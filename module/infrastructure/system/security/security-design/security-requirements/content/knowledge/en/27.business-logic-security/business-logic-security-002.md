# Workflow state transition — Specifying Secure Business State Transitions

## 1. Security Goals of State Transitions

A **workflow state transition** is the movement of a business object from its current state to another state when an action or event satisfies predefined conditions.

For example, a disbursement request progresses from draft to submitted for approval, approved, executed, and completed. Each step represents distinct business conditions. If the system allows bypassing the approval step, reusing an approval for modified content, or re-executing a request, login checks on the endpoint alone are insufficient to protect the workflow.

In the security requirements specification module, the goal is to translate these risks into concrete requirements: who is allowed to do what, from which state, on which data, with what evidence, and which outcomes are accepted.

After this lesson, readers will be able to:

- Identify states, actions, guards, and business invariants.
- Write a state transition matrix with clear roles, data conditions, and effects.
- Specify handling for concurrent requests, retries, and asynchronous events.
- Link requirements to threat models, architectural decisions, and acceptance criteria.

The roles, states, and monetary thresholds in this lesson are examples of a hypothetical system. They do not replace the business processes or internal control policies of a specific organization.

## 2. Distinguishing State, Action, and Evidence

| Component | Question to Answer | Example |
|---|---|---|
| State | What stage is the object currently in? | The request is pending approval. |
| Command | What does the subject ask the system to do? | Submit for approval, record an approval, or start execution. |
| Event | What happened and which source confirms it? | The provider confirms the transaction is completed. |
| Guard | Which conditions must hold to accept the action? | Correct tenant, authorized, sufficient approvals, and execution not yet started. |
| Effect | What data or work is produced when the action is accepted? | Create an execution intent and an audit event. |
| Invariant | What must always hold across every processing path? | The creator must not self-approve their own request. |

A status string sent by the client is not evidence that the workflow completed the previous step. Similarly, an event labeled "completed" is not trustworthy if the sender, transaction identifier, and payload have not been verified.

It is necessary to distinguish:

- **Approval evidence:** who approved, under which policy they had authority, which content revision they approved, and at what time.
- **Approved state:** the system's evaluation result indicating that the evidence is sufficient to proceed.
- **Authority to execute the next step:** a separate condition for the person or service requesting the action.

Having approval evidence does not mean every subject is allowed to execute. Conversely, someone authorized to invoke the execution function must not bypass the object's conditions.

## 3. Starting from Assets, Impact, and Threat Model

Assume a multi-tenant system managing disbursement requests. Assets to protect include request content, approval decisions, execution authority, transaction outcomes, and audit trails.

| Risk Scenario | Consequence | Direction for Requirement Specification |
|---|---|---|
| Client invokes execution directly from draft | Bypasses approval controls. | Accept only permitted state transitions and validate state server-side. |
| Creator self-approves a request | Breaks separation of duties. | Enforce that the approver differs from the creator and holds the appropriate role. |
| Modifying beneficiary or amount after approval | Reuses an approval for different content. | Bind approval to content revision; material changes invalidate the approval. |
| Two operations both act on stale state | Concurrent recall and execution, or multiple executions. | Accept changes conditionally on version and ensure atomicity. |
| Retry after lost response | Creates duplicate execution intents or business effects. | Define an idempotency contract and result lookup capability. |
| Forged or out-of-order completion event | Marks completed without a valid outcome. | Verify source, transaction linkage, state, and event type. |
| Admin path or batch processing bypasses rules | Rules hold only on one endpoint. | Enforce the same invariants across all business mutation paths. |
| User from another tenant acts on a guessable ID | Modifies or reads data outside authorized scope. | Enforce tenant and object-level authorization on every action. |

The traceability chain should follow the form:

> Risk → invariant or transition guard → requirement → architectural enforcement point → test case → evidence.

Hiding buttons in the UI helps users understand the workflow but cannot enforce the full policy. Invariants must be controlled where the server accepts and commits changes.

## 4. Building a State Model with Clear Semantics

### 4.1. Example State Set

