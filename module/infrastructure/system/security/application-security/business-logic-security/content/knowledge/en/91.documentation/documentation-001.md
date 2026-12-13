# Business rule catalog

In the **Documentation** chapter of the business logic protection module, a **business rule catalog** is a structured catalog describing what the system must allow, deny, or always keep true when executing business operations. The catalog helps product, development, testing, and operations teams agree on the answer to: **who is allowed to do what, on which object, in which state, with what data, and under what conditions?**

A statement like "refund only when valid" is not enough to prevent abuse. A caller might use the right account on the wrong order, change the amount after approval, call the execution step directly, resend the same request, or exploit two concurrent workers. The catalog must express business invariants, object-level authorization, state machine, transactions, and idempotency clearly enough that all processing paths can enforce them consistently.

This lesson uses an approval-based refund system as a composite example. The illustrative states, identifiers, permissions, and amounts are choices of the learning model; actual rules must be confirmed with an authorized business owner. The goal of the catalog is to create a verifiable contract that is traceable to implementation, evidence, and tests.

## 1. What problem does this catalog solve?

### 1.1. Scattered rules create enforcement gaps

A system might currently keep parts of the same rule in multiple places:

- The UI hides the refund button for employees without permission.
- The API checks the role but does not check which tenant the order belongs to.
- The worker only sees `APPROVED` without knowing which version the approval approved.
- The database prevents duplicate records of one type but does not prevent two transactions at the provider.
- Tests only verify the valid flow, without cases for changing the amount or running concurrently.
- A runbook allows operations to modify state without specifying the conditions and permissions that apply.

The catalog gathers the **canonical meaning of a rule** into a managed place, and then points out where it must be enforced. Writing rules in documentation does not automatically make the system secure; value emerges when there is a verifiable link between the documentation and the behavior of every entry path.

### 1.2. Distinguishing rules from related documentation types

| Artifact | Answers the question | Example |
|---|---|---|
| Business rule | What must be true? | The executed refund content must match the approved snapshot |
| Policy parameter | What value applies within what scope? | Group approval limit, approval validity period |
| State machine | Which state transitions are allowed? | Execution may be accepted only from `APPROVED` |
| Technical design | How is the rule protected? | Checking version and reserving funds within a database transaction |
| API contract | What does the caller send/receive? | Request fields, result codes, and how to look up an intent |
| Runbook | How does an operator handle a situation? | Reconciling an intent with an undetermined outcome |
| Testing | What evidence shows the implementation upholds the rule in a specific scenario? | Changing the amount after approval is blocked without issuing a money command |

These documents can reference one another but do not replace one another. An endpoint returning `409` does not yet describe the business reason; a unique constraint also does not say who has permission to create that business operation.

## 2. Classifying rules before writing

### 2.1. Common rule categories needed

| Category | Statement form | Example |
|---|---|---|
| Business invariant | Must always hold in the model's published states | Total refunded plus reserved does not exceed the order's refund limit |
| Object-level authorization | Subject is permitted for action on resource within a defined scope | Tenant A staff cannot execute a refund on a tenant B order unless cross-tenant permission is explicitly specified |
| Precondition | Must be true before a specific step | Valid approval exists for the exact snapshot when accepting execution |
| State transition | Where the current step may go and under what conditions | `APPROVED → EXECUTION_PENDING` after reservation succeeds |
| Content immutability | Which fields must not change from a certain milestone onward | Execution payload does not change after acceptance |
| Deduplication | How the same identity/request is reprocessed | Same key and same payload returns the same accepted intent |
| Recording and reconciliation | How an occurred outcome must be reflected | Provider success must be linked to the corresponding internal posting |
| Authorized exception | When a different processing workflow may be followed | Adjusting a discrepancy through a separate operation with approval and audit |

A rule may relate to multiple categories, but it should have one primary assertion so pass or violation is easy to determine. Separating "who is allowed to approve" from "what content the approval approves", and then linking the two rules, is clearer than merging every condition into one long paragraph without distinct checkpoints.

### 2.2. Do not just list input validations

`amount > 0` is necessary but not sufficient to protect the refund operation. The catalog must also answer where the amount comes from, whether it has the right currency, whether sufficient limit remains, whether it has been approved, and whether an effect was already created previously.

