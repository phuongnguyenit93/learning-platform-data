# Delegation chain: protecting delegation chains in business rules

## 1. What is a delegation chain?

In the **Delegation** chapter, a delegation chain is a sequence transferring authority to perform certain actions from one principal to another. For example:

~~~text
A delegates to B.
B is permitted to redelegate a portion to C.
C performs an operation based on authority passing through A -> B -> C.
~~~

A, B, and C can be users or service principals. However, one service calling another does not by itself constitute a valid delegation chain. The system must have evidence of who was granted what authority, for which objects, and over what time period.

A secure chain does not merely check whether C is logged in. It must prove:

- Source authority exists and is permitted to be delegated.
- Each link was issued by a principal who genuinely holds authority.
- Authority is narrowed or kept within permitted bounds.
- Every necessary link remains valid at use time.
- The current caller matches the grantee at the end of the chain.
- The operation still satisfies mandatory business rules.

If checks are missing, users can abuse redelegation to widen scope, use revoked authority, swap objects, evade limits, or turn one person into multiple approvers.

The goal of this lesson is to design a delegation chain verifiable inside the transaction recording the business decision, even under retries, revocations, and concurrent operations.

## 2. Running example and identities to separate

### 2.1. Procurement approval example

Suppose A holds source authority to approve purchase requests for unit D01, up to 100 million VND per request. Policy permits delegation within this scope.

A issues grant D1 to B:

- Action: APPROVE_PURCHASE.
- Scope: unit D01 in the same tenant.
- Maximum 60 million VND per request.
- Valid from day 22 until before the specified end instant on day 30.
- Permitted to redelegate at most one more link.

B issues grant D2 to C:

- Same action and unit.
- Maximum 25 million VND per request.
- Ends earlier than D1, at the specified instant on day 28.
- No further redelegation permitted.

Dates in the example must be stored as exact instants per policy, not based on each machine's ambiguous interpretation of "end of day".

~~~mermaid
flowchart LR
    R["A's source authority: D01, max 100M"] --> A["A"]
    A -->|"D1: max 60M, redelegation allowed"| B["B"]
    B -->|"D2: max 25M, no further redelegation"| C["C"]
    C -->|"Approval request"| P["Request belonging to D01"]
~~~

Considering only monetary caps of the same unit and meaning, C's effective authority does not exceed:

~~~text
min(100 million, 60 million, 25 million) = 25 million VND
~~~

Do not add 60 and 25. Do not use A's 100-million cap to bypass limits A placed on B or B placed on C.

### 2.2. Three concepts not to conflate

| Concept | In the example | Meaning |
| --- | --- | --- |
| Actor | C | Principal currently authenticated and submitting the operation |
| Root authority principal | A | Principal holding the source authority the chain relies upon |
| Business subject | Person or unit attached to the request | Business subject acted upon, not assumed to be A or C |

B is an intermediate principal in the chain. B does not disappear from evidence merely because C is the final actor.

If C approves a request from employee P, record C as the actor, A as the source authority, and P as the corresponding business subject. Do not record everything as A and call it "acting on behalf", as doing so destroys separation-of-duties checks and traceability.

If one person holds multiple accounts, independence policies must use trusted organizational identity to recognize that relationship. Two different account IDs are not always two independent individuals.

## 3. Effective authority is the intersection of constraints

Let:

- P0 be source authority allowed to be used and delegated.
- G1, G2, ..., Gn be the grants along the selected path.
- O be the actual business object retrieved from server data.
- X be the action to perform.
- t be the decision timestamp.

General expression:

~~~text
allowed =
    actor matches final grantee
    AND current source authority is valid
    AND all grants along the path are valid
    AND all constraints of P0, G1, ..., Gn permit (X, O, t)
    AND mandatory business conditions are satisfied
~~~

For permission sets expressible as sets, effective authority is the intersection, not the union. In implementations, many constraints are predicates over objects and context; the system must evaluate them fully rather than merely merging role lists.

| Constraint dimension | Combination rule |
| --- | --- |
| Action | Action must be allowed by source authority and every grant |
| Tenant | Must match allowed tenant domain; this example forbids cross-tenant chains |
| Object scope | Object must lie within every scope along the path |
| Per-request monetary cap | Must not exceed any applicable cap |
| Time | Must lie within the intersection of validity windows |
| Purpose or business type | Must satisfy all relevant conditions |
| Redelegation | All conditions permitting creation of a new link must be met |
| Cumulative quota | Every applicable quota must remain sufficient, not only the leaf quota |

