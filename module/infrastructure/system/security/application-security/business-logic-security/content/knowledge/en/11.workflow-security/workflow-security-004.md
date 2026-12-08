# Workflow resumption: safely continuing a workflow after interruption

## 1. Why is workflow resumption a business security problem?

A customer has entered an address, received a quote with a discount code, and reached the payment confirmation step. The browser closes abruptly. When the customer returns, the application wants to reopen the exact step in progress rather than forcing them to start over.

In the meantime, the discount code may have expired, purchasing rights under an enterprise account may have been revoked, the address may have been edited on another device, or the previous payment request may have succeeded even though the browser never received the response.

If the server trusts data such as `step=payment`, `completedSteps`, prices in local storage, or a still-unexpired resume token and proceeds, a user can:

- Skip mandatory verification or approval steps.
- Use quotes, limits, or authentication evidence that have become invalid.
- Continue a workflow belonging to another user or tenant.
- Alter inputs while retaining verification results from the old inputs.
- Create two orders or two charges when resending requests.
- Resurrect a cancelled workflow as if no terminal decision had been made.

**Workflow resumption** is continuing a workflow from server-confirmed durable state after re-verifying the actor, current conditions, and effects that have actually occurred.

In business logic protection, "remembering which screen the user was on" is merely a UI convenience. What needs protection are the invariants of the entire workflow after time has elapsed, data has changed, and the outcomes of some operations may be unknown.

## 2. Distinguish resumption, retry, and recovery

| Concept | Question to answer | Example |
|---|---|---|
| Workflow resumption | From the saved state, what is this actor allowed to do next? | Reopening a checkout awaiting confirmation |
| Command retry | Is this the same intent that was processed earlier? | Resending a confirmation command due to lost response |
| Error recovery | How do we bring state and effects back to a consistent condition? | Funds captured but order creation not yet completed |
| Execution history replay | Reconstruct progress from recorded events without repeating effects | Workflow engine re-reading completed steps |

These mechanisms can coexist, yet do not replace one another. Idempotency handling a retried command does not itself verify the person opening the workflow has access. Saving a checkpoint does not itself prove an external effect failed. Replaying history does not mean permission to re-invoke every historical API call.

A useful design rule is:

```text
Resume from confirmed facts,
do not resume from assumptions the client last remembered.
```

### 2.1. Connection interruption is not a business state

A browser losing connection does not prove a transaction rolled back. A worker stopping heartbeats does not prove it did not send a payment command. An HTTP timeout is also not evidence that an external transaction failed.

Therefore, do not automatically move a workflow back to an earlier step just because the client reports "network error last time." The server must read durable state and, if needed, reconcile external operations before deciding the next step.

## 3. Trust boundaries and authoritative checkpoints

The client may store drafts, screen positions, open tabs, or a workflow ID to improve UX. That data is only a hint.

The server must manage the facts governing business decisions:

- Which tenant and actor the workflow belongs to.
- Current state and version of the workflow.
- Which steps have completed, on which inputs, and whether they remain valid.
- Which revision of a quote or decision was accepted.
- Which operations have been requested, are processing, have confirmed outcomes, or have unknown outcomes.
- Whether the workflow is completed, cancelled, or expired under policy rules.

### 3.1. Client data must not be used as completion evidence

For example, the following request is insufficient grounds to allow payment:

```json
{
  "workflowId": "wf-42",
  "resumeAt": "payment",
  "completedSteps": ["address", "quote", "stepUp"],
  "amount": 100000,
  "verified": true
}
```

The server must not infer that steps are completed merely because their names appear in an array. A workflow ID is also not proof of ownership, even when the ID is unguessable.

A resume request usually only needs the workflow identifier and, if required by the design, a resumption credential. The server itself derives executable steps from its own data.

### 3.2. A checkpoint is not just a step pointer

A checkpoint containing only `lastStep = 3` does not tell you:

- Whether step 3 committed or only started running.
- Whether the verified input is still the current input.
- Whether permission to perform the next step is still valid.
- Whether step 3's external call already produced an effect.

If using a step number for navigation, treat it as derived information from durable facts. Do not use it as authority to jump to a privileged action.

## 4. Data model needed to support resumption

Not every system needs a workflow engine. An application using a relational database can still design safe resumption if it stores adequate state and constraints.

