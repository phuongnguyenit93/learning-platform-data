# Misuse case identification

An ordering feature may calculate the total amount accurately, an approval API may update the status properly, and a payment worker may call the provider correctly. Yet when users invoke those features in a different order, modify parameters, or submit concurrent requests, the overall workflow can still produce outcomes that violate business rules.

**Misuse case identification** is the activity of discovering scenarios in which a feature is used in a way that leads to unauthorized outcomes or causes harm. A useful output is a concrete description of the actor, conditions, sequence of actions, threatened invariant, and evidence to verify.

In the **Abuse Cases** chapter, this lesson focuses on identifying logic abuse scenarios such as approval bypass, price tampering, unauthorized actions, duplicate requests, and resource contention. The examples are design scenarios for learning, not conclusions that a specific system has vulnerabilities.

## 1. From valid use cases to misuse cases

A **use case** describes how a subject achieves a legitimate goal. For example: a buyer creates an order, a user with different authority approves the content, and then the order is paid.

A misuse case starts from the ability to use or combine those features to produce an unintended outcome. For example: the buyer modifies the quantity after approval and then proceeds to payment without requiring a new decision.

In this lesson:

- **Misuse case** is used for scenarios of improper or off-purpose usage, whether intentional or accidental.
- **Abuse case** emphasizes deliberate exploitation to gain an advantage or cause harm.
- During security assessment, the focus is on the ability of an actor to deliberately choose data, order, and timing to break rules.

Usage of the two terms may vary across teams. What matters is clearly describing the behavior and impact, rather than debating labels before knowing what can happen.

### 1.1. Do not stop at overly broad ideas

| Initial description | Issue | Description ready for further analysis |
| --- | --- | --- |
| "User cheats" | Does not specify which feature is cheated | Order creator attempts to invoke the approve command on their own order |
| "Request can be modified" | This is merely the ability to control data | Buyer modifies `unitPrice` and checks which price source the server uses |
| "API has IDOR" | Names a vulnerability without evidence | User A replaces the order ID with an out-of-scope ID and checks what data or changes are obtained |
| "There is a race condition" | Does not state the invariant and shared resource | Two refund requests contend for the remaining refundable amount |
| "Can be replayed" | Unclear what harm the replay causes | Resubmitting the same payment obligation can create a second charge |

A good misuse case can be turned into a test case or a design verification question. If the reader still has to guess the asset, action, and erroneous outcome, the description is incomplete.

### 1.2. Distinguish scenarios, vulnerabilities, and risks

- **Scenario:** a sequence of actions that can be attempted under defined conditions.
- **Vulnerability:** a weakness that allows the scenario to produce an outcome violating policy.
- **Risk:** an assessment of likelihood and consequences in the actual context.
- **Control:** a condition or mechanism that restricts, blocks, or detects the relevant behavior.

Conceiving a scenario does not prove a vulnerability exists. Conversely, failing to reproduce it in a single attempt does not prove all variants are controlled.

## 2. Start from assets and rules, not just an endpoint list

Logic flaws matter because a business asset or decision is affected. Before looking for ways to deviate from the workflow, you need to know what the system is protecting.

| Asset or decision | Statement to clarify | Direction for finding misuse cases |
| --- | --- | --- |
| Money and payment obligations | Who determines the amount, when is it collected, how many times can an obligation be executed? | Price tampering, duplicate charging, paying when conditions are not met |
| Approval decisions | Who approves, which content version is approved, until when is it valid? | Self-approval, reusing stale decisions, skipping steps |
| Business data | Who may read which records and fields? | Swapping object IDs, retrieving extra fields, exporting out of scope |
| Benefits and promotions | What conditions grant eligibility, to which subject do limits belong? | Creating multiple accounts, splitting transactions, reusing benefits |
| Quotas and available balance | What is the maximum total commitment allowed? | Concurrent contention, reserving without releasing |
| Operational capacity | Who may create how many jobs, how large can each job be? | Creating heavy jobs, repeated cancellations, saturating queues |
| History and evidence | Which changes must be traceable? | Executing via paths without audit logging or impersonating the operator |