The `min` operation holds only when limits are comparable: same currency, same unit, and same scope. Do not take `min` between "60 million per request" and "30 million per day" and treat that as a single limit.

Non-delegable conditions, such as policy-defined separation of duties, remain outside the intersection of permissive rights. Having sufficient grants never erases prohibitions.

## 4. Business invariants of a chain

These invariants should be written before designing the API:

1. Every grant belongs to one tenant and has an unambiguous identifier.
2. A child grant's parent is fixed at issuance and cannot later be switched to another authority source.
3. The grantor of a child grant must be a valid grantee of the parent or hold a separate admin permission allowed by policy.
4. Actions, objects, time, and limits of a child grant do not expand the parent's delegable authority.
5. Creating a child grant is permitted only if the parent permits redelegation and sufficient depth remains.
6. A delegation path contains no cycles across identities treated by policy as the same principal.
7. Current actor must match the leaf grantee; self-declared `actingAs` cannot swap identity.
8. Every necessary ancestor must be valid when authority is used.
9. Revoking an ancestor must strip authority from dependent paths per the chosen revocation contract.
10. A business decision must use one complete authorization path, never stitching incompatible fragments.
11. Retries create no extra decisions or additional quota consumption.
12. Audit logs preserve the real actor, source authority, and path used.

An `ACTIVE` leaf grant does not prove the entire chain is `ACTIVE`. Likewise, a parent that was valid when issuing a child does not prove the parent remains valid when the child is used.

## 5. Storage model and delegation paths

A `delegation_grant` record may include:

| Group | Illustrative fields |
| --- | --- |
| Identity | `tenant_id`, `grant_id` |
| Relationship | `parent_grant_id`, `grantor_principal_id`, `grantee_principal_id` |
| Source authority | `root_authority_id`, `root_principal_id` |
| Content | `actions`, `resource_scope`, `constraints` |
| Limits | `per_operation_limit`, `currency`, `quota_scope` |
| Validity | `valid_from`, `expires_at` |
| Redelegation | `can_redelegate`, `remaining_hops` |
| Lifecycle | `PENDING`, `ACTIVE`, `REVOKED`, `EXPIRED` |
| Auditing | `issued_at`, `issued_by_actor`, `reason` |
| Write control | `row_version` or equivalent mechanism |

Principal identities must include appropriate namespaces, such as tenant, principal type, and ID. Do not let a user ID and a service ID share the same string and be treated as the same principal or interchangeable.

In this model:

- The first grant D1 references source authority and has no parent grant.
- D2 references D1 via `parent_grant_id`.
- Tenant and source-authority links must match the parent.
- The security definition of an issued grant is immutable.
- Changing scope or duration creates a new grant, rather than silently mutating definitions that child grants depend upon.
- Revocation and expiration marking are controlled state transitions.

If in-place definition edits must be supported, use immutable versions and bind children to exact versions. Do not let `parent_id` point to "latest content" whose historical meaning can shift.

Status data can change, yet `parent` must never be moved from D1 to D9 to evade D1's revocation.

### 5.1. Clients provide only references, never author the chain

The API can accept `leaf_grant_id` to indicate the desired path. The server must traverse backward up `parent` pointers in trusted data.

Do not trust a client-sent array such as:

~~~json
{
  "actor": "C",
  "onBehalfOf": "A",
  "chain": ["D1", "D2"],
  "effectiveLimitVnd": 100000000
}
~~~

The actor comes from authentication. Source authority, path, and effective limits are all verified by the server. Client data may be a lookup hint, never proof of authority.

### 5.2. Do not mix multiple authorization paths

C may simultaneously hold:

- A separate direct permission.
- Path A -> B -> C.
- Path X -> C from another source authority.

The system may permit an operation via one of the valid routes if policy allows. Yet each route must independently satisfy all conditions.

Do not take the `APPROVE` action from path A, unit scope D02 from path X, and limit from a direct role to assemble a composite privilege nobody granted.

If selecting another route, apply that route's quota, source authority, and audit trail. Never silently switch routes after the first route's quota runs out while skipping the new route's conditions.

## 6. Safely issuing a child grant