Similarly, request data containing `tenantId`, `unitPrice`, or `approved=true` does not make them authoritative sources. The rule must specify where the system reads the object's tenant, the accepted price, or the approval decision from, and how conflicts are handled.

## 3. Structure of an implementable rule entry

### 3.1. Fields that should be described

| Field | Content to write |
|---|---|
| ID and name | Durable identifier, name expressing one primary assertion |
| Purpose/risk | Abuse or discrepancy prevented by the rule |
| Canonical statement | Mandatory condition, avoiding vague words like "valid" or "appropriate" unless defined |
| Scope | Tenant, object type, action, channel, and genuinely permitted exceptions |
| Authoritative data | Sources of identity, amount, currency, ownership relation, policy, and approval |
| Evaluation point | At creation, approval, execution acceptance, command dispatch, or result recording |
| Conditions and outcomes | What to do on pass, fail, or unknown; what effects are allowed to occur |
| Concurrency boundary | Which data must be checked/updated atomically; assumptions regarding external systems |
| Enforcement points | API, service, worker, database, or operational tools that must uphold the rule |
| Evidence | Data fields and links needed to verify the decision/change |
| Tests | Related valid, abuse, replay, interruption, and race cases |
| Change management | Business owner, maintainer, version, effective milestone, status, and superseding rule |

Not every entry needs a long paragraph in every field. Shared definitions may be referenced, as long as the reader knows exactly which definition and which version apply. IDs should remain stable when display names or chapter positions change; superseded rules should retain history instead of erasing all traces.

### 3.2. Write scopes narrow enough to prevent arbitrary interpretation

Compare two ways of writing:

> Only authorized people may issue refunds.

> When accepting `REFUND_EXECUTE`, the effective identity must have execution permission on the order belonging to the corresponding tenant; the system determines this relationship from authoritative data and a valid delegation chain. A violation rejects acceptance and creates no reservation or dispatch job from that request.

The second formulation specifies the action, object, evaluation point, source, and consequence. If cross-tenant operations or delegation are supported, it must point to the specific rule permitting them; do not use an `admin` flag as an unbounded exception.

### 3.3. Distinguish failed conditions from unknown conditions

For example, a provider timeout is an unknown outcome, which differs from the provider confirming final failure for that exact intent. Not finding a role history record also differs from having evidence that the role was prohibited at the milestone under evaluation.

The catalog needs to describe behavior for indeterminate states: whether to hold the reservation, whether retry is allowed, which identity to query by, and when to enter an exception workflow. If there are only "success/failure" branches, the implementation team can easily pick a branch that breaks money invariants or grants excessive permission.

## 4. Defining terminology and the model before cataloging

### 4.1. Non-interchangeable identities

```text
tenant + order:         scope and source object
refund intent:         durable refund intent
contentVersion:        version of business content requiring approval
stateVersion:          version used to protect state/concurrency updates
approval:              decision approving a specific snapshot
attempt:               an attempt to process an accepted intent
idempotency key:       deduplication key within a defined operation scope
provider transaction:  external effect, scoped to provider/merchant
posting group:        internal accounting group for a business effect
```

`contentVersion` and `stateVersion` are not by default the same field. Incrementing a version due to a callback updating state does not necessarily change the approved content. If a project uses one shared version, the catalog must state how approval is bound so edits are neither wrongly invalidated nor missed.

`traceId` aids observability but does not replace business identity: retries, callbacks, and workers often have different traces. A provider transaction ID may also only be unique within one merchant account, so scope is part of the linkage.

### 4.2. Illustrative state machine

| State | Meaning | Primary transitions in the model |
|---|---|---|
| `DRAFT` | Content has not yet been submitted for approval | `SUBMITTED` or `CANCELLED` |
| `SUBMITTED` | Waiting for an approval decision | `APPROVED`, edit content back to `DRAFT`, or `CANCELLED` |
| `APPROVED` | Has approval for specific content | `EXECUTION_PENDING`, edit content back to `DRAFT`, or `CANCELLED` |
| `EXECUTION_PENDING` | Execution snapshot accepted, reservation held; final outcome not yet recorded | `SUCCEEDED` or `FAILED_FINAL` when contract-compliant evidence is sufficient |
| `SUCCEEDED` | Effect succeeded and corresponding internal posting applied | Do not rewrite history to revert to a pre-execution state |
| `FAILED_FINAL` | Final failure confirmed and reservation handled per contract | Do not reuse this state to arbitrarily send a new money command |
| `CANCELLED` | Cancelled before execution acceptance under this model | Do not issue a refund command from a cancelled record |

