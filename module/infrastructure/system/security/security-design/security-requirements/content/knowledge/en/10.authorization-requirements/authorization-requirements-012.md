# Authorization decision point

## 1. Lesson goal and scope

An **authorization decision point** is where the system evaluates an access request against authorization policy to return allow, deny, or a specified handling status. In separation-of-responsibilities architectures, this component is commonly called the **Policy Decision Point (PDP)**.

A decision point can be an in-app function, a library, a sidecar process, or a shared service. Correctness does not come from having its own API; correctness depends on evaluation data, active policies, outcome contracts, and how components enforce those outcomes.

In the **Authorization requirements** chapter, the focus is turning “only authorized users may operate” into verifiable requirements:

- Which subject, action, resource, and context does the decision rely on?
- What are the provenance, freshness, and trust scopes of attributes?
- Which request does the outcome bind to, and until when is it valid?
- Which component is responsible for blocking actions when conditions fail?
- How are caching, timeouts, policy changes, and permission revocations handled?
- What evidence proves decisions and actual actions align?

Examples use a multi-tenant purchase-approval system. Numbers and durations in this lesson are hypothetical illustrations of how to specify requirements, not default thresholds for every application.

## 2. Authorization decisions differ from authentication and enforcement

### 2.1. Three distinct questions

| Responsibility | Question | Example |
|---|---|---|
| Authentication | Who is the subject and is the evidence valid? | Verify session and identify user U |
| Authorization decision | Is U permitted to perform action A on resource R in context C? | Is U permitted to approve tenant T's request P? |
| Enforcement | Does the system actually block or allow the exact evaluated action? | Service transitions P's state only when all conditions are met |

A valid authentication token does not prove a user holds approval permissions. Similarly, the PDP returning allow does not make data safe if the service still has paths skipping checks.

A decision can be expressed as:

```text
Decision = Evaluate(
    subject,
    action,
    resource,
    context,
    policy,
    authoritativeAttributes
)
```

Where:

- `subject`: subject with verified identity.
- `action`: standardized business action.
- `resource`: resource or resource collection scope.
- `context`: tenant, timestamp, authentication method, or relevant context.
- `policy`: applied policy version.
- `authoritativeAttributes`: attributes from design-designated authoritative sources.

### 2.2. Roles of PDP, PEP, PIP, and PAP

| Logical component | Responsibility |
|---|---|
| PDP: Policy Decision Point | Evaluates requests against policies and attributes, returns structured outcomes |
| PEP: Policy Enforcement Point | Blocks or executes actions, fulfills mandatory accompanying obligations |
| PIP: Policy Information Point | Supplies attributes such as membership, ownership relations, resource state |
| PAP: Policy Administration Point | Manages policy definitions, versions, approvals, and distribution |

This is a separation of responsibilities. All four responsibilities can reside in one process or be deployed separately.

```mermaid
flowchart LR
    U[Client] --> E[PEP at business service]
    E -->|Decision request| D[PDP]
    D -->|Read attributes| I[PIP and authoritative sources]
    A[PAP policy administration] -->|Policy version| D
    D -->|Decision and obligations| E
    E -->|Only when conditions pass| R[(Resource)]
    D --> L[Decision event]
    E --> X[Action event]
```

If PEP pre-sends attributes to PDP, responsibility for controlling attribute provenance must still be defined. Changing the transport channel does not make attributes more trustworthy.

## 3. Starting from assets, risks, and trust boundaries

Suppose the system stores purchase requests belonging to multiple tenants. Approvers may approve only requests within their granted scope and must not self-approve requests they created.

Typical risks:

| ID | Scenario |
|---|---|
| R-01 | Client alters tenant or subject attributes so PDP returns allow |
| R-02 | PDP evaluates request P1 yet PEP executes on request P2 |
| R-03 | Cache retains allow outcome after permissions are revoked |
| R-04 | PEP treats timeout, invalid response, or policy error as allow |
| R-05 | An API or worker skips calling the necessary decision point |
| R-06 | Resource changes after check yet before action is recorded |
| R-07 | Policy returns data-masking or audit obligations yet PEP ignores them |
| R-08 | Cannot reconcile allow decision with actual executed action |
| R-09 | Policy admin alters permissions without controls |

Boundaries to identify include:

- From client to business service.
- From user identity to service identity calling PDP.
- From PEP to PDP and from PDP to attribute sources.
- From administered policy to running policy.
- From a check-time decision to a use-time action.
- Across tenants, resources, and distinct actions.