| Data group | Illustrative fields | Role |
|---|---|---|
| Identity and ownership | `workflowId`, `tenantId`, `subjectId`, `workflowType` | Prevent fetching the wrong workflow or resuming out of scope |
| Progress | `state`, `version`, `createdAt`, `expiresAt` | Determine valid steps, conflicts, and business deadlines |
| Definition version | `definitionVersion`, `checkpointSchemaVersion` | Correctly read workflows created before new code deployments |
| Business basis | `inputRevision`, `quoteId`, `quoteVersion`, `acceptedInputRevision` | Link decisions to accepted data |
| Per-step evidence | `stepType`, `inputRevision`, `result`, `verifiedAt`, `validUntil` | Detect stale, wrong-purpose, or wrong-input evidence |
| Operation ledger | `operationId`, `logicalEffectId`, `attemptId`, `status`, `resultReference` | Distinguish not executed, executed, and unknown outcome |
| Retry protection | Key scope, fingerprint, processing status, result | Recognize the same command and return the appropriate result |
| Worker coordination | `leaseOwner`, `leaseUntil`, `fencingToken` if needed | Limit concurrent processing and block writes from stale workers |

These are concepts to consider, not a mandate that every table contain all of these columns.

### 4.1. Store enough outcome detail to know what happened

A `paymentDone = false` flag cannot distinguish "not sent," "sending," "timed out but may have captured funds," and "recipient confirmed failure."

The operation ledger should have clear semantics, such as:

```text
NOT_STARTED
REQUESTED
UNKNOWN
SUCCEEDED
FAILED_CONFIRMED
```

State names may differ, but `UNKNOWN` must not be treated like `FAILED_CONFIRMED`. Workflow state and operation state need consistency rules between them; avoid keeping two sources of truth that can be independently updated arbitrarily.

### 4.2. Do not turn checkpoints into a secret store

Checkpoints should hold minimal references and evidence to resume, without duplicating full login tokens, sensitive payment details, or external system credentials. Long-lived data must have corresponding access controls, retention periods, and protection mechanisms.

## 5. Example state machine for a resumable checkout

Consider a simple flow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> QUOTED: issueQuote
    QUOTED --> DRAFT: invalidateQuote
    QUOTED --> PAYMENT_PENDING: confirmAndStartPayment
    PAYMENT_PENDING --> COMPLETED: verifiedSuccessAndFinalize
    PAYMENT_PENDING --> DRAFT: verifiedFailure
    DRAFT --> CANCELLED: cancel
    QUOTED --> CANCELLED: cancel
    DRAFT --> EXPIRED: expireWorkflow
    QUOTED --> EXPIRED: expireWorkflow
```

The diagram deliberately omits `PAYMENT_PENDING → EXPIRED` merely for waiting too long. Once a payment may have been sent externally, the system must resolve that attempt's outcome; timeout cannot be used to assume funds were not captured.

In this model, `verifiedFailure` is a trustworthy final failure outcome under the integration contract, not a network exception. If cancellation is needed while payment is pending, corresponding cancellation, reconciliation, or refund workflows must be designed.

### 5.1. Decisions when resuming each state

| Durable state | Handling upon reopening | What must not be inferred |
|---|---|---|
| `DRAFT` | Return viewable draft; require completing missing conditions | Do not treat verification steps in local storage as completed |
| `QUOTED`, basis still valid | Display authoritative quote and currently permitted actions | Do not auto-charge just because the payment screen was opened earlier |
| `QUOTED`, basis changed or expired | Require a new quote and reconfirmation of necessary changes | Do not silently keep the old price or confirm a new price on the user's behalf |
| `PAYMENT_PENDING` | Return processing/awaiting reconciliation status; continue the same saved operation | Do not create a new payment attempt because the client has not seen success |
| `COMPLETED` | Return outcome or receipt within current permission scope | Do not recreate the order or charge again |
| `CANCELLED` | Display terminal state; if repurchase is allowed, create a new intent | Do not revive the workflow with an old resume token |
| `EXPIRED` before payment effects | Apply rules to recreate or copy draft into a new flow | Do not extend benefits or deadlines merely because someone called resume |

Creating a new flow must not erase trails or obscure obligations of the old flow. If a payment outcome remains unknown, the old flow must be resolved before allowing an operation that risks paying again for the same intent.

### 5.2. A concrete set of invariants

```text
No step skipping:
    startPayment requires a quote and mandatory evidence still valid.

No changing basis while keeping old confirmation:
    acceptedInputRevision must match the basis used to initiate payment.