The model groups cases where a command has been sent with an unclear outcome into `EXECUTION_PENDING`; a real system may add finer-grained states. A `REVIEW` flag or exception work item does not erase the financial state or the reserved amount.

Editing a significant business field before execution increments `contentVersion`, transitions back to `DRAFT`, and prevents the old approval from authorizing the new content. After execution acceptance, the payload is immutable; changing or correcting consequences must go through a separate workflow, not by changing the amount on an already accepted command.

### 4.3. At what point are permissions and approvals evaluated?

In this example, caller permissions, approval validity, and snapshot binding are checked at **execution acceptance**, in the same transaction protecting the reservation. The worker executes the accepted snapshot; a requester's role change after that milestone does not automatically rewrite the past decision. Operational restrictions that must be checked before dispatch, if any, must be documented as separate rules.

This is a contract choice of the model, not a default for every business workflow. A system requiring permission revocation to stop unsent commands must clearly describe the effective milestone, how the worker checks it, and how races with external dispatch are handled. One cannot simply write "always check permissions" and let each component choose a different time.

## 5. Sample catalog for a refund workflow

### 5.1. List of rules and primary scope

| ID | Primary statement | Enforcement milestone |
|---|---|---|
| `BLS-REF-001` | An action may only be performed on an object for which the effective identity has permission within the allowed tenant/delegation scope | Corresponding create, edit, approve, execution acceptance, and exception handling actions |
| `BLS-REF-002` | The approver satisfies role/limit permissions and the workflow's separation of duties | When approving a snapshot |
| `BLS-REF-003` | The snapshot accepted for execution matches the content and version with a still-valid approval | When accepting execution |
| `BLS-REF-004` | Accepting and recording refunds preserves the order's limit invariant | Transactions modifying reservations and refunded totals |
| `BLS-REF-005` | State transitions follow the state machine only; an accepted payload cannot be modified | All state/content update paths |
| `BLS-REF-006` | Repeated processing does not create additional intents or effects beyond the contract of the same business operation | Acceptance API, worker, callback, retry, and reconciliation |
| `BLS-REF-007` | Outcomes are recorded from evidence matching the right identity and content, without duplicate application or masking discrepancies | Recording provider results, posting, and exception handling |

This is a small set to illustrate structure, not an exhaustive list for every payment system. General conditions such as positive amount, supported currency, still-valid payment source, and well-structured input data also need appropriate definitions and links in a real catalog.

### 5.2. Two rules cannot substitute for each other

An employee with permission on an order still cannot use an approval for 40,000 VND to execute 400,000 VND: `BLS-REF-001` does not replace `BLS-REF-003`.

An amount within the limit may still lack approval: `BLS-REF-004` does not replace `BLS-REF-003`. A balanced posting group also does not prove the command was properly authorized: `BLS-REF-007` does not replace permission and approval rules.

Links between rules express conditions that must be satisfied simultaneously, rather than turning one passing check into a reason to skip the remaining checks.

## 6. Deep specification: binding approved content

### 6.1. `BLS-REF-003` in structured form

The following YAML is an example of documentation content for a rule, not a mandatory schema for every project:

```yaml
ruleId: BLS-REF-003
title: Execution snapshot must match approved content
ruleVersion: 1
status: ACTIVE
businessOwner: Role responsible for refund policy
technicalOwner: Team responsible for refund service
appliesTo:
  action: ACCEPT_REFUND_EXECUTION
  channels: [customer_api, admin_api, batch, internal_service]
evaluationPoint: Execution acceptance transaction
authoritativeInputs:
  - Intent and contentVersion from the business data store
  - Approval snapshot and cancellation/validity history
  - Evaluation time per the service's time contract
requiredConditions:
  - Approval belongs to the right tenant and intent
  - Approval approved the exact accepted contentVersion
  - Order, payment source, amount, and currency match the approved snapshot
  - Approval is still valid and not cancelled at the evaluation milestone
onPass:
  - Allow continuing to other mandatory checks
onFail:
  - Reject execution acceptance
  - Do not create a reservation or execution outbox from this request
onUnknown:
  - Do not accept execution while mandatory approval cannot be verified
concurrencyBoundary:
  - Version check and snapshot acceptance within the same transaction mechanism
  - Races between editing or cancelling approval must have a clear decision ordering
evidence:
  - Intent identity and contentVersion
  - Approval identity and approved snapshot
  - Check decision and evaluation timestamp
  - Execution snapshot along with committed reservation/outbox if accepted
tests:
  - TC-REF-003-A
  - TC-REF-003-B
  - TC-REF-003-C
```