Review outcomes must identify which mechanism protects each boundary and which requirement mandates that mechanism.

## 4. Input contract of a decision

### 4.1. Subject and delegation chain

**ADP-SUBJECT-01 — Identity with defined provenance**

> PDP may evaluate only subject details verified under a trust contract with PEP or identity sources. Clients must not self-declare roles, membership, or authentication strength and be treated as authoritative sources.

Distinguish:

- **Business beneficiary or initiator:** e.g., user U.
- **Calling service:** e.g., purchase service.
- **On-behalf-of context:** is the service acting on behalf of U?
- **Delegation limits:** what may it do on U's behalf, in which tenant, and until when?

A worker holding technical permissions to read data stores does not automatically hold business permission to export data for everyone. Conversely, writing `onBehalfOf: U` in a message does not prove the worker received valid delegation from U.

### 4.2. Actions must have stable meanings

**ADP-ACTION-01 — Explicit action catalog**

> Actions used for evaluation must map from server-side operations and belong to a managed catalog. Unrecognized actions must be denied or handled as errors per contract; never map them automatically to broader actions.

Example:

```text
purchase_request.read
purchase_request.approve
purchase_request.export
role_binding.grant
```

HTTP route names or UI buttons do not necessarily match business actions one-to-one. One endpoint can perform multiple actions needing individual checks.

Never let clients send `action=read` while the server actually records approval. PEP must derive the action code from the exact operation being performed.

### 4.3. Resource and scope

**ADP-RESOURCE-01 — Evaluated resource is the used resource**

> Decision requests must specify required resource type, identifier, and scope. PEP must bind outcomes to the exact real resource rather than reusing a decision for one object on another object.

If policies depend on tenant, creator, or request state, fetch those values from trusted sources. Client parameters can locate the object, yet never serve as self-evidence of object attributes.

For example, a service may read minimal metadata to evaluate permissions before reading full content. This internal metadata read must not disclose info to unauthorized users via responses or logs.

### 4.4. Attributes: authority, freshness, and versioning

| Attribute | Illustrative source | Constraints to clarify |
|---|---|---|
| Subject identity | Verified session or auth evidence | Issuer, audience, expiration, and session state |
| Tenant membership | Membership ledger | Version, revocation timestamp, and sync lag |
| Roles or permissions | Permission admin store | Assignment scope and current validity |
| Request creator | Business data store | Written server-side and immutable to arbitrary client edits |
| Request state | Business data store | Version tied to state transition |
| Auth strength | Verified auth outcome | Never infer from client-set boolean flag |
| Evaluation time | Server clock per design | Skew handling and expiration marks |

**ADP-ATTRIBUTE-01 — Never guess when mandatory data is missing**

> Every decision-affecting attribute must have an authoritative source, semantics, freshness requirement, and missing/error handling. Missing mandatory attributes must never default to values broadening permissions.

For instance, missing `createdBy` must not mean “request does not belong to caller, so allow approval.” The right result is insufficient eligibility until valid data is obtained.

### 4.5. Sample decision request

```json
{
  "requestId": "authz-request-example",
  "caller": {
    "serviceId": "purchase-service"
  },
  "subject": {
    "id": "user-U",
    "sessionRef": "session-reference"
  },
  "action": "purchase_request.approve",
  "resource": {
    "type": "purchase_request",
    "id": "PR-42",
    "tenantId": "tenant-A",
    "version": 17
  },
  "context": {
    "activeTenant": "tenant-A"
  }
}
```

This example describes logical contents only; it does not mean every field above is trusted upon receipt. Contracts must state which fields PEP verified, which PDP cross-checks, and which services may submit such requests.

## 5. Output contract and outcome semantics

### 5.1. Never collapse outcomes into ambiguous values

An illustrative contract can use four statuses:

| Status | Meaning in illustrative contract | How PEP handles |
|---|---|---|
| PERMIT | Policy confirms allowed with accompanying conditions and obligations | Execute only if result bindings and all mandatory obligations pass |
| DENY | Policy determines not permitted | Do not execute protected action |
| NOT_APPLICABLE | No matching allow policy found under chosen semantics | Never turn into allow |
| INDETERMINATE | Cannot fully evaluate, e.g., missing data or evaluation error | Do not execute; log error or deny per contract |

Not every engine uses these exact four names. During integration, map actual statuses cleanly to application behavior.

**ADP-RESULT-01 — Allow only from explicit valid outcomes**

