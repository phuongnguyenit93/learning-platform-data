# Delegation scope — Delegation scope in business logic security

## 1. Delegation must answer "allowed to do what, on what?"

In the **Delegation** chapter, delegation scope is the set of operations a principal is allowed to perform on behalf of another principal, on defined objects and under defined conditions.

For example, manager A allows employee B to approve refunds for store S1 during a shift, up to 2 million VND per request. This does not mean B may approve refunds for every store, edit order prices, change the payout destination, or further delegate to C.

A record stating "B can act on behalf of A" is too broad to serve as a security boundary. The system must preserve:

- The acting principal and the authority-providing principal remain distinct.
- The grantee uses only the portion of authority permitted to be transferred.
- Scope does not automatically expand when changing tenant, object, call channel, or number of grants.
- Expiration, revocation, and source-authority changes have defined effects.
- Delegation does not bypass approvals, the state machine, aggregate limits, or deduplication mechanisms.

This lesson focuses on how to model and enforce these conditions.

## 2. Distinguishing identity, source authority, and delegation grant

| Component | Meaning | Example |
|---|---|---|
| Delegator | Principal providing a transferable portion of authority | Manager A |
| Delegate | Principal designated to exercise that authority | Employee B |
| Actor | Authenticated identity of the actual call | B or an authorized service acting on behalf |
| Source authority | Basis permitting A to grant this authority | Refund approval authority in merchant M1 |
| Delegation grant | Specific decision with scope and lifecycle | B approves at S1, 2-million cap, during one shift |
| Business object | Resource actually being read or modified | Refund request and original transaction |

### 2.1. Permission to execute does not automatically include permission to delegate

A person may be allowed to approve refunds without being allowed to grant approval rights to others. Therefore, at grant creation time, check all of:

~~~text
Holds appropriate source authority
AND that portion of authority is permitted to be delegated
AND granted to an eligible recipient type
AND proposed scope does not exceed transferable scope
~~~

Do not implement "whoever can call the business endpoint can call the corresponding delegation endpoint".

### 2.2. The delegate does not necessarily already hold that business permission

B might not hold direct refund approval permission yet; the very purpose of delegation is to give B a bounded path of authority.

Therefore, do not compute permission by default as the intersection of all of A's direct business permissions and all of B's direct business permissions. That approach can prevent delegation from working at all.

Instead, verify that B satisfies the **eligibility conditions to receive and use** the authority: valid account, tenant relationship, HR status, authentication requirements, and organizational constraints. Business authority for the operation under evaluation comes from the valid grant and source authority.

If B holds other direct permissions, the system can evaluate that direct permission path separately. Do not combine part of a direct permission with part of a grant to create stronger authority without a policy permitting it.

### 2.3. Do not obscure who actually acted

Do not overwrite B's identity with A and merely log "A approved". The transaction must show which grant B acted under and on whose behalf.

RFC 8693 distinguishes delegation semantics from impersonation and describes the actor claim in the context of token exchange. Using this protocol still requires a business policy defining what authority is transferred. [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)

## 3. Dimensions of delegation scope

A safe scope is typically a multi-dimensional condition, not a single role string.

| Scope dimension | Examples to clarify |
|---|---|
| Action | Read request, approve, reject, execute, cancel, export data |
| Object type | Refund request, invoice, purchase order |
| Tenant and organizational unit | Merchant M1, store S1 |
| Object set | Specific IDs or selection predicates with defined semantics |
| Monetary value | Currency, per-command cap, value used for comparison |
| Cumulative limit | Total obligation across an envelope or cycle |
| Time | Start, exclusive end, budget cycle |
| State | Approve pending requests only, do not edit completed transactions |
| Data fields | Permitted to change beneficiary, destination account, or amount? |
| Channel and target service | Usable only at designated APIs/services |
| Delegate conditions | Active account, proper org relationship, appropriate authentication |
| Redelegation capability | Allowed to issue child grants, maximum depth? |
| Responsibility constraints | No self-approval, no forming two independent signatures from a prohibited shared source |

Read permissions also require scope. Allowing someone to view enough data to approve one request does not implicitly allow searching, downloading all customers, or exporting all tenant transactions.

### 3.1. Separate actions by business meaning

The following actions are not equivalent:

~~~text
REFUND_READ
REFUND_APPROVE
REFUND_EXECUTE
REFUND_CHANGE_DESTINATION
DELEGATION_CREATE
~~~

