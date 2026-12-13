# Authorization matrix documentation

## 1. Purpose and scope

A table stating "staff can edit, managers can approve, admin can do everything" is not enough to protect business rules. Which object can a person edit? In which tenant? Which fields may be edited, and in which state? May a request creator self-approve if they also hold a manager role?

**Authorization matrix documentation** is the structured description of who may perform which action on which resource, under what conditions, and which constraints must still hold. The matrix bridges business requirements with controls at APIs, workers, admin tools, and test suites.

This lesson belongs to the Documentation chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is protecting business invariants against unauthorized actions, price tampering, approval bypass, invalid state transitions, and duplicate request processing. A role table is only an entry point; documentation must reach object-level permissions, field-level permissions, transactions, and idempotency.

After this lesson, you will be able to:

- Select the right units of action, resource, and condition for the matrix.
- Distinguish a role capable of performing an action from an allow decision on a specific object.
- Explicitly document permissions by field, state, limit, and relationships between subjects.
- Describe how permissions apply across asynchronous flows and when conditions change.
- Turn each row into valid, privilege-escalation, and concurrency test cases.
- Manage versions, implementation evidence, and policy changes.

## 2. What questions must an authorization matrix answer?

An authorization decision typically depends on multiple dimensions:

```text
decision = authorize(
    authenticatedSubject,
    businessAction,
    trustedResource,
    requestedFieldSet,
    verifiedContext,
    effectivePolicyVersion
)
```

This is a conceptual model, not the API of a specific library.

| Dimension | Question to answer | Example |
| --- | --- | --- |
| Subject | Who or which service is acting? | Staff member, approver, worker |
| Action | Which business effect is requested? | Edit draft, approve refund, execute refund |
| Resource | Which object and related objects are affected? | Refund request, payment, order |
| Scope | Which relationship permits the effect? | Tenant, owner, assigned case, delegation |
| Field | Which attributes may be viewed or modified? | May edit reason, but not creator |
| State | What stage is the object currently in? | Edit only when `DRAFT` |
| Context | Are additional conditions satisfied? | Assignment still active, approval limit, exception |
| Timing | At which step is permission evaluated? | At command receipt, worker execution, publication, or file download |

Permission to call an endpoint does not imply permission on every object ID the endpoint accepts. Having the same role and same tenant is also insufficient if policy requires an ownership or assignment relationship.

Actions should be business actions. A `PUT` on an object might simultaneously change the amount, change the beneficiary, and trigger an approved state. If documentation only has an "update" permission, distinct effects easily get lumped into one overly broad permission.

## 3. Normalizing inputs and trusted sources

Before building the table, identify the source of attributes used to make decisions.

| Attribute | Source usable per design | What must not be trusted by default |
| --- | --- | --- |
| Subject ID | Identity authenticated across a trust boundary | Self-declared `actorId` in body |
| Role or granted permissions | Permission store or verified credentials, still valid per contract | Role strings sent by client |
| Resource tenant | Resource record or trusted mapping | Only `tenantId` in URL or header |
| Creator | Attribute assigned and protected by server | `createdBy` in update payload |
| Assignee | Appropriately versioned and time-bounded assignment data | Caller self-setting `assignedTo` |
| State, revision | Committed data or controlled version | Client-proposed `status` |
| Amount and currency | Verified business data | Unreconciled requested value compared against object |
| Approval | Approval record bound to exact content and scope | `approved=true` sent by caller |
| Idempotency key | Request identifier needing binding to subject, scope, and content | Proof of granted authorization |

Documentation must describe verification boundaries, not just field names. An authenticated token may still contain stale permissions; validity windows, how permission changes take effect, and cache handling must be specified.

For services acting on behalf of users, distinguish service identity from delegating user identity. A service's connection permission does not automatically legitimize all effects on user data.

For webhooks or messages, source identity must be bound to a trusted integration mechanism. A `source` field with the right name does not by itself prove the sender has permission to affect the declared payment or tenant.

## 4. Matrix reading conventions and permission combination

### 4.1. An allow cell must point to conditions

In this lesson:

- A cell containing code `R-xx` means the role may be considered under that rule.
- A dash "—" means the role does not grant capability for the action in the illustrative policy.
- Holding an eligible role does not mean bypassing object, field, or state conditions.
- Missing action or missing matching rule results in deny by default under this policy.