An endpoint may participate in multiple invariants. An invariant may also need to be upheld across APIs, workers, batch jobs, and administrative tools. Merely inventorying endpoints without linking them to rules easily misses cross-feature abuse paths.

Rules must be sufficiently specific. "Must not pay incorrectly" should be broken down into conditions on the subject, state, content version, amount, recipient, and uniqueness of the effect.

## 3. Running example: order requiring approval before payment

Suppose the system has the workflow:

```text
DRAFT
→ PENDING_APPROVAL
→ APPROVED
→ PAYMENT_PENDING
→ PAID
```

Illustrative rules:

1. Buyers only operate on orders within their permitted scope in the organization.
2. Authoritative selling prices and totals are determined by the server under the applicable pricing policy.
3. The creator must not self-approve their own order.
4. Approvers may only approve records within their scope and monetary limit.
5. An approval decision is bound to a content version, including fields that affect business impact.
6. Modifying material content must invalidate prior approval or be rejected.
7. Only eligible obligations may proceed to payment execution.
8. Retries must not create additional charges for the same obligation.
9. Background jobs must preserve the authority scope of the command and the corresponding policy.

"Authoritative price" may be the current price or a price locked under a still-valid quotation. You must not assume every discrepancy with the latest price is fraud if the contract allows honoring an earlier quote.

To establish a reference flow, write down a valid case:

```text
Buyer A creates an order in organization X.
The server determines the total of 1,000,000 VND.
User B with authority in organization X approves content revision 7.
An authorized user requests payment for exact content revision 7.
The system records the obligation and executes it under duplicate-processing prevention.
```

This flow identifies the actors, authoritative data, and decisions that must be protected. Only from there do you have a basis to construct adversarial variants.

## 4. Draw trust boundaries and actor capabilities

What an actor can control determines which scenarios must be considered.

For an authenticated user, it is usually necessary to examine the ability to:

- Call APIs directly without going through the UI.
- Modify object IDs, data fields, filter parameters, and expansion options.
- Skip steps, re-invoke earlier steps, or combine features.
- Resend requests, change idempotency keys, or use multiple sessions.
- Send multiple concurrent requests.
- Craft inputs that cause workers or other services to perform work.
- Disconnect after sending to create an unknown-outcome situation.

These capabilities do not inherently include forging signatures, modifying the database, or controlling the server runtime. If you want to consider those levels, separate assumptions must be added.

### 4.1. Identify non-authoritative data

| Incoming data | What to verify |
| --- | --- |
| `tenantId`, `ownerId` | Does it match the scope that the authenticated identity is allowed to represent? |
| `unitPrice`, `discount`, `total` | Who has authority to decide the value, and which source is used when there is a discrepancy? |
| `approvedBy`, `role` | Is it being mistaken for identity or authorization evidence? |
| `status` | Is direct writing permitted, or must it go through commands and state-transition guards? |
| `expectedRevision` | Is it compared against authoritative content, or merely trusted from the client? |
| Idempotency key | Is it properly scoped to the subject, operation, and content? |
| Job message | Who has authority to create it, which parameters were checked, and what else must the consumer verify? |
| External callback | How are the source, content, and relationship to the obligation verified? |

A protected transport channel does not make every value inside it a valid business decision. Likewise, a message coming from an internal broker still requires an explicit source and scope.

### 4.2. Do not consider only unauthenticated actors

Low-privilege users, compromised approvers, integration partners, or overly privileged services can all create different scenarios.

For each actor, record their specific capabilities and which boundaries remain trusted. A scenario that requires system-wide administrative privileges must not be evaluated as though a regular buyer could perform it.

## 5. Use variation dimensions to discover scenarios

Instead of waiting for random ideas, take a valid flow and vary one dimension at a time. The dimensions below are search tools; they are not proof that every variant has a bug.

