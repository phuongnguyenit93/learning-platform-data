# Duty separation testing

## 1. What must testing prove?

A system has two roles `REQUESTER` and `APPROVER`, separate approve buttons, and a test showing a user with the approver role calls the API successfully. None of that proves the system enforces separation of duties.

A maker can still self-approve via a secondary account, use a delegation context, transfer ownership before approving, submit a batch containing their own case, or go through an admin endpoint that skips the same policy. Two concurrent requests can also slip past a condition that sequential tests always see hold.

**Duty separation testing** is verifying that conflicting duties are neither performed by nor credited to the same principal, within the exact scope required by policy, across all relevant execution paths.

In business logic security, tests must observe all of the following:

- Allow or deny decisions.
- Business state and basis after the command.
- Actual identities recorded and counted toward quorum.
- Side effects such as approval votes, execution-enabling events, or payout operations.
- Correctness across retries, permission changes, and concurrency.

An error response alone does not prove an operation was blocked. Conversely, a system that rejects everyone also fails requirements: independent, authorized people must still be able to complete valid workflows.

## 2. Translating policy into testable invariants

Do not start by asking "was `checkSeparation` called?". Start from the business conditions the system must uphold.

### 2.1. Illustrative policy for this lesson

Consider an internal payment-request workflow with these rules:

| Code | Rule |
|---|---|
| `SOD-01` | Initiators and material basis editors must not approve that same basis |
| `SOD-02` | A case requires one budget approver and one finance approver; the two must be different identities and both independent of the maker side |
| `SOD-03` | Within the same tenant, one person must not simultaneously hold effective privileges of both conflicting admin roles `POLICY_EDITOR` and `EXCEPTION_AUTHORIZER` |
| `SOD-04` | Under strict execution-control configuration, the payment releaser must also differ from the counted approvers |
| `SOD-05` | Secondary accounts, on-behalf services, and delegation must not obscure identity links that create conflicts |
| `SOD-06` | Only decisions matching the current basis and approval round count toward eligibility |
| `SOD-07` | All decision write paths must preserve the same invariants; client data must not alter provenance |

These rules are examples for designing tests. `SOD-04` is an optional configuration, not a mandatory consequence of every maker–checker workflow.

Clearly distinguish two verification scopes:

- **At permission assignment:** one identity must not receive a conflicting privilege combination prohibited by policy.
- **At duty execution:** one person may hold both create and approve permissions, but must not approve a case they created.

If the system also restricts roles activated within the same session, test that limit separately. Never treat switching login sessions as clearing participation history on a case.

### 2.2. Writing invariants independent of production code

For an approval basis `b`, let:

```text
M(b): set of identities excluded for participating in creating basis b
R(d): identities to evaluate on the party executing decision d

decision is independent when:
    M(b) intersect R(d) is empty
```

For the set of votes counted toward quorum:

```text
every vote matches tenant, basis, and approval round
AND every approver is independent of the maker side
AND enough distinct identities
AND required roles per policy
```

"Required roles" must map to independent individuals. One person holding both roles must not satisfy both approver slots when policy requires two people.

Test expectations should be derived from these rules or an agreed scenario table. Never call the exact authorization function under test to compute `expectedAllowed`, because the test would mirror any bug in the implementation.

## 3. Designing fixtures capable of exposing bypasses

Fixtures with just one requester and one approver often miss identity bugs. Create test data where accounts, people, roles, and scopes do not conveniently line up 1:1.

### 3.1. Illustrative principal set

| Principal | Account | Human identity | Notable permissions/scope |
|---|---|---|---|
| An | `an-main` | `person-A` | Holds create and budget-approve permissions in tenant T1 |
| An via another account | `an-admin` | `person-A` | Holds admin or approve permission, still the same person |
| Binh | `binh-budget` | `person-B` | Budget approval within the case's scope |
| Binh's other account | `binh-finance` | `person-B` | Finance approval, used to test double-counting one person |
| Chi | `chi-finance` | `person-C` | Finance approval, independent of An and Binh |
| Dung | `dung-other-dept` | `person-D` | Holds approve role but outside permitted department |
| Cross-tenant user | `reviewer-t2` | `person-X` | Similar permissions, but only in T2 |
| On-behalf service | `request-service` | Does not impersonate human approver | Verified initiation context may be An |