When B wants to grant D2 to C, the server must:

1. Authenticate B and determine tenant.
2. Read, lock, or protect source authority and path up to D1 per a consistent protocol.
3. Verify actor matches the permitted grantee of D1.
4. Check all ancestors remain valid per policy.
5. Check D1 allows redelegation.
6. Check source authority and depth limits still allow adding a link.
7. Verify C is a valid principal within permitted scope.
8. Check C introduces no cycle under the identities used by policy.
9. Prove D2's scope is no broader than what can be transferred from D1.
10. Record D2, basis, and additional approval decisions if policy requires.
11. Commit before considering the grant issued.

If a grant remains `PENDING` awaiting approval, it cannot be used to act or delegate further yet.

### 6.1. Narrowing scope is more than comparing two strings

Valid child conditions may include:

~~~text
actions(D2) is a subset of actions transferable from D1
scope(D2) lies within scope transferable from D1
limit(D2) <= limit transferable from D1
valid_from(D2) >= valid_from(D1)
expires_at(D2) <= expires_at(D1)
~~~

If a system allows arbitrary predicate expressions, proving a child predicate is no broader than a parent predicate can be very difficult. A practical design typically uses constrained scope and constraint structures with an explicit subsumption-checking algorithm.

Do not use string prefix matching like `D01*` to decide relationships between units unless that is the defined semantics. Nor assume two differing JSON expressions have a subsumption relation merely because both contain a `departmentId`.

This lesson chooses to reject child issuance requests that widen scope. Never silently truncate and return success without informing the user of what was actually granted.

### 6.2. Consistent depth counting

Suppose `remaining_hops` is the number of subsequent links permitted to be created after the current grant.

In the example:

~~~text
D1.remaining_hops = 1
D2.remaining_hops = 0
~~~

When creating D2, require:

~~~text
D1.can_redelegate = true
D1.remaining_hops >= 1
D2.remaining_hops <= D1.remaining_hops - 1
~~~

If `D2.remaining_hops = 0`, D2 cannot be delegated further. Beyond per-grant limits, the system needs an absolute maximum depth to bound traversal cost.

A child grant must not reset `remaining_hops` to a larger default. Depth limits must follow policy on source authority and the entire path, not individual grant requests.

## 7. Cycles, identity, and source-authority spoofing

### 7.1. Blocking cycles along a path

For example, A -> B -> C -> A can loop authority back to its starting source in another form, complicating accountability and quota checks.

This lesson prohibits repeating a principal on the same path under the canonical identities used by policy. At the same time, detect:

- Duplicate `grant_id` due to corrupt data or abnormal links.
- Missing parent.
- Mismatched tenant links.
- Child's grantor not matching parent's grantee.
- Source authority changing mid-path.
- Depth exceeding the limit.

A graph having multiple paths is not itself a cycle. Two independent paths both reaching C can be valid. What must be checked is each individual path and rules governing use of multiple paths.

If an organization has multiple accounts belonging to the same person, decide whether cycle checks track technical principals or real-person identities. Separation-of-duties controls often require additional organizational identity data.

### 7.2. No self-declared representation

A header such as `X-On-Behalf-Of` or a `rootPrincipalId` field in the body does not grant authority. The receiving service must build a verified delegation context from the authenticated actor and trusted grant store.

For service-to-service communication, clearly define:

- Who the calling service is authenticated as.
- Which principals it is permitted to represent.
- Which action and object are being requested.
- Whether the proof matches the target recipient and purpose.
- Whether it may delegate further or only execute the final operation.

A service with broad technical privileges can become a confused deputy: using its own privileges to do what the caller is not allowed to do. Chain checks must bind to the real target object, not merely verify that the calling service has a valid system account.

### 7.3. Signatures do not prove current authority

A validly signed token can prove its content was issued by an issuer. It does not by itself prove:

- Ancestors have not been revoked.
- Source authority still exists.
- The current actor is allowed to use the token.
- The token matches tenant, action, object, and intended recipient.
- Grants are unexpired or have remaining quota.
- The action does not violate business rules.

If the product requires immediate revocation or shared quotas, corresponding state and consistency mechanisms are required. Never treat a long-lived token as a permanent replica of all permissions in the chain.

## 8. Checking the entire path at use time

### 8.1. Finding the path is only the first step

A traversal algorithm can:

1. Start from `leaf_grant_id` in the right tenant.
2. Follow `parent_grant_id` to the first grant.
3. Bound the number of nodes read.
4. Detect repeated grants, missing parents, and abnormal links.
5. Reverse the order to get the root-to-leaf path.
6. Look up the referenced source authority.
7. Verify actor matches the leaf grantee.

Do not let corrupt data cause infinite loops or allow each request to traverse an unbounded graph. Only parent pointers for the selected path are needed; do not walk every branch merely because a client probes thousands of grants.

Traversal results before locking are routing data. They are not yet the final allow decision.

### 8.2. Checks to re-verify under consistency controls

At the decision point:

- Source authority still belongs to the right principal and permits the action on the actual object.
- Source authority still permits delegation per policy.
- Every grant is in an allowed state.
- Every parent, grantor, and grantee relationship matches the path.
- All tenants and source authorities match.
- No cycles exist and current depth is not exceeded.
- Current time falls within every link's interval.
- All scopes, monetary caps, and other constraints permit the operation.
- Actor, root, and related identities satisfy business rules.
- Applicable quotas remain sufficient.
- Target object remains in the right state and revision.

Object attributes must come from server data. If the client sends `departmentId = D01` in the body while the real request belongs to `D02`, authorization checks must use `D02`.

Similarly, amount, request subject, supplier, and approval evidence must bind to the real revision. A request lowering price to pass limits and then executing a different price breaks invariants if two steps read two data sources.

### 8.3. Current-source-authority model

This lesson's examples use a current-source-authority reference model: the chain stops permitting an action that A has lost authority to perform or is no longer permitted to delegate.

If A's source authority drops from 100 million to 20 million, C must not continue approving 25 million merely because D2 still reads a 25-million cap. Effective authority must be recomputed using the current 20-million cap.

Another system might issue independent capabilities with their own lifetimes and revocation rules. If adopting that model, explicitly state how independently the transferred authority stands. Never use a snapshot model in one place while promising immediate revocation under a reference model elsewhere.

## 9. Transaction recording the business decision

### 9.1. Why "already checked the chain" can still fail

Example:

~~~text
T1 reads D1 ACTIVE.
T2 revokes D1 and commits.
T1 locks only D2 and writes the approval.
~~~

If the contract requires the parent to remain valid at the decision point, T1 must not ignore that D1 was revoked.

Being inside a single transaction is not enough if T1 reads D1 under an old snapshot with no mechanism to detect or prevent related changes.

A concurrency protocol is needed protecting all data that could alter the authorization outcome, not just the leaf grant row.

### 9.2. Lock scope and order

Suppose source authority, grant states, approval target, quotas, decision, and idempotency are all protected in the same database.

An illustrative lock order:

1. Operation's idempotency record.
2. Policy and required source authorities, under a stable lock order.
3. Grants along the path, under a stable lock order.
4. Related business objects, under a stable lock order.
5. Applicable quota rows, under a stable lock order.
6. Write the decision and local side effects.

All child-issuance, revocation, source-authority-edit, and operation-execution flows must follow the shared protocol for rows they touch.

Do not lock leaf-to-root in the execution API while locking root-to-leaf in another flow in an incompatible order. Sorting locks by stable ID is one option; that is no reason to skip checking the logical ordering of the path once locks are held.

Because grant definitions and parents in the example are immutable, the application can determine the set of rows to lock beforehand and then re-read state after locking. If data is missing or mismatched, abort rather than attempting to assemble an alternate path in the same decision.

### 9.3. Java pseudocode

The example below records an approval decision for one workflow step. It does not assume one decision means the entire request has all required approval tiers.

