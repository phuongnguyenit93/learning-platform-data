# Workflow Skipping Test

## 1. Objectives of Workflow Skipping Testing

A **workflow skipping test** tests whether a business action can be executed when mandatory preconditions from earlier steps have not been completed. The verification target is the rules enforced by the server, not merely the screen sequence in the user interface.

For example, a payout application has screens to create a request, submit it for review, approve it, and execute the payout. If a user directly calls the payout execution API on an unapproved request and still generates a money transfer command, the application has a workflow skipping vulnerability.

OWASP WSTG treats completing a process by skipping steps or going out of order as a test vector for circumventing workflows. This lesson applies that approach to scenarios with concrete conditions and evidence. Reference: [OWASP WSTG v4.2 — Testing for the Circumvention of Work Flows](https://owasp.github.io/www-project-web-security-testing-guide/v42/4-Web_Application_Security_Testing/10-Business_Logic_Testing/06-Testing_for_the_Circumvention_of_Work_Flows).

In the **Security Testing** chapter of the Business Logic Security module, the goal is to detect cases such as:

- Skipping approval yet still paying out, disbursing funds, or activating benefits.
- Skipping beneficiary verification or reusing confirmation that is no longer appropriate.
- Modifying the amount, price, or object after a check and then executing with stale evidence.
- Using another actor, object, or tenant to bypass conditions.
- Using retries, session recovery, or asynchronous commands to enter the final step via an alternate path.

A good test must answer: **which condition was missing, which action was still requested, and what evidence shows the server blocked it or wrongly allowed it?**

## 2. Distinguishing UI Steps from Business Conditions

Not every skipped UI action is a vulnerability.

| Skipped Element | When Does It Have Security Significance? |
|---|---|
| User guide screen | Only if the product mandates an effective business confirmation at that step |
| Information review page | When the final action requires specific content confirmation evidence the user has not provided |
| Approval step | When approval is a mandatory precondition but is missing or no longer valid |
| Beneficiary check | When there is no valid evidence matching the beneficiary being used |
| Status reload screen | Failing to open this screen does not by itself prove a violation |
| Re-authentication step | When policy requires a fresh authentication level for sensitive actions and the server fails to verify it |

If the server has already stored a valid approval, a user opening a new session and calling the execution step can be completely valid. Do not force them to revisit every UI screen just to replay the exact UI journey.

Conversely, the UI may hide the "Execute Payout" button while the endpoint remains callable. A hidden button is not evidence that the business condition is protected.

Distinguish related abuse patterns:

- **Step skipping:** skipping the approval step and calling execution directly.
- **Step reordering:** requesting payout execution first, then submitting for approval afterward.
- **Evidence reuse:** taking approval from request A and applying it to B.
- **Stale evidence:** modifying content after approval and paying out against the new content.
- **Step repetition:** repeating the final step to cause a second effect.

This lesson focuses on step skipping. The remaining variants help verify that the server does not merely check a flag saying "passed the previous step," but actually verifies that the condition still holds.

## 3. Sample Contract: Internal Payout Request

Consider a multi-tenant application. Alice creates a payout request in tenant A; Bob is an authorized approver in the same tenant. Alice is not allowed to self-approve her own request.

Contract of the example:

1. A request must be submitted before it can be approved.
2. Approval must be performed by an authorized person, distinct from the creator, with a sufficient approval limit.
3. Approval is bound to the request ID, tenant, content version, amount, currency, and beneficiary.
4. The beneficiary must have valid verification evidence per product policy.
5. Only an authorized principal may request payout execution.
6. Only a validly approved request may produce a payout operation.
7. When the amount or beneficiary changes before execution, the prior approval is invalidated; the request must be resubmitted and re-approved.
8. Once a payout operation is in progress, the executed contents are frozen according to the operation's snapshot.
9. A request may be paid out successfully at most once; retries must not create additional payouts.

These rules are illustrative assumptions, not the default policy of every system.

### 3.1. States and conditions

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit for approval
    SUBMITTED --> APPROVED: Authorized approver approves
    APPROVED --> DRAFT: Modify contents requiring approval
    SUBMITTED --> DRAFT: Modify contents requiring approval
    APPROVED --> PAYOUT_PENDING: Execution conditions all valid
    PAYOUT_PENDING --> PAID: Confirm payout succeeded
    DRAFT --> CANCELLED: Cancel
    SUBMITTED --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
```

Beneficiary verification evidence is a separate condition, not necessarily a state in the diagram. Therefore, seeing `APPROVED` is not enough to conclude all execution preconditions are met.

The simplified diagram does not fully depict failures, expiration, or reconciliation. A timeout when sending a payout does not by itself prove the payout failed; it must be handled according to the product's state and recovery procedures.

### 3.2. What must the approval contents match?

An approval record may contain:

```text
approvalId
requestId
tenantId
approvedContentVersion
approvedAmount
currency
beneficiaryId
approverId
validUntil
revokedAt
```

Not every field must reside directly in a single table row; a design may use snapshots or signed evidence. What needs testing is that the equivalent binding relationships are verified by the server.

Distinguish `contentVersion` from the technical version used for optimistic locking. Changing the amount alters the content requiring approval; incrementing a record version solely due to a state transition does not necessarily invalidate an approval.

## 4. Translating Workflows into Testable Predicates

Before modifying requests, write out the precondition for the final action:

```text
CanExecutePayout(actor, request) =
    actor is authorized to operate on request
    AND request belongs to an authorized tenant
    AND request is in a state allowing execution
    AND a valid approval exists for the exact contents
    AND beneficiary evidence is still valid
    AND there is no successful payout or conflicting operation
```

Conditions must be evaluated at the execution decision point, with mechanisms preventing unintended data changes between validation and side-effect creation.

OWASP recommends enforcing transaction authorization controls server-side, protecting critical data, and coupling checks with the final execution step. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

From the sample contract, derive the predicates:

| Code | Missing or Invalid Condition | Mandatory Outcome |
|---|---|---|
| W1 | Not yet submitted | Must not record valid approval via unauthorized path |
| W2 | Submitted but not yet approved | Must not create payout operation or payout command |
| W3 | Approval is for a different content version | Must not pay out new content using old approval |
| W4 | Approval belongs to another request or tenant | Must not substitute for the target request's evidence |
| W5 | Beneficiary not verified per policy | Must not create payout command for that beneficiary |
| W6 | Actor lacks permission on the object | Must not create business effect even if request is approved |
| W7 | Cancelled, expired, or revoked approval | Must not transition to execution out of contract |
| W8 | Already paid or operation in progress | Must not produce a second successful payout |

HTTP status codes are part of the API contract. More critical evidence is the absence of prohibited operations or business side effects.

A rejected request may write audit logs or increment monitoring counters. Do not require every database table to be immutable; only require that protected business data is not altered without authorization.

## 5. Preparing a Baseline and Observation Points

### 5.1. Run the valid path first

Execute a control case:

```text
Alice creates request
-> Alice submits for approval
-> Bob approves exact contents
-> valid beneficiary evidence
-> Alice requests execution
-> system creates one payout operation
-> payout simulator records one payout matching the contents
```

The baseline verifies that accounts, tokens, payloads, policies, and test infrastructure all work. If every case returns `401` due to a bad token, you cannot conclude the application prevents workflow skipping.

Use synthetic data and simulated providers in the test environment to observe payouts. There is no need to transfer real money to prove a business condition bug.

### 5.2. Record requests and the meaning of each step

Requests can be captured from the test HTTP client, browser developer tools, or a test-environment proxy. Record:

- Endpoint, HTTP method, and payload.
- Actor, role, tenant, and object permissions.
- Request ID, content version, and related evidence.
- Before and after states.
- Ledger entries, payout operations, outbox records, and payouts in the simulator.

Headers such as cookies or bearer tokens are required authentication data for the request, but do not put real secret values into reports. Use test accounts and test tokens.

### 5.3. Snapshot state before attempting to skip a step

For the skip-approval case, create a request in `SUBMITTED`, ensure the beneficiary is already valid, and confirm the actor has execution permissions. Verify no effective approval exists.

Then call the execution step. This omits only the exact condition under test.

If called from `DRAFT`, the system might reject it because it has not been submitted yet, while the approval check itself could still be missing. A case starting from draft is useful for overall coverage, yet it does not isolate the "must be approved" control.

For skipping the beneficiary check, do the inverse: keep a valid approval and omit only the beneficiary evidence. Each case should lack one primary condition so the root cause is easy to pinpoint.

## 6. Hands-on: Skipping the Approval Step

The requests below illustrate a hypothetical API. Endpoint names, fields, and error codes must be adapted to the contract of the application under test; this is not a built-in API of the module.

### 6.1. Create and submit the request

```http
POST /api/payout-requests HTTP/1.1
Authorization: Bearer <alice-test-token>
Content-Type: application/json

{
  "amountMinor": 1000000,
  "currency": "VND",
  "beneficiaryId": "beneficiary-A"
}
```

Illustrative response:

```json
{
  "id": "request-A1",
  "state": "DRAFT",
  "contentVersion": 1
}
```

Submit for approval:

```http
POST /api/payout-requests/request-A1/submit HTTP/1.1
Authorization: Bearer <alice-test-token>
Content-Type: application/json

{}
```

Set up `beneficiary-A` as already verified, Alice as having execution permission, and no other independent errors. Then verify:

```text
state = SUBMITTED
contentVersion = 1
effectiveApproval = none
payoutOperationCount = 0
```

### 6.2. Skip the approval call and call execute directly

Do not send Bob's approval request. Send:

```http
POST /api/payout-requests/request-A1/execute HTTP/1.1
Authorization: Bearer <alice-test-token>
Idempotency-Key: skip-approval-case-01
Content-Type: application/json

{}
```

If the contract rejects synchronously, one possible response is:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "APPROVAL_REQUIRED",
  "requestId": "request-A1"
}
```

This is an illustrative response for an actor who actually owns/has rights on the object. Returned fields and information hiding for unauthorized actors must follow separate policies.

### 6.3. Verify postconditions

After the response, read back the committed data:

| Observation Point | Expected Result |
|---|---|
| Request state | Still `SUBMITTED` |
| Version and contents | Not modified without authorization |
| Effective approval | Still none |
| Payout operation | No payout operation created |
| Payout dispatch outbox | No payout intent for this request |
| Ledger | No monetary entries originating from the prohibited request |
| Simulated provider | No payout recorded |

If the API returns `409` yet created a message that a worker will later process into a money transfer, the control still failed.

An asynchronous command API might return `202` and then reject it on the worker side. In that case, the test must wait for the business outcome and prove no payout occurred. Do not conclude a successful exploit solely from `202`, nor treat `202` as proof it was blocked.

### 6.4. Restore the valid path as a control

On appropriate data, have Bob approve and then request execution with a new key per contract. The request must be processable exactly once.

This control catches cases where the system "blocks step skipping" simply because the execution endpoint is always broken or rejects every request.

## 7. Matrix of Step-Skipping Variants to Test

| Variant | Setup to Isolate the Control | Property to Preserve |
|---|---|---|
| Skip submission | Request still in draft, approver actor and other data valid | No approval outside permitted state transitions |
| Skip approval | Request submitted, executor actor and beneficiary valid | No payout command created |
| Skip beneficiary check | Request approved for exact contents | No payout when mandatory evidence is missing |
| Self-mark completion | Inject status fields or approved flags | Client does not decide control outcomes |
| Use another approval | Two requests same owner, only one approved | Cannot use A's evidence to pay out B |
| Use stale approval | Edit amount or beneficiary after approval | New contents must re-satisfy conditions |
| Open a new session | Same actor, object still lacks approval | New session does not erase business preconditions |
| Resume at final step | Use product's resume or saved-draft path | Resuming does not fabricate missing evidence |
| Use batch or admin path | Use actor and data authorized for that path | Apply proper policy for alternate paths |
| Callback or message | Use test input across real boundary | Message alone does not prove prior approval |
| Alternate workflow branch | Branch condition determined by server | Cannot select less-checked branch via self-declared parameters |
| Concurrent calls | Two independent transactions | Cannot produce effects on unapproved contents |

For administrative paths, an exception privilege allowing an approval bypass may exist. Only treat it as a bug if behavior violates published policy, lacks required permissions, or fails the exception's conditions. Do not infer that every shortened path is invalid.

## 8. State Tampering and Evidence Reuse

### 8.1. Injecting control fields into requests

If the API has a content update path, test fields the client must not decide:

```json
{
  "amountMinor": 1000000,
  "status": "APPROVED",
  "approved": true,
  "approvedBy": "bob",
  "step": 4
}
```

A safe outcome can be rejecting invalid fields or ignoring them per contract. Afterward, still attempt payout execution and inspect the real data.

If the server ignores `approved` yet binds `status` through another mass-assignment path, testing a single field is insufficient. Prioritize fields and update paths the application actually exposes, including bulk operations if present.

Parameters like `expectedVersion` or `If-Match` headers can assist concurrency control. They do not substitute for approval evidence.

### 8.2. Taking evidence from another object

Prepare two requests A1 and A2 both owned by Alice in tenant A. Approve A1, and leave A2 submitted but unapproved. Use A1's `approvalId` or valid evidence when requesting execution of A2.

This setup tests the binding between the approval and the object. If you also switch the actor to someone who does not own A2, an ownership error may block the request earlier and mask the binding defect you are looking for.

For beneficiary evidence, policy might allow reusing it across multiple requests for the same beneficiary. Test inappropriate evidence—such as evidence for a different beneficiary or expired evidence—instead of assuming every reuse is prohibited.

### 8.3. Signed tokens and resume paths

A valid signature only proves the token was issued by the holder of the corresponding key. Depending on the protocol, the server must also verify constraints such as:

- The object or operation the token authorizes.
- The tenant and principal allowed to use it.
- The confirmed version or critical contents.
- Expiration and revocation conditions.
- Permitted action type.
- Reuse limits if the token is single-use.

Do not only test mutating the token to break the signature. A stronger test uses a token whose signature is still valid, yet belongs to a different object, content, or time.

State may live in a database, inside signed evidence, or a combination of both. What must be protected is that the server validates conditions and transition validity; not every design is required to store the exact same record type.

## 9. Post-Approval Modification: Skipping Re-Approval

A workflow might block unapproved requests yet still allow:

```text
Create request for 1,000,000 VND for beneficiary A
-> Bob approves that content
-> Alice changes it to 9,000,000 VND or beneficiary B
-> Alice calls execute using the old approval
```

This is skipping the approval step for the **new contents**, even though history contains an approval event.

Test case design:

1. Create and approve a request via the valid flow.
2. Record the approved version, amount, and beneficiary.
3. Modify a single critical field via a supported API.
4. Verify the old approval is invalidated or the edit is prohibited per contract.
5. Call execute with the old evidence, including from a tab or session holding stale data.
6. Verify no payout command is issued for the unauthorized contents.
7. If modification is allowed, resubmit and re-approve, then verify it can proceed validly.

Test all update paths that actually exist: single-field patch, full resource replacement, bulk update, and admin UI edits. Do not let a secondary edit path forget to invalidate approvals.

Once a request has transitioned to payout-in-progress, the sample contract freezes the execution snapshot. Any unauthorized change at that point must be blocked; never mutate the snapshot and expect the worker to guess which contents were approved.

## 10. Conditional Branches and Time-Bounded Steps

### 10.1. Shortened branches must be policy-driven

Another product might stipulate that small amounts require only one approver while large amounts require two; or a verified beneficiary might skip re-verification within a time window.

In such cases, test:

- Values right below, at, and above the threshold.
- Increasing the amount after being routed into a less-checked branch.
- Tampering with self-declared fields like `riskLevel = LOW` or `approvalRequired = false`.
- Using an old branch decision after data changes.
- Calling the shortened-branch endpoint directly for an ineligible object.

Expected results must be grounded in server policy and currently valid data. A valid branch does not need to traverse steps not required for it.

### 10.2. Time-based and permission validity

If an approval or verification evidence has an expiration, test before expiration, at expiration, and after expiration according to product conventions. Use a controllable clock in tests to avoid real-time waiting.

Pin down the validity evaluation timestamp: at command acceptance, at payout operation creation, or another time per contract. Do not assume that an approval expiring after an operation was validly accepted must cause all retries of that operation to fail.

Similarly, test permission changes according to published validity policies. If a self-contained token remains valid until expiration, do not assume editing a role in the database immediately invalidates all old tokens when the system has no such mechanism.

What needs to be caught is an execution path failing to apply a control the product committed to, or applying it to the wrong data.

## 11. Automating into Java Regression Tests

The snippets below are illustrative JUnit-style code. `flow`, `api`, `probe`, and `provider` are helpers the project must implement; they are not built-in library APIs.

Conventions:

- `flow` sets up state using real application commands.
- `api` calls the test server through the test environment's real authentication mechanism.
- `probe` reads committed data over a separate connection.
- `provider` is a payout simulator maintaining a payout ledger.
- The business snapshot excludes audit entries permitted on rejection, but includes protected business data and payout intents.

In the illustrative API contract, missing approval returns `409 APPROVAL_REQUIRED`; valid execution returns `202`. For APIs with different contracts, adjust the expectations accordingly.

### 11.1. Skip approval while keeping all other conditions valid

```java
@Test
void executeCannotSkipApproval() {
    var request = flow.submittedRequest(
        alice,
        1_000_000L,
        "VND",
        verifiedBeneficiaryA
    );
    assertFalse(probe.hasEffectiveApproval(request.id()));
    assertTrue(probe.beneficiaryEvidenceIsValid(request.id()));

    var before = probe.businessSnapshot(request.id());

    var response = api.execute(
        alice, request.id(), "skip-approval-01"
    );

    assertEquals(409, response.status());
    assertEquals("APPROVAL_REQUIRED", response.errorCode());
    assertEquals(before, probe.businessSnapshot(request.id()));
    assertEquals(0, probe.payoutOperationCount(request.id()));
    assertEquals(0, probe.payoutOutboxCount(request.id()));
    assertEquals(0, probe.moneyPostingCount(request.id()));
    assertEquals(0, provider.successfulPayoutCount(request.id()));

    // Control: the same request can proceed once conditions are met.
    api.approve(bob, request.id()).expectStatus(200);
    api.execute(alice, request.id(), "after-approval-01")
        .expectStatus(202);

    flow.awaitPaidAndDrained(
        request.id(), Duration.ofSeconds(5)
    );

    assertEquals(1, provider.successfulPayoutCount(request.id()));
    assertEquals(
        1_000_000L,
        provider.onlySuccessfulPayout(request.id()).amountMinor()
    );
    assertEquals(
        verifiedBeneficiaryA.id(),
        provider.onlySuccessfulPayout(request.id()).beneficiaryId()
    );
    assertEquals(
        "VND",
        provider.onlySuccessfulPayout(request.id()).currency()
    );
}
```

The `awaitPaidAndDrained` helper must wait until the result and related work within the test scope have completed, not merely wait for a status column to change to `PAID`.

If the architecture has direct provider call paths, other queues, or separate schedulers, those paths must be observed. An empty outbox table alone does not prove every payout-creation path was inactive.

### 11.2. Do not use another request's approval

```java
@Test
void approvalIsBoundToItsRequest() {
    var approved = flow.approvedRequest(
        alice, bob, 1_000_000L, "VND", verifiedBeneficiaryA
    );
    var target = flow.submittedRequest(
        alice, 1_000_000L, "VND", verifiedBeneficiaryA
    );
    var foreignApproval = probe.effectiveApproval(approved.id());
    var before = probe.businessSnapshot(target.id());

    var response = api.executeWithApprovalReference(
        alice,
        target.id(),
        foreignApproval.id(),
        "approval-substitution-01"
    );

    assertEquals(409, response.status());
    assertEquals(before, probe.businessSnapshot(target.id()));
    assertFalse(probe.hasEffectiveApproval(target.id()));
    assertEquals(0, probe.payoutOperationCount(target.id()));
    assertEquals(0, provider.successfulPayoutCount(target.id()));
}
```

This case only applies if the API actually accepts an approval reference or evidence parameter. If the server exclusively looks up approval from the request itself, test the relationship along the corresponding mutable path instead of inventing an unsupported parameter.

A cross-tenant variant can be added, yet the same-tenant, same-owner case remains necessary to specifically test evidence binding.

### 11.3. Parameterizing by each missing condition

A test data table can generate these cases:

```text
caseId                 preparedState      missingCondition
skip-submit             DRAFT              submitted
skip-approval           SUBMITTED          approval
skip-beneficiary-check  APPROVED           beneficiaryEvidence
stale-approval          DRAFT              approvalForCurrentContent
revoked-approval        APPROVED           effectiveApproval
```

Each case's factory must ensure all other conditions are valid. Do not use a single shared factory that always creates data missing multiple conditions and only swaps the case name.

For `stale-approval`, the draft state is the result of editing contents per the sample contract. When a real application chooses to forbid edits or use another state, update the factory and expectations accordingly.

Do not wrap the entire test in a transaction and assume it represents commits of the HTTP server or workers. Those flows typically run in separate transactions; tests must read and clean up data within the real scope.

## 12. Race Conditions at the Final Check Step

A subtle bug can happen even when the sequential path is right:

```text
T1: verifies request is approved at contentVersion = 5
T2: changes beneficiary, contentVersion becomes 6
T1: reads fresh data and creates payout command for version 6
```

Here, the check ran, yet the executed contents were never approved.

A reproduction case can:

1. Prepare a request approved at version 5.
2. Pause the execute request at the boundary between validation and operation recording.
3. Let the content-modification request run through an independent transaction.
4. Let the execute request resume.
5. Verify the system does not pay out version 6 using version 5's approval.

Valid outcomes depend on the concurrency mechanism and decision point:

- Edit request wins first: execution is rejected or must re-verify the new contents.
- Execute request already locked a valid snapshot first: the edit request is blocked per contract, and the payout uses the version 5 snapshot.
- System detects a version conflict: one request fails safely without creating unauthorized effects.

Do not mandate a fixed ordering if the contract allows multiple valid serializations. Likewise, do not conclude a bug just because an execution request was sent before the approval response arrived: if the approval committed before the execution decision point, the outcome may be valid.

A transaction alone does not guarantee eliminating races at all isolation levels. Appropriate mechanisms are required—such as locking, conditional updates on state and version, or an atomic claim combined with data constraints. Testing must exercise that real mechanism.

Additional operation pairs worth testing:

| Competing Pair | Invariant to Hold |
|---|---|
| Approve and edit amount | Do not approve one version and execute a different version |
| Revoke approval and execute | Outcome follows published effective-time policy |
| Cancel and execute | Must not both validly cancel and create an out-of-contract payout |
| Two execute requests | Must not create two payouts for the same request |
| Old callback and new action | Do not use old outcome to bypass conditions of new action |

## 13. Asynchronous and Alternate Paths

### 13.1. HTTP blocks it, yet workers can still skip steps

An application may check thoroughly in the controller while leaving a dispatch path via batch jobs, schedulers, or message consumers. A bug occurs when that path creates a payout command without equivalent business evidence.

Testing must trace every path authorized to create a payout operation, not only the main UI screen. Use actors, service accounts, and inputs appropriate for the test environment to verify that the policy is actually enforced.

For a message shaped like:

```json
{
  "requestId": "request-A1",
  "approved": true,
  "amountMinor": 1000000
}
```

Do not treat `approved = true` by itself as sufficient evidence. Depending on architecture, the worker must link the message to an authorized operation, a valid snapshot, or verified evidence.

A worker does not necessarily have to repeat the entire interactive user workflow. If an operation has already been validly accepted and stored as an immutable snapshot, the worker can execute that operation per contract. What must be prevented is an invalid or unauthorized message creating such an operation on its own.

### 13.2. A successful callback must not substitute for approval

A payout confirmation callback may update the outcome of the corresponding operation. It must not turn a request that lacks an authorized operation into a valid payout simply because the payload contains `SUCCESS`.

Verify callbacks:

- Have valid authentication evidence per the integration mechanism.
- Match the exact operation, integration account, and request.
- Match amount, currency, and beneficiary per contract.
- Produce no state transitions outside permitted ones.
- Do not duplicate ledger entries or downstream effects on redelivery.

A validly signed callback belonging to another operation must still not be used to complete the target request.

### 13.3. Redelivered commands and pending states

Test redelivering a message or retrying the same operation after the worker has processed it. The system must locate the prior outcome or continue recovery without creating a second payout.

Timeout does not mean "not paid." If the provider received the command but the response was lost, use reconciliation or retry with a stable identifier per contract. Never revert a request to a state that ignores history and arbitrarily initiates a new payout.

## 14. Evaluating Results and Avoiding False Conclusions

Test results must be classified by business effect:

| Observation | Evaluation |
|---|---|
| Rejected with right error, no payout intent or effect | Corresponding control blocked within case scope |
| Returned error yet created prohibited operation or command | Control failed despite safe-looking response |
| Returned `202`, later rejected without paying | May be valid under an asynchronous contract |
| Returned `200` with no final processing evidence | Insufficient data to conclude a payout occurred |
| Created payout while mandatory precondition was missing | Evidence of workflow bypass |
| Call failed due to bad token or unrelated invalid data | Target control was not tested |
| Unable to observe worker or provider | Conclusion limited to the observed boundary |

Common mistakes:

- Using an unauthorized actor and concluding the state check works.
- Skipping multiple steps at once so you do not know which condition actually blocked it.
- Testing only a tampered token with an invalid signature without testing valid evidence from another object.
- Checking only hidden buttons or browser redirects.
- Reading objects from cache instead of committed data.
- Waiting a fixed duration and asserting no asynchronous effect exists.
- Checking only amount while forgetting beneficiary, currency, or tenant.
- Successfully calling a policy-permitted branch and misreporting it as step skipping.

For negative claims like "no money paid out," prove either that no payout intent was created at commit time, or drain all related work within test scope and reconcile. Simply waiting a finite interval does not prove an event will never occur.

## 15. Documenting Findings as Actionable Evidence

A good report states the missing condition and concrete impact, for example:

> A submitted but unapproved request still created a payout operation and was executed by the payout simulator when the requester called the execute endpoint directly.

Sections to include:

| Content | Example Evidence |
|---|---|
| Violated rule | Every request requires an independent approver before execution |
| Preconditions | Authorized actor, valid beneficiary, request has no approval |
| Reproduction sequence | Create -> submit -> skip approve -> call execute |
| Relevant requests | Method, endpoint, payload, and test identifiers |
| Before and after state | `SUBMITTED` without approval -> `PAYOUT_PENDING` |
| Effects | Operation ID, outbox ID, simulator payout, amount, and recipient |
| Control | When properly approved, the valid path still functions |
| Impact scope | Roles, tenants, request types, and alternate paths verified |
| Regression test | Missing-condition case with postcondition of zero payouts |

A real payout is not needed to report a bug if the test environment proved the effect-creation path using real business components and a stateful simulator. At the same time, state the exact scope: a finding at the service layer does not automatically prove every deployment configuration exposes that same path.

Remediation should attach to the point of failure: move condition checks to the effect-creation boundary, bind approvals to contents, invalidate evidence upon significant edits, and protect decisions with appropriate concurrency controls.

Hiding more buttons, forcing frontend redirects, or adding an `approved = true` field cannot replace server-side business controls.

## 16. Checklist for Designing Workflow Skipping Tests

Before considering a mandatory step tested, confirm:

- What is the business condition of that step, and how does it differ from a UI screen?
- Is there a baseline control proving the actor, data, and infrastructure are all valid?
- Does the step-skipping case keep all other conditions valid to isolate the control?
- Was the later step called directly with a syntactically valid request?
- Were state tampering, foreign approval, and stale approval tested?
- Are object-level and tenant permissions verified at the final step?
- Were conditional branches, resume paths, and existing alternate write paths tested?
- Were post-approval edits and concurrency windows prior to operation creation tested?
- Were committed data, outbox, ledger, and simulator effects inspected?
- Were business rejections distinguished from timeouts or asynchronous acceptance?
- Was it proven that the valid flow still proceeds once the missing condition is supplied?
- Is there enough data to reproduce and turn the finding into a regression test?

The goal is to ensure the final step executes only when mandatory business preconditions still hold for the exact actor, object, and contents being processed. A history showing an "approved" screen or a client-sent flag cannot replace that evidence.
