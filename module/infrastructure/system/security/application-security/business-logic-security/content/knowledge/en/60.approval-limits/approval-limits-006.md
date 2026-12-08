# Threshold exception: controlling approval threshold exceptions

## 1. What is a threshold exception?

In the **Approval Limits** chapter, a threshold exception is a decision permitting a specific case outside standard-flow thresholds to be processed under a defined exception policy. It is not an arbitrary right to skip controls.

For example, a department head may approve purchase requests totaling no more than 100 million VND. A 120 million request must be escalated to a higher authority tier. If an emergency case permitted by policy arises, the system may support an exception workflow with separate conditions.

Distinguish three cases:

| Situation | Nature |
| --- | --- |
| Escalating a request to a higher-limit tier per standard workflow | Normal approval escalation |
| Applying a permitted exception clause to a specific case | Controlled exception |
| Sending `force=true` or editing `approved=true` to skip checks | Business rule bypass |

Not every over-threshold item needs or is allowed to use an exception. Where a normal escalation path exists, the system should follow it unless an exception clause genuinely applies.

Security risk emerges when an application turns "having an exception mechanism" into "having a check-bypass flag." Users can keep their normal login permissions yet manipulate prices, target objects, versions, or approval chains to gain authority they were never granted.

This lesson focuses on modeling an exception as **a scoped business grant with an explicit lifecycle**, enforced inside the execution-decision transaction.

## 2. A hypothetical policy for analysis

The example uses purchase requests within a tenant. Numbers are purely illustrative system data.

| Component | Hypothetical policy |
| --- | --- |
| Department-flow threshold | Total amount does not exceed 100.000.000 VND |
| Exactly 100.000.000 VND | Falls within normal threshold; all mandatory steps still required |
| Over threshold | Escalate per standard workflow |
| When exception may be requested | Emergency cases within policy-permitted categories |
| Exception ceiling | Total request amount does not exceed 250.000.000 VND |
| Exception approvers | Two independent principals from two designated authority groups |
| Request creator | Must not be either of the two exception approvers |
| Exception scope | One request, one revision, one defined content |
| Time | Server-issued validity window |
| Usage count | Once to create one durable execution decision |
| Still-mandatory controls | Right tenant, object-level permission, separation of duties, valid data, and other execution conditions |

Here, the "250 million exception ceiling" is the **ceiling on the total request amount**, not the excess above 100 million. A 300 million request is not valid merely because the excess is 200 million.

An approval limit is also not available budget. An approved request can still be rejected at execution if budget or other business conditions fail. An approval-threshold exception does not automatically grant authority to bypass every other limit.

In real products, each limit type must be classified:

- May escalate through standard workflow.
- May apply for an exception under specific conditions.
- Never permitted to be overridden in this flow.

Invariants such as never acting on the wrong tenant, never using revoked permissions, and never creating duplicate side effects must not be disabled when evaluating exceptions.

## 3. Business invariants to preserve

Let:

- `A` be the total amount computed by the server under policy.
- `T` be the normal threshold of the route under consideration.
- `E` be the exception ceiling permitted by current policy.
- `R` be the request along with the version and content to process.
- `G` be the exception grant record for `R`.
- `t` be the decision timestamp when consuming the exception.

The exception condition is not merely `A > T`. A valid decision must also guarantee:

~~~text
right object-level permission
AND mandatory baseline controls satisfied
AND policy permits this exception type
AND sufficient independent, properly authorized approvers
AND G binds to exact R and current content
AND A <= E
AND G has not been consumed, revoked, or expired
AND valid_from <= t < expires_at
~~~

At execution, the authorization branch must be structured clearly:

~~~text
executable =
    mandatory baseline controls
    AND (
        sufficient standard-route approvals
        OR sufficient exception grant per policy
    )
~~~

"Mandatory baseline controls" sit outside both branches. Never write expressions where having an exception skips tenant, principal, or state checks.

Critical invariants:

| Invariant | Bug prevented |
| --- | --- |
| Exception belongs to right tenant and request | Using another object's exception code |
| Execution content matches approved content | Increasing amount or changing recipient after approval |
| Approvers hold dedicated exception authority | Using standard approval rights to self-exceed limits |
| Sufficient independent approvers | One person using multiple accounts or roles to self-approve |
| One exception binds to at most one execution decision | Retries or concurrent requests reusing the grant |
| Grant consumption and decision write commit together | Grant consumed with no outcome, or vice versa |
| Within validity window and exact policy version | Using stale grants after conditions changed |
| Every exception has grounds and audit trail | Unexplainable bypass paths |
| Exception flow does not self-expand scope | A temporary decision turning into permanent admin privilege |

## 4. Computing thresholds accurately before considering exceptions

### 4.1. Exact equality comparison

With the policy in section 2:

~~~text
A <= 100.000.000 VND:
    may take the department route.

A > 100.000.000 VND:
    department route lacks sufficient authority.

A <= 250.000.000 VND:
    only one monetary condition of the exception route.

A > 250.000.000 VND:
    cannot use this exception type.
~~~

"Does not exceed" includes the equality point. "At or above" sets a different boundary. Derive the exact operator from policy semantics, never guess `<` vs `<=` from variable names like `threshold`.

| Total amount | Conclusion in example |
| --- | --- |
| 99.999.999 VND | Eligible for normal route |
| 100.000.000 VND | Eligible for normal route |
| 100.000.001 VND | Needs another route; department head cannot approve alone |
| 250.000.000 VND | Eligible for exception review if all other conditions hold |
| 250.000.001 VND | Exceeds ceiling of this exception |

### 4.2. Server determines the amount to compare

Never trust `totalAmount`, `unitPrice`, `discount`, or `approvedAmount` sent by the client. The server must verify the components forming `A`, such as:

- Permitted quantities and unit prices.
- Fees and taxes within policy scope.
- Valid discounts.
- Currency and conversion rules if policy converts currencies.
- Related items that must be aggregated per business definition.

If the threshold applies to the post-fee total while the UI checks only pre-fee item price, users can slip into a lower route.

In an example using integer VND, amounts can be stored as bounded integers. Never use `double` for monetary threshold comparisons. When summing with `long` in Java, guard against overflow:

~~~java
long lineTotalVnd = Math.multiplyExact(quantity, unitPriceVnd);
long totalVnd = Math.addExact(lineTotalVnd, feeVnd);
~~~

This illustrates safe integer arithmetic only. You must still validate quantity, price, fee, and policy value ranges. If arithmetic overflows or data is invalid, reject the request; never wrap around to negative values and keep comparing thresholds.

With multiple currencies, never compare a USD figure directly against a VND threshold. Policy must specify the base currency, rate source, timestamp, and rounding rules. Decision-affecting inputs must be persisted or bound to the approved revision.

## 5. Modeling an exception as a bounded grant

A `threshold_exception` record can include:

| Data group | Examples |
| --- | --- |
| Identity | `tenant_id`, `exception_id` |
| Target object | `request_id`, `request_revision` |
| Content | `request_digest`, `approved_total_vnd`, `currency` |
| Grant type | `exception_type`, `rule_id` |
| Policy | `policy_version`, permitting clause |
| Justification | `reason_code`, evidence reference |
| Requester | `requester_subject_id`, creating actor |
| Approvals | List of decisions with approver identities |
| Validity | `valid_from`, `expires_at` |
| State | `REQUESTED`, `APPROVED`, `REJECTED`, `REVOKED`, `EXPIRED`, `CONSUMED` |
| Consumption result | `consumed_at`, `consumed_by_intent_id` |
| Concurrency control | `version` |

A grant record differs from a user role. Someone permitted to approve exceptions does not automatically gain permission to edit any request, alter approved content, or execute for another tenant.

Also distinguish:

- **Policy ceiling:** maximum limit that the exception type may grant.
- **Specific decision:** which content, amount, and case were authorized.
- **Approver authority:** who is authorized to issue that decision at the time of check.

There may be ceilings per individual approver or group. That an exception type allows up to 250 million does not prove everyone in the group can approve up to that ceiling.

Do not rely on free-text notes like "boss agreed" as sole proof. Business justification must be stored structurally enough for verification and auditing, with sensitive data appropriately protected.

## 6. Lifecycle and the meaning of CONSUMED