| State | Business Meaning |
|---|---|
| DRAFT | Content is being prepared; not yet eligible for execution. |
| SUBMITTED | Content has been submitted for approval, awaiting sufficient approval decisions. |
| APPROVED | Sufficient approval evidence exists for the content revision under review. |
| EXECUTING | Execution intent has been accepted; external outcome is in progress. |
| RECONCILING | Insufficient evidence to conclude the outcome; lookup or reconciliation is required. |
| COMPLETED | Trustworthy evidence confirms a successful outcome matching the content. |
| REJECTED | Approval decision rejected the request. |
| CANCELLED | Cancelled before execution acceptance under permitted conditions. |
| FAILED | Sufficient evidence to conclude the execution attempt failed per contract. |

REJECTED, CANCELLED, FAILED, and COMPLETED are terminal states for a workflow instance in this example. If the business needs to retry, a new specified action or workflow with traceability linkage is required; do not directly edit a terminal record to erase history.

A timeout or lost response does not by itself prove execution failed. When the outcome is unclear, use RECONCILING instead of defaulting to FAILED and allowing a new execution attempt.

### 4.2. Diagram of Permitted Transitions

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit for approval
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> DRAFT: recall to edit
    SUBMITTED --> APPROVED: sufficient approvals
    SUBMITTED --> REJECTED: reject
    SUBMITTED --> CANCELLED: cancel
    APPROVED --> DRAFT: recall to edit
    APPROVED --> CANCELLED: cancel before execution
    APPROVED --> EXECUTING: accept execution
    EXECUTING --> COMPLETED: confirm success
    EXECUTING --> FAILED: confirm failure
    EXECUTING --> RECONCILING: outcome unclear
    RECONCILING --> COMPLETED: reconciliation succeeded
    RECONCILING --> FAILED: reconciliation failed
~~~

The diagram illustrates paths, not full authorization or guards. Each transition needs a corresponding condition matrix. Any unspecified transition is denied by default.

Recording an additional approval may leave SUBMITTED unchanged if the required number of approvers is not yet reached. This is still a business mutation requiring authorization, version control, deduplication, and audit.

## 5. Writing Invariants Before Writing Endpoints

In this example, key invariants include:

1. Every request and related evidence belongs to the correct tenant; subjects act only within their authorized scope.
2. The creator must not generate valid approval evidence for their own request.
3. Only content approved at the matching revision may be executed.
4. No new execution intent may be created from DRAFT, SUBMITTED, or terminal states.
5. A request has only one logical execution intent; retries or redelivered messages must not create additional intents.
6. COMPLETED is set only when trustworthy success evidence matches the request and transaction.
7. Once execution is accepted, a pre-execution cancel action must not be used to pretend external work does not exist.
8. Every accepted change must produce audit evidence per policy; error handling paths must not silently bypass rules.

Invariants must apply across APIs, admin interfaces, background jobs, data imports, batch processing, and event consumers. There must not be an "internal" path that bypasses all conditions merely because the caller is a service.

### 5.1. Separating Workflow Version from Content Revision

The two version types serve different purposes:

| Value | When Does It Change? | Purpose |
|---|---|---|
| workflow_version | On every accepted business change, including recording an approval or changing state. | Detecting actions based on stale snapshots and handling concurrency. |
| content_revision | When modifying content fields that affect the approval decision. | Identifying which content has been approved. |
| approved_content_revision | When evaluating that approval evidence is sufficient for a content revision. | Binding the approval decision to the content permitted for execution. |

A state change that increments `workflow_version` does not necessarily change `content_revision`. Using a single version number for both purposes without clear semantics may cause the system to mistakenly invalidate or retain an approval.

Material fields must be enumerated, such as amount, currency, beneficiary, receiving account, and supporting documents. Do not let the client self-declare that a change is "immaterial."

### 5.2. Binding Approval to Content and Policy

In this example, requests under 100 million VND require one valid approver; 100 million VND and above require two distinct approvers. Every approver must differ from the creator.

The specification must define amount representation, comparison rules, currency, and other thresholds if any. Do not compare unnormalized values or let the client select the approval policy.

Approval evidence must bind to `content_revision` and the applicable policy version. The policy must specify validity duration and how to handle cases where an approver's authority is revoked or the policy changes. Do not assume a past decision remains valid for current execution indefinitely.

If material content changes, the request must return to DRAFT via a permitted action, and prior approvals are no longer eligible for execution. Approval history is retained for traceability, not deleted as if it never existed.