~~~java
ApprovalResult approve(AuthContext auth, ApproveCommand cmd) {
    String fingerprint = fingerprint(
        cmd.requestId(), cmd.requestRevision(),
        cmd.approvalSlot(), cmd.leafGrantId()
    );

    return tx.required(connection -> {
        IdempotencyDecision key = idem.acquire(
            connection, auth, "APPROVE_PURCHASE",
            cmd.idempotencyKey(), fingerprint
        );

        if (key.hasResult()) {
            authorization.checkResultAccess(auth, key.originalResult());
            return key.originalResult();
        }

        DecisionContext context = delegation.lockDecisionContext(
            connection, auth, cmd.leafGrantId(),
            cmd.requestId(), cmd.approvalSlot()
        );

        PurchaseRequest request = context.request();
        request.requireRevision(cmd.requestRevision());
        request.requireApprovalStepOpen(cmd.approvalSlot());

        context.requireActorIsLeafGrantee(auth.principal());
        context.requireCurrentRootAuthority();
        context.requireValidStructureAndDepth();

        Money amount = pricing.verifiedAmountFor(request);
        Instant t = timeSource.nowAfterLocks(connection);

        context.requireEveryGrantActiveAt(t);
        context.requireEveryConstraint(
            "APPROVE_PURCHASE", request, amount
        );
        approvalPolicy.requireSeparationOfDuties(
            auth.principal(), context.rootPrincipal(),
            context.path(), request, cmd.approvalSlot()
        );

        usage.recordDecisionIfAllowed(
            connection, context, request, amount, t
        );

        ApprovalDecision decision = approvals.insertUnique(
            connection, request, cmd.approvalSlot(),
            auth.principal(), context.rootPrincipal(),
            context.pathEvidence(), t
        );

        workflow.applyApproval(connection, request, decision);
        return idem.complete(
            connection, key, ApprovalResult.recorded(decision.id())
        );
    });
}
~~~

This is pseudocode; `tx`, `delegation`, `usage`, and other APIs are abstractions to implement. Accompanying requirements:

- All related data operations share the same connection and transaction.
- `tx.required` exposes success results externally only after commit.
- `lockDecisionContext` identifies and protects the path, source authority, object, and quotas per chosen protocol.
- `requireCurrentRootAuthority` checks both current permission and delegability for this action.
- `requireEveryConstraint` checks every link, not only the leaf limit.
- `Money` has explicit currency units; never compare differing currencies with a single `min`.
- `insertUnique` enforces appropriate business constraints, such as never creating two decisions for the same approval slot of the same revision.
- `workflow.applyApproval` recalculates progress per policy; clients never set `APPROVED` status directly.
- If recording the decision fails, prior quota updates also roll back.
- Never invoke a slow external service while holding path locks.

In multi-tier approval systems, uniqueness per slot alone is insufficient to prove independence across slots. Policy must also verify source authority and identities of existing decisions.

### 9.4. Idempotency does not replace business checks

If commit succeeded yet the client lost the response, the same key and content must return the old `decision_id`. Do not record an additional decision or debit quota a second time.

If the client uses a new key, constraints on object, revision, and approval slot must still prevent duplicate effects.

If a transaction rolls back and retries, re-verify the path, source authority, state, and time. Never retain an `authorized = true` variable from the prior attempt.

A replayed result describes only an already-committed decision. It grants no additional right to use the chain for a new operation.

## 10. Per-operation limits and shared quotas

### 10.1. Issuing multiple child grants does not create additional budget

D2's 25-million cap is a per-request cap in the example. It does not specify the total value C may approve in a day.

Suppose policy adds a 50-million daily quota for decisions passing through D1. B creates two child grants, each with a 40-million per-operation cap. If each grantee approves a 30-million request, each individual call is under 40 million, yet the 60-million total exceeds D1's quota.

Check:

~~~text
each decision satisfies caps at all levels
AND new total does not exceed D1's shared quota
AND satisfies all other policy-applied quotas
~~~

Never give each child an independent 50-million copy of the quota and skip ancestor checks.

### 10.2. Updating each applicable quota in the same transaction

Illustrative SQL for a quota row identified from policy and path:

~~~sql
UPDATE delegation_usage
SET used_value = used_value + :decision_value
WHERE tenant_id = :tenant_id
  AND quota_scope_id = :quota_scope_id
  AND period_id = :period_id
  AND metric = :metric
  AND used_value <= limit_value
  AND :decision_value <= limit_value - used_value;
~~~

`decision_value` must be valid, non-negative, and within the supported numeric range. The statement succeeds only when it affects exactly one row; missing rows must be initialized via a unique-key protocol, never treated as unlimited quota.

If a path is subject to multiple quotas, all quota updates and the decision must commit or roll back together. When one quota suffices yet the next quota is exhausted, no partial deduction may remain.

Distinguish metrics: total value of approval decisions is not by default total disbursed cash. Counting rules, periods, and refund rules must be defined for the exact business domain.

### 10.3. Preventing resets or miscounting

