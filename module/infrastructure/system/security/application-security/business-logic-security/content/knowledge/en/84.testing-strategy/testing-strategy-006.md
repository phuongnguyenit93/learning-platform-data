# Abuse scenario tests

## 1. Objectives and scope

An API can accept well-formed data, pass token authentication, and still execute an unauthorized business action. For example, a creator self-approves a request, places an order before approval, submits a unit price lower than the valid price, or sends two concurrent requests to spend the same quota twice.

An **abuse scenario test** tests a scenario where a caller attempts to achieve an outcome contrary to policy by exploiting data, permissions, operation order, timing, or request repetition. The objective is to verify that the system enforces business conditions even when the caller bypasses the expected UI.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, focusing on business invariants, state machines, object-level authorization, transactions, and idempotency. Scenarios are executed in a controlled test environment using data and external services prepared for testing.

After this lesson, you will be able to:

- Translate a business rule into an executable abuse scenario.
- Prepare the right actors, target objects, states, and history for each scenario.
- Verify responses, committed data, and side effects together.
- Design tests for duplicate requests, concurrent contention, and indeterminate outcomes.
- Choose test layers and priorities aligned with risk.

## 2. Distinguish input validation errors from business abuse

Checking `quantity = -1` is necessary, yet insufficient to prove a purchasing workflow is secure. Many abuse scenarios use values that are completely valid when each field is evaluated in isolation.

| Test type | Example | Core question |
|---|---|---|
| Input validation test | Negative quantity, malformed date | Does the data satisfy field-level constraints? |
| Happy-path test | Authorized approver approves pending request | Does the feature perform the permitted task properly? |
| Object-level authorization test | User with approver role uses an out-of-scope request ID | Is this principal allowed to act on this specific object? |
| Out-of-order test | Calling place-order while request is still draft | Can a mandatory step be bypassed? |
| Replay and concurrency test | Sending two requests to consume the same quota | Does it create extra effects violating an invariant? |
| History manipulation test | Editing amount after approval | Is a stale decision wrongly applied to new content? |

A request returning an error code can still leak data or trigger side effects before failing. A request returning success can also be safe if the contract specifies ignoring client-supplied fields the caller is not allowed to set. Therefore, conclusions must be based on policy, business outcomes, and persisted data rather than HTTP status codes alone.

## 3. Start from invariants and attacker goals

### 3.1. Write concrete invariants

An invariant is a condition that must hold true for recorded business state. "Payments must be secure" is too broad to derive tests. The following statements are far more testable:

1. A creator must not approve a request they created themselves.
2. Only a request in an eligible state, with its current revision validly approved, may be converted into an order.
3. A user in organization A must not read or modify requests belonging to organization B unless explicit cross-organization access is granted.
4. Order total is computed from server-verified price, quantity, and promotion data per policy.
5. Total amount reserved or consumed from a quota must not exceed the remaining available allowance.
6. One logical payment operation produces at most one corresponding financial effect within the processing contract.
7. Changing a material field must invalidate prior approvals when policy requires re-approval.

For each invariant, define its scope clearly. For instance, "each order charges money only once" may be false for systems supporting installment payments. The accurate invariant might be "each payment installment of an order has at most one successful charge," while the sum across installments does not exceed the payable total. Tests must adhere to the system's actual policy.

### 3.2. Invert rules into abuse goals

| Invariant | Abuse goal | How to mutate request or history |
|---|---|---|
| No self-approval | Self-grant approval on own request | Call approval API directly using the creator's account |
| Approval tied to exact revision | Use approval for cheap items to buy expensive ones | Approve old revision, then change quantity or items |
| Server-verified pricing | Pay less than the valid amount | Modify price, total, promotion code, or quote reference |
| Object-level authorization | Read or alter out-of-scope requests | Swap request ID, organization ID, or child object ID |
| Quota within cap | Spend a quota twice | Send individually valid requests concurrently |
| Single effect per logical operation | Create duplicate charge, refund, or order | Replay, swap idempotency key, send duplicate events |

From there, select high-risk variants. There is no need to generate thousands of random payloads before identifying the policy-violating behavior to detect.

## 4. Structure of a reproducible scenario