## 6. State Transition Matrix as a Business Contract

| From → To | Action and Subject | Key Guards | Required Effects |
|---|---|---|---|
| DRAFT → SUBMITTED | Creator submits for approval. | Correct tenant, authorized, content complete and valid. | Freeze submitted content revision; write audit. |
| SUBMITTED → SUBMITTED | Approver records a decision, but count is not yet sufficient. | Different from creator, valid role, no duplicate active decision. | Store evidence, increment `workflow_version`; execution not yet allowed. |
| SUBMITTED → APPROVED | System evaluates that sufficient valid decisions exist. | Enough distinct approvers for the exact `content_revision` and policy. | Store evidence set with `approved_content_revision`. |
| SUBMITTED → REJECTED | Authorized approver rejects. | Decision permitted by policy and current version. | Record rejector, reason, and evidence; terminate workflow instance. |
| SUBMITTED or APPROVED → DRAFT | Creator recalls to edit. | Execution intent not yet accepted; recall permission and matching version. | Invalidate approval for subsequent execution; preserve history. |
| DRAFT, SUBMITTED, or APPROVED → CANCELLED | Subject authorized to cancel for each stage. | Execution not yet accepted; matching tenant and version. | Record cancellation reason; prevent subsequent execution. |
| APPROVED → EXECUTING | Authorized execution subject. | Approval still valid, content matches, all execution conditions met. | Create one logical execution intent, record audit and processing message. |
| EXECUTING → RECONCILING | Processing service cannot conclude outcome. | Tracked execution attempt exists and final outcome evidence is missing. | Retain execution attempt ID; do not create a new attempt on timeout. |
| EXECUTING or RECONCILING → COMPLETED | Service processes trustworthy evidence. | Verifiable source, matches transaction, amount, currency, and beneficiary per contract. | Store success evidence and business outcome. |
| EXECUTING or RECONCILING → FAILED | Service processes evidence concluding failure. | Evidence sufficient to exclude unclear outcome per contract. | Store conclusion and basis; do not automatically reopen workflow. |

The phrase "authorized to cancel" in real documentation must be expanded into specific roles and conditions per state. Do not let an ambiguous matrix cell become a universal cancel permission for everyone.

Guards must rely on server-side data and trustworthy policy sources. Object permissions, action permissions, current state, content, and version must be checked together; knowing an object ID does not prove authority to modify it.

## 7. Preventing Race Conditions and Stale-State Updates

### 7.1. The Check-Then-Update Problem

An error-prone approach is reading the `APPROVED` state, checking permissions, and then updating to `EXECUTING` in a separate step without protecting data between the two steps. In the gap, the creator may have already recalled the request to `DRAFT`.

Requirements must enforce that checks on state, version, and transition-deciding data remain valid at the time the change is committed. Locks, conditional updates, version control, or equivalent mechanisms may be used; the implementation must be proven via concurrency tests.

Example of two commands both using `workflow_version` 17:

~~~text
Current: APPROVED, workflow_version = 17

Command A: recall to edit, based on version 17
Command B: start execution, based on version 17

If A commits first:
  state becomes DRAFT, version becomes 18
  B must not execute based on the version 17 snapshot

If B commits first:
  state becomes EXECUTING, version becomes 18
  A must not proceed with pre-execution cancel or recall
~~~

Two distinct commands must not both produce conflicting invariant-breaking outcomes from the same version. Retrying the same already-accepted command is a separate case requiring an idempotency contract.

### 7.2. The Unit of Change Must Encompass Related Data

When starting execution, updating state alone without creating the processing intent can leave the object stuck. Conversely, emitting a processing message before the state update commits can launch work for a failed transition.

Pseudocode illustrating a local unit of work:

~~~text
within an appropriate transaction boundary:
  fetch object by trusted tenant and request identifier
  verify current permissions per action policy

  if the same command was already processed:
    verify payload matches and permission to read current result
    return receipt per contract, perform no new effects
  else:
    verify workflow_version and current state
    evaluate guards on authoritative data
    compute new state, evidence, and effects to record
    persist business mutation
    persist deduplication receipt
    persist mandatory audit
    persist asynchronous processing intent if the action requires it