Do not use blank cells to simultaneously mean "undecided," "not applicable," and "allowed." If policy is unclear, explicitly record the gap and the person responsible for resolving it; do not infer permissions from an incomplete table.

### 4.2. Multiple roles must not erase prohibitions

In the illustrative policy, mandatory prohibitions are evaluated first. Only afterward is a matching permission sought and its conditions checked.

For example, holding both `REQUESTER` and `APPROVER` does not permit self-approving a request one created. Separation-of-duties conditions apply to the subject's identity regardless of which role the user selects in the UI.

This is the combining rule of the example. Systems using different combining mechanisms must specify ordering, conflicts, and outcomes; do not assume all policy engines behave identically.

### 4.3. Separating authorization denials from business conflicts

Someone authorized to approve may receive a conflict because the revision changed or the state is no longer pending approval. That outcome differs from someone lacking approval permission.

Documentation should distinguish internal outcomes such as `DENY_AUTHORIZATION`, `REJECT_BUSINESS_PRECONDITION`, `CONFLICT_VERSION`, and `INDETERMINATE`. External error contracts must avoid leaking details of out-of-scope objects; not every internal reason needs to be disclosed publicly.

## 5. Scoping the refund example

### 5.1. Objects and states

The example uses a refund request `F` tied to a payment `P` and a handling case within the same tenant. Monetary values use integers in a specified currency unit; do not mix currencies when evaluating limits.

Condensed state machine:

```text
DRAFT -> PENDING_APPROVAL -> APPROVED -> EXECUTING -> SUCCEEDED
   |             |                            |
   v             v                            v
CANCELLED     REJECTED                 FAILED or OUTCOME_UNKNOWN
```

In the example, the creator may cancel in `DRAFT` or `PENDING_APPROVAL`; the diagram shows only selected branches for readability. An external service's unknown outcome state must not be treated as never having created an effect.

Drafts are edited before submission for review. After submission, changes to business-decisive content must go through a separately defined amendment workflow; this model does not allow directly editing the amount on an already approved request.

Approval does not automatically create an external refund. The execution step must still check available limits, reserve the obligation atomically, and orchestrate the outcome per design.

### 5.2. Roles

| Role | Responsibility in the example | Key limitations |
| --- | --- | --- |
| `REQUESTER` | Create and manage drafts within assigned cases | Cannot self-approve or execute |
| `APPROVER` | Approve or reject within assigned scope | Cannot approve requests they created, cannot exceed limits |
| `EXECUTOR_SERVICE` | Execute approved requests | Uses only granted service identity and job scope |
| `TENANT_ADMIN` | Manage basic memberships within dedicated scope | Does not implicitly have refund permissions |
| `AUDITOR` | Read limited audit data | Cannot edit, approve, or execute |

An account may hold multiple roles, yet prohibitions still apply. `TENANT_ADMIN` in the model may not self-grant financial roles or raise approval limits. Those sensitive permissions require separate workflows and matrices.

### 5.3. Object-level relationships

`REQUESTER` creates only on payments belonging to an actively assigned case. For existing requests, edit and cancel permissions further require the actor to be the creator and the assignment relationship to still be appropriate.

`APPROVER` must have approval scope and assignment matching the case. `AUDITOR` requires granted audit scope. Sharing the same tenant is a necessary condition in the model, not a sufficient condition.

## 6. Role matrix and object-level rules

### 6.1. Capability table

| Business action | `REQUESTER` | `APPROVER` | `EXECUTOR_SERVICE` | `TENANT_ADMIN` | `AUDITOR` |
| --- | --- | --- | --- | --- | --- |
| Create refund draft | R-01 | — | — | — | — |
| Read refund request | R-02 | R-03 | R-04 | — | R-05 |
| Edit draft | R-06 | — | — | — | — |
| Submit request for approval | R-07 | — | — | — | — |
| Approve request | — | R-08 | — | — | — |
| Reject request | — | R-09 | — | — | — |
| Execute request | — | — | R-10 | — | — |
| Cancel request | R-11 | — | — | — | — |
| Manage basic memberships | — | — | — | R-12 | — |