If B is granted `REFUND_APPROVE`, the server must not infer that B can change payout accounts or execute arbitrary refund commands.

If a business action requires reading data to perform it, policy may allow reading the necessary portion within the proper context. Do not use that dependency to grant unrestricted read access.

### 3.2. Do not let conditions lose their pairing

Suppose A grants:

~~~text
Rule 1: read at S1.
Rule 2: approve at S2.
~~~

If the system flattens this into:

~~~text
actions = {READ, APPROVE}
stores = {S1, S2}
~~~

and permits every combination, B gains unintended approval permission at S1.

Preserve the pairing via complete individual rules:

~~~json
{
  "rules": [
    {"action": "REFUND_READ", "storeIds": ["s1"]},
    {"action": "REFUND_APPROVE", "storeIds": ["s2"]}
  ]
}
~~~

The same principle applies to currency, monetary caps, object types, and tenants. Do not take the action from one grant, the scope from another grant, and the highest cap from a third grant.

## 4. Running example: approving refunds in a store

Suppose:

- A holds source authority to approve refunds in merchant M1, up to 20 million per request.
- Policy permits A to delegate part of this authority.
- B is eligible to receive delegation in M1.
- A grants B approval rights at store S1, up to 2 million per request.
- Validity window from `2026-11-22T01:00:00Z` to before `2026-11-22T09:00:00Z`.
- Delegation envelope has a 5-million budget in the finalized window, shared across grants sharing that envelope.
- No redelegation, destination changes, or self-approval allowed.

A server-side record may carry the meaning:

~~~json
{
  "delegationId": "delegation-example",
  "version": 1,
  "sourceAuthorityId": "authority-a-example",
  "envelopeId": "envelope-example",
  "delegatorPrincipalId": "person-a",
  "delegatePrincipalId": "person-b",
  "tenantId": "merchant-m1",
  "rules": [
    {
      "action": "REFUND_APPROVE",
      "storeIds": ["store-s1"],
      "currency": "VND",
      "maxAmount": "2000000",
      "allowedRefundState": "PENDING_APPROVAL"
    }
  ],
  "validFrom": "2026-11-22T01:00:00Z",
  "validUntil": "2026-11-22T09:00:00Z",
  "allowSubdelegation": false,
  "status": "ACTIVE"
}
~~~

Values are hypothetical for illustration. `envelopeId` points to a limit ledger with its own time bounds and budget; changing tokens or issuing additional grants does not create new budget.

| B's operation | Scope evaluation result |
|---|---|
| Approve 1.5 million at S1, within window and valid data | May be suitable; still requires checking source authority, budget, and invariants |
| Approve 3 million at S1 | Exceeds per-request cap |
| Approve 1 million at S2 | Outside store scope |
| Approve request belonging to another merchant | Wrong tenant |
| Change destination account before approving | Action not granted |
| Grant similar authority to C | Redelegation not permitted |
| Approve at exact 09:00Z mark | Outside validity window |
| Approve request created by B | Violates separation of duties |
| Use two grants under the same envelope to claim budget twice | Not permitted |

A grant being smaller than source authority on the monetary cap does not prove the entire scope is valid. Every scope dimension must still be checked.

## 5. Computing effective scope along a complete authority path

### 5.1. Checks at issuance and at use

At grant issuance:

~~~text
Granted scope
    lies within transferable portion of source authority
    AND complies with delegation issuance policy
    AND grantee is eligible
~~~

At use time, under this lesson's active-source-authority-dependent delegation model:

~~~text
Request is valid under delegation when:
    actor matches designated delegate
    AND grant is valid
    AND valid source authority path exists
    AND request satisfies all conditions of that path
    AND grantee remains eligible
    AND no business or responsibility constraint is violated
~~~

Effective usable scope never exceeds what was originally granted, even if A's authority is later increased. Raising A's cap from 20 million to 50 million does not turn B's 2-million grant into 50 million.

If A's source authority is narrowed, what B can use must also be blocked or narrowed under this policy. This is the **source-authority-dependent delegation** choice. If a system permits an independent grant type that survives changes to source authority, that type must be designed and approved separately.

OWASP emphasizes per-request authorization checks on the exact resource. An active grant does not replace checking the current target object. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

### 5.2. Multiple grants are multiple paths evaluated separately