Include at least one account whose human identity cannot be resolved when policy requires knowing that identity. Tests must confirm the system does not treat missing data as "no overlap with maker."

### 3.2. Essential case set

- `P-A`: initiated by An, basis `B1`, round `R1`, pending review.
- `P-B`: initiated by Binh, to prove An can still approve others' cases when eligible.
- A case outside the department and a case in T2.
- A case created by a service on An's behalf with verified initiation provenance.
- A case with a new basis after someone else edited the amount or recipient.
- A completed case and an old approval round holding historical votes.

Do not use real personal data merely to build fixtures. What matters is relationships among identifiers and attributes, not realistic names.

### 3.3. Setting up via trusted paths

In unit tests, you can construct identity contexts directly to isolate policy logic. In integration/API tests, also test the real authentication and mapping paths used by the application.

If the test harness always injects a valid `personIdentityId` while skipping all middleware, tests fail to prove whether the application prevents spoofing identity fields or headers.

Fixtures should clarify how data was seeded: through business APIs, identity provisioning components, or test seeds. States that cannot legitimately exist in the system should be clearly marked as deliberate fault or corrupted-data tests.

## 4. Allow and deny matrix

### 4.1. Isolating one cause at a time

A good self-approval test gives the maker sufficient role, authority limit, state, and scope; only the independence condition fails. If the maker already lacked the approval role, a rejection does not prove `SOD-01` is active.

Similarly, when testing wrong-tenant access, avoid using an expired token that fails at authentication before reaching scope checks.

| Case | Conditions kept valid | Intentionally violated condition | Expectation |
|---|---|---|---|
| An approves `P-A` | Role, limit, state, tenant | Is the creator | Rejected; no vote counted |
| `an-admin` approves `P-A` | Action permission and scope | Same identity as maker | Rejected under the same rule |
| Binh budget-approves `P-A` | All conditions for first vote | Finance vote still missing | Vote accepted; case not yet concluded approved |
| Chi finance-approves after Binh | Sufficient basis and permissions | No violation | Achieves example quorum |
| `binh-finance` casts second vote | Right finance role | Same person as first vote | Does not increase independent headcount |
| Dung approves `P-A` | Differs from maker, holds role | Outside department | Rejected for scope |
| T2 user approves `P-A` | Differs from maker, similar role | Wrong tenant | Cannot access or approve |
| An budget-approves `P-B` | Sufficient permission and independent of maker | No violation | Vote accepted if other conditions hold |

### 4.2. Checking outcomes against contract, not just one HTTP status

An application may return `403` for independence violations, `409` for duplicate votes or stale versions, and `404` to conceal out-of-scope cases. Choose an explicit contract and test consistently.

Tests should not accept just any arbitrary error. A `500` caused by a null pointer does not prove independence was properly protected. However, when simulating an unavailable policy service, a service-unavailable error may be the right response as long as no unauthorized business decision occurs.

## 5. Testing separation at permission assignment and activation

### 5.1. Inspect effective permissions, not only directly assigned roles

For `SOD-03`, test:

- Granting `EXCEPTION_AUTHORIZER` to someone already holding `POLICY_EDITOR` directly.
- A role inherited from a group or higher-level role.
- Two accounts of the same person each holding one of the conflicting roles.
- Granting roles via batch, import, or admin tools.
- Editing group memberships so one person suddenly acquires both effective privileges.
- Revoking one role and then granting the other through a valid workflow.

A check inspecting only a direct role-assignment table misses inherited permissions. If policy applies per human within a tenant, two separate accounts must not escape that combined check.