### 6.1. Grant lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED: Submit exception request
    REQUESTED --> APPROVED: Sufficient independent decisions
    REQUESTED --> REJECTED: Does not meet conditions
    REQUESTED --> REVOKED: Withdraw request
    APPROVED --> CONSUMED: Record execution decision
    APPROVED --> REVOKED: Revoke before use
    APPROVED --> EXPIRED: Validity period elapsed
~~~

`REQUESTED` does not authorize execution. `APPROVED` is also insufficient if past `expires_at`, mismatched on version, or no longer compliant with applicable policy.

In this example, `CONSUMED` means the exception has been bound to **one durable execution intent**: an internal decision authorizing execution of immutable content. It does not necessarily mean the external operation has finished.

Agree on this semantics before building retries and integrations.

### 6.2. Request lifecycle

One possible model:

~~~text
DRAFT
-> PENDING_REVIEW
-> READY_TO_EXECUTE
-> EXECUTION_PENDING
-> EXECUTED
~~~

`REJECTED` or `CANCELLED` branches may exist per policy. Never let clients set `READY_TO_EXECUTE` or `EXECUTED` directly.

In the transaction creating the execution intent:

- Request transitions from `READY_TO_EXECUTE` to `EXECUTION_PENDING`.
- Exception transitions `APPROVED → CONSUMED` if that route is used.
- An execution intent with a unique identifier is persisted.
- Related idempotency result and outbox record commit together.

`READY_TO_EXECUTE` state is only one part of the checks. The execution path must still check approval evidence, grant, and current version. A stale status cannot replace the full authorization conditions.

### 6.3. Do not automatically restore a grant after external failure

If a grant is consumed and the external service times out, do not immediately revert it to `APPROVED`. A timeout may have occurred after the external service already executed.

The system must query and reconcile against the original execution intent. If a retry is needed, use the same business identifier and appropriate idempotency. If failure is confirmed and a replacement decision is needed, follow a workflow ensuring the old intent can no longer produce side effects.

## 7. Who may request and who may approve an exception?

### 7.1. Checking permissions by action and object

Separate at least these permissions:

- Create or edit a request.
- Request an exception for a rule type.
- Approve an exception within an assigned scope.
- Revoke an unused grant.
- Initiate execution.
- View evidence and audit logs.

Every permission requires appropriate tenant, unit, object, and monetary scope limits. Knowing an `exception_id` does not confer permission to use or revoke the grant.

Hard-to-guess UUIDs only reduce guessability; they do not replace checking relationships among grant, request, and actor.

### 7.2. Two steps do not automatically mean two independent people

A workflow with two approval slots can still be completed by one person if:

- One person has two accounts.
- The same person is assigned two roles.
- The exception requester is also the approver at the later step.
- An indirect delegate circles back to approve for the grantor in a policy-forbidden manner.

Independence checks must use the system's authoritative identities and relationships, not merely compare two usernames or role strings.

Policy must specify which conflicts are prohibited. In this example, the request creator must not participate in either approval decision, and the two approvers must be distinct organizational identities.

### 7.3. Exception authority must be granted explicitly

Do not infer over-threshold approval rights solely from normal approval rights. A department head must not turn a 100 million limit into 250 million simply by selecting an `exception_type`.

Clients may propose an exception type; the server decides whether that type is applicable and who may approve it.

Delegation must also have appropriate scope, duration, and limits. Never let a delegate grant broader authority than the grantor held or bypass workflow independence conditions.

## 8. Binding exceptions to approved content

### 8.1. Version is part of the grant

Suppose an exception is approved for:

~~~text
request_id: R-42
request_revision: 7
supplier: S-10
total: 120.000.000 VND
items: defined content
~~~

If the creator changes the supplier or raises the amount to 200 million in revision 8, revision 7's grant must not apply even though 200 million is still under the 250 million ceiling.

The policy ceiling indicates how high the system can authorize. It does not prove the approver consented to any arbitrary content below that ceiling.

In this example, any change affecting approved content invalidates prior decisions. Even a reduction in total amount must follow versioning rules; never assume approvers cared only about a single number.

### 8.2. Server-generated digest

`request_digest` can be computed from a canonical representation of:

- Tenant, `request_id`, and revision.
- Requesting principal, unit, and beneficiary.
- Supplier or receiving account details.
- Item list, quantities, unit prices, fees, and discounts.
- Total amount, currency, and applied conversion rules.
- Exception type, clause, and relevant policy version.

The server computes the digest from canonical data; never accept a client hash as sufficient evidence. All permission-affecting fields must be covered. Two JSON payloads with different field ordering must not cause ambiguity about business content; clear canonicalization rules are required.

The digest supports content binding and auditing. It does not replace object permissions, row locks, version checks, or persisting required data.

### 8.3. Edits must invalidate in a controlled manner

A flow for editing submitted content can:

1. Lock the request per the application's protocol.
2. Verify no durable execution intent exists for that content.
3. Increment the revision and save the new content.
4. Mark prior approval decisions and grants as no longer usable.
5. Return the request to the appropriate review step.
6. Commit all changes.

The execution path must still check revision and digest even if the system already marked stale grants. Checking at point of use defends against stale data, overlooked write paths, or concurrent requests.

## 9. Transactions at the execution point

### 9.1. Why checking at approval time is not enough

A grant may be valid when approved yet invalid at execution time:

- The request changed revision.
- The grant was revoked or expired.
- An approver lost authority under the applicable policy.
- Policy lowered thresholds or exception ceilings.
- Another request already consumed the grant.
- Aggregate limits or exception quotas are exhausted.

Therefore, execution requires an atomic decision point. Never check a grant in one request and rely on a frontend flag in a subsequent request.

### 9.2. Consistency boundary of the example

Assume request data, applicable policy, authority evidence, grants, related quotas, execution intents, and idempotency are all protected within the same database.

A protocol can lock in a consistent order:

1. Operation's idempotency record.
2. Policy and authority rows requiring verification.
3. Aggregation or quota rows if policy defines them.
4. The request.
5. Exception grant and related approval decisions.
6. Write the execution intent and resulting records.

Rows within the same group are locked in a deterministic key order. Every edit, approve, revoke, and execute flow must obey this shared protocol, not just the execution endpoint.

Routing data may be read ahead to determine which rows to lock, but links and versions must be re-verified once locks are held. If the set of rows to lock changes, restart/handle per the protocol rather than acquiring locks arbitrarily in reverse order.

A transaction alone does not freeze every condition you read. Choose appropriate locks, conditional updates, or version checks for every piece of data used in the decision.

### 9.3. Conditional update to consume a grant

The SQL below illustrates the write-time guard after verifying authority and mandatory conditions under a consistency mechanism:

~~~sql
UPDATE threshold_exception
SET state = 'CONSUMED',
    consumed_by_intent_id = :intent_id,
    consumed_at = :decision_time,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND exception_id = :exception_id
  AND request_id = :request_id
  AND request_revision = :current_request_revision
  AND request_digest = :current_request_digest
  AND approved_total_vnd = :computed_total_vnd
  AND currency = 'VND'
  AND approved_total_vnd <= :current_exception_cap_vnd
  AND policy_version = :current_policy_version
  AND version = :locked_exception_version
  AND state = 'APPROVED'
  AND valid_from <= :decision_time
  AND :decision_time < expires_at;
~~~

Proceed only if exactly one row is updated. Amounts and ceilings in parameters are server-determined, never taken directly from the client request.

This statement does not by itself prove two approvers or that policy permits an emergency case. Those conditions must be verified from trusted data and protected within the same protocol.

Within the same transaction:

- Insert a unique execution intent by tenant, request, and revision.
- Conditionally transition request state checking current revision and state.
- Record quota or aggregation per policy definition.
- Write outbox if external work is needed.
- Complete the idempotency record.

If any step fails, roll back everything. Never commit a `CONSUMED` grant without a matching execution intent, nor commit an exception-backed execution intent without validly consuming the grant.

The execution intent's unique constraint also protects against two requests using different keys or different `exception_id`s for the same request revision.

### 9.4. Java pseudocode

This is an illustrative structure; the APIs below are application abstractions, not a standard library.