The owner roles in the example need to be mapped to actual responsible individuals/teams. Test IDs must link to existing tests or be marked as unimplemented; a list of IDs by itself does not prove coverage.

### 6.2. Table of examples and counterexamples

| Approval | Acceptance request | Rule outcome |
|---|---|---|
| Intent v3, 40,000 VND, right order, still valid | Same v3 and same content | Passes this rule; must still check permissions, limits, and state |
| Intent v3, 40,000 VND | Intent v4, 400,000 VND | Fails; creates no reservation/execution outbox |
| Intent v3, 40,000 VND | 40,000 VND but different order or payment source | Fails even though amounts are equal |
| Intent v3, valid in an earlier read but cancelled before acceptance milestone | Same content | Fails per contract-defined commit/check ordering |
| Mandatory approval cannot be read | Request declares `approved=true` | Cannot be verified; do not use request flag instead of evidence |

Do not check only a fingerprint without defining which fields participate and how they are normalized. If a fingerprint is used for the snapshot, there must be canonicalization rules, a version, and the ability to trace back to the content; a fingerprint does not itself prove the approver had authority.

## 7. Specifying limits, transactions, and idempotency

### 7.1. `BLS-REF-004`: limits are concurrency-scoped rules

Let `R` be the total permitted refund limit of an order in the same currency, `F` be the total recorded as successfully refunded, and `P` be the total reserved for intents without a final outcome:

```text
F >= 0
P >= 0
F + P <= R

Accepting a new amount A:
    A > 0
    F + P + A <= R
    P_new = P + A

Recording success for reserved amount A:
    F_new = F + A
    P_new = P - A

Recording final failure for amount A:
    F_new = F
    P_new = P - A
```

Updates may be applied only once for the corresponding intent in this design. Data read to evaluate limits and modify reservations must have a transaction/concurrency mechanism protecting the entire relevant order scope, not just locking the new intent individually.

If an order has `R = 100,000`, `F = 30,000`, `P = 40,000`, the available amount is 30,000 VND. Two workers must not both accept two new 20,000 intents merely because each worker previously read 30,000 remaining. The catalog must state the mandatory outcome: only an eligible amount may be accepted, and any unaccepted attempt creates no separate reservation or money command.

Moving a reservation to refunded within the same local transaction keeps the sum `F + P` unchanged. If the ledger or reservation resides in another service, the handoff protocol, durable work, and per-stage invariants must be specified. A transaction in one service does not automatically encompass the provider or ledger service.

Amounts must have an exact representation and a defined unit/currency. Do not sum across currencies or use floating-point numbers to evaluate limits. The rule must also identify the source of `R` and which paths may modify `R`, so a limit adjustment operation does not bypass concurrency protection.

Cases where the provider has already created an out-of-contract effect must be recorded truthfully and routed to exceptions. Do not omit a transaction from the ledger or alter the amount just to make internal formulas still appear valid. Invariants are what the system must protect and detect violations of, not a reason to hide evidence of an occurred violation.

### 7.2. `BLS-REF-006`: explicitly defining what "the same request" means

An illustrative idempotency contract for the acceptance step:

| Component | Rule in the example |
|---|---|
| Key scope | Tenant + acceptance operation type + idempotency key |
| Bound content | Intent identity, contentVersion, order, payment source, amount, currency, and defined decision-affecting fields |
| Same key, same content | Return/look up the same acceptance outcome or same intent per contract; create no new reservation |
| Same key, different content | Report conflict; do not silently accept an alternative intent or payload |
| Two concurrent requests | Only one acceptance decision for that scope commits; the other reads the outcome or receives the contract-defined response |
| Looking up old outcomes | Still check object access permissions; knowing a key does not grant permission to view data |
| Protection retention | Explicitly state key/identity retention policy and behavior when deduplication evidence is no longer sufficient |