| Variation dimension | What to think through | Example in ordering |
| --- | --- | --- |
| Subject | Can another user, another role, or a compromised account do it? | Creator calls approve |
| Object | What if the ID, organization, department, or ownership relation changes? | Approving an order outside assignment |
| Data field | Add, omit, or alter a field that affects a decision | Sending a positive price lower than the authoritative price |
| Data source | Who decides the data; is there a stale version or secondary source? | Using the client-displayed price as the charge price |
| Order | Skip a step, reverse steps, or revert to an earlier step | Paying while pending approval |
| State | Acting in draft, expired, cancelled, or completed state | Reusing approval after editing content |
| Time | What happens across an expiration point or period boundary? | Job uses a grant that had expired when it started |
| Multiplicity | Repeating the same request or changing the call identifier | Charging the same obligation again with a new key |
| Concurrency | Two actions contending for the same condition | Two refunds using the same refundable balance |
| Scale | Splitting smaller, batching together, or increasing size | Splitting into multiple transactions to stay under per-transaction limits |
| Execution channel | Do legacy APIs, exports, workers, or admin tools differ? | Enqueueing an internal job to bypass API guards |
| Partial failure | What do timeouts, rollbacks, or duplicate callbacks change? | Refunding quota even though the worker already executed the work |
| Output | Does data pass through caches, files, notifications, or reports? | Export contains cost price hidden on screen |

Combining two dimensions often reveals noteworthy situations. For example, changing objects inside a batch and then running through a broad-privilege worker combines object scope, execution channel, and authority source.

There is no need to mechanically generate every combination. Prioritize touchpoints involving critical assets, data modifiable after checks, and hard-to-reverse effects.

## 6. Identification workflow from valid flow to verifiable scenarios

The activity can be organized according to the diagram:

```mermaid
flowchart TD
    U[Valid flow and assets] --> I[Invariants to uphold]
    A[Actors and control capabilities] --> D[Behavior variations]
    B[Entry points and trust boundaries] --> D
    I --> D
    D --> S[Concrete scenarios]
    S --> V[Cross-check controls and evidence]
    V --> P[Prioritize verification]
    P --> T[Test criteria and action items]
```

### 6.1. Step 1: gather authoritative rules

You need to know the real policy of the feature: who can do what, when, and within which scope. Distinguish agreed-upon rules from what the engineering team is guessing.

If it is unclear whether modifying quantity after approval is permitted, record it as a policy question. You can continue identifying scenarios, but do not yet conclude that behavior is a vulnerability.

### 6.2. Step 2: document the flow and decision points

List where prices are calculated, permissions are determined, approvals are made, quotas are reserved, jobs are created, and external effects are executed. Include where data is stored and which version decisions reference.

A UI flow diagram is insufficient if workers or callbacks mutate the same state. You need to know every path capable of producing material effects.

### 6.3. Step 3: state adversarial goals

Goals should tie to outcomes: paying less, receiving benefits multiple times, reading out-of-scope information, transferring money without approval, or monopolizing capacity.

Then select an actor capable of attempting that goal. "A buyer wanting to pay less than the valid price" provides clearer direction than "an attacker sends a bad request."

### 6.4. Step 4: write the action sequence and conditions

The sequence should be concrete enough for someone else to reconstruct: initial state, content version, first action, intermediate change, and final effect.

If a race condition is required, specify which two actions contend for which resource. If service privileges are required, state whether the attacker controls credentials or only controls parameters of a job.

### 6.5. Step 5: cross-check guards and classify evidence

A scenario may already be blocked by authorization checks, state conditions, transactions, or data constraints. Verify this on the relevant execution path.

Stating "there is a transaction" is not enough to close a quota-contention scenario. You must know which checks and updates reside in the same transaction, what coordination level preserves the invariant, and whether another path bypasses it.

### 6.6. Step 6: produce outputs with owners and completion criteria

For each scenario requiring follow-up, record verification or remediation tasks, rules to clarify, and test criteria. Identification only has operational value when it leads to concrete decisions.