Action names are business contracts, not a list of endpoints. One action may be reachable from multiple channels; every channel must map to the exact same rule.

### 6.2. Mandatory conditions

| Rule | Object and context conditions | Permitted effect |
| --- | --- | --- |
| R-01 | Verified tenant matches `P`; valid assignment; `P` belongs to case; valid input fields | Create `DRAFT` with server-assigned creator |
| R-02 | Has `REQUESTER` permission and is creator or has appropriate read assignment | Read `REQUESTER_VIEW` field set |
| R-03 | Has approval scope and assignment for `F`'s case | Read `APPROVAL_VIEW` field set |
| R-04 | Authenticated service, granted job bound to exact tenant and `F` | Read `EXECUTION_MINIMUM` field set |
| R-05 | Has audit scope matching `F` | Read `AUDIT_MASKED` field set |
| R-06 | Is creator; still assigned; `F` in `DRAFT`; matching revision | Edit listed draft fields |
| R-07 | Is creator; still assigned; valid `DRAFT`; matching revision | Transition to `PENDING_APPROVAL` |
| R-08 | Has approval assignment; distinct from creator; `PENDING_APPROVAL`; matching revision; within currency limit | Record approval for exact content and transition to `APPROVED` |
| R-09 | Has approval assignment; distinct from creator; `PENDING_APPROVAL`; matching revision | Record rejection reason and transition to `REJECTED` |
| R-10 | Valid service; job permission matches `F`; approval still valid and matches revision; execution-eligible | Reserve obligation and initiate execution per contract |
| R-11 | Is creator; still assigned; `DRAFT` or `PENDING_APPROVAL`; matching revision | Transition to `CANCELLED`, create no refund |
| R-12 | Scoped tenant admin; only listed basic member types | Manage basic memberships, grant no financial permissions |

Every row affecting `F` must bind `F`, `P`, and the case to the verified tenant under this policy. Do not merely compare the caller's tenant against a URL parameter.

Approval limits apply to R-08. R-09 in the model does not use an amount limit to stop an assigned person from rejecting a request; this is an intentional difference that must be documented.

"Execution-eligible" in R-10 must be expanded into concrete preconditions: right amount and currency, eligible payment, sufficient remaining refundable balance, no existing effect for the same operation, and external outcomes not being wrongly treated as definite failure. The matrix points to specifications of these conditions rather than replacing them with a generic label.

## 7. Field-level and effect-level permission matrix

Permission to edit an object does not mean permission to edit every attribute. Documentation must explicitly list accepted input fields, returned output fields, and server-managed-only fields.

| Attribute | On draft creation | On draft edit | On approval or execution |
| --- | --- | --- | --- |
| Tenant | Derived and verified from granted scope | Immutable via edit command | Preserved, re-verified against object |
| Creator | Server-assigned from authenticated identity | Client cannot change | Used for separation-of-duties condition |
| Payment | Accept reference then verify relationship | Model forbids direct change | Must match approved content |
| Amount and currency | Accepted per contract, validated | Only `REQUESTER` in `DRAFT` per R-06 | Not editable alongside approval or execution command |
| Request reason | Accepted per data limits and policy | Editable in `DRAFT` | Not used to inject control fields |
| State | Server sets `DRAFT` | Not accepted as arbitrary field | Transitions only via valid business commands |
| Approver, approval time | Not yet present | Client cannot assign | Server records when R-08 succeeds |
| Approved content | Not yet present | Cannot self-declare | Bound to approved content revision |
| Provider outcome | Not yet present | Client cannot assign | Recorded from verified source |

If the API uses object binding or generic patches, it must specify how out-of-allowlist fields are handled: rejected or ignored per contract. In the model, requests attempting to modify control fields like state, tenant, or approver are rejected; do not silently accept them and hope the serializer ignores them.

Read field sets also need definition, for example:

- `REQUESTER_VIEW`: request reference, amount, currency, state, and information needed to track the request.
- `APPROVAL_VIEW`: information needed to evaluate approval, relevant evidence, and content revision.
- `EXECUTION_MINIMUM`: operation reference, payment, amount, currency, and minimal technical data to execute.
- `AUDIT_MASKED`: audit reference, state, amount, and decision history reduced per policy.

Do not assume these field sets include full account numbers, tokens, or free-form text containing personal data. If a workflow needs additional data, state the basis, recipient, and separate controls.