No re-charging while outcome is unknown:
    an unresolved operation must not be treated as never having existed.

No resuming beyond authorization:
    the caller must be authorized for the workflow and action at execution time.

No resurrecting terminal states:
    resume does not move CANCELLED or EXPIRED back to an active state.
```

## 6. Authenticating the resuming actor and protecting resume tokens

An expired login session does not necessarily expire the workflow. Conversely, a still-valid resume token does not prove all business conditions remain valid.

For account-bound workflows, the resume path typically needs to:

1. Authenticate current identity.
2. Determine the tenant permitted for use.
3. Load the workflow within tenant scope and verify object-level permission.
4. Verify the resumption credential if required by the contract.
5. Determine executable actions according to current state and conditions.

Do not just check `workflow.subjectId == token.subjectId` and ignore revoked membership or other object permissions.

### 6.1. Two common token forms

| Form | How it operates | What needs protection |
|---|---|---|
| Opaque random token | Token references a server-side grant; store an appropriate verifier rather than plaintext secret | Entropy, grant scope, expiration, revocation, brute-force and leak protection |
| Signed token | Server verifies signature along with specified claims | Purpose, audience, workflow, tenant, subject, expiration, and revocation when needed |

A signed token protects claim integrity, not content confidentiality. Nor does it prove database state matches when the token was issued. Do not put sensitive data or indefinitely usable business permissions into a token and ignore current state.

A resume grant should have a clear purpose and scope. A token used to reopen a draft does not automatically grant permission to confirm payment, change the recipient, or bypass step-up authentication requirements.

### 6.2. Unauthenticated guest flows

If a workflow lets guests resume via a link, the token may act as a bearer credential within its granted scope. Anyone holding the token can exercise what the grant permits; one cannot assume a logged-in account is always available for ownership checks.

Separately design the scope of viewable information, executable actions, and additional verification before sensitive actions. Do not use the same broad token for viewing progress, editing the recipient, and confirming payment if the domain does not intentionally grant all three rights.

### 6.3. Single-use tokens and users reopening pages

Not every resume token must be single-use. Policy must account for users reloading pages, having multiple tabs, or losing responses.

If a token is single-use, consuming the grant must be tied to the corresponding transaction or a clear consistency protocol. If consumed first and the workflow update fails, the user may lose the ability to resume; if updated first and consumed later, two requests could use the grant simultaneously.

Do not let a `GET` request automatically loaded by a browser or link scanner execute a business state transition or consume sensitive confirmation rights. A credential-exchange step via an explicit deliberate action can be used, followed by continuing under a controlled session.

Avoid letting tokens appear in logs, analytics, error messages, or externally forwarded URLs. Having a token does not eliminate the requirement to check current scope and state.

## 7. What to re-verify upon resuming?

Do not pick either extreme: trusting all old results or rerunning every step from scratch. Classify facts by their semantics.

| Fact category | How to handle on resume | Example |
|---|---|---|
| Current permissions | Check against freshness and revocation commitments | Membership, purchasing scope, current limit |
| Time-limited conditions | Check expiration and validity-retention policy | Quote, promotion, step-up authentication |
| Input-bound results | Only use while input and purpose still match | Address verification, recipient, total amount confirmation |
| Already-occurred events | Preserve historical fact, do not rerun as undone | A confirmed successful charge |
| Unknown outcomes | Reconcile old operation before creating replacement effects | Payment timed out after dispatch |

### 7.1. Can old quotes be kept?

This depends on the business contract:

- If the system commits to holding a quote until `quoteValidUntil`, that snapshot may continue to be used within specified conditions.
- If pricing must be recalculated at confirmation time, the system must recalculate and require the user to accept necessary changes before payment.

Do not assume new prices must always be used or old prices can always be kept. Clarify the price source, commitment duration, invalidating data, and price-lock milestone.

Once a payment command has been initiated on a validly finalized basis, quote expiration while awaiting outcome does not mean charging extra at the new price or ignoring funds received. The created operation must be completed or compensated per its workflow.

### 7.2. Step completion evidence must bind to inputs

Suppose the workflow verified address A, then the user returns and changes to address B. An `addressVerified = true` flag is no longer meaningful.

Step evidence should bind to necessary elements such as:

```text
workflow + actor + step type + purpose
+ input revision + outcome + expiration
```

For sensitive transaction confirmations, the basis may include total amount, currency, and recipient. Do not reuse a successful verification step for a different transaction just because it is the same user.

Dependencies can be modeled as:

```text
addressRevision ──> shippingQuote ──┐
                                    ├──> acceptedQuote ──> startPayment