~~~java
ExecutionResult execute(AuthContext auth, ExecuteCommand cmd) {
    String fingerprint = fingerprint(
        cmd.requestId(), cmd.requestRevision(), cmd.exceptionId()
    );

    return tx.required(connection -> {
        IdempotencyDecision key = idem.acquire(
            connection, auth, "EXECUTE_PURCHASE_REQUEST",
            cmd.idempotencyKey(), fingerprint
        );

        if (key.hasResult()) {
            authorization.checkResultAccess(auth, key.originalResult());
            return key.originalResult();
        }

        ExecutionContext context = workflow.lockDecisionContext(
            connection, auth, cmd.requestId(), cmd.exceptionId()
        );

        PurchaseRequest request = context.request();
        authorization.requireExecutionPermission(auth, request);
        request.requireRevision(cmd.requestRevision());
        request.requireReadyToExecute();

        context.requireMandatoryControls();
        long totalVnd = pricing.recomputeAndVerify(context);

        RouteDecision route = approvalEngine.requireAuthorizedRoute(
            context, totalVnd
        );

        Instant decisionTime = timeSource.nowAfterLocks(connection);

        if (route.usesException()) {
            route.grant().requireActiveAt(decisionTime);
            route.grant().requireExactBinding(request, totalVnd);
        }

        String intentId = ids.newExecutionIntentId();
        intents.insertUnique(connection, intentId, request, route);

        if (route.usesException()) {
            exceptions.consumeExactlyOnce(
                connection, route.grant(), request,
                context.currentPolicy(), totalVnd,
                decisionTime, intentId
            );
        }

        usage.recordDecisionIfAllowed(
            connection, context, totalVnd, route
        );
        requests.markExecutionPending(connection, request, intentId);
        outbox.enqueueExecution(connection, intentId);

        ExecutionResult result = ExecutionResult.pending(intentId);
        return idem.complete(connection, key, result);
    });
}
~~~

Contracts of the abstractions:

- All data operations inside share the same connection and transaction.
- `tx.required` exposes success externally only after commit.
- `lockDecisionContext` executes the locking protocol and re-reads current data rather than assembling cached copies.
- `requireMandatoryControls` is never skipped when the route is an exception.
- `approvalEngine` verifies the standard or exception route from verified policy, permissions, and evidence; clients cannot pick a weaker route.
- `pricing` verifies amount and content match the approved revision. Price changes cannot silently reuse an old grant.
- `consumeExactlyOnce` and `markExecutionPending` verify affected row counts. Conflicts trigger rollback.
- `usage` records only policy-defined cumulative limits; if exceeded, the entire transaction rolls back.
- `nowAfterLocks` reads the decision time after acquiring locks from the chosen authoritative source.
- Never call slow external services while holding these locks.

The example returns `EXECUTION_PENDING` because only an internal durable decision exists so far. Never return "paid" or "procurement completed" until the external system confirms it.

## 10. Cumulative limits and splitting behavior

### 10.1. Define which unit the threshold applies to

A policy of "100 million per request" differs from "100 million per purchase need" or "100 million per unit per day."

If policy truly evaluates each request independently, two 60 million requests do not automatically violate 100 million. To forbid splitting to evade approval tiers, business requirements must define an aggregation scope.

Example scopes include:

- The same system-identified purchase need.
- The same contract or procurement batch.
- The same unit and expense type within a period.
- A policy-defined group of related requests.

Never let clients assign a fresh `group_id` to split one need into independent groups. Group fields need trusted sources or a verification workflow.

### 10.2. Aggregation checks must also be atomic

Suppose an additional policy applies thresholds across the same purchase need. With 60 million already committed, two new 30 million requests run concurrently.

If both read the old total of 60 million and conclude the new total is 90 million, the system could commit 120 million via the lower route.

Lock or conditionally update the scope's aggregate row inside the decision-creating transaction. Aggregation should include active execution intents per policy definition, even if external completion is still pending when they represent limit-occupying commitments.

Do not count only completed effects if pending decisions can still finish afterward.

When cancelling or releasing a commitment, decrement the aggregate only when policy permits and it is guaranteed that the decision can no longer produce effects. Cancel retries must never decrement the aggregate twice.

### 10.3. Behavioral detection and invariants are not the same

Observing near-threshold requests with the same supplier close in time helps flag splitting signals. Those signals can route items for review or investigation, but do not prove every transaction shares the same need.