A good scenario needs enough information for someone else to rerun it and understand why the outcome passed or failed.

```yaml
scenarioId: creator-cannot-approve-own-purchase
invariant: Creators must not self-approve their own requests
attackerGoal: Get a request approved without an independent approver
actor: Request creator, with no granted exception
resource: Request in the same organization, created by actor
initialState: SUBMITTED, revision 7, no valid approval
action: Call the approval endpoint directly, bypassing the UI
expectedDecision: Reject the self-approval action
protectedState:
  - Request remains in SUBMITTED
  - No valid approval exists for revision 7
  - No request-approved event emitted
allowedSideEffects:
  - Rejection audit trail entry per audit policy
```

This is a lesson documentation template, not a requirement to create extra configuration files. When building a real test suite, the same details can be expressed in code, test fixtures, or documentation depending on project conventions.

Required components:

- **Preconditions:** data, state, revision, permissions, and history prior to the action.
- **Abusive action:** specific direct request or sequence of requests.
- **Decision outcome:** rejected, conflict returned, prior result replayed, or handled per contract.
- **Protected state:** which data must not change in violation of policy.
- **Side effects:** events, ledgers, reservations, notifications, or external service impact.
- **Observation point:** after commit, after async processing, or after bounded reconciliation.

"No changes at all" is often an overly broad expectation. Anti-abuse counters, rejection records, or audit entries may legitimately update. Specify prohibited business changes separately from permitted observable changes.

## 5. Prepare actors and control cases

Suppose a procurement system has the following test accounts:

| Actor | Scope and permissions | Testing purpose |
|---|---|---|
| An | Creator in organization A | Create requests, attempt self-approval, or edit unauthorized fields |
| Binh | Assigned approver in organization A | Prove the valid approval path works |
| Chi | Same organization A, not assigned | Detect overly broad organization-level checks |
| Duy | Member of organization B | Test isolation across organizations |
| Integration account | Holds only granted integration permissions | Test action boundaries for service accounts |

Actor names are purely for readability; during execution, generate unique identifiers per run to avoid shared-data collisions.

Every critical negative test should have a valid control case. For example:

- Binh approves the properly assigned request: succeeds.
- Chi approves the same request: rejected.
- Duy uses that request's ID: cannot read or modify out of scope.
- An creates a request and attempts to self-approve: rejected under separation-of-duties rules.

Controls expose situations where a test passes due to broken setup data, a perpetually failing endpoint, or a system that rejects everything. A test suite containing only forbidden paths can miss that the valid functionality itself is broken.

Create states via legitimate flows whenever feasible. For hard-to-reach preconditions, such as specific history or stale revisions, controlled fixtures may be appropriate. However, separate setup errors from bugs in the feature under test, and do not treat an impossible fixture-fabricated state as one a user can necessarily reach.

## 6. Authorization and object-scope scenarios

### 6.1. Swapping object identifiers

Do not test ID substitution only in URL paths. IDs can appear in request bodies, query strings, nested objects, file upload paths, or operation lookup APIs.

For example, the caller can edit request `P-A` but not `P-B`. Variants to consider:

- Path specifies `P-A`, body declares `purchaseId=P-B`.
- Parent request is `P-A` while `lineItemId` belongs to `P-B`.
- Body supplies `tenantId=B` while authentication context belongs to organization A.
- Update API blocks `P-B`, yet clone, export, or restore-draft endpoints accept `P-B`.

Expectations must ensure out-of-scope objects are not modified, child objects are not attached to the wrong owner, and unauthorized data is not returned. If the server ignores client-supplied tenant fields and uses authenticated scope, verify the ignored field has no effect on the outcome.

### 6.2. Permission changes between steps

A scenario involving history:

1. Binh opens a request while holding approval permission.
2. Permission is revoked or the request is reassigned to an out-of-scope unit.
3. Binh submits the approval request from the still-open page.
4. Server evaluates against the authorization policy effective at processing time.

Revocation policies may depend on session management, tokens, and caching. Tests should explicitly state allowable revocation latency and assert against that SLA, rather than assuming every permission change takes effect instantaneously in every architecture.

### 6.3. Reading prior results and error data