Do not use order ID as the unique key for all refunds if the business allows multiple partial refunds. Nor should a new key be treated as proof that a new business intent is permitted. The durable `intentId` and approval/limit rules continue to protect the business operation beneath the request layer.

For the provider, the catalog must reference the exact idempotency scope and retention of the adapter contract. Keeping the same key string after the protection period expires does not guarantee the command will not create a new effect. When a prior outcome is undetermined and conditions for safe retry are absent, the model must keep an unfinished state, reconcile, or escalate to an exception instead of issuing a replacement command.

### 7.3. `BLS-REF-007`: recording must be grounded and deduplicated

Recording results requires verifying provider/merchant scope, business reference or linked identity, amount, currency, and meaningful status per contract. A source-authenticated callback does not automatically prove the content matches the intent; a stale notification must not pull a succeeded state backward to in-progress.

When recording success in a local database model, the business posting group, reservation transition, and state update must be protected transactionally alongside identity constraints. A posting group may contain multiple debit/credit lines; do not wrongly specify that each refund always has only one ledger line.

If there are two successful provider transactions for an intent allowed only one refund, the rule must require full discrepancy detection. Do not simply take the latest transaction or delete a line to make reports "match." Adjustments/compensations are separate business operations with their own permissions, reasons, audit, and deduplication.

## 8. Mapping rules to enforcement points

### 8.1. A list of rules requires multiple defense points

| Processing path | Primary responsibility in the model |
|---|---|
| Create/edit intent | Verify object permissions; obtain authoritative data; increment contentVersion and invalidate reuse of old approval when content changes |
| Approve | Check approver permissions/limits, separation of duties, and approved snapshot |
| Accept execution | Atomically check permissions, approval, state, version, idempotency, and reservation by scope |
| Dispatch worker | Use accepted payload; preserve identity/idempotency; apply pre-dispatch restriction rules if contract-specified |
| Callback/result lookup | Authenticate appropriate source, match right identity/content; record idempotently without invalid state regression |
| Reconciliation job | Find missing/conflicting items, record verified effects with proper authority; do not create new money intents autonomously |
| Admin API/batch/ops tools | Uphold corresponding conditions or go through specified exception workflows; no generic bypass path |
| Database | Protect uniqueness, relationships, and atomic changes per design; does not replace the full business authorization policy |

Hiding buttons or validating on the client only supports UX. Mandatory rules must be enforced at authoritative system boundaries, including non-UI paths.

The catalog should point to findable components/commands/schema constraints or code regions, rather than embedding a full copy of the implementation. If a component is renamed or split into a service, update the link while preserving the meaning of the rule ID.

### 8.2. Explicitly noting rule groups requiring an atomic decision

Pseudocode for the acceptance step in one database:

```text
BEGIN TRANSACTION
    check_permissions_and_object_scope()
    read/lock_or_check_version_by_protected_scope()
    process_idempotency_key_and_compare_locked_content()
    verify_state_and_approval_snapshot_still_eligible()
    check_limit_and_create_reservation_exactly_once()
    lock_immutable_execution_payload()
    write_outbox_and_durable_decision_evidence()
COMMIT

worker processes committed work only
```

This is a logical boundary to implement, not a claim that a single lock type suits every schema. When an approval is cancelled or an intent is modified concurrently, the system must re-check required data at the time the decision is applied; having read valid data at the beginning of the request is not enough.

Do not hold a database transaction open across network calls just to make steps look sequential. Communication outside the transaction needs its own protocol for durable data, retries, unknown outcomes, and reconciliation. The catalog must specify which parts are locally atomic and which must converge under stated conditions.

### 8.3. Evidence enabling verification of catalog enforcement

Depending on the rule, it must be possible to link intent/contentVersion, approval snapshot, permission/policy version decision, committed reservation/outbox, attempt, provider transaction, and posting. An `ALLOW` or `SENT` log does not by itself prove the whole business chain is valid.

Keep requester, approver, worker, and exception handler identities separate. If denials must be recorded, specify an evidence path that is not lost when a business transaction rolls back. Collect enough to verify decisions while limiting secrets and unnecessary personal data.

## 9. Turning the catalog into tests with clear oracles

### 9.1. Linking rule IDs to test examples