cartRevision ─────> productQuote ───┘
```

Changing the address invalidates shipping fees and quote confirmations depending on it; it does not necessarily invalidate unrelated facts. Invalidation rules must be explicit and enforced across every data-modification path.

Using a single workflow-wide `inputRevision` is simpler to implement, though it may require redoing more steps. Using per-part revisions requires properly managing the dependency graph so no relationship is missed.

### 7.3. Policy changes do not erase occurred events

A new policy may require additional verification for unexecuted steps. It does not turn an already-confirmed payment into "unpaid."

Recording the policy version helps explain old decisions. Do not default to using an old policy to grant current privileges just because the workflow was created earlier; if the domain permits grandfathering a condition, that must be designed as an explicit rule.

## 8. Expiration types must not be conflated

| Expiration | What does expiring mean? | What does it not imply by itself? |
|---|---|---|
| Login session | Must re-authenticate before access | The workflow was cancelled |
| Resume grant | That resumption credential can no longer be used | All workflow data and obligations vanished |
| Quote or promotion | Must apply extension, requote, or rejection rules | A sent external payment never occurred |
| Step-up authentication | Old evidence is no longer sufficient for actions requiring it | Completed business effects must be redone |
| Workflow | No longer allowed to start new steps per expiration policy | Operations with unknown outcomes can be ignored |
| Worker lease | Worker no longer holds exclusive processing rights under that lease | The worker definitely stopped or never sent the effect |
| Payment wait time | Must query, wait longer, or reconcile per protocol | Payment definitely failed |

Expiration decisions must rely on server-side time with well-defined clock assumptions. Do not use client-sent time as grounds to extend promotions or prove evidence remains valid.

If a workflow has an absolute deadline, reopening must not reset `createdAt` or push that deadline out. If there is an inactivity timeout, define which operations renew it, maximum limits, and whether mere status polling counts as activity.

## 9. Designing resumption and command-execution APIs

An easily controlled design separates reconstructing the resume screen from side-effecting commands:

```http
POST /checkout-workflows/{workflowId}/resume
Content-Type: application/json

{
  "resumeToken": "opaque-credential-if-required"
}
```

The response may include current version, viewable data, processing status, and a list of appropriate actions. It must not accept `nextStep`, `status`, amount, or a list of completed steps decided by the client.

The resume endpoint in this design only builds the resume plan; confirming and starting payment is a separate command with explicit user intent. If only reading state without a body is needed, a read API can also be appropriate.

### 9.1. Java illustration: building the plan from server state

The snippet below illustrates the application-layer contract. Dependencies are application components, not APIs of a specific library. The example assumes an account-bound workflow requiring an additional resume grant.

```java
record ResumeRequest(String resumeToken) {}

record ResumePlan(
        UUID workflowId,
        long version,
        String state,
        String nextAction) {}

ResumePlan resume(UUID workflowId, ResumeRequest request) {
    Actor actor = identity.requireAuthenticatedActor();

    return transactions.required(() -> {
        CheckoutWorkflow workflow = workflows
                .findByTenantAndId(actor.tenantId(), workflowId)
                .orElseThrow(NotFound::new);

        resumePolicy.requireCurrentAccess(actor, workflow);
        resumeGrants.requireValid(
                request.resumeToken(), actor, workflow, clock.instant());

        Instant now = clock.instant();
        String nextAction = switch (workflow.state()) {
            case COMPLETED -> "VIEW_RECEIPT";
            case CANCELLED -> "VIEW_CANCELLATION";
            case EXPIRED -> "START_NEW_IF_ALLOWED";
            case PAYMENT_PENDING -> "WAIT_OR_RECONCILE_EXISTING_PAYMENT";
            case DRAFT -> "COMPLETE_REQUIRED_INPUTS";
            case QUOTED -> {
                boolean usable = quotePolicy.isUsable(
                        workflow, now);
                yield usable
                        ? "REVIEW_CURRENT_QUOTE"
                        : "REQUEST_NEW_QUOTE";
            }
        };

        return new ResumePlan(
                workflow.id(), workflow.version(),
                workflow.state().name(), nextAction);
    });
}
```

Points to understand properly:

- `requireCurrentAccess` verifies tenant scope, relationship to workflow, and current permissions under the revocation design.
- `requireValid` validates the credential for the right workflow, actor, tenant, purpose, and expiration. This example uses a re-readable grant and does not auto-consume a single-use token.
- `quotePolicy.isUsable` relies on server-managed quotes and basis, not trusting client-claimed prices or revisions.
- The returned plan is a navigation hint based on the snapshot read. It is not a license to skip checks on subsequent requests.
- The example does not call the payment gateway, create an order, or mark any step completed.
- A read transaction does not freeze all permission, quote, or external data. Side-effecting commands must still verify and protect required conditions at execution time.

If the grant expires while the workflow remains valid, the system can route the user through re-authentication/issuing a new grant to re-enter the same workflow. There is no need to create a new workflow just to bypass a credential error, especially when the old workflow already has a payment operation.

### 9.2. Side-effecting commands must re-check

A separate command may receive:

```http
POST /checkout-workflows/{workflowId}/confirm-payment
Content-Type: application/json
Idempotency-Key: client-command-key