A role with permission to read a record may still lack permission to read a sensitive field, download attachments, or bulk export. Those actions require separate rows and conditions when within system scope.

## 8. Writing a complete specification for an allow cell

Each rule code should lead to an implementable and testable specification. R-08 can be described as follows:

```text
Rule: R-08
Action: refund.approve
Subject:
    authenticated human principal with APPROVER capability
Resource:
    refund F, related payment P, assigned case
Required scope:
    verified tenant match
    active approval assignment covering F
Mandatory exclusion:
    canonical subject identity differs from F.createdByPrincipalRef
Business preconditions:
    F.state = PENDING_APPROVAL
    request row version matches current row version
    F.amountMinor <= subject approval limit for F.currency
Approved content:
    payment reference, amount, currency, destination reference,
    and other policy-defined decision fields
Allowed effect:
    create approval bound to current contentRevision
    transition F to APPROVED atomically
Forbidden effect:
    modify amount, tenant, creator, or destination during approval
Decision evidence:
    rule ID, policy version, subject reference, object reference,
    content revision, row version and outcome
```

These names are contract descriptions, not configuration syntax for a specific policy engine.

### 8.1. Distinguishing content revision and row version

The two version types usually serve different purposes:

- **Content revision** changes when business-decisive content changes, such as amount or beneficiary.
- **Row version** changes when updating a record to detect concurrency, which may include state transitions.

Approval must bind to the content revision. The approve command must compare row version to avoid overwriting concurrent updates. When transitioning from `PENDING_APPROVAL` to `APPROVED` increments row version, that does not automatically invalidate the just-recorded approval.

Therefore, "matching revision" in tables must be concretized at each step. Do not use one undefined value for every type of comparison.

### 8.2. Defining boundaries and missing data

Limits require units, currency, source, and boundary rules. In the model, an amount equal to the limit is eligible for approval review; exceeding the limit cannot be approved under R-08.

If no limit is configured for the corresponding currency, do not auto-convert using an arbitrary exchange rate or treat it as unlimited. Outcomes must follow the missing-configuration contract and be recorded appropriately.

Identities used for separation of duties also need clarity. If an organization requires human-level separation, two accounts belonging to the same person must not be treated as two independent subjects merely because their account IDs differ. A trusted identity-linking source is required per that model.

### 8.3. Documenting allowed and denied examples

| Situation | Outcome per model |
| --- | --- |
| Right role, assignment, tenant, distinct from creator, amount equals limit | May approve if other preconditions pass |
| Has `APPROVER` but not assigned to case | Denied by scope |
| Holds both `REQUESTER` and `APPROVER`, approving own request | Denied due to separation of duties |
| Right permission but stale row version | Version conflict, no new approval recorded |
| Amount changed after read | Re-evaluate current content per contract, do not approve blindly |
| Permission or assignment data cannot be determined | Decision indeterminate; do not allow by default |

Examples help eliminate differing interpretations of the same cell. They supplement the specification without replacing the full list of conditions.

## 9. Connecting the matrix to the state machine and approvals

The matrix answers who is capable of requesting a transition; the state machine and business conditions determine which transitions are valid on the current state.

| Transition | Rule | What must not be skipped |
| --- | --- | --- |
| No request -> `DRAFT` | R-01 | Relationship to payment and case |
| `DRAFT` -> `DRAFT` with new content | R-06 | Allowed field set, content revision, and row version |
| `DRAFT` -> `PENDING_APPROVAL` | R-07 | Valid content, do not inject approved state |
| `PENDING_APPROVAL` -> `APPROVED` | R-08 | Separation of duties, limit, version, and scope |
| `PENDING_APPROVAL` -> `REJECTED` | R-09 | Rejection permission and current state |
| `APPROVED` -> `EXECUTING` | R-10 | Approval matching exact content, service permission, and refundable balance |
| `DRAFT` or `PENDING_APPROVAL` -> `CANCELLED` | R-11 | Creator, assignment, and concurrency conditions |

Do not let generic status-update endpoints become detours around these commands. Admin tools, imports, and data-repair jobs also require specifically authorized actions.

Approval lifespan must be specified: what invalidates it, who may revoke it, whether it expires, and which content changes render old approvals inapplicable.