Where grouping cannot be determined reliably, state the mechanism's limits clearly and design appropriate verification steps. Never treat IP filtering or matching description strings as hard invariants.

Organizations may also cap the count or total value of exceptions per unit per period. That is a separate quota, not identical to an individual grant's monetary ceiling, and must be checked and updated in the same consistency boundary.

## 11. Policy and authority changes after approval

### 11.1. Choose clear validity rules

Two common approaches:

| Approach | What must be specified |
| --- | --- |
| Re-verify current policy and authority before use | Which changes force an old grant to be re-approved |
| Honor decisions issued under old versions within allowed bounds | Which cases are grandfathered and which require mandatory revocation |

Never choose implicitly by omitting version checks.

This lesson's example takes the conservative approach: before consumption, `policy_version` must match current policy and approvers must still hold authority under the selected rules. On mismatch, halt and require re-review instead of silently upgrading the grant to the new policy.

If the exception ceiling drops from 250 million to 150 million, a 200 million grant cannot proceed under this example.

### 11.2. Authority revocation and grant consumption must be ordered

If an approver's authority is revoked concurrently with grant consumption, the system needs an ordering mechanism. In a single-DB model, authority rows or relevant revisions can be guarded under the same protocol as the consumption transaction.

Calling a role-check function and using that result minutes later does not prove authority remained valid at the decision point.

If IAM or policy lives in an external system, do not assume an HTTP check commits atomically with the business DB. Use a protocol matching your chosen guarantees, such as versioned and scoped evidence, revocation rules, or other coordination. When mandatory conditions cannot be verified, never default to allowing.

### 11.3. Never rewrite history to legitimize a grant

Issued decisions must preserve the original approver, timestamp, content, and policy version. If re-review is needed, create a new decision or new version linked in history.

Never rename the approver, overwrite an old `policy_version` with a new one, or edit amounts in approval records to make a grant "look valid."

## 12. Expiration, revocation, and external integration

### 12.1. When does the validity window apply?

In this example, the grant must be active when the execution intent is created:

~~~text
valid_from <= decision_time < expires_at
~~~

Exactly at `expires_at`, it is expired. Time is determined by the server's authoritative clock after acquiring locks.

If an intent validly commits before expiration, the consumer can process downstream effects per policy. The grant must never be consumed twice. If the product requires re-checking before external effects, model that rule and safe cancellation explicitly.

Never let one service interpret `expires_at` as start deadline and another as completion deadline without a shared contract.

### 12.2. Revocation before and after CONSUMED

Before `CONSUMED`, revocation transitions `APPROVED → REVOKED` via a transaction competing with consumption. Only one decision order is valid: if revocation wins, no intent is created; if consumption wins, the grant is already bound to the intent.

After `CONSUMED`, changing grant status does not undo external effects. You need workflows to cancel the intent, halt unsent tasks, or compensate based on real-world state.

Never claim "revoked so definitely not disbursed" when a command may already be in flight at another service.

### 12.3. Outbox and idempotency

Within the same local transaction, record:

~~~text
grant CONSUMED
+ request EXECUTION_PENDING
+ execution intent
+ outbox event
+ idempotency result
~~~

After commit, workers publish or process the outbox. Workers may retry, so the intent identifier must be used consistently when interacting externally.

Outbox alone does not guarantee the receiver executes only once. Receiver-side idempotency or appropriate confirmation, query, and reconciliation mechanisms are needed.

If the client loses the response after commit, retrying with the same key must return the old intent. If sending a new key, unique constraints on the request and grant state must still prevent new effects.

A `CONSUMED` grant must never be re-issued as a fresh authorization. The system only returns the already-created result to authorized viewers.

## 13. Bypass patterns to recognize