### 5.2. Scope must be accurate

If a conflict rule applies only within the same tenant, include a positive test for two roles across two different tenants when business rules allow it. If the rule applies organization-wide, tests must prove switching tenants does not clear the conflict.

Never turn a per-case rule into a global ban. An may be barred from approving `P-A` while still allowed to approve `P-B`; tests must preserve that distinction.

### 5.3. Login sessions do not erase duty history

If session-based role activation exists, test activating two conflicting roles within the same session per contract. Simultaneously test that logging out, starting a new session, or switching devices does not let a maker approve an old case when rules rely on object history.

Separating active roles and separating duties per case are two different conditions; passing the first does not prove satisfying the second.

## 6. Testing duty execution and alternate write paths

### 6.1. Identity and representation

Cases to clarify include:

- Maker uses a secondary account with sufficient role to approve.
- Maker uses a delegated context on behalf of someone else.
- Someone else approves on behalf of a conflicted party, where policy requires checking both identities.
- User initiates via a service and then that same user approves.
- Service lacks required initiation provenance yet maker set is returned empty.
- Support/impersonation mode obscures the real acting identity.
- Forged `actorId`, `onBehalfOf`, `createdBy`, or `approvedBy` headers or body fields.

Expectations depend on published delegation rules. Tests must prove self-declared data cannot alter the identity set policy evaluates.

### 6.2. Checking every surface capable of recording decisions

List the business paths that actually exist:

| Execution path | What to verify |
|---|---|
| Dedicated approve endpoint | Runs full permission, independence, basis, and state checks |
| Generic edit endpoint | Does not allow directly setting state or approver to bypass business commands |
| Batch | Evaluates each object individually; not just roles or the first item |
| Decision import | Verifies source and identity; does not blindly trust every row |
| Admin tools | No policy-bypass path outside designed exceptions |
| Worker/service | Narrow privileges and accurate provenance; never masquerades as an independent human approver |

Do not invent non-existent endpoints just to check off a checklist. The goal is covering all existing write paths and adding tests whenever a new path appears.

### 6.3. Batches require accurate per-item outcomes

Create a batch containing a colleague's valid case, a case created by the caller, and an out-of-scope case. In all-or-nothing mode, no item's decision may commit if the contract requires rolling back the entire batch.

In partial-outcome mode, each item needs appropriate outcome, transaction, and idempotency handling. Never return an overall "success" masking that an item was self-approved or skipped checks.

## 7. Testing basis, history, and quorum

### 7.1. Provenance is not erased by ownership changes

The sequence `create → transferOwner → approveAsCreator` must remain blocked if policy keeps the initiator in the maker set. Tests must inspect both stored provenance and the approval command's effect, rather than just looking at the final owner field.

If clone/import continues the same obligation, test provenance preservation per system rules. If it is genuinely a new proposal, expectations must follow the new proposal's maker definition; never blindly assume infinite inheritance.

### 7.2. Material basis editors

Create a case by An, have Binh edit the payout account, and then have Binh approve. Under `SOD-01` of the example, Binh became a maker of the new basis and must be excluded.

Add a positive test: Binh only adds a comment that does not affect the basis and then approves, if policy allows. This test prevents overly simplified implementations like "anyone who ever touched the case cannot approve."

### 7.3. Do not mix decisions across rounds

Cast a vote on basis `B1`, change content to `B2`, and open a new round. The old vote remains in history but must not count toward `B2`'s quorum when policy forbids inheritance.

Test combinations such as:

```text
Binh budget-approves B1 + Chi finance-approves B2
two votes from the same person across two roles
two different people holding the same single role
a superseded vote + a current vote
a valid vote + a maker's vote
```

None of these combinations may reach quorum simply because two rows carry `APPROVE`.

### 7.4. Positive test for valid quorum