> PEP may execute protected actions only upon receiving a valid PERMIT for that exact request. Empty responses, unparseable payloads, unknown statuses, unsupported contract versions, or timeouts must never count as allow.

Never treat non-null objects, HTTP success codes from PDP, or non-empty strings as permission evidence. A transport-level successful PDP call can still carry DENY or INDETERMINATE.

### 5.2. Binding outcomes to requests

Outcomes must carry enough info so PEP never confuses evaluations:

- Decision ID and request correlation ID.
- Subject or normalized subject reference.
- Action.
- Resource, tenant, and resource version when relevant.
- Policy version and critical state versions.
- Evaluation timestamp and validity boundary.
- Mandatory obligations, if any.
- Internal reason code and bounded diagnostic info.

**ADP-BINDING-01 — Never swap decisions**

> PEP must verify the outcome matches the subject, action, resource, and scope being executed. Outcomes from another request or expired outcomes must be rejected.

```json
{
  "requestId": "authz-request-example",
  "decisionId": "decision-example-91",
  "decision": "PERMIT",
  "subjectId": "user-U",
  "action": "purchase_request.approve",
  "resource": {
    "id": "PR-42",
    "tenantId": "tenant-A",
    "version": 17
  },
  "policyVersion": "purchase-policy-v8",
  "evaluatedAt": "2026-01-15T10:00:00Z",
  "validUntil": "2026-01-15T10:00:05Z",
  "obligations": [
    {
      "type": "AUDIT_APPROVAL_ATTEMPT",
      "required": true
    }
  ],
  "reasonCode": "APPROVAL_CONDITIONS_SATISFIED"
}
```

The five-second window in the example does not guarantee safety against changes occurring inside those five seconds. If conditions depend on request state, PEP must still protect version and conditions when recording the action.

### 5.3. Decision IDs are not bearer passes

`decisionId` serves referencing and investigation, not by default as a permission-granting secret. Clients must not submit an old decision ID to invoke arbitrary operations.

If a design uses portable decision tokens across components, specify separately:

- Issuer and authorized consumers.
- Integrity and authenticity protection mechanisms.
- Subject, action, resource, and bound scopes.
- Expiration and revocation conditions.
- Multi-use vs. single-use semantics.
- Anti-replay and consumption tracking when needed.

A routine internal PDP response does not automatically become such a token.

## 6. Mandatory obligations and advice

### 6.1. Conditional allowance

A decision can require PEP to carry out obligations such as:

- Returning only a permitted field subset.
- Applying tenant- and scope-based data filters.
- Having appropriate step-up authentication evidence.
- Logging mandatory events before or alongside sensitive operations.
- Constraining the action to a specific resource version or slice.

**ADP-OBLIGATION-01 — Never ignore obligations**

> If a PERMIT decision includes mandatory obligations, PEP may let the action complete only under those exact obligations. Unrecognized, unsupported, or unfulfillable obligations must lead to defined denial or error behavior, never silent omission.

For example, a service must not return an entire record because it has not implemented field masking requested by PDP.

**Advice** can assist explanation or optimization without being mandatory for correctness. Contracts must clearly separate advice from obligations. Never downgrade an obligation to advice just to avoid error handling.

### 6.2. Obligations have execution stages

Not every obligation completes before reading data. Example:

| Obligation | Illustrative stage |
|---|---|
| Verify auth strength | Before executing protected operation |
| Check resource version | Bound to write or state transition |
| Filter sensitive fields | Before content leaves protected boundary |
| Record operation intent | Before or inside transaction per design |
| Record actual outcome | After outcome known, with appropriate durability guarantees |

Specifications must describe how obligations are ensured at the right stage. You cannot always fix a data leak by returning an error after data has already been sent.

For audits, durable writes alongside business transactions or appropriately guaranteed event mechanisms may be needed. If remote collectors go down, local buffering must have defined capacity and full-buffer behavior.

### 6.3. Data filters must not become arbitrary commands

If PDP returns filter conditions, contracts should use bounded, verifiable structures or references to known rules. PEP must never concatenate untrusted strings into SQL or query commands.

**ADP-FILTER-01 — Enforcing filters with exact semantics**

> Every returned filter representation must belong to supported forms, be validated, and translate into safe query predicates. Translation must preserve authorization semantics, including tenant bounds, boolean combinations, and missing-value handling.

A filter-translation bug can cause PDP to decide right while returned data remains wrong.

## 7. Where to place the decision point in the architecture