| Flawed design | How invariants break | Remediation |
| --- | --- | --- |
| Request includes `skipApproval` or `force` | Client disables checks | Server derives route from policy |
| Having `APPROVER` role approves every tier | Normal permission becomes exception authority | Separate authority, scope, and ceilings |
| Authorizing solely by `exception_id` | Reusing another request's grant | Verify tenant, request, revision, and content |
| Grant records only "up to 250M" | Swapping target or price within ceiling | Bind specific decision to approved content |
| Comparing client-only totals | Editing prices or omitting fees for lower route | Compute and verify on server |
| Two approval steps by same person | No true independence check | Check authoritative identity and conflicts |
| Approving then editing without new revision | Stale approval covers new data | Version content and invalidate stale decisions |
| Checking grant in one place, committing effect elsewhere | Two requests consume the same grant | Consume in same transaction as durable decision |
| Reverting grant to `APPROVED` on timeout | Old effect may still succeed | Reconcile intent and retry with same ID |
| Relying on worker to set `EXPIRED` | Lagging worker extends grant lifetime | Check timestamps at time of use |
| Raising user's limit to approve one case | Exception becomes permanent privilege | Scoped grant for a single decision |
| Aggregating via unprotected queries | Concurrent requests jointly exceed total | Lock or atomically update aggregate row |

An "emergency path" is still a business workflow. It needs entry criteria, accountable owners, scoped permissions, a consumption point, and history. It should never exist as an admin endpoint accepting a flag to jump directly to `EXECUTED`.

## 14. Testing logic attack scenarios

### 14.1. Matrix under the example policy

Normal-route cases assume other conditions are already met. Exception cases must be tested against the exact exception route rather than conflated with a higher standard tier.

| Scenario | Required proof |
| --- | --- |
| Total 100.000.000 VND | Not classified as exceeding department threshold |
| Total 100.000.001 VND with only department approval | Does not execute; authority is insufficient |
| Total 250.000.000 VND with valid grant and conditions | Exception may be consumed |
| Total 250.000.001 VND on this exception route | Rejected for exceeding ceiling |
| Sufficient higher-tier standard approvals exist | Does not force exception if policy doesn't require it |
| Client edits `totalAmount` or `force` | Does not alter route or skip checks |
| Wrong tenant, request, or subject | Cannot use out-of-scope grant |
| Only one of two required approvers | Does not create eligible exception grant |
| One person uses two accounts to approve | Blocked if same identity under independence policy |
| Creator is also an approver | Rejected per separation of duties |
| Approver exceeds their own ceiling | Does not produce a valid decision |
| Supplier changed after approval | Old-revision grant cannot be used |
| Amount increased or decreased after approval | Enforces example's revision rules accurately |
| Request supplies self-computed hash | Does not replace server-verified digest |
| Grant `APPROVED` but expired | Cannot be consumed even if worker hasn't run |
| Consumption exactly at `expires_at` | Rejected |
| Grant already `REVOKED` or `CONSUMED` | Grants no additional authority |
| Two requests, same grant, same key | One creates intent; the other replays result |
| Two requests, same grant, different keys | At most one effective intent |
| Two grants for same request revision | Intent unique constraint prevents double execution |
| Failure after `CONSUMED` update before intent or commit | Full rollback |
| Commit succeeds but response lost | Retry returns existing intent |
| Retry after rollback encounters new policy | Re-checks current data and policy |
| Ceiling lowered or approver loses rights before use | Halts per example's current-policy rule |
| Revocation racing with consumption | One valid order; cannot both revoke and issue intent |
| Multiple concurrent requests in same aggregation group | Does not exceed total via lower tier if aggregation policy applies |
| External service timeout | Does not reopen grant to cause second effect |
| Outbox worker receives duplicate event | Creates no new business effect beyond the intent |

### 14.2. Boundary tests go beyond monetary amounts

Besides `T − 1`, `T`, `T + 1` and `E − 1`, `E`, `E + 1` in standard units, also test:

- Revisions before and after a content edit.
- Before expiration, at exact expiration, and after expiration.
- Active authority versus recently revoked authority.
- One person, two people, and two accounts of the same person.
- Unused grant, contested grant, and consumed grant.
- Old `policy_version` versus current `policy_version`.
- Committed outcome versus rolled-back transaction outcome.

For currencies with minor units or FX conversions, use the policy's real standard unit rather than assuming a 1-unit offset everywhere.

### 14.3. Concurrency testing on real storage

Transaction scenarios should run across multiple connections against the target database. Coordinate:

1. Transaction A holds the grant and request prior to consumption.
2. Transaction B attempts to execute or revoke the same object.
3. Let A commit or roll back per scenario.
4. Let B proceed and observe the re-read decision.
5. Query committed data to verify invariants.