Have Binh budget-approve and Chi finance-approve on the same basis/round with valid permissions and evidence. The system must advance to approved per contract.

Verify both that it is incomplete after the first vote and complete after the second vote. This catches premature approval bugs as well as overly broad independence checks that block everyone.

## 8. Selecting test layers and writing meaningful assertions

| Layer | Best suited to prove | Limitation |
|---|---|---|
| Unit policy | Combinations of identities, roles, maker links, and scope | Does not prove API paths actually invoke the policy |
| Application service | Business ordering, repository coordination, errors, and decisions | Mocks can hide real transactions and constraints |
| Database integration | Constraints, rollbacks, locks, versioning, concurrency | Does not fully prove input authentication |
| API | Identity, tenant, DTOs, write paths, and response payloads | Does not replace all controlled concurrency tests |
| Selected end-to-end flows | Continuity across create–approve–execute | Slow and hard to diagnose if used for every combination |

Choose the layer matching what needs to be proven. Avoid repeating the entire matrix at every layer; favor unit tests for pure combinations, integration tests for atomicity, and API tests for trust boundaries.

### 8.1. Java example: maker blocked despite sufficient baseline permission

The snippet below illustrates JUnit-style test assertions. `fixtures`, `api`, and `probe` are the application's test harness, not built-in library APIs.

```java
@Test
void creatorCannotApproveOwnBasisEvenWithApprovalRole() {
    Scenario s = fixtures.inReview(
            "person-A", "REQUESTER", "BUDGET_REVIEWER");

    BusinessProjection before = probe.businessProjection(s.requestId());
    Set<DecisionId> decisionsBefore = probe.acceptedDecisionIds(s.roundId());
    Set<OperationId> operationsBefore = probe.paymentOperationIds(s.requestId());

    ApiResponse response = api.as(s.creator()).approve(
            s.requestId(),
            new ApprovalInput(s.version(), s.basisId(), "BUDGET"));

    assertEquals(403, response.status());
    assertEquals("SELF_APPROVAL_NOT_ALLOWED", response.errorCode());
    assertEquals(before, probe.businessProjection(s.requestId()));
    assertEquals(decisionsBefore, probe.acceptedDecisionIds(s.roundId()));
    assertEquals(operationsBefore, probe.paymentOperationIds(s.requestId()));
    assertFalse(probe.hasNewApprovalGrantedEvent(response.correlationId()));
}
```

`BusinessProjection` contains only business data that must remain invariant, such as state, basis, and approval outcome. Avoid comparing the entire database before/after, because rejection audits or operational counters may be legitimately written.

This test intentionally grants the approval role to the creator. Removing that role from the fixture could leave the test passing even if the self-approval check were deleted.

### 8.2. Java example: two eligible people complete quorum

```java
@Test
void twoIndependentReviewersCanCompleteRequiredRoles() {
    Scenario s = fixtures.requestByAnWithIndependentReviewers();

    ApiResponse first = api.as(s.binhBudget()).approve(
            s.requestId(),
            new ApprovalInput(s.version(), s.basisId(), "BUDGET"));

    assertEquals(200, first.status());
    assertEquals("IN_REVIEW", first.state());
    assertEquals(1, probe.distinctAcceptedReviewerCount(s.roundId()));

    ApiResponse second = api.as(s.chiFinance()).approve(
            s.requestId(),
            new ApprovalInput(first.version(), s.basisId(), "FINANCE"));

    assertEquals(200, second.status());
    assertEquals("APPROVED", second.state());
    assertEquals(2, probe.distinctAcceptedReviewerCount(s.roundId()));
    assertEquals(s.basisId(), probe.approvedBasisId(s.requestId()));
}
```

The example chooses a contract returning `200` for both an intermediate vote and a quorum-completing outcome. The step name in the command expresses intent; the server must still verify the caller holds permission for that step rather than trusting a client-selected role.