Quota scope and period must be server-determined. Clients must never swap dates, time zones, parent grants, or root principals to spin up a fresh counter.

If multiple constraint sources point to the same quota row, normalize the key set so that row is updated the exact number of times policy specifies. Never accidentally debit the same quota twice because it appeared under two labels.

Conversely, two distinct grants both depending on one root quota must not split into two independent root counters.

Revoking or re-issuing a grant does not automatically restore consumed quota. If the business allows releasing a recorded usage, that operation must bind to the exact decision and include anti-double-refund protection.

## 11. Separation of duties in delegation chains

### 11.1. Changing the actor does not always produce an independent reviewer

Suppose A creates a request and then delegates to B to approve. B is a different actor, yet the decision still relies on A's authority.

If policy requires the creator not to supply the approval authority for their own request, A -> B does not make the review independent. Checking only `actor != creator` is insufficient.

Depending on policy, examine:

- Real actor identity.
- Represented root identity.
- Creator, beneficiary, or requester.
- Intermediate principals when conflict rules require.
- Other existing approval decisions.

Do not assume every ancestor is the creator or beneficiary. Relationships must come from real data and conditions must be defined by policy.

### 11.2. Two grantees can still share one authority source

A delegates to B and C. B approves the first slot, C approves the second slot.

If policy requires two distinct operators, check the corresponding identities. If policy requires two independent authority sources, two decisions both relying on A are insufficient.

For this reason, audit and decision records must retain the root authority principal or relevant source-authority identifier, not merely the actor.

Do not allow one principal to split authority into multiple child grants to manufacture multiple independent "yes votes" from a single source.

### 11.3. Non-delegable permissions

Certain actions may require the authority holder to act directly or go through an additional flow. For example, policy may forbid delegating authority to modify the delegation mechanism itself or approve special exceptions.

The system must check the delegability attribute of actions and scopes. Never deduce "A can do X" implies "A can give X to anyone".

## 12. Revocation, expiration, and cascading validity

### 12.1. Revoking an ancestor invalidates the path

If D1 is revoked, D2 is no longer usable in this lesson's reference model, even if D2 still stores `state = ACTIVE`.

There are two distinct jobs:

- **Blocking authorization:** checking ancestors during usage decisions.
- **Cleanup or status display:** updating descendants, caches, indexes, and notifications.

Cleanup work can run in the background. It must never be the sole condition blocking authority whose source is gone.

You do not need to finish scanning thousands of descendants before considering D1 revoked for authorization purposes. However, all usage paths must genuinely check or have a consistent invalidation mechanism per contract.

### 12.2. Revocation racing with operations

In a single-DB model, when the locking protocol is followed:

- Revocation commits first: the operation re-reads, sees the invalid ancestor, and is rejected.
- Operation holds necessary locks, writes decision, and commits first: subsequent revocation blocks new decisions.

A validly committed approval does not vanish when a grant is revoked. If an old decision must be cancelled or re-reviewed, a dedicated workflow for the business object is required.

Never edit historical approver records to make it look as though a prior decision never existed.

### 12.3. Expiration across the whole path

The effective time interval is the intersection of intervals:

~~~text
effective_from  = latest start boundary
effective_until = earliest end boundary

valid when effective_from <= t < effective_until
~~~

If the intersection is empty, there is no instant at which that path can be used.

Right at the end boundary, it is expired. Capture authoritative time after acquiring required locks; never use client time or time read before waiting on locks.

A worker not yet transitioning a grant to `EXPIRED` does not extend the deadline. Conversely, a child token must not carry an expiration beyond what the parent path permits.

### 12.4. Caches and multiple services

If every service caches authority paths for 10 minutes, revoking in the DB does not immediately block every service.

Choose the guarantee level explicitly:

- Query authoritative state for impactful decisions.
- Or use versioning, invalidation, and freshness checks meeting the contract.
- Or accept a clearly specified residual validity window for independent evidence.

Never promise immediate revocation if the architecture has only self-contained tokens with no revocation-checking channel.

When mandatory data cannot be verified, do not default to using stale caches as if definitely still valid. Disconnected behavior must match risk level and authorization contract.

## 13. Recorded decisions and asynchronous work

Suppose C recorded a valid approval decision and wrote an outbox entry. A consumer processes the event after D1 is revoked.

Distinguish:

- Consumer executing the effect of an already-committed decision.
- Consumer requesting new authority to perform a new action.