Use barriers, latches, or appropriate coordination primitives; never rely solely on sequential calls or random sleeps.

After tests, assert:

~~~text
A request revision has at most one effective execution intent.

Every CONSUMED grant points to the exact committed intent.

Every exception-routed intent has a matching grant,
exact content, and corresponding authorization evidence.

No partial orphan writes remain after rollback.

Quotas and aggregates match counted decisions per policy.
~~~

When reconciling multiple tables, use a consistent snapshot or synchronization mechanism. Never read parts on opposite sides of a commit and conclude data drifted.

Mock repositories can test service branching, but do not prove locks, unique constraints, and rollbacks protect real data.

## 15. Audit and abuse detection

Logs for an exception decision should answer:

- Who requested, who approved, and who initiated execution.
- Tenant, request, revision, and digest.
- Normal threshold, exception ceiling, and total evaluated amount.
- Currency, conversion data, or relevant rounding rules.
- Exception type, clause, `reason_code`, and policy version.
- Checked independence and authority conditions.
- Timestamps of grant, expiration, revocation, or consumption.
- Related intent, idempotency, and integration events.

Store data with appropriate access controls and retention policies. Never log authentication tokens, secret keys, or full sensitive data.

Signals worth observing:

- Sudden spikes in exceptions by unit or approver group.
- Clustering near thresholds or exception ceilings.
- Requests edited immediately after approval.
- Repeated attempts using grants for the wrong tenant, request, or revision.
- Rates of revocation, expiration, and consumption.
- Unusual pairs of approvers appearing together.
- High intent retries or unreconciled integration states.
- Mismatches between consumed grants and corresponding intents.

Near-threshold signals do not by themselves prove fraud. They help select cases for audit and policy review.

Do not use unbounded identifiers like `exception_id` or `request_id` as metric labels. Use aggregated metrics for operations and access-controlled logs for object-level investigation.

Audits must preserve original history. Someone authorized to update policies must not have a silent path to rewrite old decisions to conceal a threshold breach.

## 16. Self-analysis scenario

Request `R` is at revision 7, total 120 million VND, and grant `G` has two independent exception approvals.

| Next action | Correct handling per example |
| --- | --- |
| Creator increases amount to 200M, still under 250M ceiling | Cannot reuse old `G`; approved content changed |
| Another request uses `G` for request `S` of the same amount | Rejected for wrong target object |
| Exception approver loses authority before `G` is used | Halt and re-evaluate under chosen current-policy rule |
| Client sends same request with new key after commit | Does not create a new intent; business constraint still protects |
| External worker times out after intent committed | Query and reconcile intent; never reopen `G` |
| Two 60M requests created for the same need | Apply aggregation policy if defined; do not rely solely on per-ticket threshold |
| Admin wants to approve a 300M case using `G` | Rejected for exceeding this exception type's ceiling; must use another permitted workflow |
| Wants to cancel after `G` is `CONSUMED` | Handle intent lifecycle and real-world effect, not merely flip grant to `REVOKED` |

What must be explained in every case is **what content** and **which decision** the authority was granted for, not merely whether a user holds a role named `APPROVER`.

## 17. Implementation checklist

- Does the threshold apply per request, need, unit, or which period?
- Are exact equality points at threshold and ceiling handled per policy language?
- Is standard escalation clearly separated from exceptions?
- Which baseline controls must never be overridden in exception flows?
- Are amounts, currencies, and total components server-verified?
- Who may request, approve, revoke, and consume grants?
- Does independence check real identities and conflict relationships?
- Does the grant bind to the exact tenant, request, revision, content, and amount?
- Do post-approval changes properly invalidate prior decisions?
- Which version of policy and authority is verified at time of use?
- Do grant consumption, intent creation, request update, and idempotency share one transaction?
- Does a unique constraint block two intents for the same content?
- If aggregation or quotas exist, are concurrent requests jointly controlled?
- Do expiration, revocation, and retries preserve the single-use invariant?
- Are external failures reconciled without automatically reopening consumed grants?
- Can audits prove the grounds, approvers, and content of every exception?

A safe exception is a decision granted within narrow bounds and re-verified at point of use. It resolves policy-accepted cases while preserving object-level permissions, approved content integrity, and end-to-end workflow consistency.