### 7.1. Deployment options

| Option | Benefits | Requirements to address |
|---|---|---|
| In-process code or library | Local calls, easily tied to business data | Avoid policy drift across services; manage library versions |
| Local process or sidecar | Decouples evaluation, reduces remote network hops | Policy distribution, attribute sync, local channel protection |
| Shared remote PDP | Centralized governance and visibility | Latency, load, caller identity, availability, and network partitions |
| Hybrid | Central governance plus resource-adjacent evaluation | Clearly define decision authority and freshness at each layer |

Choices must stem from sensitivity, data sources, latency targets, and operational capability. “Centralized” can refer solely to policy governance rather than forcing every evaluation through one central server.

### 7.2. Gateways and resource-owning services

Gateways can verify identity, intended tenant, or coarse API-group permissions. Resource-owning services typically have more accurate object and business-state info.

**ADP-COVERAGE-01 — Sufficiently informed decisions at the right point**

> Every path using protected resources must pass through an enforcement point holding a sufficient decision for that action. Coarse gateway checks must never replace object checks when the gateway lacks mandatory attributes.

Multi-tier checks can coexist, provided each tier clearly states what it protects. Never let teams assume another team already checked object-level permissions.

### 7.3. Protecting the decision service itself

**ADP-CHANNEL-01 — Authenticating and bounding callers**

> Channels between PEP, PDP, and attribute sources must protect authenticity and integrity across trust boundaries. PDP must identify calling services and restrict which request types, tenant scopes, or attribute sources each service may use.

PDP should not be an open interface allowing arbitrary clients to probe others' permissions or enumerate resources. Policy details, relationships, and outcomes can be sensitive data.

Requirements must also cover message sizes, evaluation complexity limits, timeouts, per-caller rate limits, and diagnostic data access controls.

## 8. Policy management and combination rules

**ADP-POLICY-01 — Traceable versioning**

> Every decision must identify the policy version and critical data states used. Policy changes require accountable owners, testing, risk-proportional approvals, and deployment history.

Policies must state explicitly:

- Which outcome returns when no rule matches.
- How multiple matching rules combine.
- Whether mandatory deny conditions override allow.
- How conflicts or evaluation errors are represented.
- Which attribute or schema versions are supported.

The lesson's example selects: allow only when a matching allow basis exists and no mandatory constraint is violated; missing mandatory data yields non-allow. This choice must appear in both PDP and PEP.

Policy changes must be tested with both allowed and denied scenarios. Proving a new policy allows intended users is insufficient; also verify blocked users remain blocked.

During concurrent multi-version rollouts, specify how PEP detects incompatible versions and avoids using cached results from old semantics. Rolling back to a prior version is also a security change capable of restoring removed permissions.

## 9. Decision caching and freshness bounds

### 9.1. Caching is part of the security model

Caching lowers latency and load yet extends how long outcomes stay in use. Distinguish:

- Policy artifact caches.
- Subject or resource attribute caches.
- Decision result caches.
- Session context or permission claim caches.

Layers can stack latency. Setting a short TTL on decisions is insufficient if upon expiration PDP re-evaluates over stale attributes lacking freshness bounds.

**ADP-CACHE-01 — Cache keys preserve full semantics**

> Decision cache keys must distinguish every factor capable of altering outcomes, including subject, caller or delegation context where relevant, tenant, action, resource, influential parameters, and corresponding policy or data versions.

For example, never share caches across:

- Two different users.
- Two tenants sharing identical local resource IDs.
- Reading requests vs. approving requests.
- Two request versions with different creators or states.
- Exporting standard fields vs. exporting additional sensitive fields.
- A subject who completed step-up auth vs. one who has not.

Verbatim strings need not sit in keys. Even with derived representations, teams must prove semantically distinct requests cannot collide.

### 9.2. Validity must not outlive evidence

**ADP-FRESHNESS-01 — Lifetimes based on evaluated data**

> Outcomes may be used only while policies, attributes, and relevant evidence remain within defined freshness limits. PEP must never extend an outcome's validity merely because it was freshly read from cache.

Bounds can be expressed as:

```text
Outcome expiration
  <= policy permitted usage limit
  <= mandatory attribute freshness limit
  <= session or delegation evidence expiration
  <= action-specific limit
```

If a source provides neither version nor expiration, use another mechanism proving staleness bounds, or do not cache decisions depending on that source.

On cache reuse, per-access obligations still must run. For instance, an audit event from the first evaluation does not replace resource usage events on subsequent hits.