One representation:

~~~text
Allow if there exists at least one authority path
    that completely covers the request
    and all global constraints are satisfied.
~~~

Do not stitch together insufficient fragments from multiple paths into a new path.

Example:

~~~text
Grant G1: S1, max 2 million.
Grant G2: S2, max 8 million.

Do not infer: S1, max 8 million.
~~~

If the business supports an aggregation or grant-combination mechanism, the combination rule, limit ledger, and evidence must be defined explicitly. Do not treat holding multiple grants as a default license to sum authority.

### 5.3. Global constraints still apply

Even when a matching grant exists, preserve:

- Total already-refunded and held amounts do not exceed the refund-eligible amount.
- Envelope budget is not exceeded by multiple users using it concurrently.
- No self-approval or bypassing required independent approver count.
- No acting in the wrong state or skipping mandatory approval steps.
- No duplicate side effects on retry.

Scope bounds the delegated portion of authority. It creates no exemptions from system-wide rules.

## 6. Objects in scope: snapshot or dynamic condition?

### 6.1. Two ways to select resources

**Fixed list at issuance:** the grant covers only specific request IDs. New resources are not automatically added.

**Dynamic condition:** the grant applies to requests currently belonging to store S1 and meeting other criteria. New resources may be covered if that is the granted semantics.

Do not choose one approach and describe it as the other. "All existing requests" differs from "all current and future requests at S1".

### 6.2. Changes to object relationships must be re-checked

If a request is moved from S1 to S2, a grant scoped only to S1 does not automatically remain valid for new operations.

Read tenant, store, state, and original transaction relationships from server-side data. Do not trust a `storeId` in the request body to conclude an object is in scope.

If users are permitted to edit attributes used in scope conditions, prevent them from temporarily moving an object into scope to approve it and then moving it back out. Unit transfers may need controls, snapshots locked, and re-approval triggered when material relationships change.

Display names or string prefixes are not reliable ownership relationships. Identical IDs across two tenants must not cause data to be looked up in the wrong scope.

### 6.3. Missing fields do not mean unrestricted

Specify clearly:

- Does an empty list mean no permission or an invalid request?
- Is an omitted monetary cap an error or a special privilege type?
- Are wildcard symbols supported?
- Is an omitted end time allowed to be issued?

In the example, missing or uninterpretable required scope is rejected. Never fall back to broad defaults like "all tenants", "all actions", or "never expires" merely to avoid null errors.

## 7. Java example: checking local scope conditions

The following Java 17+ snippet illustrates checking the dimensions of a direct grant in the example. Data is loaded and verified on the server, not bound raw from a request.

Monetary amounts in the example are integer VND per contract. Real-world limit aggregation also requires overflow checks and atomic updates.

~~~java
import java.time.Instant;
import java.util.Set;

final class DelegatedRefundScope {
    enum Action { REFUND_APPROVE }
    enum RefundState { PENDING_APPROVAL, APPROVED, COMPLETED }

    record Actor(String principalId, String tenantId) {}

    record GrantView(
            String delegatorId,
            String delegateId,
            String tenantId,
            Set<Action> actions,
            Set<String> storeIds,
            long maxAmountVnd,
            Instant validFrom,
            Instant validUntil,
            boolean active) {

        GrantView {
            actions = Set.copyOf(actions);
            storeIds = Set.copyOf(storeIds);
            if (maxAmountVnd <= 0
                    || !validFrom.isBefore(validUntil)) {
                throw new IllegalArgumentException("Invalid delegation scope");
            }
        }
    }

    record RefundView(
            String tenantId,
            String storeId,
            String makerPrincipalId,
            String currency,
            long amountVnd,
            RefundState state) {}

    static boolean matchesLocalScope(
            Actor actor,
            GrantView grant,
            RefundView refund,
            Instant decisionAt) {

        return grant.active()
                && actor.principalId().equals(grant.delegateId())
                && actor.tenantId().equals(grant.tenantId())
                && refund.tenantId().equals(grant.tenantId())
                && grant.actions().contains(Action.REFUND_APPROVE)
                && grant.storeIds().contains(refund.storeId())
                && "VND".equals(refund.currency())
                && refund.amountVnd() > 0
                && refund.amountVnd() <= grant.maxAmountVnd()
                && !decisionAt.isBefore(grant.validFrom())
                && decisionAt.isBefore(grant.validUntil())
                && refund.state() == RefundState.PENDING_APPROVAL
                && !actor.principalId().equals(refund.makerPrincipalId())
                && !grant.delegatorId().equals(refund.makerPrincipalId());
    }
}
~~~

