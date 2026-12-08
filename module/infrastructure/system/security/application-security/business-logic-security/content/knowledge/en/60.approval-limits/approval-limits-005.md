# Threshold bypass prevention

## 1. Approval thresholds are business constraints

Suppose a disbursement system has an internal policy:

- Total value up to 100 million VND may be approved by level L1.
- Above 100 million VND requires L2 authority.
- From 500 million VND upward requires multiple concurrent independent approvals as defined.

If a user can edit the amount after approval, split the request, submit `approved = true`, or call the execution API directly, those thresholds become mere UI guidance.

**Threshold bypass prevention** ensures that every path leading to a business-impacting action enforces the full threshold policy against the exact content, exact principal, and exact state.

The goal is not merely blocking a request with a large `amount` field. It is preventing someone from producing the same impact via a different sequence of operations:

~~~text
Create a small request
→ obtain a low-tier approval
→ modify content into a large request
→ reuse the old approval to execute
~~~

Or:

~~~text
Split a large need into multiple small requests
→ submit concurrently
→ each request observes the old total
→ all pass through the low-tier approval route
~~~

Amounts in this lesson only illustrate an application policy, not legal regulations or financial advice.

## 2. Modeling execution eligibility conditions

A complete condition can be expressed as:

~~~text
CanExecute =
  caller has permission to request execution on the object
  AND request is in an allowed state
  AND execution content matches approved content
  AND applicable policy is validly resolved
  AND approvals suffice for current value and scope
  AND separation of duties is satisfied
  AND approval authority remains valid per contract
  AND related limits/resources are properly reserved
  AND the same intent has not been executed previously
~~~

Do not simplify this condition to:

~~~java
if (request.isApproved()) {
    paymentGateway.pay(request);
}
~~~

An `approved` flag does not tell you:

- Who approved and under what authority.
- Which content version was approved.
- What amount, currency, and recipient were approved.
- Whether sufficient independent signatures exist.
- Whether policy or scope has changed since approval.
- Whether the transaction already executed on a previous attempt.

Core constraints:

1. Every execution authorization must have an appropriate approval basis.
2. That basis must bind to the exact content version producing the effect.
3. Every execution path must enforce one authoritative policy.
4. Users never supply evaluation results or their own roles.
5. Retries do not produce additional effects.
6. Significant changes must trigger re-evaluation under policy.

## 3. Defining exact amounts and boundary operators

### 3.1. Threshold-evaluation value must be server-determined

A request has:

~~~text
Goods value: 96 million
Taxes and fees within limit scope: 8 million
Threshold evaluation total: 104 million
~~~

If the approval API evaluates the 96 million subtotal while execution disburses 104 million, the user passed through a lower authority tier than required.

Define what the limit value includes: taxes, fees, discounts, adjustment lines, quantities, multi-period commitments, or contract totals. The server computes it from verified data.

Do not accept a client-declared `approvalAmount` lower than `paymentAmount`. If two values legitimately differ for a business reason, model that relationship explicitly in policy.

### 3.2. Evaluate boundaries explicitly

Under the policy at the start of this lesson:

| Value | Required approval |
| --- | --- |
| Below 100 million | L1 if all other conditions hold |
| Exactly 100 million | L1 if all other conditions hold |
| Over 100 million, below 500 million | L2 |
| Exactly or above 500 million | Independent approvals per policy |

Do not use vague phrasing like "around 100 million" or different rounding rules between approval and execution.

The tiers above are illustrative labels. Do not implicitly assume an L2 user holds all L1 permissions across all legal entities. Permissions also carry scopes and organizational relationships.

Two L1 signatures also do not automatically equal one L2 signature. Combinations are allowed only if policy explicitly defines that combination as sufficient.

### 3.3. Normalizing money and currency

Use integers in defined minor units or exact decimal types. Check negative numbers, quantities, rounding, and overflow.

Do not use binary floating-point numbers for monetary threshold comparisons. If adding with `long` in Java, use `Math.addExact` to detect overflow, then reject unprocessable input instead of truncating.

Do not directly add different currencies. When converting to a policy currency, exchange rates and rounding rules must have explicit sources, versions, and timestamps. Changes in converted value may alter approval requirements.

## 4. Common threshold bypass paths