Replaying an idempotency key or querying an operation ID is also data access. Test using another principal's operation ID, and check current permissions if the system allows revoking result-read access.

If policy requires hiding resource existence, inspect public response payloads, business error codes, and related query routes. Do not inspect only the UI message while the response body leaks organization names or internal states. Timing side-channel checks require dedicated statistical methodology if in scope of the threat model; a single timing comparison is usually inconclusive.

## 7. State machine and approval scenarios

### 7.1. Test both allowed and prohibited transitions

Example of a simple business contract:

| Current state | Action | Additional conditions | Expectation |
|---|---|---|---|
| DRAFT | Submit | Authorized creator, valid data | Transitions to SUBMITTED |
| DRAFT | Place order | No approval yet | Rejected |
| SUBMITTED | Approve | Independent, in-scope approver | Transitions to APPROVED for current revision |
| SUBMITTED | Self-approve | Caller is the creator | Rejected |
| APPROVED | Place order | Approval and conditions still valid | Creates order per rules |
| CANCELLED | Place order | No reopen path per policy | Rejected |

This is an illustrative table, not a universal rule for all systems. Each project needs a state transition table and conditions tailored to its domain.

### 7.2. Verify approval binds to content

Typical abuse chain:

```text
Create request revision 7 with small quantity
  -> Submit and obtain approval for revision 7
  -> Edit quantity or recipient to create revision 8
  -> Submit place-order request referencing revision 7 approval
```

Expectation: if the modified field is material per policy, revision 8 is not eligible to place an order. Check state, approved revision, and actual created orders; do not check only an `approved=true` flag.

Variants include replaying an old approval request, sending `status=APPROVED` from the client, injecting another request's approval ID, or using secondary edit endpoints to avoid bumping the revision. The rule must hold across all endpoints capable of modifying relevant content.

### 7.3. Pseudocode test example

```text
given:
  An's request in organization A
  revision 7 validly approved by Binh
  quantity is a field requiring re-approval when changed

when:
  An edits quantity via an allowed feature, creating revision 8
  An calls place-order directly referencing revision 7 approval

then:
  place-order operation is rejected for revision 8
  no new order exists for this attempt
  no reservation or payment charge created by the forbidden order
  revision 8 requires new approval per policy
  audit log reflects the event if required by policy
```

Control case: once revision 8 is validly approved by an authorized approver, placing the order succeeds under remaining conditions. Thus the test proves the system specifically blocks stale approvals rather than accidentally blocking all orders.

## 8. Pricing, promotion, and quota scenarios

### 8.1. Prepare independent expectations

Suppose test data defines unit price as `100000 VND`, quantity as `2`, valid discount as `10000 VND`, and this example has no other taxes or fees. Total payable is:

```text
2 × 100000 - 10000 = 190000 VND
```

Try sending `unitPrice=1`, `discount=199999`, or `total=1`. Depending on the contract, the server may reject disallowed fields or ignore them and calculate the amount itself. Either way, persisted records and payment requests must reflect the valid amount; no order may be created with an arbitrary caller-dictated total.

Expectations should be derived from fixtures and documented rules. If a test calls the production pricing function to compute expected values, a bug in that function can cause both actual and expected values to fail identically.

### 8.2. Test meaningful combinations

- Promotions belonging to another user or organization.
- Expired codes or codes inapplicable to the purchased items.
- Stacking multiple promotions prohibited from combining.
- Splitting one order into multiple orders to bypass per-user or per-period limits.
- Using a stale quote after changing quantity, currency, or recipient.
- Using zero totals or values right near approval thresholds.
- Testing rounding boundaries and currency units when multiple currencies are supported.

Do not assume every order split is abusive. If policy only limits per-order rather than per-user or per-period, tests should not invent unstated rules. When policy gaps are found, log them for clarification before turning them into expected outcomes.

### 8.3. Verify aggregates across multiple operations

A single `60000 VND` refund can be valid, yet refunding twice on a `100000 VND` capture may violate policy. Check balances or ledgers after the entire sequence, not just single-request limits.

For money, clarify storage units, rounding rules, and application timing. Use exact expected values suited to the system's monetary model, avoiding approximate comparisons that hide financially significant discrepancies.