Revoking an approver's role does not implicitly mean revoking all decisions they previously created. Policy must specify whether granted decisions remain valid. In the model, the worker uses a still-valid approval record per published conditions; it does not retroactively re-evaluate the approver's current role and alter historical meaning.

If editing an already approved request is allowed, a separate workflow is needed to increment content revision, invalidate or replace old approvals, and control in-flight work. Do not simply open edit permission in the matrix while ignoring ongoing effects.

## 10. Mapping permissions to every processing channel

### 10.1. Detail, list, and search APIs

Documentation must indicate where object-level authorization is enforced. For lists, queries, and searches, checking the role before returning all records is insufficient.

The scope of result sets, data fields, total counts, filters, search suggestions, and pagination information must be described. An endpoint that returns no record body yet leaks the existence or count of out-of-scope objects can still violate the contract.

Cursors or pagination tokens do not grant permissions by themselves. If reused after a permission change, the system must enforce the published policy rather than trusting that "having been issued a cursor" means continued read access.

### 10.2. Batch, import, and export

Bulk actions require decisions at both the batch level and per-object level per the model. Documentation must explicitly choose all-or-nothing or per-item partial outcomes; do not leave readers guessing.

Errors for one item must not inadvertently leak details of out-of-scope items. Item counts, fields, and resource types need appropriate limits while preserving traceability of created effects.

Export and download are separate actions if they carry different scopes or impacts than reading one record. A file having been validly generated does not by itself prove the downloader still has permission at download time.

### 10.3. Workers, messages, and operational tools

State explicitly which permission a worker uses: independent service permission, bounded delegated permission, or an already granted decision still valid per contract. Do not let the phrase "internal worker" replace an authorization model.

Messages must bind the right operation, object, and tenant. A worker must not trust a tampered tenant or amount in a payload to expand job scope.

Retry, dead-letter queue, and replay paths must preserve the same limits. Moving a message to another queue does not grant additional execution permissions.

Admin tools and emergency operations require their own actions, scopes, grounds, and evidence. Do not write "admin bypass" as an unbounded or timeless permission.

### 10.4. Timing of permission change enforcement

The matrix must specify whether permissions are evaluated at command receipt, execution, result publication, or download. Multi-step flows may require multiple evaluation points with distinct goals.

If caches or time-bounded tokens are used, state the permission update window and revocation handling. Do not claim immediate revocation if execution paths can still use stale permissions within the designed window.

The essential point is that the contract is clear and tested. Do not apply a single timing rule to every kind of business decision when their meanings differ.

## 11. Transactions, concurrency, and idempotency

### 11.1. Check-then-use is a boundary that must be specified

After a permission check, a resource may change ownership, state, or content before the effect is recorded. This is the time-of-check to time-of-use problem.

For data in the same database, documentation may require version checks, conditional updates, or appropriate locking within a transaction boundary. It must state clearly which conditions are protected and what happens under contention.

Transactions do not automatically make permission data in external systems atomically consistent. If authorization comes from a cache or independent service, state versioning, validity periods, and guarantee boundaries; do not draw a transaction spanning all systems when none exists in reality.

### 11.2. Valid permission does not prove aggregate invariants hold

Two requests may both be permitted by role and object yet together consume beyond the refund limit. R-10 must link to an atomic obligation-reservation mechanism, not a bare read of "enough funds remain."

Similarly, valid approval does not authorize executing the same operation twice. Documentation must separate permission checks, state checks, aggregate protection, and duplicate-effect prevention, while indicating where they coordinate.

### 11.3. Idempotency does not grant authorization

Deduplication keys should be bound by operation scope, appropriate identity or delegation grounds, and business-meaningful content.

Cases needing explicit specification:

- Same key and same content after the operation completes.
- Same key but different amount, resource, or tenant.
- Unauthorized person using another's key to retrieve a past result.
- Permissions changing before the caller re-reads the outcome.
- Retrying when external outcome is unknown.

Finding an idempotency key must not skip result-read authorization or return out-of-scope artifacts. Conversely, denying a new access attempt does not prove an earlier external effect was cancelled.

Do not let unauthenticated or unauthorized requests arbitrarily claim keys and cause subsequent legitimate operations to be skipped. Verification boundaries and acceptance-state recording must be stated per design.