after transaction commits:
  deliver persisted intent to processing component per contract
~~~

This is a semantic description, not a library API. If authorization is provided by an external service, define the authorization evaluation point, acceptable revocation lag, and how that decision binds to the command. A lock on a business record does not automatically make authorization decisions across all systems strictly synchronous.

Persisting intents and delivering messages can use a pattern such as a transactional outbox. Writing the intent in the same transaction does not mean the message is delivered only once; consumers still need deduplication and outcome tracking.

### 7.3. Do Not Use Local Rollback to Interpret External Effects

A local database transaction cannot automatically undo an operation already accepted by an external system. Once executed, refunds or compensations require a separate workflow, separate permissions, and separate evidence.

Do not transition `COMPLETED` back to `APPROVED` to "redo," do not delete execution traces, and do not set `CANCELLED` to hide an external transaction that is still running. Such operations cause state to no longer reflect business reality.

## 8. Retries, Duplicate Messages, and Late Outcomes

### 8.1. Idempotency Contract for Commands

A command may be resent because the client lost the response, a proxy disconnected, or a background job retried. The specification must state:

- Key scope: tenant, object, action type, and information needed to distinguish commands.
- How equivalent payloads are determined using a server-controlled canonical representation.
- Same key with different payload must be handled as a conflict.
- Receipt retention duration and behavior after expiration.
- Returned result when the first command committed but the client did not receive it.
- Permissions to check before returning the stored receipt or result.
- How to ensure the deduplication receipt is not decoupled from the business effect.

A retry of the same command may carry the old `expected workflow_version` because the first command already incremented the version. The contract must recognize the matching receipt before concluding it is a new command based on stale state. However, stored data must not be returned to someone who no longer has read permission.

Using a new key for the same object must not bypass guards. If the object is already `EXECUTING` or terminal, a new execution command must still be blocked per the state model.

### 8.2. Events from External Systems

A callback or outcome message must be treated as untrusted input until verified:

1. Sender authenticity and message integrity via the approved mechanism.
2. Provider, transaction, and related execution intent identifiers.
3. Tenant and object derived from server-managed bindings.
4. Outcome attributes must match, such as amount, currency, and beneficiary.
5. Uniqueness or duplicate processing rules.
6. Whether the current state permits that event type.

Do not use tenant or ID from the payload as the sole basis for selecting the record to update. Reconcile against the execution intent recorded by the system.

If the same completion event is received again, the system must not produce additional effects. If already `COMPLETED` and a stale event arrives stating "in progress" or a transient error, do not automatically regress the state.

Conflicting or mismatched events must be logged and routed to a reconciliation process. Do not pick outcomes solely by message arrival order if that order does not prove business sequence.

### 8.3. Unclear Outcomes Require Dedicated Handling Deadlines

When response is lost from the execution provider, `RECONCILING` indicates a lack of conclusive evidence. Define lookup methods, check intervals, intervention permissions, and alerting deadlines.

For example, if an object stays in `RECONCILING` for over five minutes, the system raises an alert within the next 60 seconds. This is an illustrative monitoring threshold; passing five minutes does not automatically become evidence to transition to `FAILED`.

If the external party supports deduplication, bind the reused identifier to one business intent. If that capability does not exist, there must be retry limits and outcome determination mechanisms before retrying. Do not claim external effects occur only once merely because internal messages are deduplicated.

## 9. Sample State Transition Requirements

### SR-WF-001 — Permitted Transition Set and Default Deny

The server accepts only actions and transitions declared in the approved business model. Undeclared transitions must be rejected without modifying data or creating execution work.

Clients must not arbitrarily set the target state via generic field updates. This rule applies to APIs, batch processing, admin interfaces, and background jobs.

Acceptance evidence includes testing permitted transitions and step-skipping transitions such as `DRAFT` to `EXECUTING` or `COMPLETED`, including via update paths other than the main UI.

### SR-WF-002 — Action Permissions and Object Scope

Each command must check tenant, object access permissions, action permissions, and separation-of-duties conditions per active policy.

Tenant and subject sources must be established from trusted context. Client-declared values must not expand permission scope. Policies regarding permission decision validity and revocation lag must be documented.

Evidence must include unauthorized accounts, accounts with revoked permissions, and accounts from other tenants. Rejection responses must not disclose business content outside authorized scope.