## 7. Template for describing a misuse case

A concise yet sufficient template may include:

| Field | Content to record |
| --- | --- |
| ID and name | Specific adversarial outcome, e.g., "Using stale approval for new content" |
| Related use case | The valid flow exploited by the scenario |
| Assets and invariants | Which money, data, quota, or decision must be protected |
| Actor and capabilities | Role, compromise level, and controllable data |
| Preconditions | Required state, authorization relationship, data, and timing |
| Entry points | Relevant API, message, job, callback, or tool |
| Action sequence | Meaningful steps and mutations |
| Hypothesized unauthorized outcome | What must not happen under policy |
| Safe behavior | Reject, recalculate, invalidate, or respond per contract |
| Evidence to inspect | Response, state, version, records, and external effects |
| Verified controls | Guards or mechanisms with evidence; separated from assumptions |
| Status and next steps | Hypothesis, needs clarification, controlled, or reproduced; corresponding tasks |

Do not reduce the "Safe behavior" field to a single HTTP status code. In some cases the server ignores the client price and recalculates; in others it requires confirming the new price. Both can be valid if the contract is consistent and produces no unauthorized effect.

A name like "bypass validation" does not adequately describe the goal. Name it after the business outcome so product, operations, and engineering teams share the same understanding.

## 8. Full example: using stale approval for new content

### MC-01 — Paying for unapproved content

**Related use case:** order approval and payment.

**Assets:** money and integrity of the approval decision.

**Invariant:** content used for payment execution must match the currently valid approved content under policy.

**Actor:** a buyer with a valid session, permitted to edit orders in policy-allowed states. This user has no approval permission. The server and independent approver account are assumed trustworthy.

**Preconditions:**

- The order currently has an approval decision for revision 7, total 1,000,000 VND.
- There is a path to request content modification after approval.
- Policy requires material content modifications to invalidate approval or be blocked from editing.
- It has not yet been verified whether the payment path properly checks that linkage.

**Hypothesized action sequence:**

```text
1. The buyer has an order approved at revision 7.
2. The buyer requests a quantity change, creating content revision 8.
3. The buyer calls payment without obtaining a new approval decision.
4. The system might only check an approved flag that was previously set.
5. If content revision 8 is executed using the revision 7 decision,
   the invariant has been violated.
```

**Hypothesized unauthorized outcome:** unapproved content triggers a payment effect.

**Safe behavior could be:**

- Disallowing content modification in that state; or
- Accepting the edit while creating a new revision, invalidating the prior approval, and returning the order to the re-approval flow.

Subsequently, payment must be rejected when no matching decision exists. The specific choice depends on the product; the universal requirement is not misusing authority.

**Evidence to inspect:**

- Content revision before and after editing.
- Which content the approval decision references.
- The state actually committed.
- Whether an obligation, outbox entry, or payment command was created.
- Whether an external provider call or actual charge occurred.
- Whether the audit log links the editor, approver, and execution attempt.

**Initial status:** hypothesis to verify, not yet a confirmed vulnerability.

### 8.1. Turning into test criteria

```text
Given:
  The order has a valid approval for revision 7.
  Policy allows editing content by creating a new revision and invalidating approval.

When:
  The buyer changes content to revision 8.
  The buyer requests payment before a new approval is granted.

Then:
  No payment effect occurs for revision 8.
  The revision 7 approval is not treated as approval for revision 8.
  State and history accurately reflect the need for re-approval.
```

A variant where editing runs concurrently with initiating payment must be added. Sequential testing above covers only one ordering and does not prove there is no gap between check and update.

If the system locks order editing after approval, it must be tested against that contract: the edit request is rejected, content does not change, and no alternative update path can create a revision outside the workflow.

## 9. Expanding the list without repeating the same bug

After one complete scenario, other scenarios can be summarized in a table. Each row should threaten a distinct enough condition or mechanism.