Correlation IDs of new calls and original decision IDs should be logged separately. Reusing a verified outcome inside PEP does not permit clients to replay PDP responses.

### 9.3. End-to-end revocation latency specification

**ADP-REVOCATION-01 — Measurable marks and scope**

> When permissions or membership are revoked, all new decisions in protected scope must exclude revoked permissions within a defined maximum time, measured from successful commit at the authoritative source.

Suppose the target is 60 seconds. Teams must examine the entire chain:

```text
Permission source commits revocation
  → Replicas and attribute sources see change
  → PDP evaluates on appropriate data
  → Stale cache entries cease being used
  → PEP decides for new operations
```

An illustrative budget might allocate up to 20 seconds for data propagation, 20 seconds for result caches, 10 seconds for processing overhead, and 10 seconds clock-uncertainty reserve per defined model. This is just an allocation; prove no unaccounted cache or path extends past the budget.

A p95 or average time does not prove a 60-second upper bound. Specify assumptions, failure cases, and behavior when upper bounds cannot be guaranteed, such as denying sensitive actions.

Deny result caches also need limits. Holding DENY too long can lock out newly granted users, harming availability goals.

## 10. Timeouts, errors, and availability

### 10.1. No result is not permission

**ADP-FAILURE-01 — Explicit error behavior**

> For each action category, specifications must define handling for timeouts, connection errors, missing attributes, policy errors, and overload. None of these cases may auto-generate allow decisions.

Applications can return service errors or denials per contract. HTTP code mappings must fit API and disclosure policies; never confuse operational outages with proof that users definitely lack permissions.

In every case, protected operations execute only with a valid allow basis.

### 10.2. Degradation fallbacks

A fallback can use verified unexpired policies and sufficiently fresh attributes for an approved subset of actions. It must be pre-designed, bounded, and alerted.

Example:

| Operation type | Illustrative decision when remote PDP fails |
|---|---|
| Public info reads | Handle under separate public policy |
| Routine data reads | Use cached results only if all approved conditions still hold |
| Expense approval | Never use cached PERMIT; return error or deny without valid evaluation |
| Admin permission grants | Never relax approval conditions or drop mandatory attribute sources |

Specify how to exit degraded mode, maximum duration, and how to detect data is no longer fresh enough. Never let a temporary exception become an open-ended operating mode.

### 10.3. Processing budgets and retries

**ADP-CAPACITY-01 — Finite resources**

> PDP and PEP must have timeouts, in-flight request limits, bounded queues, and overload behaviors. Retries must be bounded, neither blowing overall deadlines nor triggering unintended duplicate business actions.

Measure separately:

- Attribute fetch time.
- Evaluation time.
- Transport and queuing time.
- Obligation execution time.
- Request-to-response total time.

A short deadline helps little if after the client gets an error, downstream tasks still record actions outside the contract.

Retrying a decision call and retrying a business operation are separate things. PDP's `requestId` does not automatically guarantee an approval or payout records only once. If idempotency is needed, design it on the business operation.

## 11. Keeping decisions accurate at time of use

### 11.1. Gap between check and execution

Example:

1. PDP reads request version 17, status SUBMITTED.
2. PDP allows U to approve.
3. Another operation updates the request to version 18.
4. PEP still writes approval based on the old outcome.

**ADP-CONSISTENCY-01 — Bind conditions to usage**

> When permissions depend on resource state, PEP must ensure the used state matches the evaluated state. If outcome-affecting changes occur, the system must re-evaluate or deny before protected side effects.

One implementation uses resource versions and conditional writes. On version mismatch, never proceed by dropping the version check.

This is a property requirement, not mandating a specific database type.

### 11.2. Resource changes and permission revocation are two distinct issues

Checking `resource.version` protects against request mutations. It does not automatically detect membership revoked in another source.

Therefore, designs must jointly handle:

- Resource state consistency at write time.
- Permission and membership freshness bounds.
- Outcome expiration.
- Conditions for in-flight operations.

If business logic demands strict ordering between permission revocation and writes across multiple systems, build matching coordination. You cannot prove that requirement solely with a short TTL or a local resource version.

### 11.3. Multi-step decisions

A workflow might include creating requests, attaching docs, submitting, and approving. Allow to create does not automatically allow subsequent steps.

**ADP-WORKFLOW-01 — Each action retains exact decision scope**