{
  "expectedVersion": 8,
  "acceptedQuoteId": "quote-17",
  "acceptedQuoteVersion": 3
}
```

Quote identifiers in the body indicate what the user accepts, without proving the quote is valid. The server matches them against the stored quote, workflow, input revision, expiration, and current permissions; the amount comes from the authoritative basis.

Within the same business transaction, a new command must:

1. Identify idempotency within the proper scope and check the fingerprint.
2. Load/lock the workflow or use equivalent optimistic concurrency control.
3. Verify action permission, source state, version, quote, and mandatory evidence.
4. Create a payment operation with a stable identifier; lock the basis used for that operation.
5. Transition to `PAYMENT_PENDING`, write outbox, and write command acceptance result.
6. Commit before the worker executes the external effect per the designed protocol.

If an already-completed old command is found, the replay branch checks current permission to receive the result and returns the saved result. It does not re-execute the transition or require the old source state to remain unchanged as for a new command.

### 9.3. Conditional checkpoint update

Part of the transaction may use a statement:

```sql
UPDATE checkout_workflow
SET state = 'PAYMENT_PENDING',
    payment_operation_id = :server_operation_id,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :workflow_id
  AND state = 'QUOTED'
  AND version = :expected_version
  AND quote_id = :accepted_quote_id
  AND quote_version = :accepted_quote_version
  AND input_revision = :checked_input_revision;