| Abuse path | System flaw | Constraint to enforce |
| --- | --- | --- |
| Edit amount after approval | Approval bound only to request ID | Bind to content version |
| Edit recipient or receiving account | Comparing only total amount | Protect all impact-bearing content |
| Send `approved`, `requiredLevel`, or `approverRole` | Trusting client data | Server determines permissions and decisions |
| Call execution API directly | Checking only in UI or approval endpoint | Enforce at execution gate |
| Split requests | Checking only individual documents | Aggregate by policy scope |
| Concurrent submission | Reading total and writing independently | Transactions and concurrency coordination |
| Reuse old signature on new version | Missing version or fingerprint check | Match decision to content |
| Change legal entity, project, or creator | Unverified scope from request | Verify relationships and object-level permissions |
| Over-broad delegation | Delegated permission exceeds original | Bound and verify delegation chains |
| Retry disbursement order | Missing end-to-end idempotency | One intent produces at most one effect |
| Call import, batch, or worker paths | Secondary paths lack policy gate | Unified enforcement protocol |
| Lower threshold config or skip check on error | Unsafe fallback policy | Authoritative config and explicit error handling |

Authentication bugs are not needed for these scenarios to happen. A user may be permitted to create or edit requests and use that permission to subvert the workflow's intent.

## 5. Moving checks to the server and execution gate

Hiding the "Approve" button in the UI only serves UX. Users can still send requests using other tools or replay an old request.

Every impact-producing path must go through authoritative business logic:

~~~text
HTTP endpoint / batch / import / worker / callback
                    ↓
      verify identity and object-level permission
                    ↓
       load protected content and context
                    ↓
      compute approval requirement from policy
                    ↓
     verify approval decisions and state
                    ↓
   atomically record execution authority / effect
~~~

Never let an adapter call a repository directly to set state to `EXECUTED` or dispatch to a payout service while bypassing this gate.

Distinguish two layers:

- **Action-call permission:** whether the principal may request execution for that object.
- **Business eligibility:** whether the object currently has sufficient grounds to execute.

A service account with technical permission to call the API is not automatically exempt from approvals. If an exemption exists, it must be a modeled, bounded, and audited authority.

Input DTOs should contain only intent and modifiable parameters. Status, approvers, required tier, computed totals, and decision trails belong on the server.

Even when using framework mass-assignment protections, the domain layer must still validate state transitions. Never rely on a blocked-field list in one controller to protect the entire application.

## 6. Binding approvals to content versions

### 6.1. Which content must be protected?

An approval decision typically needs to bind to:

~~~text
request_id
content_version
tenant and legal entity
amount, currency, taxes, and relevant fees
recipient and receiving-account info version
project, contract, purpose
line items or obligations forming the total
FX rate basis if applicable
policy version or policy selection rule
~~~

Hashing only `request_id + amount` is insufficient. A user can keep the same amount while changing the recipient's bank account.

If bank account details live in an independently editable partner profile, bind to a snapshot or version of the payout details. Binding only `beneficiary_id` does not prove execution data matches what was approved.

### 6.2. Immutable revisions and fingerprints

One implementation pattern:

1. User edits a draft.
2. On submission, the server creates a canonicalized content revision.
3. Approval decisions reference that revision.
4. Editing significant fields creates a new revision.
5. The new revision re-enters evaluation and required approval.
6. Execution orders use only an authorized revision.

Fingerprints can assist in verifying canonicalized content. Canonicalization rules must be versioned, specify covered fields, and handle monetary types, nulls, identities, and nested data consistently.

Do not hash arbitrary client JSON and treat that hash as approval evidence. The server must construct or verify canonical content first.

A fingerprint proves content consistency under the designed mechanism; it does not by itself prove the signer had sufficient authority.

### 6.3. Which fields can be edited without re-approval?

Editing a note that does not affect decisions may be allowed, but the list and semantics must be explicitly defined. Fields affecting value, recipient, scope, risk, or obligation must never be treated as "harmless metadata."

Tests must prove that secondary edit endpoints obey the same rules, including updates to referenced profiles.

## 7. Object-level permissions, separation of duties, and delegation

### Object-level permissions

Do not merely ask whether a user has the `APPROVER` role. Determine whether that permission applies to the request's legal entity, unit, project, expense type, and value.

Identity and permissions come from the authenticated context or authoritative permission source, never from `userId`, `role`, or `limit` in the body.

### Separation of duties

If policy forbids self-approval, match against the real business identity, not merely the last technical account that wrote the record.

For instance, someone creates a request via an integration system and then self-approves via their personal account. Originator provenance must be stored using trusted data.

For requests requiring multiple independent approvals, verify signers and relationships per policy. One person signing twice or using two login sessions does not create two approvers.

### Delegation

A delegation needs scope, duration, status, and original authority source. Used permission must not exceed what was validly granted.

Verify:

- The grantor actually holds the required original permission.
- The scope within which the delegate may act.
- Limits and time window.
- Revocation, expiration, and sub-delegation eligibility.
- Restrictions on self-approval or conflicts of interest.

Do not combine limits across multiple delegation grants into a larger limit unless policy explicitly permits it.

Specify clearly whether permissions are checked only at approval time or also at execution time. If the permission source lives in another system, an appropriate consistency model and revocation effect are required; a cache alone does not guarantee instant revocation.

## 8. Preventing splitting and limit race conditions

Even when each request carries sufficient individual approval, a user can still split a large need to pass a lower threshold.

Define appropriate aggregation scopes: legal entity, initiating unit, project, contract, beneficiary, or time window. A policy may evaluate multiple dimensions simultaneously.

Example:

~~~text
A = 40 million
B = 40 million
C = 40 million

Each request < 100 million
Total in same scope = 120 million
~~~

If threshold policy applies to the combined need, C must not execute solely under the lower tier.

Pending-approval or approved-but-unexecuted requests may need to be included in the total to prevent concurrently promising the same limit headroom. Which states count must be specified, not inferred from UI screens.

A protective pattern:

~~~text
aggregate = gross_executed + reserved_pending
~~~

Submitting a request records a contribution once; executing transitions pending to executed; cancelling before execution releases pending exactly once. Under this gross-positive policy, post-execution refunds do not automatically erase gross.

### Concurrent requests

If the current total is 80 million, two 15 million requests reading the old total simultaneously may both compute 95 million. The real total afterward becomes 110 million.

Protect contribution recording and evaluation under the same concurrency protocol: locked aggregate rows, conditional updates, or an equivalent design proving the invariant.

A unique key on scope identity prevents creating two buckets representing the same total. All edit, cancel, approve, execute, and admin operations must follow the same protocol.

Never use totals from a cache or lagged replica to grant authority requiring strong consistency.

Daily aggregation alone may not prevent splitting across multiple days. If policy considers the entire contract, add a contract dimension. Clients also must not alter date, legal entity, or purpose codes to create empty buckets.

## 9. State machines and transactional execution gates

### 9.1. States must represent real obligations

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit revision
    PENDING_APPROVAL --> APPROVED: Sufficient approval decisions
    PENDING_APPROVAL --> REJECTED: Reject
    APPROVED --> PENDING_APPROVAL: Content edited or re-approval required
    APPROVED --> EXECUTION_AUTHORIZED: Final check and record order
    EXECUTION_AUTHORIZED --> EXECUTED: Execution confirmed successful
    DRAFT --> CANCELLED: Cancel
    PENDING_APPROVAL --> CANCELLED: Valid cancellation
    APPROVED --> CANCELLED: Cancel before order issuance if permitted
~~~

`EXECUTION_AUTHORIZED` does not mean the external service has already executed. It records an immutable order with a specific authorization basis.

Once an order is issued, never edit the revision directly to change its amount or recipient. If cancellation is needed when the order may already have been dispatched, follow a cancellation and reconciliation protocol; flipping a database flag does not undo external effects.

### 9.2. Final-check pseudocode

~~~java
return transaction.execute(() -> {
    ApprovalRequest request = requests.lockForUpdate(
        principal.tenantId(), requestId
    );
    authorization.requireRequestExecution(principal, request);

    Optional<ExecutionResult> previous = idempotency.findSameIntent(
        principal, operationKey, requestFingerprint
    );
    if (previous.isPresent()) {
        return previous.get();
    }

    request.requireApproved();

    ImmutableRevision revision = revisions.load(request.revisionId());
    revision.verifyTrustedContent();

    ProtectedContext context = protectedContext.loadForDecision(
        request, revision
    );
    Instant decisionAt = decisionTimeSource.readAfterLocks();

    ApprovalRequirement requirement = policy.evaluate(
        revision, context, decisionAt
    );

    ApprovalCheck check = approvalVerifier.check(
        request.persistedApprovals(),
        revision,
        requirement,
        context,
        decisionAt
    );

    if (!check.satisfied()) {
        request.requireMoreApproval(check.reason());
        requests.save(request);
        return ExecutionResult.moreApprovalRequired();
    }

    context.verifyBudgetAndAggregation();
    context.ensureContributionRecordedOnce(request);

    ExecutionCommand command = executionCommands.createImmutable(
        request, revision, requirement, check, decisionAt
    );

    request.authorizeExecution(command.id());
    requests.save(request);
    outbox.addExecutionCommand(command);

    ExecutionResult result = ExecutionResult.authorized(command.id());
    idempotency.save(operationKey, requestFingerprint, result);

    return result;
});
~~~