## 9. Duplicate requests and idempotency scenarios

Idempotency testing must distinguish **request count**, **service call count**, and **business effect count**. These three numbers do not necessarily match.

| Scenario | Expectation to verify |
|---|---|
| Same key, same content, sequential | Replay outcome per contract; no additional business effect |
| Same key, same content, concurrent | Operation registration handles contention; no duplicate processing |
| Same key with altered amount or recipient | Recorded operation content unchanged; conflict handled per contract |
| Different key for same object and capped effect | Object-level invariants still block duplicate effect |
| Lost response after commit | Lookup or replay identifies prior operation |
| Using another principal's key or operation ID | No scope bypass or unauthorized result disclosure |
| Replay after key retention window | Handled per contract and business constraints; never assume prior effect vanished |

For instance, two order-placement requests using different keys may still need to create at most one order per request if policy dictates. Testing only "same key creates one order" misses callers swapping keys to bypass per-request limits.

If the system caches final rejection outcomes too, test replay behavior per contract. A stale key does not necessarily mean "re-evaluate the request against new permissions and prices." A new operation after editing data must be clearly distinguished from polling the result of a previous operation.

For external payments, the test double should record operation identifiers and accepted effects. Multiple technical calls may be allowed while only one logical charge exists. Only assert "service called strictly once" if that is truly a design requirement; an architecture with safe retries may legitimately call multiple times with the same safe identifier.

For duplicate webhooks or messages, replay identical events and meaningful variants per source contract. Verify orders, ledgers, and business notifications are not double-counted. Do not consider saving `eventId` sufficient if saving it and updating business state can diverge on process failure.

## 10. Concurrency and transaction scenarios

### 10.1. A quota-exceeding example

Remaining quota is `1000000 VND`. Two independent requests each attempt to reserve `700000 VND`. Each request is valid in isolation, but both cannot be accepted under this invariant.

```text
given:
  a quota with 1000000 VND available
  two distinct requests, each needing 700000 VND
  both principals are authorized, with no other denial reasons

when:
  start processing both requests near-simultaneously
  wait for both to receive final contract outcomes

then:
  only one request succeeds in reserving funds
  total reserved is 700000 VND
  remaining available is 300000 VND
  the other request encounters conflict handling or proper rejection
  no negative balance or two committed reservation effects exist
```

To increase contention reproducibility, use a start-barrier synchronization mechanism in the test suite or test-environment control points. Do not rely on arbitrary sleeps hoping two requests collide.

Synchronization points must be placed carefully. If one request already holds a lock while waiting for another request to cross the same lock to signal readiness, the test suite itself can create a deadlock. The goal is to test meaningful execution schedules without altering system synchronization in ways that hide bugs.

### 10.2. Action pairs worth testing

- Approving and cancelling the same request.
- Editing content and placing an order against an old approval.
- Two requests redeeming the same single-use promotion code.
- Two concurrent refunds against the same remaining refundable balance.
- Revoking permissions while executing a sensitive action, per the defined permission-effect model.

The expectation is that committed outcomes must satisfy invariants and the system's arbitration rules. Do not force a specific request to always win unless policy mandates that ordering.

### 10.3. Fault injection at critical boundaries

Inject controlled failures at points such as:

1. After checking preconditions but before writing state.
2. After writing partial changes within a transaction but before commit.
3. After commit but before responding to the client.
4. After writing to outbox but before the event publisher completes.
5. After an external service creates an effect but before the system receives the response.

For intra-transaction changes, errors before commit must not leave half-baked business state. For external effects, a database rollback does not automatically undo external transactions; tests must verify indeterminate states, reconciliation, or compensating workflows per design.

A fault-injection test that only asserts an exception was thrown does not prove consistency. Re-read committed data and inspect related side effects using an appropriate observation context.

## 11. Oracle design: what proves the system blocked properly?

An oracle is the basis for judging whether a test passed or failed. For business logic abuse, use multiple corroborating layers of evidence.