The former requires verifying the event binds to a real decision and deduplicating processing. The latter must evaluate current authority per policy.

If an external action may execute only while the chain remains valid at dispatch time, model that extra condition explicitly. Never assume approval time and execution time are the same instant.

Decision evidence should preserve:

- Actor, root principal, and path used.
- Object version, action, and scope.
- Content or appropriate digest.
- Decision timestamp.
- Policy version.
- Decision identifier and related outbox reference.

Consumer retries must never generate a new approval or synthesize an alternate delegation path. An outbox does not guarantee the receiving system causes effects only once; the receiver still needs idempotency or an equivalent mechanism.

For long-running tasks holding resources, revoking a grant also raises whether to halt active tasks or only block new ones. That is a separate execution contract; writing `REVOKED` in the DB does not automatically revoke technical access of a worker that already acquired a resource.

## 14. Designs prone to creating privilege-escalation paths

| Design | Problem | Mitigation |
| --- | --- | --- |
| Check only the leaf grant | Ignores revoked parent or root limits | Check entire path at use time |
| Union privileges of all grants | Combines into ungranted authority | Select one complete path, take intersection of constraints |
| Child sets higher cap than parent | Expands privilege via redelegation | Verify narrowing at issuance and use |
| Allow `parent_id` changes | Switches authority source after issuance | Make immutable or bind to fixed version |
| Valid token signature equals allow | Ignores revocation, quota, and object conditions | Verify fully per contract |
| Trust `actingAs` or `rootPrincipal` from client | Spoofs source authority | Build context from auth and server grants |
| Each child gets independent root quota | Multiplies total limit | Use shared ancestor quota |
| Two different account IDs mean two approvers | May be same person or same authority source | Check identities and independence conditions |
| Revoke then wait for worker to update children | Authority usable during lag | Block via ancestor or equivalent consistency mechanism |
| Re-issuing grant resets quota | Evades period limits | Scope quotas by policy, not just new ID |
| Log as if root acted directly | Loses true actor and accountability | Record actor, root, and path |
| Approving one step marks whole workflow complete | Skips remaining tiers | Compute state transitions per full policy |

## 15. Testing business logic attack scenarios

### 15.1. Matrix based on the A -> B -> C example

Assume source authority and grants are valid, on the right object, and free of other blockers.

| Scenario | Result to prove |
| --- | --- |
| C approves 25 million at D01 | May be permitted if all conditions hold |
| C approves 25 million plus one standard currency unit | Blocked by D2 |
| C approves D02 request | Blocked as out of scope |
| Client claims 20 million total, DB records 30 million | Uses true value and rejects |
| C sends `actingAs = A` | Not elevated to A's cap |
| Actor other than C uses leaf D2 | Rejected for wrong leaf grantee |
| B issues 80M child when D1 allows only 60M | Rejected at issuance |
| D2 has `expires_at` after D1 | Rejected per this lesson's child-issuance rule |
| C attempts to create D3 when `remaining_hops = 0` | Redelegation forbidden |
| Child grant switches tenant or `root_authority_id` | Rejected |
| Missing parent or mismatched grantor | Forms no valid path |
| A -> B -> C -> A | Blocked by cycle-prohibition rule |
| Chain exceeds maximum depth | Halts within bound, no infinite traversal |
| D1 revoked, D2 still ACTIVE | C cannot use D2 |
| A's source authority loses APPROVE_PURCHASE | C cannot continue using that authority |
| Source cap drops to 20 million | C cannot approve 25 million |
| Exactly at earliest deadline | Rejected as expired |
| Waits on lock past deadline | Captures fresh time and rejects |
| Two concurrent requests share ancestor quota | Total does not exceed ancestor quota |
| Issuing extra child or changing key | Does not reset root quota |
| Retry after lost response | Same `decision_id`, no second quota debit |
| Retry after rollback | Re-evaluates path and current time |
| New key for same approval slot | Writes no additional effective decision |
| A is request creator and C represents A | Enforces conflict rule across actor and source authority |
| B and C approve two slots from same source A | Not counted as two independent sources if policy requires |
| Two incomplete paths exist | Never merged into one complete permission |
| Another path satisfies all conditions | May be chosen per policy, with right quota and audit |
| Validly signed token when parent revoked | Blocked if contract requires current state |