The example adopts the rule disallowing both the grantee and the source-authority provider from approving requests they created themselves. As a result, A cannot create a request and then have B use A's delegated authority to bypass the no-self-approval condition.

Checks **not yet included** in this function:

- Current source authority and whether A is permitted to delegate.
- Account state, eligibility to hold authority, and representation relationship.
- Total envelope budget, and parent grant chain if any.
- Relationship to original payment transaction and valid refund destination.
- Content revision, independent approval count, and deduplication mechanism.
- Locking, transaction boundaries, and freshness of authority data.

The name `matchesLocalScope` reflects that limitation. Returning true is not the final refund execution decision.

Identifier fields must be normalized and checked for non-missing values in the internal data creation layer. Do not construct a valid grant merely by letting the client pass `active=true`.

## 8. Redelegation must not expand scope

### 8.1. Child authority must be bounded by the parent path

If the system supports A -> B -> C, verify that B is permitted to redelegate. Permission to use a grant does not imply permission to create child grants.

Typical conditions:

~~~text
child actions are within actions parent allows to be redelegated
child object scope lies within parent scope
child monetary cap does not exceed applicable parent cap
child time window does not exceed parent validity window
child target services and usage conditions are no broader than parent's
parent grant and source authority remain valid
depth limits and cycle prevention are satisfied
~~~

For the same monetary unit and meaning, an effective cap can be bounded by the minimum cap along the path. That alone is not enough for other scope dimensions: resource sets and conditions must be delegated with exact semantics.

### 8.2. Do not multiply budget via child grants

Suppose the root envelope has 5 million. B issues two child grants, each stating "5 million". If each child grant has its own counter unrelated to the root, total usage could reach 10 million.

A design must maintain a shared budget or allocate portions with a controlled ledger:

- If shared, each reservation must check both the child limit and the root limit.
- If partitioned, the sum of allocated portions must not exceed what the parent can allocate.
- Cancelling and creating another grant must not reset already-spent amounts.
- Swapping tokens or changing IDs does not create a new envelope.

Do not use a per-command `maxAmount` field in place of total budget. Someone can send multiple commands below the cap and still exceed the allowed total.

### 8.3. Parent revocation and cycle prevention

In this lesson's source-authority-dependent model, a child grant must not be used for new decisions if the parent expires, is revoked, or no longer has a valid authority path.

Store source, parent, and root relationships sufficiently for enforcement and auditing. Block cycles such as A -> B -> A if policy does not support them, and cap depth to avoid unbounded verification paths.

Do not store only the last principal's name and discard source-authority history.

## 9. Tokens, services, and the risk of using broad privilege for callers

### 9.1. A token scope does not fully describe business rules

The string `refund:approve` does not itself express store, currency, per-command cap, total budget, or who is being represented.

You can use a token pointing to a server-side grant, or a mechanism carrying verified detailed conditions. Either way, the resource server must still enforce the specific action rules.