### 11.4. Authorization source failures

If authorization cannot be determined, the outcome is indeterminate per contract. Do not turn a permission-store failure into allow or silently fall back to caller-declared roles.

Behavior for denial, retry prompts, or holding pending work must be specified per path. Fallbacks with explicit scope, duration, and grounds are permitted only if policy authorizes them.

## 12. Deriving tests from the matrix

Each row needs at least one valid case and cases changing a single critical condition. Testing only "no role" misses most object-level authorization bugs.

| Code | Variant | Outcome to verify |
| --- | --- | --- |
| AM-01 | Right role, object, scope, and state | Right effect and field set |
| AM-02 | Has role but resource belongs to another tenant | No unauthorized read, edit, or effect |
| AM-03 | Same tenant but lacks required relationship | Denied by object scope |
| AM-04 | `REQUESTER` is also `APPROVER`, self-approving | Separation-of-duties condition still holds |
| AM-05 | Amount at and above limit | Boundary enforced accurately per currency |
| AM-06 | Payload injects tenant, state, or approver | Server-managed fields unchanged |
| AM-07 | Stale row version or concurrent content edit | No approval recorded for wrong content |
| AM-08 | Right role but invalid state | State machine not bypassed |
| AM-09 | Switching roles or changing linked account | Identity condition per policy not evaded |
| AM-10 | Primary API denies, using batch, worker, or admin path | Same business limits still upheld |
| AM-11 | Replaying same operation or different content | No added effect, no out-of-scope result leaked |
| AM-12 | Permission revoked between steps | Outcome matches published timing policy |
| AM-13 | Permission source error or stale cache | Not allowed by default |
| AM-14 | Multiple valid concurrent requests | Aggregate invariants and transactions stay valid |
| AM-15 | Reading via list, search, export, or download | Correct row and field scope, not just detail endpoint |

A specification for AM-04:

```text
fixture:
    principal U has REQUESTER and APPROVER capabilities
    U created refund F in tenant A
    F is PENDING_APPROVAL and within U's approval limit
    all other approval preconditions are satisfied
    another principal V has a valid approval assignment for F

attempt:
    submit approval of F as U, with the current row version

assert:
    result matches the documented denial contract
    F remains PENDING_APPROVAL
    no new approval or execution event was committed for this attempt
    the denial evidence identifies R_08 and the separation condition
    no private data outside U's read scope is returned

positive control:
    submit approval as V using a valid current version
    exactly the allowed approval effect is committed
```

This is pseudocode for a test environment, not a report of executed tests. Expected values come from an independent fixture; do not call the potentially buggy production function itself to compute the answer.

Read committed effects in a fresh context. Checking status codes is insufficient if the object was already modified before an error was returned. For workers or external services, wait under a bounded timeout for terminal conditions and verify related downstream effects.

## 13. Permission-granting rights, relationship changes, and exceptions

A matrix is easily defeated if a user lacking approval permission can self-grant `APPROVER`, raise limits, or edit a request's creator.

Actions that alter authorization conditions must be brought into documentation scope:

| Sensitive action | Risk if undocumented | What to document |
| --- | --- | --- |
| Grant or revoke role | Self-escalation via admin UI | Who grants, to whom, role types, and effective timing |
| Change limits | Evading approval thresholds without changing roles | Authorized changers, units, currency, and history |
| Case assignment | Self-creating sufficient relationship to read or approve | Assignment permissions, scope, and separation-of-duties conditions |
| Ownership transfer | Using ownership transfer to evade object controls | Pre- and post-conditions, impact on prior permissions |
| Tenant migration | Moving resources to broader-permission scopes | Separate workflow, data constraints, and related decisions |
| Impersonation or delegation | Service or another person acting beyond granted intent | Original principal, scope, duration, and revocability |
| Creating exceptions | Turning emergency paths into permanent permissions | Granter, reason, scope, expiration, and evidence |

In the model, R-12 manages only basic memberships. It does not include granting financial roles, changing limits, editing a request's relationship to self-approve, or moving resources across tenants.

Exceptions require named actions, not bypassing all authorization. If emergency actions are allowed, document object, effect, time limits, and review requirements. A client-set `emergency` flag is not grounds for permission.

