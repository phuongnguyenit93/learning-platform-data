# Fine-grained access

## 1. What is fine-grained access?

**Fine-grained access** is making authorization decisions at a granular enough level to reflect the exact permitted scope: not merely whether a user can enter a feature, but which action they may perform, on which specific resource, on which data fields, and under what context.

For example, two users both hold the `Reviewer` role yet are assigned to different teams. Allowing both to open the expense-review screen does not mean they may approve every reimbursement request in the organization.

A decision may need to answer:

```text
Is Binh allowed to approve reimbursement request e-104
of tenant-a, belonging to team-7,
at its current amount and current status,
within the active session?
```

“Granularity” does not come from the number of role names or database tables. It comes from modeling and enforcing the distinctions that actually govern access.

| Control level | Illustrative question |
|---|---|
| Feature | Is the user allowed to use the expense management feature? |
| Action | May the user read, edit, submit, or approve? |
| Object or record | Which reimbursement requests may the user act on? |
| Attribute or field | Which fields may the user view or modify? |
| Context and state | Do session assurance, limits, team relations, and business state qualify? |

A coarse gate remains useful to block callers who have no business using a feature at all. However, per-object and data-level constraints must be checked where full context is available.

## 2. Object-level and property-level authorization

Two boundaries commonly missed are permissions on individual objects and permissions on properties of those objects.

**Object-level authorization** confirms whether the subject may perform the requested action on the exact object. Being allowed to read one’s own reimbursement request does not automatically grant permission to read someone else’s by swapping an ID in the URL. OWASP highlights this as the core of Broken Object Level Authorization. [OWASP API1:2023](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)

**Property-level authorization** confirms which specific attributes the subject may read or modify. Viewing a reimbursement request does not imply viewing payout bank account numbers; editing a description does not imply editing the submitter or approval state. OWASP covers both sensitive property exposure and unauthorized property modification under Broken Object Property Level Authorization. [OWASP API3:2023](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/)

These two layers complement each other. An API that filters records properly yet serializes the whole entity can still leak sensitive fields. An API that filters fields carefully yet loads an unauthorized record is still broken.

### 2.1. Fine-grained access is not tied to a single model

Several mechanisms can express granular permissions:

| Representation | Role in a decision |
|---|---|
| RBAC | Defines feature categories or action sets available to a role |
| ACL | Records per-resource grants for users, groups, or workloads |
| ABAC | Evaluates attributes of the subject, resource, and context |
| ReBAC | Evaluates relationships such as team membership, assignee, or owner |
| Business policies | Enforces state transitions, limits, separation of duties, and workflow rules |

For example, the `Reviewer` role unlocks participation in reviews; team-assignment relations define scope; amount limits and currency determine which requests are approvable; session policy requires adequate authentication assurance.

You do not need a new role for every combination of team, amount, and state. Frequently changing dimensions can be represented via relationships or attributes rather than multiplying roles.

### 2.2. Granular permissions must reflect product semantics

Splitting into too many permissions with no business distinction makes configuration hard to understand. Conversely, collapsing reading, editing, sharing, and approving into a single “manage” permission grants broader rights than needed.

A useful permission boundary aligns with differences in effect, data sensitivity, authorized actors, or control requirements. You should be able to explain why two actions need distinct permissions.

## 3. End-to-end example: multi-tenant reimbursement platform

Suppose an application processes reimbursement requests across multiple organizations. A record has these fields:

```text
expenseId
tenantId
teamId
submitterId
amountMinor
currency
description
status
bankAccountNumber
internalRiskNote
version
```

`amountMinor` is an integer representing the amount in the currency’s smallest unit defined by the application. Comparing approval limits must use matching currency and unit conventions; never compare raw integers across different currencies directly.

Example states include `DRAFT`, `SUBMITTED`, `APPROVED`, and `REJECTED`. These values are part of the product contract, not a universal standard for every reimbursement flow.

### 3.1. Example rules

All operations require a valid identity, active account, and verified tenant scope. On top of that, we define these rules:

| Action | Key conditions |
|---|---|
| Read basic info | Submitter reads own requests; team-assigned reviewer reads team requests in `SUBMITTED`, `APPROVED`, or `REJECTED` |
| Edit draft content | Submitter edits own request while `DRAFT`, restricted to allowed fields |
| Submit request | Submitter transitions `DRAFT` to `SUBMITTED` after data validation |
| Approve | Reviewer assigned to the right team, not self-approving, request is `SUBMITTED`, amount within limit in matching currency, session meets required assurance |
| View full bank account | Not granted via basic read; requires dedicated payout action and actor |
| View internal risk notes | Not granted to submitters or reviewers via basic read |

This is an illustrative policy. Real systems may have multi-tier approvals, dedicated accounting permissions, or exception workflows; those cases must be modeled explicitly.

### 3.2. Concrete data for tracing decisions

```text
Expense:            e-104
Tenant:             tenant-a
Team:               team-7
Submitter:          user:an
Amount:             2_000_000 minor units
Currency:           VND
Status:             SUBMITTED
Version:            12

Reviewer:           user:binh
Assigned scope:     tenant-a / team-7
Limit:              5_000_000 VND minor units
Session assurance:  HIGH
```

Under these rules, Binh may approve `e-104` if all facts remain valid at enforcement time.

If `e-104` belongs to `team-9`, Binh cannot approve it merely by holding the same role. If Binh is the submitter, the no-self-approval rule blocks it. If the request currency differs from the limit currency, do not ignore that difference and compare raw integers.

### 3.3. Roles do not replace scope

An overly broad check looks like:

```text
if actor has role REVIEWER:
    allow approving any expenseId
```

It ignores tenant, team, submitter, amount, status, and session. Fine-grained access adds the exact distinctions that change the decision rather than treating a role name as the whole answer.

## 4. Inputs must come from authoritative sources

An accurate policy expression still yields wrong results if inputs are controlled by the caller.

| Fact | Authoritative source in the example |
|---|---|
| User identity and session level | Authentication context verified by the backend |
| Account status | Identity lifecycle management source |
| Active tenant | Verified tenant membership or grant |
| Team, submitter, amount, request status | Business record from the expense store |
| Reviewer’s assigned team | Governed assignment or permission-relation store |
| Approval limit and limit currency | Controlled approval-authority configuration |
| Fields client wants to change | Untrusted payload, checked against policy |

Clients may send resource IDs and proposed changes. Clients must never self-assert “I review this team”, “this resource belongs to my tenant”, or “my session assurance is HIGH”.

Even backends must separate verified facts from forwarded data. A service with a valid workload identity that forwards frontend-declared claims verbatim can still feed corrupted inputs to the evaluator.

### 4.1. Scope and identifiers need unambiguous meaning

A decision request can be represented as:

```text
subject:   user:binh
action:    expense:approve
resource:  expense:e-104
tenant:    tenant-a
context:   session, team assignment, limit, and record snapshot
```

Do not equate HTTP methods with full action semantics. Submitting, approving, and rejecting may all use `POST` while requiring different policies.

Similarly, an OAuth scope permitting calls to the reimbursement API group does not select which records may be accessed. Scopes and per-object permissions must be combined per application contract.

### 4.2. Missing data is not evidence permitting access

If team assignment or approval limits cannot be fetched, the system lacks sufficient basis to approve. Never default limits to infinity or teams to the entire tenant.

Operational tooling can distinguish input errors, dependency failures, and policy denials, yet only a valid permit decision opens execution. Indeterminate states must never be treated as `PERMIT`.

## 5. Separating decision from enforcement

In a policy-based architecture, the PDP evaluates rights while the PEP sits on the resource operation path and enforces outcomes. Both roles may run in one process or across separate services.

```mermaid
sequenceDiagram
    participant U as User
    participant S as Expense service / PEP
    participant A as Attribute and relation source
    participant P as Policy evaluator / PDP
    participant D as Expense store

    U->>S: Request to approve e-104
    S->>D: Fetch record snapshot within tenant scope
    D-->>S: e-104, version 12
    S->>A: Fetch assignments, limits, and valid context
    A-->>S: Verified facts
    S->>P: Evaluate expense:approve
    P-->>S: Decision for exact subject/action/resource
    alt Permitted and state still valid
        S->>D: Conditional transition SUBMITTED -> APPROVED
        D-->>S: Update result
        S-->>U: Business response
    else No valid permit decision
        S-->>U: Do not execute approval
    end
```