### SR-WF-003 — Approval Bound to Exact Content Revision

Each valid approval evidence item must bind to the subject, `content_revision`, and policy used for evaluation.

In the example, thresholds under 100 million VND require one approver; at or above that threshold require two distinct approvers. The creator must not be counted in the approver set. Two records or two submissions from the same subject must not count as two people.

Modifying material fields must follow the recall-to-edit action or an equivalent specified action, invalidating prior approvals for the new content. Approved content must not be edited directly while preserving execution eligibility.

Evidence must include exact threshold boundaries, modifying the amount, changing the beneficiary, and resubmitting an approval decision by the same person.

### SR-WF-004 — Concurrency Control and Atomic Commit

Each new command that modifies business state must carry or use an appropriate version basis. State, version, and guards on business data must remain valid when changes commit.

Related changes including state, approval evidence, command receipt, mandatory audit, and execution intent must be kept consistent via a transaction unit or equivalent proven mechanism.

When recall and execution compete on a version, both conflicting effects must not be accepted. The losing command must not emit execution messages or leave partial changes.

### SR-WF-005 — Single Logical Execution Intent and Safe Retries

Each request in the example has only one logical execution intent. Retries of the same command within the receipt retention window must map to the initial command's outcome without creating additional intents.

In the example, deduplication receipts are retained for at least 24 hours from command acceptance. After the retention period, if no receipt remains, the system returns current state per read permissions and lookup contract; it must not automatically re-execute the command merely due to a missing receipt.

Even after receipt expiration, state-based guards and unique constraints on the execution intent must still prevent creating a second intent for the same request. Transport-layer deduplication does not replace business invariants.

### SR-WF-006 — Outcome Verification and Unclear State Handling

Only authorized sources and evidence matching the stored intent may transition the object to `COMPLETED` or `FAILED`.

Lost responses, timeouts, or transient errors are insufficient to prove `FAILED`. Cases lacking conclusive basis must be tracked in `RECONCILING` per contract.

Duplicate, late, or conflicting events must be handled per policy without regressing terminal states or launching new execution. Manual intervention requires separate permissions and evidence, not direct updates that bypass controls.

### SR-WF-007 — Audit and Decision Reconstruction

Every accepted change must leave evidence of object, tenant, action, before and after state, before and after version, subject, timestamp, policy, and related evidence links.

Mandatory audit must be stored consistently with the business change per approved mechanism. If the central audit channel is unavailable, completion is allowed only when a fallback durable storage mechanism satisfies policy.

Rejections must record appropriate reasons for investigation without leaking secrets. Audit records must not contain tokens, passwords, or unnecessary full sensitive payloads.

## 10. Business-Targeted Test Matrix

| Test Group | Scenario | Outcome to Prove |
|---|---|---|
| Happy path | Create, submit, gather sufficient decisions, execute, and receive outcome. | Each step satisfies guards; evidence binds to exact object and content. |
| Step skipping | Invoke execution directly from `DRAFT` or self-send `COMPLETED` state. | No state change, no intent created, and no external effects generated. |
| Separation of duties | Creator self-approves or one approver submits multiple times. | Does not satisfy eligibility via invalid decisions or duplicate subjects. |
| Content modification | Recall, change beneficiary, then attempt to reuse old approval. | New content not eligible for execution; old history remains but cannot be misused. |
| Race condition | Recall and execution both use the same `workflow_version`. | Only one new change commits; no partial effects from the losing command. |
| Retry | Drop response after command commits, then retry with same key. | Returns receipt per contract; no second intent created. |
| Key conflict | Reuse key with different payload. | Rejects conflict; does not turn new content into old command's outcome. |
| Tenant and permissions | Use subject from another tenant or with revoked permissions. | No changes, no unauthorized reads of data or receipts. |
| Outcome events | Send duplicate, late, mismatched transaction, or unverified source events. | No false completion, no state regression, and no re-execution. |
| Partial failure | Inject failure before commit or before delivering stored message. | No state missing an intent; persisted work is safely reprocessed. |
| Reconciliation | Lose outcome then receive late success evidence. | `RECONCILING` resolves properly; no new execution attempt due to timeout. |

Example concurrency scenario:

~~~gherkin
Feature: Recall and execution cannot both win on the same version

  Scenario: Two distinct commands both rely on the approved version
    Given a request in tenant A is APPROVED at workflow_version 17
    And the approval matches the current content_revision
    And the creator has recall permission and the executor has execution permission
    When recall and execution commands race on version 17
    Then at most one new business change commits from that version
    And if recall wins, no execution intent exists
    And if execution wins, pre-execution recall is rejected
    And the unaccepted command leaves no partial effects
    And audit is sufficient to determine the committed decision
~~~

Concurrency tests must control the intersection between reading data, evaluating conditions, and committing. Simply sending two sequential requests and seeing success does not prove race coverage.

Evidence must be verified in business data, processing intents, and external outcomes in the test environment, rather than comparing response codes alone. For simulated external systems, document model limitations; simulation does not automatically prove all real provider behaviors.

## 11. Audit and Recovery Without Losing Business Truth

Audit must answer: who requested the action, based on what content, what the system checked, which decision committed, and which effects are pending or completed.

Do not log merely "update succeeded." Two requests with the same final state may have completely different histories, such as passing all approvals versus being directly edited by an admin tool.

Distinguish between:

- **Rejected command:** no business change, though an investigation trail may be needed.
- **Committed command:** change and mandatory evidence recorded.
- **Delivered message:** processing component received the work; does not prove effect completion.
- **Confirmed effect:** business outcome evidence exists per contract.
- **Unclear outcome:** requires reconciliation; must not be interpreted as not executed.

When restoring data from an older backup, the system may revert to a state not reflecting external effects that already occurred. Before resuming processing, reconcile intents, transactions, and evidence to avoid re-execution.

Corrective tools must use authorized business actions with audit. If administrative exceptions are needed, the specification must state who may use them, conditions, additional evidence, and monitoring mechanisms. There must be no "arbitrary status edit" permission merely because the operator is an administrator.

## 12. Common Specification Pitfalls

| Insufficient Statement | Missing Element | How to Clarify |
|---|---|---|
| "Only authorized users can change state." | Missing source state, guards, or object permissions. | Write a matrix of subject, action, state, and data conditions. |
| "Hide the execute button until approved." | APIs and other paths may still accept it. | Enforce server-side across all mutation paths. |
| "Two approval records are enough." | Two records could be from the same person or for different content. | Count distinct subjects and match content revision. |
| "Once APPROVED, it can execute." | Content, evidence validity, or permissions may have changed. | Re-evaluate execution conditions per policy. |
| "Check state then update." | Concurrency gap exists. | Bind check and commit with an appropriate atomic mechanism. |
| "On timeout, mark FAILED and retry." | External effect may have occurred. | Use unclear state, execution identity, and reconciliation. |
| "Message delivered once so cannot duplicate." | Retries or cross-system failures can duplicate effects. | Specify idempotency and invariants at each boundary. |
| "Last received event is the latest truth." | Messages may arrive out of order or be untrustworthy. | Verify source, content, state, and reconciliation rules. |
| "Admins can edit directly to resolve incidents." | May bypass separation of duties and lose history. | Define specific remediation workflows, permissions, and audit. |

## 13. Maintaining Requirements Across the Development Lifecycle

During business analysis, define the meaning of each state, terminal conditions, and non-skippable steps. During threat modeling, include post-approval content modification, race conditions, replay, forged events, and administrative paths.

During design, link each SR-WF requirement to authorization checks, data transactions, command receipts, processing intents, and outcome consumers. During development, centralize business rules or apply a consistent mechanism so processing paths do not interpret them differently.

During acceptance testing, verify both happy paths and disallowed transitions, concurrent mutations, and partial failures. During operations, monitor stuck objects, prolonged `RECONCILING`, unprocessed intents, and administrative interventions.

Every state or policy change requires re-evaluating the matrix and evidence. Adding a "fast-track approval" path, changing monetary thresholds, or allowing beneficiary edits after approval can invalidate prior tests.

Practice exercise: design a refund workflow with request, approval, execution, and confirmation steps. List the invariants, transition permissions, material fields, handling of two competing commands, retry after lost response, and late success events. For each requirement, state one risk, one architectural enforcement point, and evidence sufficient to determine pass or fail.