> Decisions apply only to specified actions or action groups. New steps must be evaluated against matching policies and states, unless a multi-step delegation has been explicitly defined in scope, duration, and conditions.

## 12. Lists, batch processing, and background tasks

### 12.1. Decisions for datasets

For list or report export APIs, resources are not just single object IDs. Systems must decide dataset scope and permitted fields.

Two common paths:

- Evaluate per object and serve only permitted objects.
- Translate authorization conditions into semantically equivalent query filters.

**ADP-COLLECTION-01 — Consistent scope on aggregated data**

> Lists, searches, counts, pagination, aggregations, and exports must apply matching authorization limits. Never filter only final payloads while leaking out-of-scope metadata or totals.

Filtering after pagination creates sparse pages or leaks info via totals. Evaluate processing order, cost, and data actually observable by clients.

If using query filters instead of per-object evaluation, verification plans must cross-check both approaches on representative datasets, including missing attributes and wrong tenants.

### 12.2. Batch processing

**ADP-BATCH-01 — Defined partial outcomes**

> Bulk requests must specify per-element vs. whole-batch decisions, and how remaining elements behave when one element is denied or indeterminate.

For instance, business logic may choose “all or nothing” for multi-request approvals. Then one unauthorized element must not leave other requests written beforehand outside the contract.

If partial outcomes are allowed, responses and audits must clarify which parts executed without disclosing contents of out-of-scope parts.

### 12.3. Asynchronous tasks

**ADP-ASYNC-01 — Intentional evaluation timing**

> Background tasks must carry verifiable subject, tenant, action, and resource context. Policies must clearly choose between current runtime permissions vs. prior delegation with dedicated scope, duration, and limits.

Queuing a task does not freeze permissions forever. If workers execute hours later, re-check or verify delegation remains valid per design.

Worker service identities only govern which infrastructure components workers access. They never replace business permissions of the user the worker serves.

## 13. Complete specification example for request approval

### 13.1. Context

A request has:

```text
PurchaseRequest
  id
  tenantId
  departmentId
  createdBy
  status
  version
```

Approvers must hold `purchase_request.approve` in the right tenant and department. Creators cannot self-approve. Only SUBMITTED requests transition to APPROVED.

### 13.2. Sample requirement

**ID:** ADP-APPROVE-01  
**Risks:** unauthorized approval, self-approval, or using stale-version evaluation outcomes.  
**Enforcement owner:** purchase request service together with relevant PDP components.

**Mandatory statement:**

> Before approving a request, PEP must ask PDP to evaluate the authenticated subject, approve action, exact resource, and tenant context. PDP may return PERMIT only when the subject holds effective permissions in matching scope, the request is in SUBMITTED state, and subject differs from creator. PEP may record approval only when the outcome is valid, unexpired, mandatory obligations are met, and request version still matches the evaluated version. Any error or unconfirmed condition must produce no approval.

**Illustrative parameters:**

- No caching of PERMIT decisions for this action.
- Outcome valid at most 5 seconds and never exceeding limits of underlying evidence.
- Permission revocation target across all protected paths is at most 60 seconds.
- If PDP or mandatory attribute sources fail operating conditions, grant no approval.
- Decisions, decision usages, and business outcomes reconcilable via correlation IDs.

### 13.3. Acceptance flow

```text
1. PEP verifies session, identifies subject and action code.
2. Service fetches required request metadata from trusted source.
3. PDP receives request and retrieves required permission attributes.
4. PDP evaluates managed policy version.
5. PEP checks validity, request binding, and outcome expiration.
6. PEP prepares or fulfills obligations at right stages.
7. Service transitions state with version and business condition controls.
8. System records actual outcome, then returns appropriate response.
```

If step 7 detects the request changed, the stale outcome must not proceed. The system can request re-evaluation on the new version, with bounded retries and clear business contracts.

### 13.4. Acceptance criteria

| Test condition | Mandatory outcome |
|---|---|
| Permitted user approves another's request within scope | Can approve when all other conditions hold |
| Creator holds both requester and approver roles | Cannot self-approve |
| Client alters tenant or resource ID | Cannot use permissions of old object or tenant |
| PDP returns PERMIT for a different request | PEP rejects using the outcome |
| PDP returns PERMIT missing contract-required obligations | Treat response as invalid; no approval |
| PEP does not support a mandatory obligation | No approval |
| Expired decision | Cannot be used |
| Request changes version before write | Re-evaluate or deny; never write based on stale state |
| Permission revoked past 60s mark | All new in-scope decisions reject revoked permission |
| Mandatory PDP, permission source, or resource source error | No approval occurs |