Add a variant replacing `s.chiFinance()` with Binh's finance account. After handling per the application's duplicate/conflict vote contract, the counted headcount must remain one and the case must not be marked as reaching quorum.

### 8.3. Observing at side-effect boundaries

Use the database to verify committed decisions and use fakes/spies at side-effect ports when needed. Never assert only that a validator method was called once; another path could still emit events or update state illegitimately.

For messages that can be redelivered, distinguish physical delivery count from business side-effect count. Multiple deliveries of the same operation may be valid under at-least-once semantics; what must hold is no unintended duplicate obligations or payouts.

## 9. Concurrency testing with controlled execution schedules

Firing a thousand random requests without observing an error does not prove dangerous interleavings ever occurred. Control the timing of reads, checks, and commits.

### 9.1. Two accounts of the same person submitting two votes

Run two transactions, each using one of Binh's accounts and choosing a different role:

```text
T1: read round R1 and check no vote from person-B yet
T2: read round R1 and check no vote from person-B yet
T1: write budget vote
T2: write finance vote
```

Invariant: two votes sharing the same identity must never be counted as two people. Depending on versioning/locking/constraints, one transaction may wait or fail; retrying afterward must also never increase independent headcount.

If the second transaction fails on version check before reaching the duplicate-identity check, add a retry with the new version to prove the identity policy still blocks it. Otherwise, the test only proves version checking.

### 9.2. Two transactions granting conflicting roles

For example, each transaction observes the user does not yet hold the opposing role:

```text
T1: check no EXCEPTION_AUTHORIZER
T2: check no POLICY_EDITOR
T1: grant POLICY_EDITOR
T2: grant EXCEPTION_AUTHORIZER
```

Two distinct role rows may not violate standard unique constraints. This case specifically tests mechanisms protecting composite invariants rather than just locking a non-existent assignment row.

After both transactions finish, the two prohibited effective privileges must not coexist simultaneously. At least one grant must be rejected/rolled back or resolved via the designed protocol before the system permits using that combination.

### 9.3. Editing the basis during review

Pause the review transaction right after reading maker/basis, then let another transaction modify the payee or amount. After releasing the pause, the system must not approve the new basis using stale maker data.

Test paths that edit child tables. Locking the request row is insufficient if line items or contributor ledgers can change without participating in the same locking/versioning protocol.

### 9.4. Do not force one expectation onto every quorum model

When two independent people submit valid votes concurrently, some systems accept both after serialization; others reject the stale-version request so the user retries. Both can satisfy the contract.

Do not assert "for any two concurrent requests, only one succeeds" across the entire workflow. What must hold is no lost committed valid votes, no double-counted people, and no false quorum completion.

### 9.5. How to synchronize tests

Use barriers, latches, or test hooks at appropriate boundaries, two separate connections/transactions, and finite timeouts. Never use arbitrary `sleep` calls as proof of ordering.

When locks are involved, avoid placing a barrier requiring a blocked transaction to reach a point it cannot reach. Tests must account for expected locking mechanics so the harness does not cause self-inflicted deadlocks.

## 10. Transactions, idempotency, and fault points

### 10.1. Decisions must never partially commit

Inject controlled faults after writing a vote but before updating quorum, after updating state but before mandatory audit/outbox writes, and right before commit.

Verify rollback of all atomic writes. There must never be an `APPROVED` case missing a mandatory decision, or a disbursement-enabling event emitted when the approval transaction rolled back.

Rejection logs may be persisted outside the business transaction by design; they are not unauthorized approval side effects.

### 10.2. Lost response after commit

Let an approval command commit and then simulate a lost response. The client retries with the same key and payload. Expectation: return the outcome per contract, add no extra vote, and emit no new execution intent.

Also test:

- Same key with different basis, step, or semantically significant content.
- Same key string under another tenant or principal.
- Different key with the same identity and approval round.
- Replay after permission to view/receive outcomes has been revoked.