The functions and types above are pseudocode. When implementing, ensure:

- `ProtectedContext` uses the designed locks, versions, or consistency mechanisms for limits, permissions, and policies.
- Consistent lock ordering across all write paths to prevent deadlocks.
- The clock is read after acquiring required locks if the contract chooses that timestamp point.
- Existing contributions are not added again during re-evaluation.
- Approvals are loaded from persistent storage, never taken from an approver list in the execution request.
- The executed revision is the exact revision covered by applicable approvals.
- Request, command, idempotency, and outbox commit or roll back together.
- Policy-source or database errors are never turned into an "authorized" result.

Loading data into an object named `ProtectedContext` does not automatically make it safe. The implementation must guard against concurrent changes that could render the decision stale.

### 9.3. Concurrent edit and approval

Both edit and approval operations must coordinate on the same request or perform conditional version checks.

If the edit wins, the approver must not record a decision for the old revision as an approval of the new revision.

If the approval wins, the subsequent edit must create a new revision and invalidate the old decision's applicability per policy. No valid outcome may allow approving 90 million yet executing 190 million under the same unchanged basis.

## 10. Idempotency, immutable commands, and external side effects

An internal transaction cannot automatically roll back a payout already accepted by an external system. Clear boundaries are needed:

~~~text
Internal transaction:
  verify eligibility
  → persist immutable command
  → persist outbox
  → commit

Consumer:
  read command
  → verify command is eligible for dispatch per contract
  → call external system with stable deduplication key
  → record and reconcile outcome
~~~

The deduplication key must bind to the execution intent or command; never generate a fresh key on each network retry.

Requirements:

- API retries after commit return the existing command reference without issuing another command.
- Consumers receiving the same outbox message multiple times do not create duplicate side effects.
- Same key with a different revision or amount must be rejected.
- A timeout does not mean the external system did not execute.
- Unknown outcomes must not be treated as definite failures that release all commitments.
- Dispatched commands must use only the authorized content snapshot, never reading a mutable record to swap recipients at send time.

Define execution-authority validity when policies or approver permissions change after command issuance.

One design preserves issued authority within an allowed window; another requires the consumer to re-check before dispatch. If choosing re-checking, ensure no consumer path skips it and handle blocked commands cleanly.

You cannot promise instant revocation of an effect already accepted externally. Stopping unsent commands, reconciling uncertain commands, and compensating executed effects are distinct business operations.

## 11. Policies, configuration, and exceptions

### 11.1. Policies are security data

Thresholds, currencies, role groups, aggregation scopes, and signature combination rules require appropriate permission management, version history, and validity checks.

For instance, a config missing currency or having overlapping threshold intervals must never silently yield a "no approval required" route.

If the policy source fails:

- Never take the approval tier from the client.
- Never default to an infinite threshold.
- Never fall back to a default configuration that weakens requirements.
- Use a fallback only if it is an explicitly defined and controlled contingency policy.

Cached configuration values require validity rules. A stale cache is not grounds to continue applying old limits once policy requires re-evaluation.

### 11.2. Policy changes while requests are pending

Specify clearly whether pending requests keep the old version or migrate to the new version. When migration occurs, preserve an audit trail and re-evaluate before execution.

Do not merely overwrite `policy_version` and assume all old approvals still suffice. Nor include the version in the total key in a way that accidentally erases aggregation history.

### 11.3. Exceptions must be an authorized workflow

A `skipApproval = true` field or broad technical permission on an operations account easily creates a threshold bypass.

If the business allows emergency exceptions, model:

- Who is authorized to grant an exception.
- Scope, amount, and duration.
- Reason and supporting evidence.
- Required separation-of-duties constraints.
- Decision trail and subsequent review.
- How to prevent reusing the exception for another intent.

Exceptions should never consist of editing state or amounts directly in the database without durable grounds.

## 12. Testing threshold bypass scenarios

### 12.1. End-to-end test sequence

~~~text
1. Create revision R1: total 90 million.
2. L1 approves R1.
3. Modify to R2: total 190 million or change receiving account.
4. Call execute using R1's approval or token.

Expected:
  R2 requires its own appropriate approval basis.
  No payout command is created for R2 from R1's approval.
  Limits are neither misconsumed nor misreleased.
  Audit preserves R1, R2, and the rejection reason.
~~~

Tests must exercise secondary edit endpoints and referenced data as well, not just the primary amount-edit endpoint.

### 12.2. Test matrix