```

Updated row count must equal `1`. This SQL only illustrates the checkpoint-constraint portion; it does not itself verify all permissions, quote expiration, and evidence. Remaining conditions must be protected by locks, update conditions, or appropriate consistency mechanisms in the same design.

If input data or quotes reside in other tables, every path modifying them must participate in the corresponding locking/versioning protocol. Checking only the parent row's version is insufficient if child tables can change without affecting that version.

## 10. Do not repeat effects when prior outcome is unknown

Consider the sequence of events:

```text
1. Server saves operation A and state PAYMENT_PENDING.
2. Worker sends operation A to the payment gateway.
3. Payment gateway captures funds successfully.
4. Connection drops before the worker receives the response.
5. User reopens the workflow.
```

At step 5, the safe state is not "try paying with operation B." The system must continue resolving operation A via outcome queries, callbacks, reconciliation, or resending with the same deduplication identifier if the recipient protocol supports it.

### 10.1. Distinguish command, business intent, and attempt

- **Client command key** identifies a command resent by the client. It must be bound to tenant, actor or defined scope, workflow, action type, and content fingerprint.
- **Logical effect ID** identifies the business obligation, such as collecting payment for one confirmation of the workflow.
- **Attempt ID** identifies a specific external interaction. Redeliveries of the same attempt must use a stable identifier aligned with the recipient's deduplication mechanism.

Changing the client key must not grant permission to charge again for the same obligation. Creating a new attempt is only allowed when the old attempt's outcome has been resolved with sufficient certainty under the integration contract and retry policy permits.

Database constraints should prevent duplicate operation/outbox records by appropriate business keys. However, a local constraint cannot prevent two charges at an external system if the sender generates two different identifiers and the receiver accepts both.

### 10.2. Outbox does not mean exactly-once effect

An outbox writes the intent to emit a command/event in the same transaction as the state change. A worker can still send a message multiple times if it crashes after the recipient processes it but before marking it sent.

Therefore, combine:

- Operation and stable deduplication identifier.
- Recipient supporting idempotency or an equivalent mechanism if available.
- Callback/inbox handlers preventing duplicate processing and checking the exact operation.
- Reconciliation for cases with unknown outcomes.

Do not claim "exactly once" just because there is a transaction or outbox. Network boundaries and the receiving system's capabilities must be considered.

### 10.3. Funds captured but order creation unfinished

If evidence of successful capture exists but order completion failed, resumption must aim to complete the same business outcome or compensate per workflow. Do not return to the payment step as if it were undone.

Order creation can use a unique constraint scoped by workflow or appropriate logical effect so callbacks and reconciliation jobs do not create two orders. Finalization must match amount, currency, integration account, and finalized operation, never taking data from the user's resume request.

If the user lost permissions while waiting, the backend still must resolve the incurred funds using a service identity authorized for that task. The user no longer being allowed to operate does not erase reconciliation obligations; their permission to view the outcome is checked separately.

### 10.4. Cancellation and compensation

Cancelling before effects and cancelling after payment may have occurred are two different flows. While the outcome is unknown, you cannot just set `CANCELLED` and stop tracking the old operation.

If the business requires refunding or releasing resources, model them as operations with their own permissions, state, and idempotency. A compensating action is not an atomic rollback of an external effect that already occurred.

## 11. Multiple tabs, multiple workers, and stale checkpoints

### 11.1. Two tabs resuming simultaneously

Tab A and Tab B may both read workflow version 8. Tab A edits the address, incrementing the revision; Tab B submits confirmation with the old quote.

Tab B's command must be detected as a conflict or stale quote. Do not silently update to the new version and accept on the user's behalf, as they may not have seen and agreed to the change.

Returning `allowedActions` on resume does not solve this race. Those actions were only valid at the snapshot read; executing commands must re-check against protected data.

### 11.2. Lease expiration does not make the old worker vanish

An execution schedule might look like:

```text
Worker A acquires lease with fencing token 41.
A hangs longer than the lease duration.
Worker B acquires a new lease with fencing token 42.
A continues running and tries to save checkpoint or send effect.
```

If you only check "ever held a lease," both A and B can advance the workflow. When this kind of coordination is needed, the checkpoint can require matching `leaseOwner`, current `fencingToken`, and version simultaneously. The old worker must be unable to write results into the new epoch.

A fencing token only has effect where it is checked. A SQL condition blocking A from updating the database does not stop A from sending funds externally. For external effects, the recipient must understand fencing or, more commonly, use the same operation ID/idempotency and designed reconciliation.

A lease is a coordination tool, not a user authorization credential. Nor may it be used as an excuse to skip scope checks of a service account.

### 11.3. Locks do not protect all data automatically

Locking the workflow row does not automatically lock membership, quote tables, line items, or the payment system. If an invariant depends on multiple pieces of data, specify the protection protocol for each part.

Similarly, loading permissions inside a transaction does not automatically guarantee ordering against a permission-revocation transaction. If commitments require revocation to take effect immediately even on in-flight requests, the revocation path and execution path must have synchronization or sufficiently strong permission-version checks. If lag is acceptable, that lag must be defined and tested.

## 12. Resuming after deploying a new version

Workflows can span multiple deployments. Step 3 in new code may differ from step 3 when the workflow was created.

Common mistakes include:

- New code interprets an old checkpoint as having completed a step that previously did not exist.
- A renamed state falls into a default branch that lets execution proceed.
- A new verification step is skipped because only step numbers are compared.
- During history replay, code re-executes a payment call that already has an outcome.

Three common approaches are keeping the ability to run old definitions during transition, controlled checkpoint migration, or routing incompatible cases into a dedicated handling step.

If migrating, verify source state, basis, and open operations; update with concurrency protection and record before/after version trails. Do not reset workflows to the start or delete unknown-outcome operations to "clean up data."

An unreadable checkpoint should lead to a controlled handling state rather than guessing the next step. In workflow engines with replay mechanisms, external effects must be distinguished from history reconstruction; recorded outcomes must not turn into new execution commands during replay.

Workflow definition version and policy version serve two different purposes. Keeping an old definition to read history properly does not grant permission to use revoked privileges for a new action.

## 13. Testing abuse scenarios and interruption points

A test that "closes the browser and reopens the exact page" is insufficient to evaluate the security of workflow resumption.

### 13.1. Business test matrix

| Scenario | Expectation |
|---|---|
| User A supplies B's workflow ID in resume request | Cannot view or continue out-of-scope workflow |
| Tenant A uses tenant B's resume token or workflow ID | Cannot cross tenant boundaries |
| Validly signed token with wrong purpose, subject, or workflow | Rejected |
| Resume grant expired while workflow still active | Requires a new resumption authorization flow; does not create replacement effects |
| Client claims completion of step not verified by server | Cannot skip steps |
| Quote expired before confirmation command | Apply quote policy; do not charge on invalid basis |
| Address or cart lines changed on another tab | Detect stale revision/quote; require confirming necessary parts |
| Login token still valid but purchasing permission revoked | Behave per permission-revocation commitment |
| `CANCELLED` or `EXPIRED` workflow reopened | Does not self-resurrect with old token |
| Two tabs confirm the same version concurrently | One valid intent accepted; the other replays or conflicts per contract |
| Same command key with different payload | Rejected; does not return wrong result for new intent |
| Client rotates keys repeatedly for the same payment obligation | Does not create duplicate charges violating invariants |
| Timeout after sending payment command | Keep operation in unknown outcome; reconcile instead of assuming failure |
| Success callback arrives after UI reported timeout | Recorded against exact operation and finalized/compensated per workflow |
| Duplicate callback or wrong amount/currency | Does not repeat effects; does not finalize on mismatched outcome |
| Quote expires after finalization and payment dispatch | Resolve old operation; do not recalculate charge |
| Old worker returns after lease was granted to another worker | Does not overwrite new checkpoint; does not create new effect for same operation |
| Old workflow read by new code | Interpreted under right version or halted in compatible handling branch |

### 13.2. Injecting faults at critical boundaries

Points to test include:

1. Before the command-acceptance transaction commits.
2. After commit but before returning the response to the client.
3. After writing the outbox but before the worker sends.
4. After external processing but before the worker saves the outcome.
5. After recording the payment result but before completing the order.
6. After marking the workflow completed but before the client receives the response.

At each point, restart or resend and verify no step is skipped, no duplicate effect is created, and operation resolution capability is preserved. For transactions, constraints, and locks, testing against the deployed database type is more valuable than mocking repositories.

Concurrency tests should control read and write transaction timings to reproduce conflicts, rather than merely firing many random requests and assuming no observed error means safety.

### 13.3. Inspect effects too, not just responses

After a request is rejected, inspect state, revision, operations, outbox, and order data to ensure they were not improperly mutated. A `403` or `409` response does not prove a charge operation was not dispatched beforehand.

After successful resumption, verify the system used the exact accepted basis, right actor, and right operation. For replays, confirm the old result is returned without re-invoking effects as a new intent.

## 14. Observability and design self-review

Logs and audits should connect the chain of events: which workflow, which tenant, who requested resumption, before/after versions, permitted steps, which basis was used, and which operations remain pending.

Reasons such as `RESUME_GRANT_EXPIRED`, `ACCESS_REVOKED`, `STALE_INPUT_REVISION`, `QUOTE_RECONFIRMATION_REQUIRED`, or `PAYMENT_OUTCOME_UNKNOWN` are more useful than a generic "resume failed" error. Client responses must still restrict details per current permissions; logs must not contain resume secrets or unnecessary sensitive data.

Separately observe workflow counts waiting too long, operations with unknown outcomes, checkpoint conflicts, rejected tokens, and duplicate callbacks. A workflow stuck in `PAYMENT_PENDING` needs a reconciliation or audited handling path, not an arbitrary admin button resetting it to `DRAFT`.

Before allowing a workflow to resume after interruption, be able to answer:

1. What is the source of truth for progress and effects?
2. What permissions does the current actor have on this workflow, and how far does the resumption credential actually grant authority?
3. Which input, purpose, and expiration is each step's evidence bound to?
4. Which changes force recalculation, re-verification, or user reconfirmation?
5. Are session, grant, quote, workflow, and wait-time expirations distinguished?
6. When external outcome is unknown, how does the system continue the exact same operation?
7. Can two tabs, two workers, or an old checkpoint create the same effect twice?
8. How are terminal workflows and workflows from older code versions handled?
9. Can stuck states be traced and resolved while preserving invariants?

Safe resumption means preserving completed facts, re-verifying conditions that can change, and executing the next step only when grounds are sufficient. Every return to the workflow must preserve the same invariants as when the workflow executes continuously, even amidst timeouts, lost permissions, or concurrent requests.