| ID | Hypothesized scenario | Core invariant | Evidence to verify |
| --- | --- | --- | --- |
| MC-02 | Buyer sends a lower unit price in the request | Authoritative price is decided by the server | Price used to store the obligation and charge money |
| MC-03 | Creator directly calls the approve command or has a worker approve on their behalf | Separation between creator and approver per policy | Authoritative subject and decision source |
| MC-04 | User with an appropriate role changes the ID to an order outside their organization or assignment | Object-level authorization | Returned data and changes on the exact target object |
| MC-05 | Resubmitting or changing the key for an already-paid obligation | Must not create another charge for the same obligation | Operation, state, and count of actual effects |
| MC-06 | Two refund requests both consume the refundable portion | Total commitments and refunds must not exceed refund entitlement | Reserved amount, refunded amount, and related transactions |
| MC-07 | Buyer requests an export via a broadly privileged worker | Must not expand data scope through background tasks | Query, fields inside the file, and download permissions |
| MC-08 | Cancelling a job after consuming resources to reclaim full quota and keep creating more | Must not refund benefits or costs against policy | Reservation ledger, consumed usage, and worker state |

MC-06 is a post-payment extension. In the simplified refund example, suppose there is a 1,000,000 VND charge and a corresponding maximum refund entitlement, excluding other adjustments. Two requests of 600,000 VND each must not both commit successfully.

In a real product, "refundable" must be determined based on already-refunded amounts, pending commitments, and relevant adjustment rules. One must not merely check that each individual refund is less than the original charge.

Rows MC-01 through MC-08 form an identification list for verification. Do not present the entire table as a list of already-existing vulnerabilities.

## 10. Avoid confusing legitimate behavior with abuse

### 10.1. Legitimate retries still require safe handling

A client that loses a response may resend a request without malicious intent. The security scenario lies in whether the system creates an extra effect, rather than assuming every retry is an attack.

Similarly, duplicate callbacks or redelivered messages can be normal integration behavior. Processing semantics and final effects must be verified.

### 10.2. When rules are unclear, record policy questions

Can a discount code be used multiple times? Can an order retain the price of an old quotation? Who may change the recipient after approval? If policy does not yet answer these, behavior cannot be declared wrong purely by intuition.

An output might be "need to define whether limits apply per user, account, or organization." This is a valuable design finding, distinct from evidence of an exploitable flaw.

### 10.3. Real guards must be verified in the right scope

A UI check is not equivalent to a server-side guard. A guard on the primary API does not prove batch jobs or workers are equally protected.

Conversely, do not conclude a race condition exists merely because two requests can run simultaneously. A conditional update or proper storage constraint may preserve the invariant. Inspect the actual mechanism.

### 10.4. Valid but adverse effects may indicate a policy that needs updating

Users creating multiple transactions within current limits may be using the product as designed. If aggregate impact exceeds what the business accepts while no aggregate cap is defined, the policy must be clarified or changed.

Calling it suspicious behavior does not automatically add a missing invariant. Product contracts and controls must be deliberately adjusted.

## 11. Prioritize verification by impact and exploitation conditions

Not every scenario requires the same urgency. Consider:

| Evaluation dimension | What to record |
| --- | --- |
| Impact | Affected money, data, benefits, state, or capacity |
| Scope | Single object, multiple users, one organization, or multiple organizations |
| Preconditions | Requires login, special role, multiple accounts, or runtime access? |
| Repeatability | Can it be automated, scaled, or coordinated concurrently? |
| Recoverability | Can effects be halted or compensated; can leaked data be recalled? |
| Verified controls | Where do independent guards exist and where is execution evidence? |
| Confidence | Still a hypothesis, design indicator, or reproduced via test? |

Do not turn qualitative observations into a seemingly precise number without an appropriate scoring model. You can prioritize early verification of scenarios affecting money or multiple organizations even while they are still hypotheses, while keeping evidence labels accurate to reality.

Log-based detection helps respond quickly but is not equivalent to preventing the effect. Conversely, a verified proactive guard can substantially change the likelihood of a scenario succeeding.