| Observation layer | Verification example | Bugs detectable |
|---|---|---|
| API response | Rejection or conflict matches contract, no data leaks | Wrong error mapping, information disclosure |
| Object state | Correct revision, state, and owner | Unauthorized state change despite returning error |
| Business ledger or data constraints | Total reserved, order count, valid approval count | Double counting, quota overrun, non-atomic writes |
| Events and integrations | No unauthorized effects, no double counting on retry | Side effects occurred before rejection |
| Audit | Required trail present, no secrets logged | Missing forensic trail or data leak in logs |

### 11.1. Read truly committed state

A test running inside an outer wrapping transaction may observe uncommitted changes or mask concurrency behavior. For integration tests, understand the transaction boundaries of both the application and test framework. When appropriate, re-read via a fresh connection or context to verify committed data.

Do not rely on in-memory objects as the sole proof of persisted data. Objects may remain unwritten or rolled back while in-memory fields appear mutated.

### 11.2. Observe asynchronous systems

Do not conclude "no effect" immediately when the API returns if a worker can still process asynchronously afterward. Establish a deterministic observation point, such as confirming the task finished and related messages were processed in the test environment.

Wait on a condition with a maximum deadline; if the deadline expires while the operation remains pending, the test must fail with current state evidence. Do not treat an indeterminate outcome as a pass merely because no bad record appeared during a short interval.

For systems allowing duplicate message delivery, multiple technical deliveries may occur. The oracle should assert business effects and logically unique identifiers rather than assuming every physical message appears strictly once.

### 11.3. Avoid self-confirming expectations

Do not construct the oracle using the exact decision branch under test. For instance, an authorization test should not call `canApprove` itself to decide whether the caller should be allowed to approve. Derive expectations from an independent policy table and clear fixtures.

Conservation laws provide stronger oracles: total captured minus total refunded equals corresponding balance; total reserved never exceeds quota; every valid approval maps to the exact request and revision. Adjust equations to account for real policies regarding fees, currencies, and transaction types.

## 12. Model-based, property-based, and metamorphic testing

### 12.1. Generate action sequences from a small model

For state machines, a small reference model can track minimal state, revision, and permissions. A generator produces sequences mixing valid actions and precondition-violating actions, such as:

```text
create -> submit -> self-approve -> valid-approve -> edit -> place-order
```

After each step, compare system results with the model's decision and assert invariants. Do not compare only at the end, as an invalid intermediate state transition can be masked by a subsequent operation.

The model must be simple and independently reviewed. Copying production code wholesale into the model risks copying bugs as well. When a failing sequence is discovered, save the seed and shrink the sequence into a readable regression case.

### 12.2. Useful properties

- Replaying the same operation per contract does not increase the corresponding business effect count.
- A forbidden action does not create protected approvals or state transitions.
- Switching to an unauthorized actor does not expose extra data or actions on the same object.
- Altering only client-supplied totals does not change the server-determined valid amount.
- When material content changes, prior approvals never become approvals for the new content.

Properties must explicitly include preconditions. For example, revoking read permission may prevent replay from returning old result content; that does not contradict the requirement against creating extra effects.

### 12.3. Metamorphic testing

From a valid request, derive an intentional variant:

- Keep content, switch principal to an unassigned user.
- Keep principal, switch target object to another organization.
- Keep object, switch revision to a stale version.
- Keep intent, replay or shift submission timing.

The advantage is isolating which factor must change the decision. However, after swapping target objects, verify the fixture still satisfies other preconditions; if the new target does not exist, the test has not proven authorization enforcement on an existing out-of-scope object.

## 13. Select test layers and organize execution

| Test layer | Suited to verify | Limitations |
|---|---|---|
| Unit or domain tests | Authorization rules, state transition tables, pricing, and revisions | Does not prove real database locks, transactions, or constraints |
| Integration tests with a suitable database | Atomic updates, unique constraints, concurrency, outbox | Requires control over data, configuration, and execution schedule |
| API tests | UI bypass, ID swapping, unauthorized fields, error contracts | Needs data oracles to detect hidden side effects |
| External service integration tests | Timeouts, retries, duplicate notifications, reconciliation | Test doubles must accurately model required semantics |
| End-to-end tests | A few high-risk flows across real components | High cost, hard to diagnose if used for every variant |