| Test ID | Primary rule | Scenario and oracle |
|---|---|---|
| `TC-REF-001-A` | `BLS-REF-001` | Tenant B subject acts on tenant A order outside any permitted delegation: blocked, no state change/effect from that attempt |
| `TC-REF-002-A` | `BLS-REF-002` | Creator self-approves when workflow prohibits it: no valid approval created and cannot proceed directly to execution |
| `TC-REF-003-A` | `BLS-REF-003` | Approval matches v3 and 40,000, other conditions met: accepts exact snapshot and reserves properly |
| `TC-REF-003-B` | `BLS-REF-003` | Approved v3 40,000, edited to v4 400,000 then old approval reused: execution rejected, no 400,000 command created |
| `TC-REF-003-C` | `BLS-REF-003`, `BLS-REF-005` | Edit/cancel approval races with acceptance: only outcome consistent with valid decision ordering commits |
| `TC-REF-004-A` | `BLS-REF-004` | Two 20,000 intents contend for 30,000 available: both cannot be accepted; total limit remains valid |
| `TC-REF-005-A` | `BLS-REF-005` | Edit amount after `EXECUTION_PENDING`: accepted payload unchanged, no command dispatched with new amount |
| `TC-REF-006-A` | `BLS-REF-006` | Resend same key/same payload: same intent, no increase in reservation or out-of-contract effects |
| `TC-REF-006-B` | `BLS-REF-006` | Same key/different payload: conflict reported, no replacement intent silently spawned |
| `TC-REF-007-A` | `BLS-REF-007` | Success callback delivered twice and reordered with old event: effect recorded once, reservation transitioned properly, state does not regress |
| `TC-REF-007-B` | `BLS-REF-006`, `BLS-REF-007` | Provider succeeds then response lost: reconciles to the existing transaction, no additional refund |

These IDs are design examples; a project's catalog must clearly mark whether tests are implemented, executed, or missing. Do not use a "has test" checkbox as a substitute for actual test suite results.

### 9.2. Using control breakpoints for contention tests

For `TC-REF-003-C`, let path A read approval v3 and pause before the acceptance step. Let path B attempt to edit the content or cancel the approval, and only then let A proceed. Inspect version, commit order, reservation, outbox payload, and fake provider history.

In this lesson's content-editing model, valid outcomes may be:

- B edits first and commits new content back to `DRAFT`: A cannot use approval v3 to accept the new version.
- A accepts first with snapshot v3 40,000: B cannot alter the accepted payload; if executed, only the 40,000 snapshot is used.

There must never be an outcome where A uses approval v3 to send v4's amount. Waiting an arbitrary duration without verifying milestones easily causes tests to miss creating the actual race condition to be proven.

### 9.3. Oracles must go beyond response codes

For denied cases, inspect committed data, reservations, outbox, and related provider effects to verify no side effect was masked behind an error response. For retry cases, count actually succeeded transactions, not just requests or log lines.

For money invariants, check milestones before/after transactions and committed state; do not treat unpublished intermediate values inside a transaction as an observable system state. For unknown outcomes, verify safety beforehand and convergence after the provider/database/worker satisfy stated recovery assumptions.

Separate pure rule tests, database/transaction tests, restart tests, and adapter contract tests according to what needs to be proven. A unit test returning `false` does not prove all call paths block before financial effects occur.

## 10. Versioning, effectiveness, and rule changes

### 10.1. Separating rule versions, policy parameters, and software versions

| Version type | Example | Reason to distinguish |
|---|---|---|
| Rule | Approval must bind to contentVersion, replacing status-only checks | Changes the meaning of permitted conditions |
| Policy parameter | Approver limit by group/currency or approval expiration | Same rule form, different applied values |
| Schema/data contract | Adding payment source to the approved snapshot | Changes how content is represented and checked |
| Software | Release enforcing the corresponding rule version | Shows which deployed build enforces which rule |

A limit figure without unit, currency, scope, and effective milestone causes differing interpretations. If a rule uses a threshold, include the comparison operator, e.g., `amount <= approvalLimit`, boundary handling, and parameter source. When a mandatory policy cannot be fetched, there must be specified behavior rather than defaulting to a permissive value.

The catalog also has a document lifecycle such as draft, active, being superseded, or retired. Those statuses differ from the refund intent state machine; do not share field names while dropping definitions.

### 10.2. Changes must not silently rewrite the past