These cases must run on the actual execution path, not solely by calling PDP directly and comparing output strings.

## 14. Logging and explainability

### 14.1. Separating decision events from action events

**ADP-AUDIT-01 — Reconcilable from evaluation to usage**

> The system must record enough information to reconcile decision requests, evaluation outcomes, PEP usage, and actual action outcomes for sensitive operations.

Example distinct events:

```text
AUTHORIZATION_EVALUATED
AUTHORIZATION_RESULT_REJECTED
AUTHORIZATION_RESULT_USED
PURCHASE_REQUEST_APPROVAL_COMMITTED
```

A PERMIT event does not prove a request was approved. Post-decision, operations can fail due to version changes, expiration, or storage errors.

Useful info includes:

- Request ID, decision ID, and usage ID.
- Calling service identity and business subject.
- Action, resource reference, and tenant.
- Policy version, resource version, and required permission states.
- Outcome, internal reason code, and error category.
- Evaluation, usage, and completion timestamps.
- Required obligations and execution outcomes at suitable granularity.

Never log tokens, session secrets, or entire business payloads just to boost diagnostics. Audit read rights and retention must match the sensitivity of embedded data.

### 14.2. Explaining to the right audience

Clients may need to know only that operations are unauthorized or temporarily unavailable. Operations teams need finer detail to distinguish:

- Valid policy denial.
- Missing policy.
- Insufficiently fresh attributes.
- Data source error.
- Expired or mismatched-binding outcome.
- Unfulfilled obligation.
- PEP missing a check path.

Detailed explanations should flow only through appropriately authorized channels. Info about roles, tenant structures, or others' resources can aid enumeration if exposed publicly.

### 14.3. Operational metrics

| Metric | Interpretation |
|---|---|
| Attribute fetch and evaluation time | Pinpoints slow dependencies, checks budgets |
| INDETERMINATE or transport error rate | Signals source quality and availability |
| Cache hit rate per action type | Assesses cache effectiveness within permitted scope |
| Expired or mismatched-binding outcomes at PEP | Finds coordination bugs or misuse signs |
| Mandatory obligation failures | Identifies enforcement gaps |
| Observed revocation latency | Cross-checks end-to-end freshness targets |
| Decision volume by calling service | Detects new paths, traffic spikes, or abuse |
| Sensitive actions lacking decision references | Detects PEP bypasses or audit bugs |

Never use high PERMIT rates as an authorization quality metric. A flawed policy can allow access very fast and very consistently.

## 15. Verification and traceability matrix

### 15.1. From risks to evidence

| Risk | Related requirements | Evidence |
|---|---|---|
| Spoofed subject or attributes | ADP-SUBJECT-01, ADP-ATTRIBUTE-01 | Client inputs cannot override authoritative attributes |
| Using decision for wrong object | ADP-RESOURCE-01, ADP-BINDING-01 | Swapping subject, action, or resource is blocked |
| Retaining permissions too long | ADP-FRESHNESS-01, ADP-REVOCATION-01 | Measure revocation across cache tiers and instances |
| Timeouts or errors granting access | ADP-RESULT-01, ADP-FAILURE-01 | Each failure type produces zero protected actions |
| Skipping obligations | ADP-OBLIGATION-01 | Unknown or failing obligations leak no data or allow actions |
| Checking on stale state | ADP-CONSISTENCY-01 | Alter resource between evaluation and write |
| Access path bypassing authorization | ADP-COVERAGE-01, ADP-ASYNC-01 | Inventory and test APIs, workers, admin tools |
| Uncontrolled policy changes | ADP-POLICY-01 | History, approvals, versions, and change test results |
| Unreconcilable actions | ADP-AUDIT-01 | Linkable event chain without secrets |

### 15.2. Test groups to coordinate

- **Policy tests:** deterministic inputs and attribute sets yield exact outcomes, including conflicts and missing attributes.
- **Contract tests:** unknown enums, unsupported schemas, missing fields, wrong data types, and mismatched bindings.
- **Integration tests:** confirm PEP actually blocks actions and enforces obligations.
- **Concurrency tests:** alter resource version or permission state mid-request.
- **Failure tests:** cleanly sever dependencies, induce timeouts, malformed responses, and overload.
- **Operational tests:** policy rollouts, revocations, degradation drills, and audit reconciliation.

Use synthetic data and controlled environments. Never access real resources unauthorizedly to prove contracts work.