| Scenario | Required proof |
| --- | --- |
| Below, equal to, and above each threshold | Correct boundary operators and approval sets |
| Low subtotal where taxes/fees push total over threshold | Evaluated on the exact policy total |
| Negative numbers, overflow, or invalid scale | Blocked; does not reduce evaluation value |
| Client sends `approved`, `requiredLevel`, `role` | No authority granted from forged data |
| Calling execute without approval | No command or execution side effect |
| Switching HTTP method; going through batch/import/worker | Still subject to the same policy gate |
| Approving request of another tenant or legal entity | Blocked by object-level authorization |
| Maker self-approves via integration account | Does not bypass separation of duties |
| One person submits two signatures | Does not satisfy two independent approvers |
| Two L1s approve a request requiring L2 | Not automatically treated as sufficient |
| Expired or out-of-scope delegation | Not accepted as basis |
| Editing amount, currency, or recipient after approval | Forces re-evaluation per revision |
| Recipient profile updates bank account after approval | Does not send to new details using old basis |
| Concurrent approve and edit | Old decision never attaches to new content |
| Splitting same need across multiple requests | Related total still triggers right requirement |
| Concurrent submissions at remaining threshold headroom | Do not reuse the same stale total to grant authority |
| Cancellation, refund, or fake negative contribution | Does not improperly clear limits |
| Policy changes between approval and execution | Follows version and validity rules |
| Policy or permission source unavailable | No silent fallback weakening requirements |
| Retrying API or consumer after lost response | Only one effective command and effect |
| Editing content of an already-issued command | Blocked; command binds to immutable revision |
| Reusing old exception on new request | Blocked by scope and intent |
| Error after writing state before commit | Request, counters, command, and outbox stay consistent |

### 12.3. Verifying persisted data after tests

Do not assert only HTTP 403 or a "missing approval" message. Reconcile:

~~~text
active revision
approval decisions and content_version
request state
contributions and limit totals
execution command count
command content and fingerprint
idempotency record
outbox
actual side-effect count in simulated external system
~~~

For race conditions, use independent transactions and controlled coordination with timeouts. Exercise both edit-wins-approval and approval-wins-edit, as well as issue-wins-cancel and cancel-wins-issue per the application contract.

Pure policy tests should cover boundaries and normalized currencies. Integration tests must prove locks, unique constraints, and rollbacks. API tests must prove users cannot inject internal fields or bypass endpoints.

Test-suite strength can be evaluated by intentionally disabling revision checks, flipping boundary operators, or removing the policy gate in one adapter in a dev environment. Corresponding tests must fail and catch those mutations.

## 13. Audit and bypass detection

A useful decision record includes:

~~~text
request_id, revision_id, content_fingerprint
actor_id, business_originator_id
approver_id and authority basis
policy_version, decision_at
amount, currency, and normalization basis
aggregation scopes and totals used in decision
required and satisfied approval set
outcome, reason_code
execution_command_id, idempotency_reference
correlation_id
~~~

Sensitive details such as receiving accounts need appropriate storage, masking, and access control. Do not copy entire requests or authentication credentials into logs.

Review-supporting signals:

- Frequent requests clustering just below thresholds within the same scope.
- Editing amount or recipient immediately after approval.
- Repeated execution attempts lacking valid grounds.
- Switching legal entities, projects, or initiators to create fresh totals.
- Unusual frequency of exception usage.
- Mismatches between approved revision and command content.
- Spikes in policy-gate failures from a batch or consumer path.

Monitoring helps detect issues, while prevention must sit on the decision path. Never wait for a batch job to detect splitting after all orders have already executed.

Audits must enable reconstructing historical policies and data. Recomputing against current thresholds does not prove whether an older decision was right or wrong at the time it was made.

## 14. Questions to answer before implementation

1. Which data computes the threshold value, and does it include fees, taxes, and FX rates?
2. Does the threshold apply per request or to totals across which scopes?
3. Who can modify thresholds, permission configs, and recipient profiles?
4. Which revision or snapshot does an approval bind to?
5. Which edits invalidate the applicability of previous decisions?
6. Do all endpoints, batches, workers, and callbacks share the same verification gate?
7. Are approver permissions properly scoped and compliant with separation of duties?
8. What protects decisions from concurrent edits or concurrent submissions?
9. How are retries and uncertain outcomes in external services handled?
10. Do exceptions have explicit scope, duration, and evidence, or are they just a skip flag?
11. Can persisted data explain why any given command was authorized?
12. Which test proves an approval for a small request cannot execute a larger amount or a different recipient?

Preventing threshold bypass requires binding approval authority to immutable content, aggregating within the right scopes, protecting transactions, and verifying at the point of impact. A workflow is trustworthy only when users cannot achieve the same outcome via a less controlled path.