RFC 9396 defines `authorization_details` to carry richer authorization request data in OAuth. The specific fields and semantics of a given authorization type still need to be implemented and agreed upon across the system. [RFC 9396](https://www.rfc-editor.org/rfc/rfc9396.html)

Do not treat using JSON with many fields as proof that those conditions are actually enforced.

### 9.2. Bind to the right service and actor

If a token is intended only for the refund service, do not accept it at the payout service merely because they share an issuer. Verify issuer, audience/target service, and token type per the authentication contract.

If a grant is bound to B, the call must prove the actor matches B or an authorized representation path. A bearer token does not by itself prevent copying and reuse by someone else; the token model and protections must match user-binding requirements.

Do not treat `delegationId` as a sole secret password. Knowing an ID does not prove the caller is the designated grantee.

### 9.3. Avoiding confused deputy

A service with a broad technical account receives a request from B. If the service only checks "B is allowed to call me" and then uses admin privilege to refund any order, it strips away the caller's scope.

When passing through intermediate services, propagate verified context or a finalized business command containing:

- Actual actor and source authority.
- Grant, version, and delegation path.
- Authorized object, action, and content.
- Target service, expiration, or commitment boundary to enforce.

Do not trust public headers such as `X-Act-As` as authoritative sources. Receivers should also not trust an actor string stuffed into a message without source authentication and content control.

## 10. Transactions, budgets, and revocation boundaries

### 10.1. Reference processing flow

~~~text
BEGIN
  1. Identify actor from authenticated context.
  2. Read grant, source path, and object in the right tenant.
  3. Coordinate data that must remain consistent.
  4. Verify version, state, time, and scope.
  5. Verify actor eligibility and separation-of-duties conflicts.
  6. Check idempotency for the same intent.
  7. For a new intent:
       - verify business invariants;
       - check and reserve required envelope budget;
       - record approval evidence bound to exact content;
       - update state if policy thresholds are met.
  8. Save result and audit record.
COMMIT
~~~

This is a conceptual flow, not a lock ordering guaranteed for every database. Reading data before locking is insufficient if that data can change; re-read or verify versions within the decision boundary.

In PostgreSQL, row locks can coordinate concurrent updates on related data. Select the right representative records and access protocol for the invariant being protected. [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)

### 10.2. Budgets with held amounts

For the 5-million envelope in the example:

~~~text
spent amount + held amount + new obligation <= 5,000,000 VND
~~~

Two concurrent requests must not both read the remaining balance and both exceed the limit. Checking and incrementing the hold must be coordinated or updated conditionally.

Policy must define when funds are counted: in the example, the obligation is held when approval is accepted against the envelope; when the refund succeeds, it moves from held to spent. Never count the same obligation twice.

If a request requires multiple signatures, define how responsibility and limits are attributed. Do not hold the full amount once per signature as if they were separate ledgers, nor omit the hold altogether because "it's only approved, money hasn't moved yet".

When a request is cancelled or fails, release holds only upon a confirmed terminal state. A payment-side timeout may represent an unknown outcome; do not assume nothing was spent.

### 10.3. Revocation must have explicit guarantees

Locking a refund record does not lock source authority in a separate IAM service. `@Transactional` does not automatically span multiple datastores or caches either.

The system must define:

- At what point does revocation take effect?
- For how long at most may a node use stale cached data?
- How does revoking a parent grant affect child grants?
- How are commands already accepted but not yet dispatched externally handled?
- If source authority cannot be verified, does the action wait or get rejected?

An unexpired token does not prove a grant has not been revoked. If revocation must take effect before a new decision commits, a corresponding state check, authority version, or coordination mechanism is required.

Do not describe revocation as "immediate everywhere" when in practice it merely waits for tokens to expire.

## 11. Scope must be preserved through the execution gateway

### 11.1. Approval evidence is not an unlimited flag

In the example, B's evidence must be bound to:

~~~text
actor B and delegator A
grant ID, version, and source authority
refund request ID and content revision
amount, currency, original transaction, and valid destination
scope and policy applied
envelope and recorded obligation portion
decision timestamp
~~~

If the amount or refund destination changes, old evidence must not automatically apply to the new version. If grant scope is narrowed, the execution gateway must apply the chosen validity policy.

In this lesson, we choose to verify that the delegation path remains valid at the execution-command creation gateway. If B approves before 09:00Z but command creation occurs after 09:00Z, do not assume the grant still permits it: another valid authority or follow-up workflow is needed.

Another business may choose to preserve validity for commands committed before expiration. That must be explicitly defined; never leave it to workers to choose whichever is convenient.

### 11.2. Separating approvers is not just based on accounts

Suppose policy requires two independent approval sources. A grants both B and C approval authority, and then B and C both sign.

If policy treats two delegates from the same authority source as one responsibility position, those two signatures do not provide two independent sources. Keep grant provenance and define how positions are counted, rather than simply counting two account IDs.

There is no single independence rule for all organizations. What is mandatory is that policy explicitly chooses the role of actor, delegator, and source authority in the calculation.

### 11.3. Commands and events must not drop conditions

After the final check, an immutable execution command and outbox event can be written in the same transaction. The worker dispatches the exact finalized content.

Do not let a worker receive just an ID and use system privilege to read newly modified content, bypassing the original scope and evidence. If the worker must re-evaluate, it needs sufficient data sources and policy to do so properly.

An outbox does not guarantee side effects happen only once. Stable business identifiers, duplicate handling, and external result reconciliation are still required.

## 12. Grant lifecycle and scope changes

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Active: check source and approve issuance
    Proposed --> Rejected: issuance not permitted
    Active --> Expired: validUntil reached
    Active --> Revoked: revoke
    Active --> Suspended: suspend
    Suspended --> Active: permit restoration
    Suspended --> Revoked: revoke
    Suspended --> Expired: time elapsed
~~~

Restoration must not automatically extend expiration or increase caps.

When modifying scope:

- Expanding objects, actions, money, or time must be treated as an authority-granting change.
- Narrowing requires defining impact on tokens, caches, and pending evidence.
- Store versions and history rather than overwriting and losing the trail.
- Tokens pointing to older versions must have defined policy handling.
- Do not create a new envelope merely to discard already-used budget.

Information that changes without increasing authority still has audit significance. Do not judge safety solely by whether a numeric cap decreased.

With idempotency, retrying the same intent must not grant additional delegations or approve again. Returning an old result after grant expiration still requires appropriate read permission; returning an existing result is not the same as executing the action again.

## 13. Testing business logic attack scenarios

The following table lists test scenarios for an implementation, not results executed against a specific system.

| Scenario | Property to preserve |
|---|---|
| Principal with usage rights but no delegation rights creates a grant | Delegation cannot be issued |
| Proposed scope exceeds source authority in one dimension | Not accepted merely because other dimensions are smaller |
| B approves S2 using a grant only for S1 | Object scope cannot be bypassed |
| Modifying tenant or store in request body | Server data determines true relationship |
| Grant allows reading S1 and approving S2 | Does not produce S1 approval rights via set flattening |
| G1 gives S1 low cap, G2 gives S2 high cap | Not combined into S1 with high cap |
| B lacks direct approval rights but holds valid grant | Allowed via delegation path if all other conditions hold |
| B uses another valid direct permission | Evaluated on that separate path, not wrongly merged with grant |
| Exact `validFrom` and `validUntil` boundaries | Start inclusive, end exclusive |
| A's authority increases after grant issuance | B's scope does not automatically expand |
| A's source authority is narrowed or lost | Chosen dependency model is applied |
| Creating child grant when disallowed | Rejected |
| Child grant broader than parent or parent inactive | Cannot be used for new decisions |
| Creating a cycle or exceeding depth | No infinite check paths or privilege expansion |
| Creating multiple grants/tokens under same envelope | Budget is not multiplied |
| Two concurrent requests exceed remaining balance | Accepted only within aggregate limit |
| Creator asks delegate to use creator's own authority to sign | Does not bypass defined separation rule |
| Two delegates from same source sign two independent slots | Configured source-responsibility rule is enforced |
| Changing beneficiary or amount after approval | Old evidence does not apply to new version |
| Service uses admin account on caller's behalf | Does not drop scope and source authority |
| Validly signed token for wrong target service or wrong actor | Cannot be used outside authentication contract |
| Knowing another person's delegation ID | Insufficient to use the grant |
| Revocation, stale cache, or failing authority source | Behavior matches published guarantee level |
| Retries, duplicate events, or timeouts | No extra grants, evidence, or side effects |

Tests should inspect the decision, committed records, budget ledger, and business outcomes. A request returning an error does not by itself prove no prior side effects occurred.

Valid cases are equally important: a design requiring B to already hold all direct permissions can wrongly reject every genuine delegation.

## 14. Audit and core invariants

Audit logs must show who granted, who used, on whose behalf, via which authority path, and on what content. Record modifications, suspensions, expirations, revocations, and usage outcomes.

Audit read access must align with tenant and responsibility. Do not log full tokens, secrets, or unnecessary sensitive account data in general logs.

Key invariants:

- Every action has at least one complete, currently valid authority path.
- Delegated scope does not exceed what is permitted to be transferred.
- Actor identity and source authority are never swapped.
- Rule sets preserve exact pairing among actions, objects, and conditions.
- Multiple grants or tiers do not automatically expand scope or budget.
- Delegation does not bypass separation of duties, the state machine, or monetary invariants.
- Evidence and execution commands bind to the exact content version.
- Retries and lifecycle changes do not duplicate side effects or reset entitlements.

Delegation scope is a concrete business boundary. A sound design lets delegates perform the exact work entrusted to them while preserving all limits that the grantor and the entire system must obey.