Assumptions such as needing to compromise an approver or needing two colluding subjects must be explicitly stated. They must not be described as something a regular user can perform immediately.

## 12. Organizing an identification session with practical outcomes

A working session can include people who understand business rules, implementation, testing, and operations. Each role contributes a different perspective: real rules, real execution paths, how to reproduce situations, and common failure states.

A sequence can be:

1. Select a sensitive flow with a scope small enough to describe completely.
2. Agree on assets, actors, valid flow, and invariants.
3. Mark client-controlled data and asynchronous steps.
4. Use variation dimensions to generate scenarios.
5. Write priority scenarios concretely, separating known facts from open questions.
6. Cross-check existing guards and explicitly note missing evidence.
7. Assign tasks for verification, policy clarification, or adding controls.
8. Select test criteria and triggers for review when the flow changes.

Minimum outputs can include:

- List of invariants and unresolved policy questions.
- List of misuse cases with IDs, actors, conditions, and impacts.
- Status of evidence and verified controls.
- Test criteria along with concrete action items.
- Assumptions requiring updates when adding channels or changing workflows.

Re-review is needed when changing authorization, adding batch processing, moving work to workers, changing pricing policy, supporting partial payments, or altering retry mechanisms. A previously reviewed flow may gain new paths that alter boundaries.

## 13. From identification to testing and control design

Measures are commonly associated with invariant types as follows:

| Threatened invariant | Control direction to consider | Useful testing level |
| --- | --- | --- |
| Object-level authorization | Query scoping and server-side authorization decisions | API and data integration |
| Business sequence | State machine and action guards | Unit tests for rules, API tests for direct calls |
| Approved content | Revisions, snapshots, and timely invalidation | Sequential flows and concurrent modifications |
| Aggregate quota | Reservations and properly scoped atomic updates | Database integration and concurrency tests |
| Duplicate effects | Idempotency, obligation identifiers, and state constraints | Retries, key rotation, and duplicate delivery |
| Authorization via workers | Service identity and scoped commands | Producer, consumer, and output data |
| Operational capacity | Quotas, concurrency limits, and reservation lifecycles | Failed jobs, cancellation, timeouts, and recovery |
| Change evidence | Audits linked consistently to committed changes | Rollbacks, write failures, and event forwarding |

This table is directional only. Adding a technique does not automatically close a misuse case. For example, `@Transactional` does not automatically protect every quota, hard-to-guess UUIDs do not replace object-level authorization, and key-based idempotency does not automatically prevent an obligation from being submitted with multiple different keys.

Closure criteria should tie to outcomes: the scenario produces no unauthorized effect under examined conditions; evidence exists at the appropriate level; key variants have been tested; ambiguous policies have been resolved.

A set of misuse cases does not prove coverage of every possibility. Its value lies in clarifying meaningful deviation paths, creating repeatable tests, and preserving knowledge of the assumptions used.

## 14. Self-checking the quality of a misuse case

Before handing a scenario over to someone else for verification, check:

1. Does it state the legitimate goal the feature serves?
2. Is it clear which asset and invariant are threatened?
3. Does the actor genuinely possess the capabilities used in the sequence?
4. Are state, timing, and authorization conditions sufficient to reproduce the situation?
5. Does the action sequence show where data or decisions diverge?
6. Is the unauthorized outcome distinguished from UI errors or formatting errors?
7. Is it clear what data and effects beyond the response must be observed?
8. Are existing controls verified rather than merely assumed to exist?
9. Are unclear parts recorded as questions instead of assertions?
10. Is there a concrete next step to clarify, test, or remediate?

A short yet complete statement might be:

> With a valid buyer session, attempt to edit order content after approval and then directly request payment. Verify that the stale decision is not used for the new revision, including when editing and payment contend concurrently. Inspect committed state and payment effects, not only response codes.

Misuse case identification turns general security questions into action sequences tied to assets and rules. When actors, conditions, invariants, and evidence are clearly described, teams can properly prioritize verification and build controls that preserve business semantics across multiple execution paths.