A PDP returning `PERMIT` does not mutate the record by itself. The PEP must still apply the exact action, target object, and required enforcement conditions.

Conversely, an API returning `DENY` after already updating data fails to protect the operation. Checks must complete before protected side effects and coordinate with data state at execution time.

## 6. Single-record access vs. multi-record queries

Checking one specific expense answers: “May Binh read `e-104`?”. A listing endpoint must answer: “Which expenses may Binh read?”.

These are related but distinct problems. OPA distinguishes evaluating a request with a known target from finding values or resources that satisfy policy; the latter can yield filtered data or filter predicates. [OPA, Data Filtering](https://www.openpolicyagent.org/docs/filtering)

### 6.1. Filter by permissions before exposing results

For the branch where employees read only their own submissions, an illustrative query is:

```sql
SELECT expense_id, amount_minor, currency, description, status
FROM expenses
WHERE tenant_id = :verified_tenant_id
  AND submitter_id = :verified_subject_id
ORDER BY expense_id
LIMIT :page_size;
```

Named parameters represent values bound through the data-access layer, never string concatenation from requests.

This query illustrates only the submitter-reads-own branch. It does not express reviewer rights, reviewer status constraints, or other grant paths. Supporting those requires predicates matching the policy rather than simply dropping the submitter condition.

Tenant and subject parameters must originate from verified backend context. Renaming a client-supplied `userId` parameter to `verified_subject_id` does not establish trustworthiness.

### 6.2. Pagination and counts must share the same scope

Fetching 100 arbitrary records and discarding unauthorized ones can yield empty pages even when valid records follow. Returning a tenant-wide total count alongside user-filtered items can also leak out-of-scope information.

You can push permission filters to the query source, use an authorized-resource index, or process batches with an appropriate pagination contract. What matters is that datasets, counts, cursors, and ordering never leak unauthorized data.

Do not assume every policy translates faithfully into a single SQL clause. If using a translator or partial evaluation, restrict supported constructs and verify that filter predicates match decision policy semantics.

A policy-to-filter translation error must never cause the system to drop permission clauses and return the unfiltered list anyway.

### 6.3. Search and aggregations are protected data too

Submitter names, invoice snippets, autocomplete suggestions, counts, and total amounts can all be sensitive. Protecting the detail endpoint is insufficient if a statistics endpoint exposes other teams’ data.

Even when individual rows are hidden, repeated aggregate queries can allow inferring single-record values. If the product must curb inference, design appropriate aggregation policies; row-level read permissions alone do not solve that entire problem.

## 7. Permission to read a record does not mean reading every field

Suppose Binh may read basic details of `e-104`. The response might include:

```json
{
  "expenseId": "e-104",
  "amountMinor": 2000000,
  "currency": "VND",
  "description": "Business travel expense",
  "status": "SUBMITTED"
}
```

The response does not automatically include `bankAccountNumber` or `internalRiskNote`. Those fields fall outside basic read permission in this example, even if the backend loaded them for another internal task.

One implementation uses explicit DTOs or projections per read privilege. When a new field is added to the domain entity, it will not automatically appear in APIs just because a serializer dumps the entity.

### 7.1. A field mask is an enforcement contract

If a PDP returns a field mask, an illustrative response might be:

```json
{
  "effect": "PERMIT",
  "action": "expense:read",
  "resourceId": "e-104",
  "readableFields": [
    "expenseId",
    "amountMinor",
    "currency",
    "description",
    "status"
  ],
  "policyRevision": "expense-policy-8"
}
```

This is a custom JSON format explaining the design, not a standard schema of any specific product.

The PEP must verify that the response matches the request and then strictly apply the field set. If the PEP reads only `effect` and ignores `readableFields`, enforcement no longer matches the granular decision.

Policy field names must map against an internal allowlist of supported attributes. Never pass arbitrary field strings into dynamic SQL or unrestricted reflection.

If a contractually required response field cannot be disclosed under granted permissions, the system needs defined handling. Never include sensitive fields just to make a response “complete”.

### 7.2. Masking must happen before release

Returning full bank account numbers in JSON and hiding them with CSS does not protect data. The raw value remains in the payload, browser DevTools, and frontend logs.

Partial masking, omitting the field completely, and returning a transformed value are three distinct options. Decide who sees what and how much disclosure is acceptable.

In GraphQL, a requested field is not a permitted field. Resolvers or data-assembly layers must enforce the same policies as corresponding REST paths; never treat a schema field’s existence as authorization to expose it to every caller.

## 8. Write permissions must control each change

An employee may edit their own expense while it is `DRAFT`. Per the example, they may edit `description`, `amountMinor`, and `currency` when valid.

They must not directly modify:

```text
tenantId
teamId
submitterId
status
approvedBy
bankAccountNumber
internalRiskNote
system-managed version
```

Some fields change through dedicated actions elsewhere, such as submission or payout processing. That does not make them editable via the draft-update endpoint.

### 8.1. Validate the set of requested fields

The check can be expressed as:

```text
requested_fields ⊆ allowed_fields(actor, action, resource, context)
```

In this illustrative design, if a payload includes any disallowed field, the entire update request is rejected. This lets callers recognize unaccepted changes rather than silently dropping fields while reporting success.

Other products may allow partial updates, provided they document return behavior clearly and avoid misleading callers into thinking everything succeeded.

Check fields even when the client-supplied value appears identical to the current value. Normalization and equality rules can vary; a write-protected field should not become a controllable input merely because one request leaves it unchanged.

### 8.2. Check both prior state and intended target state

Draft-editing rights do not allow using the payload to flip status to `APPROVED`. Amount-editing rights do not allow submitting negative amounts or corrupting currency units.

An update flow should verify:

```text
Does the current state permit this action?
Does the actor have permission on this exact record?
Are all modified fields within allowed scope?
Is the resulting target state valid?
Is the write still bound to the checked version?
```

Data validation and authorization are separate checks. A valid amount does not prove the actor may change it; an authorized actor does not make a negative amount valid.

### 8.3. State-transition endpoints need distinct actions

You can separate endpoints:

```text
PATCH /expenses/e-104/draft
POST  /expenses/e-104/submit
POST  /expenses/e-104/approve
POST  /expenses/e-104/reject
```

Splitting endpoints expresses business intent, yet path names alone do not protect operations. Every route must still check action, object, state, and relevant conditions.

If a system uses a unified endpoint, change classification must map accurately to the specific actions requiring authorization instead of checking one generic `update` permission for all mutations.

## 9. Java-syntax illustration of approval policy logic

The following is Java-syntax pseudocode clarifying policy conditions. Types and helpers carry illustrative names; this is not a library API or production-ready service.

```java
Decision canApprove(
        VerifiedSubject actor,
        ExpenseSnapshot expense,
        ApprovalGrant grant,
        VerifiedContext context) {

    if (!inputsValid(actor, expense, grant, context)) {
        return Decision.indeterminate("INVALID_OR_MISSING_INPUT");
    }

    if (!actor.isActive()
            || !actor.canUseTenant(expense.tenantId())) {
        return Decision.deny("SUBJECT_NOT_ELIGIBLE");
    }

    if (!grant.approverId().equals(actor.id())
            || !grant.tenantId().equals(expense.tenantId())
            || !grant.teamId().equals(expense.teamId())
            || !grant.isActiveAt(context.serverTime())) {
        return Decision.deny("APPROVAL_SCOPE_MISMATCH");
    }

    if (expense.submitterId().equals(actor.id())) {
        return Decision.deny("SELF_APPROVAL_FORBIDDEN");
    }

    if (expense.status() != ExpenseStatus.SUBMITTED) {
        return Decision.deny("STATE_NOT_APPROVABLE");
    }

    if (!expense.currency().equals(grant.currency())) {
        return Decision.deny("CURRENCY_MISMATCH");
    }

    if (expense.amountMinor() > grant.limitMinor()) {
        return Decision.deny("APPROVAL_LIMIT_EXCEEDED");
    }

    if (context.assurance() != Assurance.HIGH) {
        return Decision.deny("STRONG_SESSION_REQUIRED");
    }

    return Decision.permit("EXPENSE_APPROVAL_ALLOWED");
}
```

`inputsValid` here checks identifier completeness, data types, positive amounts, non-negative limits, and required attributes. Authoritative sourcing and freshness belong to the layer building these verified snapshots.

The `Verified` prefix describes an input contract only. Renaming a client-submitted object to `VerifiedSubject` does not create verification proof.

### 9.1. No self-approval is an object-level condition

One user may hold both employee and reviewer roles. Checking only the reviewer role allows that user to approve their own requests.

The condition `expense.submitterId() != actor.id()` binds to the specific record. It must apply alongside scoped reviewer permissions rather than treating dual roles as an error or skipping the rule when the second role exists.

This is an example of separation of duties. Flows requiring dual approval or barring creators from executing payouts must likewise model those relationships and state transitions.

### 9.2. Session assurance needs an explicit definition

`HIGH` here is an application-mapped level derived from authentication evidence and system policy. It is not a boolean chosen by the frontend.

If a user must step up authentication, completing step-up must produce a new backend-accepted context, followed by re-evaluating against current resource state. Never unconditionally reuse a decision generated beforehand.

## 10. Snapshot decisions must match the persisted mutation

After policy permits `e-104` at version 12, an illustrative conditional update is:

```sql
UPDATE expenses
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND expense_id = :expense_id
  AND status = 'SUBMITTED'
  AND submitter_id <> :verified_actor_id
  AND version = :expected_version;
```

This statement illustrates record-level preconditions at execution time. It does not replace the full policy: reviewer rights, team grants, limits, and session assurance were verified in the decision flow.

If zero rows are updated, never report approval succeeded merely because the earlier check returned `PERMIT`. The record may have changed state, version, or scope; handle it per conflict and disclosure contracts.

Version checks work only when every relevant field mutation bumps the version consistently. Changing team or amount without incrementing `version` lets operations act under stale-data decisions.

### 10.1. Some facts live outside the record’s transaction

An approval grant can be revoked in the authorization store while the expense stays at version 12. An expense version check alone cannot detect that change.

Depending on product requirements, re-check grants close to execution, use a revision mechanism, or coordinate state explicitly. No single `UPDATE` statement merges independent systems into one atomic transaction.

Concurrent approval requests must also avoid duplicate side effects. Conditional state transitions and idempotency controls complement authorization checks; they do not replace them.

### 10.2. `PERMIT` alone may be insufficient when obligations apply

An engine may issue a permit paired with obligations, such as disclosing only a subset of fields or persisting a mandatory audit event before releasing data.

If the PEP cannot support or fulfill a required obligation, it must not treat `PERMIT` alone as sufficient. Contracts between decision and enforcement layers must govern this upfront.

## 11. Databases can assist, with clear protection boundaries

Service-layer checks can be reinforced with database controls such as Row-Level Security restricting readable or mutable rows by policy.

PostgreSQL enforces default deny when RLS is enabled with no matching policies. However, superusers and roles with `BYPASSRLS` bypass RLS; table owners also bypass it unless forced. Inspect both policies and actual runtime connection roles. [PostgreSQL, Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)

RLS alone does not guarantee sensitive fields are stripped from API responses, prevent self-approval, or verify session assurance. Enforce those at layers holding the necessary facts and authority.

When using connection pools, set and clear request user/tenant context within proper scope. Never let a subsequent request inherit a previous request’s context, and never confuse a shared database login with end-user identities.

Supplementary controls help only when data access paths actually traverse them. Admin tools, background jobs, and privileged roles must be evaluated within the same design.

## 12. Workload identity vs. acting on behalf of users

In multi-service architectures, separate the caller’s technical identity from the user identity on whose behalf work runs.

```text
caller workload: expense-api
subject user:    user:binh
action:          expense:approve
resource:        expense:e-104
```

`expense-api` having technical permission to call the evaluator or update the database does not permit Binh to approve arbitrary records.

### 12.1. Avoid applying broad service privileges to user requests

A common flaw is letting a gateway authenticate the user while downstream services use a broad machine account and skip user checks. Every authenticated user then effectively inherits the service’s scope.

In the example’s delegated model, verify the workload is permitted to perform that category of work, propagate user identity over trusted channels, and enforce user policy on the resource.

An `X-User-Id` header does not prove delegation by itself. If internal headers are used, govern who can set them and strip forged values from external callers; use identity-propagation mechanisms suited to the architecture.

### 12.2. Autonomous workload tasks are a separate case

A payout service may hold `payout:prepare` for `APPROVED` expenses in a specific tenant scope. That is a workload permission, not a reviewer’s basic read permission.

If the task needs full bank account numbers, the allowed field set for payout preparation differs from the expense-reading API. Never expose those sensitive fields to reviewers merely to reuse one shared response type.

Workload rights also need a lifecycle: owning team, resource scope, action set, lifetime or conditions, and revocation. A service name must never act as an undocumented superuser role in code.

## 13. Batch and asynchronous operations still need granular permissions

A request may contain a list of expenses:

```json
{
  "expenseIds": ["e-104", "e-105", "e-106"]
}
```

You cannot check the first expense and apply that decision to the entire list. Each item may differ in tenant, team, submitter, amount, or state.

### 13.1. Choose operation atomicity explicitly

Two common product contracts:

| Contract | Behavior when one element is unauthorized |
|---|---|
| All-or-nothing | Execute none of the batch if the full set fails design conditions |
| Per-item results | Execute only authorized items and return structured per-item outcomes |

This is a business and transactional choice, not an automatic property of fine-grained access. Also specify handling for non-existent IDs and error disclosure depth.

A partial-outcome response should not leak details about expenses the caller is unauthorized to know exist.

### 13.2. Permission to create, run, and download jobs

An export job has at least three moments to examine:

```text
1. User requests creating the job.
2. Worker reads and processes data.
3. A principal downloads the output file.
```

Permission at creation time does not guarantee permissions stayed unchanged until execution. Depending on requirements, the job may re-verify active scope and rights, or rely on a dedicated time-bounded delegated authorization.

Export files are resources too. Control who may download them and for how long, rather than relying solely on sharing a generated URL upon completion.

Permission to read individual expenses does not necessarily imply bulk export. Exporting creates higher aggregation and copying risk, so products may require a dedicated permission.

## 14. Revocation and caching across decision dimensions

Fine-grained access highlights multiple factors that alter outcomes. Caching solely by user and resource is usually insufficient when action, fields, session assurance, team, or limits also affect decisions.

In the example, approval depends on:

```text
Identity and account status
Authorized tenant
Reviewer team assignment
Limit and currency
Submitter, status, amount, and expense version
Session assurance level
Policy version
```

Designs can use revisions, invalidation, bounded reuse windows, or evaluation close to execution. What matters is knowing which changes must invalidate prior results.

### 14.1. Decision caches vs. data caches have different requirements

Full entity caches may serve internal callers only. Before returning data to a caller, the PEP must still enforce record permissions and field projections.

If a response cached for a payout workload is returned verbatim to a reviewer, bank account numbers leak even though both actors may access the same expense.

Response caches must incorporate visibility scope or build safe per-request projections. Sharing a resource ID does not mean two callers see the same fields.

### 14.2. Revoking scope does not make tokens vanish

If Binh loses a team assignment, Binh may still hold an existing session or token. Define what is read from tokens, what is reloaded live, and effective revocation latency.

Do not pack all dynamic permissions into tokens and assume valid tokens always reflect live state. Signature and expiration checks validate token integrity per contract; they do not reflect grants modified elsewhere.

For cached decisions, also distinguish revoking one grant path from losing all access. A user may hold another direct grant; investigation must trace the path producing `PERMIT` rather than inspecting only the recently removed role.

### 14.3. Dependency failures must be represented accurately

Timeouts reading limits, PDP errors, and no-matching-policy states are distinct outcomes. In this article’s design, none of them provides a basis to permit approval.

A system may use a valid snapshot within an approved window. Still, “we had data earlier” does not prove the snapshot is fresh enough for the current action.

Improving availability should rely on deployment architecture, data sourcing, and suitable staleness budgets—not turning authorization failures into default permits.

## 15. Audits must capture reasons and enforcement scope

When investigating a decision, “Binh is a reviewer” is too vague. A useful trace shows which team scope Binh held, which expense was evaluated, and which conditions produced the outcome.

Recorded details may include:

```text
requestId and decisionId
caller workload and subject
tenant, action, resource
policy revision
evaluated expense version
observed assignment and limit revisions or markers
effect and reasonCode
permitted field projection or allowed field changes
PEP enforcement outcome
```

Not every source provides global revisions. Record freshness evidence matching real capabilities rather than inventing markers that imply a unified snapshot where none exists.

### 15.1. Decision and business effect are distinct events

A `PERMIT` may lead to no update if the expense version changed. Conversely, an `APPROVED` record requires a corresponding permit basis and actor.

Linking decision traces with enforcement outcomes helps separate policy bugs, data errors, and integration mistakes. Logging only at the PDP misses service paths that skip enforcement.

Logging must also minimize exposure. Never dump full bank account numbers, raw tokens, or invoice contents into logs merely to explain authorization. Fields permitted in API responses are not necessarily safe to replicate across every observability store.

### 15.2. Permission changes are privileged operations too

Who assigns reviewers, who raises approval limits, and who edits session policy are administrative decisions affecting authorization.

Do not guard the approval endpoint finely while letting ordinary users edit their own limits or team assignments. Granting and modifying permissions must be bounded by scope and delegation rules.

When emergency or break-glass paths are needed, define actions, scope, duration, and audit trails. Avoid an unexplained “admin is always allowed” branch hiding remaining constraints.

## 16. Design verification scenarios

The table below lists learning scenarios for the illustrative policy, not test results from a real system:

| Scenario | Expectation |
|---|---|
| Submitter reads own expense in valid tenant | Reads basic info projection |
| Submitter swaps ID to another person’s expense | Denied; knowing ID grants nothing |
| Reviewer assigned to `team-7` reads `team-9` expense | Denied unless another grant path applies |
| Same-team reviewer reads expense in another tenant | Blocked by tenant boundary |
| In-scope reviewer requests `bankAccountNumber` | Field omitted outside basic read rights |
| Employee edits `description` on own `DRAFT` expense | Allowed when input is valid |
| Same request also edits `submitterId` or `status` | Whole request rejected per example contract |
| Reviewer approves own submission | Denied |
| Amount exceeds limit in matching currency | Denied |
| Request currency differs from limit currency | Does not compare raw integers and allow |
| Session below required assurance level | Not approved; needs upgraded auth context and re-check |
| Record changes amount or team after evaluation | Conflict detected via appropriate version check |
| Reviewer grant revoked while record unchanged | Do not rely solely on expense version to assume grant remains valid |
| One item in batch is unauthorized | Enforces published all-or-nothing or per-item contract |
| Cache holds response with more fields than caller may view | Never returns over-broad cached payload |
| Export worker runs after requester loses rights | Follows defined job authorization and re-check policy |
| PDP fails or response lacks required condition | Does not execute merely because explicit `DENY` is absent |
| Service holds permission yet DB connection bypasses RLS | Recognize real protection scope rather than assuming RLS blocks it |

Meaningful tests inspect returned payloads, mutated fields, and business side effects. Testing a boolean function alone misses serializers, list queries, and background tasks taking alternate paths.

Test pairs differing along a single dimension: same user different tenant, same tenant different team, same expense different action, same action different field, or same data with different session assurance. That pinpoints exactly which dimension was overlooked.

## 17. Designing granularity without losing maintainability

Fine-grained access can be built around a clear list of actions and resource scopes rather than starting with dozens of role names or ad-hoc exceptions.

For each action, identify which facts govern permission, which sources are authoritative, where enforcement sits, and which mutations invalidate prior decisions. Then define protections for records, fields, listings, and state transitions.

Depending on architecture, you can use an embedded library, a policy engine, or a dedicated authorization service. Splitting out a separate service does not automatically make permissions finer; a service-layer function can enforce fine policies cleanly when inputs and all execution paths are controlled.

The invariant to preserve is matching decision scope to the scope of disclosed data and executed side effects. Feature-level access is the entry point; permission on the exact object, exact fields, exact action, and exact moment completes access control for that operation.