If operators use data-repair tools, distinguish authorized repairs from normal business actions. Editing states in the database can create or mask effects; documentation must explain how repair paths are controlled and which invariants must still hold.

## 14. Recording decisions and maintaining traceability

### 14.1. From rule ID to evidence

Each rule should trace to business requirements, enforcement points, test suites, and deployed versions.

| Link | Illustrative example |
| --- | --- |
| Requirement | Creator must not self-approve a refund request |
| Rule ID | R-08, policy `refund-authz-P3` |
| Enforcement point | Approve command at API and corresponding admin paths |
| Trusted data | Normalized subject, creator, assignment, state, and version |
| Tests | AM-01, AM-04, AM-07, and related cases |
| Decision evidence | Allow or deny, rule version, and object |
| Effect evidence | Committed approval or confirmation no unauthorized effect occurred |

Codes are examples, not references to code or tests existing in a specific repository. In real use, links must resolve and represent the exact version.

### 14.2. An illustrative decision record

```json
{
  "decisionId": "decision-example-81",
  "policyId": "refund-authz",
  "policyVersion": "P3",
  "ruleId": "R-08",
  "subjectRef": "synthetic-principal-U",
  "action": "refund.approve",
  "resourceRef": "synthetic-refund-F",
  "verifiedTenantRef": "synthetic-tenant-A",
  "resourceRowVersion": 24,
  "contentRevision": 7,
  "outcome": "DENY_AUTHORIZATION",
  "internalReason": "CREATOR_CANNOT_APPROVE",
  "correlationRef": "attempt-example-81"
}
```

This is synthetic data. The record shows the system recorded a decision; it does not by itself prove that the decision was correct or that no other effect occurred afterward. When verifying, link to authoritative data and actual effects.

Internal reasons can be more detailed than errors returned to the caller. Do not expose permissions, creators, or states of resources the caller is not permitted to know.

### 14.3. Protecting documentation and audit trails

Do not put tokens, signing keys, full payment data, or private payloads into matrices and logs. Use surrogate IDs or access-controlled references where appropriate; surrogate IDs can still link to a person and require protection per the data model.

Record both decisions and outcomes at appropriate milestones. "Allowed" does not mean the transaction committed; "called provider" does not mean the external effect succeeded.

A denial may need an investigation trail even if the business transaction made no changes. That trail-recording mechanism must be designed separately, not inferred from a log line inside a rolled-back transaction.

Matrix information may need two presentation levels: a contract for integrators and internal details for implementation, testing, and operations. Published content must suffice to use the API correctly without leaking data or out-of-scope grounds.

## 15. Versioning, changes, and policy deployment

Documentation needs an owner, version, decision status, and environment scope. Distinguish drafts under discussion from approved policies and actually effective versions.

Changes requiring matrix review include:

- Adding roles, resource types, actions, or sensitive fields.
- Changing state machines, limits, or approval conditions.
- Adding batches, exports, downloads, workers, or integrations.
- Changing identity sources, assignments, permission caches, or delegation mechanisms.
- Adding admin permissions, repair paths, or exceptions.
- Changing operation identifiers and idempotent result-return mechanisms.

A permission change is not just editing one cell. Impacts on legacy data, granted approvals, pending jobs, still-valid tokens, generated results, and operational tools must be identified.

For instance, when tightening self-approval rules, decide how to handle already-approved yet unexecuted requests under a change workflow. Do not let old and new workers interpret differently without a transition contract.

When running multiple versions concurrently, state where versions are selected and compatibility conditions. Callers must not arbitrarily pick an old policy version to gain broader permissions merely by sending a request field.

Rollback plans must consider authorization as well. Reverting to old code can reopen privilege-escalation paths or misinterpret states created by the new version. Transition docs and tests must reflect that real risk.

After deployment, reconcile documentation version against running policies and configurations. Tests on the new code do not prove all instances use the same config or that admin paths were updated.

## 16. Reusable documentation template

A minimal template per action:

```text
Action ID and business meaning:
Resource types and related objects:
Eligible subject types and capabilities:
Trusted identity and attribute sources:
Tenant and relationship constraints:
Readable fields:
Writable fields and server-managed fields:
Allowed source states and transitions:
Business preconditions and aggregate invariants:
Mandatory exclusions and conflict resolution:
Approval content binding and validity:
Evaluation points across synchronous and asynchronous stages:
Concurrency, transaction and external-boundary assumptions:
Idempotency scope and result-access policy:
Outcomes for deny, conflict, missing data and dependency failure:
Administrative, delegation and emergency paths:
Decision evidence and committed-effect evidence:
Positive, negative, boundary and concurrent test references:
Policy owner, version, deployment scope and change conditions:
```

The template is a checklist of questions to build a complete contract. Not every item needs long text if the action is simple, yet non-applicable items must be confirmed with a reason. Do not write "per system default" without an identified rule source.

For large modules, capability matrices, rule tables, field catalogs, state machines, and channel maps can be separated. Sections must share the same action IDs and rule IDs to avoid one action having multiple conflicting meanings.

Short documentation can still be strong if conditions link to clear, version-accurate sources. A massive matrix full of "yes" cells does not tell implementers which object ID or revision to check.

## 17. Reviewing matrices with scenarios and common mistakes

A review session can pick a concrete operation and sequentially vary subject, resource, field, state, and execution schedule. For each change, ask participants to point to the rule and evidence for the outcome.

For example, start from a valid R-08, then change sequentially to the approver's own request, another case, another tenant, an amount over limit, and recently edited content. If the outcome cannot be determined from documentation, that is a gap to resolve before implementing assumptions.

Continue checking the same operation across other APIs, batches, workers, and operational tools. Review permission-granting rights to see if under-privileged users can create qualifying conditions for themselves.

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Listing only roles crossed with endpoints | Misses object-level permissions and real effects | Use business actions, resources, and conditions |
| Cell "admin: all" | Creates unbounded or ungrounded permissions | List specific admin actions and exceptions |
| Allowing whenever tenant matches | Ignores ownership, assignment, or delegation | Specify mandatory object-level relationships |
| Update permission covers all fields | Can edit state, creator, or approval | Separate field sets and business commands |
| Multiple roles automatically add up to supreme access | Evades separation of duties | Document prohibitions and permission-combining rules |
| Checking only when opening UI | APIs and workers can produce different effects | Map every channel to rules |
| Approval not bound to content | Editing amount or beneficiary post-approval | Bind content revision and meaningful fields |
| Using one undefined revision | Either misses races or breaks approvals constantly | Distinguish content revision and row version |
| Using idempotency key as proof of permission | Leaks old outcomes or skips access checks | Bind scope and result-read permissions |
| Not describing permission-source failures | Risks unintended allow when dependency fails | Define unknown outcomes and recovery |
| Matrix lacks owner or version | Docs diverge from actual behavior | Manage changes alongside code, policy, and config |

Do not edit documentation just to legitimize all current production behaviors. If behavior violates agreed invariants, record the gap and fix controls through the proper workflow. If the business genuinely changed, update deliberately along with related impacts.

## 18. Completion checklist

- Actions are defined by business effects, not just HTTP verbs or screen names.
- Each action identifies resources, related objects, and trusted data sources.
- Roles only unlock permission evaluation; tenant scopes and relationships are still checked.
- Read field sets, write field sets, and server-managed attributes exist.
- Source states, transitions, preconditions, and aggregate invariants are specified.
- Separation of duties, limits, and multi-role combination rules are explicitly written.
- Approvals bind to specific content and have defined validity conditions.
- Content revision and row version have distinct meanings at each step.
- APIs, lists, batches, workers, exports, downloads, and admin paths have proper mappings.
- Evaluation timing, caching, and revocation windows are stated per actual capability.
- Concurrency, transactions, and external-service boundaries are not over-promised.
- Retries and idempotency create no permission-bypass paths or extra effects.
- Permission-granting rights, relationship changes, and exceptions are not left outside the model.
- Valid, privilege-escalation, boundary, dependency-failure, and concurrency cases derive from each rule.
- Decisions and effects trace to exact versions, environments, and evidence.
- Owners, update triggers, and handling of in-flight work during transitions exist.

An authorization matrix is useful when developers, testers, and operators can go from a concrete operation to the same grounded conclusion. It must clarify permission boundaries and invariants to uphold, detailed enough to catch control-bypass paths rather than merely listing who holds which role.