Before applying a new version, determine:

1. Which actions start using the new rule and at which milestone.
2. Which contract governs prior intents, approvals, and already accepted payloads.
3. Whether re-approval, data migration, snapshot backfilling, or exception routing is needed.
4. Whether two worker/API versions running concurrently during rollout preserve invariants.
5. During a software rollback, how schemas and data created under the new contract are handled.

For example, adding currency or payment source to content requiring approval does not mean missing fields can be auto-filled into old approvals and treated as if the approver consented. An authorized transition decision and evidence are needed instead of altering historical snapshots.

Save the relevant version/policy at the milestone needed to reconstruct decisions. Using current permissions or the latest catalog to evaluate all past actions can yield wrong conclusions.

### 10.3. Detecting drift between documentation and implementation

A business change should identify affected rule IDs, new statements, changed enforcement points, data/evidence to add, and verification tests. When the catalog says a rule applies to batch but batch lacks the corresponding enforcement path, that is a gap to address.

Automated checks can detect orphaned rule IDs, tests referencing retired rules, or schema changes without updated descriptions. An ID string appearing in code only proves a reference exists, not that the rule is enforced correctly. Generating docs from code also does not replace confirmation of business meaning by an authorized owner.

## 11. Writing patterns that easily create interpretation gaps

| Unclear phrasing | Problem | Way to clarify |
|---|---|---|
| "Only admin may execute" | Unclear permission type, object, tenant, and evaluation milestone | Specify action, resource, delegation scope, permission data, and evaluation time |
| "Must be approved" | Unknown which amount/version the approval covers | List bound fields and how editing content invalidates approval |
| "Do not refund more than paid" | Unhandled prior refunds, reservations, currency, and contention | Define `R`, `F`, `P`, data sources, and scoped transactions |
| "Prevent duplicate sending" | Unclear if duplicate request, intent, or provider effect | Define identity, key scope, payload, retention, and replay behavior |
| "Roll back on error" | Database cannot roll back money that already went externally | Specify local boundary, unknown state, reconciliation, and compensation |
| "Information must be accurate" | No authoritative source or matching condition | Specify where each field comes from and how conflicts are handled |
| "Exceptions exist for operations" | Can become a bypass around all controls | Specify exception action, permissions, approval, limits, and separate evidence |
| "Security tests exist" | Unknown which case tests which rule and which effect | Link test ID, oracle, implementation scope, and test run results |

Several organizational mistakes also quickly erode a catalog's value: copying the same rule across multiple pages without a canonical source; mixing mandatory requirements with unapproved ideas; documenting only the happy path; omitting admin APIs/workers; deleting old rules so historical decisions cannot be reconstructed.

The catalog should have a way to mark assumptions and open questions. Do not turn unconfirmed assumptions into mandatory statements, or write "to be added later" and treat all enforcement points as complete.

## 12. Practical exercise: building a catalog for an abusable flow

Choose the refund flow in this lesson or a price-modification/order-approval/privilege-grant flow with clear states. Perform step by step:

1. List actions, subjects, resources, tenants, authoritative data sources, and identities that must persist across retries/restarts.
2. Draw or tabulate the state machine; mark the milestone when the payload is accepted and which fields remain editable.
3. Write separate rules for object permissions, approval authority, approved content, limits, state transitions, deduplication, and outcome recording.
4. For each rule, record ID, purpose, canonical statement, scope, evaluation milestone, data sources, and behavior on fail/unknown.
5. Pick at least one rule with a race condition; describe which data must be protected together and valid outcomes when two operations run concurrently.
6. Map rules to relevant APIs, workers, databases, batches, and operational tools; clearly state where protections are missing.
7. Write a test table covering valid flow, modifying content after approval, wrong tenant, step skipping, duplicate requests, provider timeout, and duplicate callbacks.
8. Describe evidence allowing a reviewer to link decisions to snapshots, monetary effects, and internal postings without trusting a single summary log.
9. Simulate a policy change while intents are still in flight; state which version applies to which decision and the transition conditions.

Deliverables should include the rule catalog, shared glossary/state machine, and a traceability matrix to enforcement points, evidence, and tests. A reader should be able to pick any rule and answer: **what does it protect, on which data and at which milestone is it evaluated, where is it enforced, what happens on failure, and how is implementation compliance proven**.