### 15.3. Sample acceptance scenario

```gherkin
Feature: Do not use decisions from stale resource versions

  Scenario: Request changes after PDP allows
    Given U has permission to approve tenant A request P
    And P is in SUBMITTED status with version 17
    And PDP returned PERMIT bound to P and version 17
    When P is updated to version 18 before recording approval
    And PEP attempts to use the old outcome
    Then the system does not record approval based on version 17
    And the system re-evaluates or returns a defined denial
    And the old decision can be reconciled with actual processing outcome
```

This scenario is a verification specification, not proof of passing runs. Actual evidence must record software versions, policy versions, configs, test data, and results.

### 15.4. Invariant property checks

Properties useful for organizing tests:

```text
DENY or errors produce no protected actions.

PERMIT is used only for the exact evaluated subject, action, and resource.

Mandatory obligations never vanish along the execution path.

Decisions are never used past validity bounds.

Every resource-using path has an appropriate authorization basis.

Permission revocation meets published end-to-end limits.
```

Apply these invariants alongside explicitly specified exceptions. Never use a vague exception like “trusted internal service” to skip the entire model.

## 16. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Assuming having a PDP means full authorization | PEPs or background paths can still skip checks | Inventory enforcement points and test side effects |
| Trusting every attribute PEP sends | PEP might forward unverified client inputs | Specify authoritative sources and trust contracts |
| Treating HTTP success as PERMIT | Response body may hold DENY or evaluation error | Parse statuses against explicit schemas |
| Reusing PERMIT for different actions | Permissions expand outside evaluated scope | Bind subject, action, resource, and parameters |
| Setting TTL and ignoring data sources | Fresh caches can still hold stale info | Define freshness across the entire chain |
| Allowing on timeout | Failing dependencies become bypasses | Design bounded degradation modes and explicit allow conditions |
| Dropping unsupported obligations | Data stays unmasked or actions lack conditions | Failing mandatory obligations leads to non-allow |
| Checking then writing without binding versions | Old decisions apply to new states | Bind evaluation to usage and check consistency |
| Logging PERMIT as a succeeded action | Investigations misread what happened | Separate decisions, usages, and business outcomes |
| Protecting only detail APIs | Lists, exports, or totals still leak | Apply scope to datasets and metadata |

## 17. Applied exercise

A platform uses a remote PDP. PEP caches PERMIT by `userId` for 10 minutes. Clients can send `tenantId` and `resourceOwner` in requests. If PDP times out, the service uses the most recent allow outcome. Report export workers check only that the initial request was accepted.

Complete the following:

1. Identify which info is being trusted without basis.
2. Explain why cache keys and durations lack semantics.
3. Write minimal input and output contracts for a specific action.
4. Specify behavior when PDP or membership sources fail.
5. Choose permission revocation target, measurement marks, and component scope.
6. Define worker policy: current permissions vs. bounded delegation.
7. Write six verification scenarios including resource swapping, revocation, and timeouts.
8. State how to link a PERMIT outcome to actual actions via auditing.

Self-check hints:

- `userId` fails to distinguish actions, tenants, and resources.
- `resourceOwner` requires a trusted source.
- The most recent outcome may belong to another request or already be expired.
- Previously accepted tasks do not prove the requester holds permissions at runtime.
- Protect returned data, side effects, and logged info.
- Revocation targets must cover source data, PDP, caches, and PEPs.

## 18. Specification self-checklist

Before locking requirements, answer:

- Are business subject, calling service, and delegation chain distinguished?
- Do actions and resources have stable IDs, scopes, and semantics?
- Does each mandatory attribute have an authoritative source and freshness limit?
- Do PERMIT, DENY, and error statuses have explicit enforcement behavior?
- Are outcomes bound to exact requests and validity expirations?
- Do mandatory obligations have execution stages and error handling?
- Are all APIs, workers, export flows, and admin tools covered?
- Do caches and degradation fallbacks meet revocation targets?
- Are resource state changes between check and use handled?
- Do lists, totals, batches, and delayed tasks have appropriate separate contracts?
- Are policy versions and change admin permissions controlled?
- Does evidence connect risks, requirements, decisions, and actual actions?

A trustworthy authorization decision point preserves the chain **authoritative inputs → deterministic policy → scoped decision → full enforcement → reconcilable evidence**. Only when the full chain is specified can teams prove an allow decision genuinely leads to the right action on the right resource under the right conditions.