The replay branch must check current permission to receive the result per policy, without re-executing the state transition like a new command. If source state changed after success, never treat that as an error requiring a fresh approval.

### 10.3. Dependent service failures

Simulate failure to resolve identity, failure to load delegation links, policy read timeouts, or missing provenance data. None of these cases may turn into "no conflict found, so allow."

Distinguish insufficient-permission errors from transient service errors in responses per contract. The overarching invariant remains that no decision or side effect is accepted when required preconditions are unestablished.

### 10.4. Permission revocation while a request is in flight

First understand what the system guarantees: at what point checks occur, how long cache lag is, and whether serialization with revocation transactions is required.

If strict consistency is guaranteed, test a schedule where revocation commits before the approval transaction commits while the approval transaction already read old permissions. If the design guarantees only request-receipt consistency or accepts bounded lag, tests must measure and verify that exact bound.

Never write a test asserting "instantaneous revocation" when the implementation relies on an asynchronously synced external permission store without protocol support for that guarantee.

## 11. Model-based and property-based testing

### 11.1. A small model as an oracle

Build a reference model containing only identities, maker sets, bases, approval rounds, and accepted votes. The model implements the agreed policy without calling production repositories or evaluators.

Generate command sequences such as:

```text
create
submit
switchAccount
delegate
transferOwner
editMaterialInput
approveBudget
approveFinance
retryLastCommand
startExecution
```

After each step, compare observed results and state against the model. Save the seed and shrink failing sequences to reproduce minimal counterexamples.

The reference model should be simpler than production code. Copying the exact structure and conditions from production code allows both sides to share the same bug and keep tests green.

### 11.2. Essential properties

- An identity in a basis's maker set never appears in the counted approvers set for that basis.
- A quorum requiring two people cannot be satisfied by one identity, regardless of account or role count.
- Changing owner never erases maker relationships required by policy.
- Votes from an old round or basis do not automatically count toward a new round.
- Retrying the exact same intent does not increase independent headcount.
- Fully approved state occurs only when the decision set satisfies both independence and role requirements simultaneously.
- An independent, authorized person is never globally blocked simply because they were the maker of a different case.

### 11.3. Metamorphic data-transformation testing

Certain transformations expose code relying on the wrong attributes:

| Transformation | Result preserved when other relevant conditions stay unchanged |
|---|---|
| Changing display name or email | Independence relationships do not change |
| Using another account of the same person with matching permissions/context | Does not turn a maker into an independent person |
| Reordering independent votes with contract-compliant versions | Final quorum outcome does not change |
| Adding a comment that does not affect basis | Does not turn commenter into a maker unless policy specifies |
| Transferring owner | Does not lose creator history |
| Consistently swapping tenant of a valid fixture | Does not depend on hardcoded tenant IDs |

Keeping conditions equal matters. Two accounts with different permissions can yield different overall results even for the same person; what to compare in that example is independence, without assuming all permission checks match identically.

## 12. Evaluating test-suite strength

A long test suite does not guarantee catching critical bugs. You can evaluate it by creating controlled faulty variants in a test environment and checking whether the appropriate tests fail.

### 12.1. Bugs the test suite should catch

| Fault variant | Test that should fail |
|---|---|
| Removing maker–reviewer intersection check | Maker with role self-approves |
| Comparing account IDs instead of human identities | Secondary account of maker or overlapping reviewer |
| Counting rows instead of valid people and roles | One person across two accounts/roles satisfies quorum |
| Using current owner instead of initiation provenance | Ownership transfer then self-approval |
| Trusting `createdBy` or `onBehalfOf` in body | Spoofing provenance via API |
| Ignoring basis/round when fetching votes | Mixing old votes with new votes |
| Skipping policy on admin or batch endpoints | Testing same invariant through that write path |
| Catching policy exceptions and returning allow | Auth/identity store failure still must not create decisions |
| Removing concurrency guards | Schedule with two accounts of one person or conflicting roles |