### 15.2. Testing revocation racing with usage

Use two connections on the target database engine:

1. Transaction A prepares to record an approval under D2.
2. Transaction B revokes D1.
3. Coordinate so each transaction acquires the decision locks first in turn.
4. Let the first transaction commit, then let the other proceed.
5. Inspect results and committed data.

Results must match the established order. There must never be a case where an operation uses a path revoked before its decision point yet succeeds by reading an unprotected stale copy.

Similar tests must cover changes to source authority, quotas, request states, and revisions.

### 15.3. Testing child issuance racing with revocation

Another scenario:

~~~text
B begins issuing D2 based on D1.
A concurrently revokes D1.
~~~

If revocation wins per protocol, B must not issue a usable child grant as if the parent still held authority. If child issuance completes first, D2 must still lose usable validity when D1 is revoked afterward.

Never treat the fact that D2 was already created as a reason to detach it from its ancestor.

### 15.4. Verifying invariants after commit

Beyond API responses, query data using a consistent snapshot to confirm:

- Each decision points to the right actor, root, and path used.
- Target object version and decided content match audit logs.
- No two effective decisions exist for the same slot if policy permits only one.
- Quotas match decisions currently counted per policy.
- No orphan quota updates remain after rollback.
- A rejected decision never advances the workflow to the next step.
- Grant parents and definitions were not altered outside the workflow.

Unit tests can verify predicates and branches. Mock repositories do not prove row locks, unique constraints, post-lock timestamps, and rollbacks work correctly on a real database.

Use barriers or latches to coordinate contention points. Never simply sleep randomly and conclude no race condition exists.

## 16. Auditing, observability, and investigation

A decision using a delegation chain should store enough to answer:

- Who actually performed it?
- Upon which source authority did they rely?
- Through which grants and intermediate principals?
- Which action on which object and revision?
- Which scopes, monetary caps, quotas, and independence conditions applied?
- At what instant and under which policy version?
- Was the decision a replay of an already-committed attempt?

Audit logs can record the list of grant IDs with immutable definition versions or equivalent evidence. A `path_digest` helps check integrity, yet cannot explain history if the system deleted every definition the digest references.

Do not store only the user's current display name; names can change. At the same time, never log authentication tokens, signing secrets, or unnecessary sensitive data.

Useful signals:

- Redelegation frequency and chain depth by group.
- Attempts to issue children exceeding scope or depth.
- Requests using revoked ancestors.
- Operations near caps and rapid increases in child grant counts.
- Multiple paths from the same source used to evade quotas or independence checks.
- Rates of wrong tenant, wrong leaf actor, and wrong object.
- Cache invalidation lag relative to revocation contract.
- Conflicts, retries, and lock wait times at decision points.
- Discrepancies between quotas and decisions.

Signals guide investigation and do not by themselves prove every long chain or high grant count is malicious.

Aggregate metrics by appropriate dimensions. Avoid using every `grant_id` or `request_id` as an unbounded-cardinality label; use controlled logs to investigate a specific path.

## 17. Implementation checklist

- Are actor, root authority principal, and business subject distinguished?
- Is source authority permitted to be delegated for this action?
- Does the client pass only a reference rather than self-declaring the whole path?
- Are grant parents and security definitions immutable or pinned to fixed versions?
- Does a child's grantor match the parent's grantee?
- Are child permissions checked for narrowing across every dimension?
- Do `can_redelegate`, `remaining_hops`, and absolute depth have consistent semantics?
- Are missing parents, cycles, wrong tenants, and mismatched source authorities detected?
- At use time, does the system verify all ancestors and current source authority?
- Is effective authority computed along one complete path instead of unioning fragments?
- Is the action evaluated against server-side object, price, and real revision?
- Does separation of duties consider actor, source authority, and related principals?
- Are ancestor quotas shared, updated atomically, and not reset when issuing children?
- Do decision, quota, workflow, and idempotency share the same commit boundary?
- Does revocation racing with usage have a protected decision ordering?
- Do caches, tokens, and multiple services meet the revocation contract?
- Do retries and background jobs avoid writing or causing side effects a second time?
- Can audit logs reconstruct who did what via which authority path?

A secure delegation chain preserves authority provenance and limits across every link. The final grantee may exercise only the portion of authority remaining valid across the entire path, in the exact business context, and with traceable accountability.