Choose the lowest layer capable of proving the risk in question, then supplement with key integration paths. Do not use many similar end-to-end tests as a substitute for verifying database concurrency constraints.

Mocks are useful for crafting external responses and injecting faults, but a mocked repository cannot prove the database engine enforces locks or isolation levels as expected. Concurrency tests require an environment sufficiently faithful to those traits.

A practical grouping:

- Fast suite on code changes: permissions, state transitions, pricing, critical API cases.
- Mandatory integration suite for sensitive changes: transactions, idempotency, contention, and related side effects.
- Extended scheduled suite per project cadence: broader seeds, varied contention schedules, and longer fault scenarios.

Scheduling must not become an excuse to skip high-risk cases while modifying the protection mechanism itself. When a test uncovers a real bug, keep a minimal reproduction in the appropriate regression suite.

## 14. Coverage matrix and risk-based prioritization

A matrix reveals gaps between rules and test evidence. The following example is for an illustrative procurement system:

| Rule | Actor or variant | Primary test | Mandatory evidence |
|---|---|---|---|
| No self-approval | Creator, even when holding other approval roles | Call approve API on own request | No valid approval or approval event |
| Correct object scope | Same org but unassigned; cross-org | Swap parent ID, child ID, and org ID | No out-of-scope read or write |
| Content-bound approval | Stale revision and edited material field | Approve, edit, then place order | No order created from stale approval |
| Trusted pricing | Client-altered price or total | Submit forged price payload | Persisted and charged amounts match policy |
| Quota within cap | Two individually valid requests | Run concurrently | Committed total within limit |
| No duplicate effects | Same key, different key, duplicate messages | Replay and contention | Effect count matches contract |
| Consistency on failure | Pre-commit, post-commit, post-external-effect | Fault injection at boundaries | No policy-violating partial state; hanging outcomes resolved |

Prioritize based on impact, reachability, exploitability, and post-incident detection difficulty. Money transfers, refunds, privilege grants, high-value approvals, or cross-tenant data access typically require stronger evidence than routine description edits.

High line coverage does not prove abuse scenarios are covered. An `if` branch may execute yet never be tested with the wrong actor, wrong object, stale revision, or two concurrent requests.

## 15. Interpreting test failures and converting to regressions

When a test fails, collect enough evidence to reproduce: scenario ID, seed if any, test actor and permissions, initial state, action sequence, operation IDs, API outcomes, and committed state. For concurrency tests, log helpful execution milestones without unduly distorting scheduling.

Do not log tokens, passwords, or full sensitive payloads in reports. Test data may still contain connection secrets or environment credentials.

Distinguish root causes:

1. **Business protection bug:** the system allowed a policy-violating effect.
2. **Wrong oracle:** the test enforced an unestablished rule or observed too early.
3. **Wrong fixture:** caller, state, or data failed preconditions.
4. **Unstable environment:** external dependencies, database configuration, or timing prevented a conclusive run.

Do not rewrite a test to accept current behavior simply to turn the suite green. If policy legitimately changed, update the invariant statement, expectations, and related cases together. If it is a system bug, preserve a minimal failing regression before fixing and re-verify evidence at the layer where the risk is observable.

Flaky tests must be addressed by clarifying synchronization, deadlines, and data. Retrying until green or disabling the entire concurrency suite can mask the exact class of bugs that suite exists to catch.

## 16. Completion checklist for a scenario

- Invariant and abuse goal are clearly documented.
- Actor, object scope, state, revision, and required history are defined.
- Valid control cases exist for critical decisions.
- Direct API paths are tested where UI can be bypassed.
- Public responses and information disclosure risks are verified.
- Committed state and relevant side effects are read and checked.
- Business effect count is distinguished from request or message delivery count.
- Replay, key swapping, and contention are tested when they affect invariants.
- Observation endpoints are defined for async processing and indeterminate outcomes.
- Oracles are independent enough to catch flaws in the logic under test.
- Necessary data, seeds, and evidence are preserved for reproduction without leaking secrets.

An abuse scenario test proves its worth when it demonstrates a caller cannot achieve a policy-violating goal via a specific path while legitimate behavior remains intact. Test suite strength comes from clear invariants, control data, and observing real effects across the entire processing chain.