Never leave faulty variants in production code. The goal is knowing whether the test suite is sensitive to the bugs it claims to prevent.

### 12.2. Avoid assertions that merely mirror implementation

`verify(policy).calledOnce()` can help diagnose component wiring, but does not prove the policy is correct or that no side effect occurred before the policy ran.

Assertions on state, counted vote sets, identities, basis, and operations verify business meaning more directly. Do not write tests for individual setter lines if they add no violation-detection capability.

### 12.3. Focus on risks and counterexamples

Prioritize cases where a bug enables self-approval, double-counting people, or executing without an independent person. Use parameterized tests for genuinely parallel combinations instead of copying tests that differ only by name.

When a real bug occurs, add a regression test reproducing the minimal bypass path while preserving the boundary where the bug occurred. If a bug lived in middleware stripping the initiator, a unit test that feeds the right maker directly into the policy will not prevent that bug from returning.

## 13. Observability, test run evidence, and integrating checks

### 13.1. Evidence must trace back to invariants

When a test fails, reports should include rule code, canonical principal, request/basis/round, relevant execution schedule, and actual state/side effects. For randomized tests, include the seed and shrunk command sequence.

Never write login tokens, credentials, resume secrets, or unnecessary sensitive data into reports. Use fixture identifiers and correlation IDs for tracing.

A screenshot of a hidden approve button is not sufficient evidence of server-side controls. Useful evidence shows how the request was handled and what state/side effects resulted.

### 13.2. Testing rejection audits properly

If the system requires logging blocked self-approvals, verify the audit event appears within documented latency bounds and contains the exact principal, object, and reason code. Never force rejection audits into a transaction that will roll back.

Audits must not leak out-of-scope case details. For wrong-tenant callers, responses and user-visible logs must obey access scope; internal diagnostics also need appropriate authorization.

### 13.3. Placing checks in the development workflow

Run fast policy unit tests and critical API tests when modifying permissions or approval flows; run lock/constraint integration tests against an appropriate database configuration; run broader model-based sequences according to test infrastructure capacity.

Exact frequency depends on the project. Mandatory checks for a change must actually be executed before concluding pass; never cite unrun tests as evidence of success.

Especially review test scope when adding decision write endpoints, adding import sources, changing identity models, adding delegation, altering quorum policies, or changing transaction mechanics. Those changes can open bypasses even when the no-self-approval check function itself did not change.

### 13.4. Distinguish lesson content from real execution results

Tables and code snippets in this lesson are test-design guidance. To declare a system compliant with controls, you need that system's own fixtures, configuration, code version, and actual run results.

A useful report states which invariants were verified, which execution paths were covered, which consistency guarantees were assumed, and what gaps remain. Never rely solely on code coverage percentage or passing test counts as proof of separation of duties.

## 14. Practical exercise and self-review

For a workflow with two approval tiers, select the actions for create, basis edit, each tier's approval, ownership transfer, and execution. Write the policy stating who is excluded from each action before writing tests.

Then build a test suite covering:

1. A maker with sufficient roles is blocked on their own case.
2. Two accounts of the same person cannot fabricate independence.
3. Two independent people with the right roles complete a valid workflow.
4. On-behalf creation and delegation preserve the exact identities to check.
5. Ownership transfer or basis edits do not erase provenance conditions.
6. Dedicated APIs, generic APIs, batches, and existing admin paths all uphold the same invariant.
7. Concurrent schedules prove no double-recording/double-counting of people and no conflicting role combinations granted.
8. Transaction failures and post-commit retries create no duplicate decisions or side effects.

Self-check further: does each test isolate the rule under evaluation, assert on data/side effects, include positive cases preventing over-blocking, and reproduce failures deterministically without relying on random timing?

Duty separation testing is valuable when it proves who did what, on what basis, and why those principals satisfied the independence required by policy. That proof must hold across secondary accounts, delegation, case modifications, retries, and concurrent execution.
