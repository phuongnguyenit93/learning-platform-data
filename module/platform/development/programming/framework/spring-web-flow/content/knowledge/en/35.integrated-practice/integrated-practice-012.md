# Evaluating a Design Using Diagrams, Data Contracts, and Test Evidence

A Spring Web Flow design is not proven merely by valid XML, a clean diagram, or an all-green test suite. You must show that the journey satisfies business requirements, data moves across steps under an explicit contract, and tests actually observe the guarantees the design claims.

In the **Integrated Practice** chapter of the **SPRING_WEB_FLOW** module, this lesson uses a course registration journey to evaluate a design through three artifacts: orchestration diagrams, data contracts, and test evidence. The pieces must connect: every invariant has an enforcement point, every transition has explicit conditions, and every critical claim has matching evidence.

The example serves as a reference design for this exercise rather than a test report from a live application. Requirement IDs, test IDs, and templates below exist to structure the evaluation.

## 1. Start with Invariants, Not State Counts

### Exercise Context

An authenticated user opens a registration draft, edits information, checks eligibility via a subflow, reviews, and confirms. The user can go back to edit, cancel prior to confirmation, or resume from the draft if the execution is gone.

The draft is persisted durably; the execution is transient orchestration state. A single draft may produce at most one completed registration under the exercise rules.

Requirements are numbered for traceability:

| ID | Invariant to Protect | Example Violation |
| --- | --- | --- |
| R1 | Only the rightful owner may read and confirm a draft | Changing `draftId` in the URL opens someone else's draft |
| R2 | Invalid input never proceeds to eligibility checks or confirmation | Invalid email still reaches review |
| R3 | Eligibility check results belong to the exact data version | Editing the draft while reusing a token from an older version |
| R4 | Subflow returns outcomes and outputs per contract | Outcome is rejected, yet parent still enters review |
| R5 | Repeated confirmation for the same intent never creates a second registration | Double-clicking creates two records |
| R6 | Completion is reported only after a definite business outcome | Timeout with unknown commit status shows a success page |
| R7 | Back, cancel, and expired execution have clear behavior | Cancel tries to bind invalid fields and traps the user |
| R8 | Sessions and data across journeys never leak or mix | Two tabs read the wrong form or confirmation result |

These invariants belong to application design—not every line is provided automatically by Web Flow. Evaluators must identify what the framework handles versus what services, the database, or the integration layer must enforce.

A requirement like "use `flowScope` properly" is too vague. Translate it into observable criteria: data needed across states survives back navigation, a subflow does not accidentally mutate the parent's form, and two executions never share an unsafe mutable bean.

## 2. Using State Diagrams to Evaluate Forward and Backward Paths

Diagrams must use state and event names traceable to real configuration. Each node must indicate whether it is an interactive step, service action, subflow, or terminal point.

```mermaid
stateDiagram-v2
    [*] --> loadDraft
    loadDraft --> details: loaded
    loadDraft --> denied: missingOrDenied
    details --> saveDraft: next, valid data
    details --> cancelled: cancel
    saveDraft --> checkEligibility: saved
    saveDraft --> conflict: stale
    checkEligibility --> prepareReview: verified
    prepareReview --> review: prepared
    checkEligibility --> details: rejected or cancelled
    review --> details: edit
    review --> cancelled: cancel
    review --> confirmRegistration: confirm
    confirmRegistration --> completed: committed
    confirmRegistration --> conflict: stale
    confirmRegistration --> checkEligibility: verificationRequired
    confirmRegistration --> recovery: unknown
    conflict --> loadDraft: reload
    recovery --> lookupResult: checkResult
    lookupResult --> completed: found
    lookupResult --> review: definitelyNotCommitted
    lookupResult --> recovery: pending
    completed --> [*]
    cancelled --> [*]
    denied --> [*]
```

Classification of states in the reference design:

| State | Role |
| --- | --- |
| `loadDraft`, `saveDraft` | Actions reading/saving the draft with permission and version checks |
| `details`, `review` | Interactive `view-state`s |
| `checkEligibility` | Subflow checking eligibility of the persisted draft |
| `prepareReview` | Action checking outputs and preparing the confirmation intent before review |
| `confirmRegistration`, `lookupResult` | Actions invoking confirmation or result-lookup services |
| `conflict`, `recovery` | `view-state`s offering controlled recovery choices |
| `completed`, `cancelled`, `denied` | `end-state`s with distinct semantics |

The diagram focuses on business branches and uncertain confirmation outcomes. Infrastructure errors during load/save/eligibility checks still require their own policy in Section 8; never treat branches omitted from the diagram as safe to ignore.

When evaluating, check:

- Are all primary states reachable from the start state?
- Is there a sensible exit from every recovery `view-state`?
- Are user events confused with action or subflow outcomes?
- Does a back-navigation loop drop data or trigger unintended side effects?
- Can any path reach `completed` without a successful confirmation or lookup outcome?

In Web Flow's model, a flow definition has one start state and states carrying distinct behaviors. Diagrams should reflect that structure rather than merely listing pages. See [FlowDefinition API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/definition/FlowDefinition.html).

## 3. Adding a Transition Table So Diagrams Become Contracts

Labels like `next` or `success` cannot explain conditions and data on their own. A transition table clarifies what diagrams leave implicit.

| ID | Source & Signal | Condition / Action | Target | Requirement |
| --- | --- | --- | --- | --- |
| T01 | Start with `draftId` | Service checks read permission | `details` or `denied` | R1 |
| T02 | `details/next` | Permitted fields bound, conversion and validation succeed | `saveDraft` | R2 |
| T03 | `details/next` with invalid data | Display errors; skip save/eligibility steps | Stay in `details` | R2 |
| T04 | `saveDraft/saved` | Receives new snapshot and version; invalidates stale check tokens | `checkEligibility` | R3 |
| T05 | `checkEligibility/verified` | Output token matches draft and version; prepares confirm intent | `review` | R3, R4 |
| T06 | `checkEligibility/rejected` or `cancelled` | Does not retain prior valid token | `details` | R4 |
| T07 | `review/edit` | Clears stale transient confirmation state | `details` | R3, R7 |
| T08 | `review/confirm` | Disallows arbitrary re-binding from review; service checks invariants | `confirmRegistration` | R1, R3, R5 |
| T09 | `confirmRegistration/committed` | Valid receipt returned | `completed` | R5, R6 |
| T10 | `stale` outcome | Never overwrites another tab's edits | `conflict` | R3, R8 |
| T11 | `verificationRequired` outcome | Eligibility must be re-checked for current data | `checkEligibility` | R3 |
| T12 | `unknown` outcome | Keeps intent ID for lookup; never retries blindly | `recovery` | R5, R6 |
| T13 | `lookupResult/found` | Receipt located matching owner and intent | `completed` | R1, R6 |
| T14 | `lookupResult/definitelyNotCommitted` | Confirmation service may retry using the same appropriate intent | `review` | R5, R6 |
| T15 | Cancel before confirmation | Skips unnecessary binding/validation; creates no registration | `cancelled` | R7 |

T03 is typically the result of view/binding/validation keeping execution in the same state rather than a separate labeled `<transition>` in XML. Transition IDs trace behavior rather than forcing a 1:1 mapping to XML elements.

T14 must be interpreted strictly: a single lookup finding no row does not always prove the prior operation cannot still commit late. If the outcome is pending or unreconciled, stay in `recovery` rather than declaring failure and generating a fresh request.

## 4. Using Sequence Diagrams to Verify Ownership of Work

State diagrams describe orchestration. Sequence diagrams show who validates data, who commits, and when completion can be reported.

```mermaid
sequenceDiagram
    participant U as User
    participant F as Root Flow
    participant D as DraftService
    participant E as Eligibility Subflow/Service
    participant C as ConfirmationService
    participant B as Database
    U->>F: next with valid details
    F->>D: saveOwned(owner, draftId, expectedVersion, form)
    D->>B: Save if version still matches
    B-->>D: New snapshot version v
    D-->>F: draftId, v, and canonical data
    F->>E: Check draftId, v
    E-->>F: verified and eligibilityToken
    F-->>U: Render review
    U->>F: confirm
    F->>C: Confirm intent K for draftId, v
    C->>B: Check invariants and write atomically
    B-->>C: Committed receipt R
    C-->>F: committed, R
    F-->>U: completed
```

In this design, the form is saved into a versioned draft **before** eligibility checking. Consequently, the token and the confirmation command reference the same canonical persisted data. Checking a mutable in-memory form object while confirming against a different database draft leaves the data contract open.

Key evaluation questions:

- Is the actor taken from server-side authentication or from a hidden input?
- Are both read and confirm permissions verified inside the service?
- Which snapshot does review display, and does it share the exact version used by confirm?
- Is the receipt returned only after commit, or does the service participate in an uncommitted outer transaction?
- If the response drops after commit, which identifier enables looking up the outcome?

Web Flow actions bridge to the service layer and return logical events so the flow decides navigation. Never put view selection into services or force controllers to stitch journey steps manually. See [Action API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/Action.html).

## 5. Writing Data Contracts Thorough Enough to Catch Scope and Trust Errors

Every critical field needs a type, source, owner, lifecycle, authorized mutators, and change-handling rule.

| Data | Source & Write Rules | Suggested Location | What Must Be Verified |
| --- | --- | --- | --- |
| `draftId` | External input supplies ID; service verifies ownership | `flowScope` and durable draft | Knowing an ID does not grant access |
| `owner` | Server-side authentication context | Resolved on service calls | Never bound from forms |
| `form.displayName`, `form.email` | Edited by user in `details` | `flowScope.form` | Only whitelisted fields may bind |
| `draftVersion` | Snapshot returned by service | `flowScope` | Authoritative version never comes from hidden fields |
| `eligibilityToken` | Issued by eligibility service | `flowScope` | Bound to owner, draft, version, and TTL; never browser-bound |
| `submissionId` | Server-bound to a specific confirm intent | Durably queryable | Stable across retries of the same intent |
| `receiptId` | Confirmed by service/database | Flow output and durable store | Exists only after definite outcome; checked on lookup |
| Binding/validation errors | Request processing layer | Framework message/view mechanism | Never masquerades as saved business data |
| Screen suggestion lists | Lookup service | `viewScope` if view-only | Reconstructible; never held past needed lifecycle |

`RequestContext` exposes scopes and execution/event metadata inside Web Flow requests. During evaluation, check every read/write against scope lifetimes instead of just reading variable names. See [RequestContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/RequestContext.html).

### Rules to State Explicitly in Writing

1. The parent flow's mutable form must not automatically serve as the subflow's flow scope; pass required data via explicit inputs/outputs.
2. An object passed via input may still share the same mutable reference unless copied. Isolation cannot be inferred merely from having two scopes.
3. `conversationScope` suits data shared across one parent/child interaction, yet never replaces type contracts and is not the default bucket for everything.
4. Executions and sessions can expire; recoverable data must have durable backing outside transient scopes.
5. Never store services, servlet requests, or huge object graphs inside forms eligible for snapshotting.

If the user edits the form and saves a new version, old eligibility tokens must not remain usable. An older version's confirmation intent must also never silently swap payloads under the same `submissionId`. The server can issue a fresh intent for the new revision while the "one registration per draft" constraint still protects the business layer.

## 6. Evaluating Subflows by Explicit Inputs, Outcomes, and Outputs

For the `eligibility` subflow, the minimum contract in this exercise is:

| Element | Contract |
| --- | --- |
| Input `draftId` | Required string identifying the draft |
| Input `draftVersion` | Integer version of the persisted data |
| Actor context | Server-verified; never trust a request-supplied actor ID |
| Outcome `verified` | Includes a token bound to the exact draft/version and actor |
| Outcome `rejected` | No valid token; parent must not reach review |
| Outcome `cancelled` | Cancels only the check step; parent returns to `details` per design |
| Infrastructure failure | Never mapped to `verified` or a fake business rejection |

XML excerpt illustrating the parent flow wiring:

```xml
<subflow-state id="checkEligibility" subflow="eligibility">
    <input name="draftId" value="flowScope.draftId"/>
    <input name="draftVersion" value="flowScope.draftVersion"/>
    <output name="eligibilityToken" value="flowScope.eligibilityToken"/>

    <transition on="verified" to="prepareReview"/>
    <transition on="rejected" to="details"/>
    <transition on="cancelled" to="details"/>
</subflow-state>
```

The `prepareReview` state in the diagram verifies the contract output and prepares the confirmation intent before entering `review`. A `verified` outcome lacking a valid token is a contract violation that must be handled rather than treated as review preparation succeeding. Whenever you alter these steps in code, update the diagram and transition table together.

In the child flow, declare inputs and outputs per outcome, for example:

```xml
<input name="draftId" type="java.lang.String" required="true"/>
<input name="draftVersion" type="java.lang.Long" required="true"/>

<!-- Subflow states perform checks and set the token when valid. -->

<end-state id="verified">
    <output name="eligibilityToken" value="flowScope.eligibilityToken"/>
</end-state>

<end-state id="rejected"/>
<end-state id="cancelled"/>
```

This is a contract excerpt, not a complete flow file. Invalidate old tokens before re-checking and along appropriate edit/rejected/cancelled paths. An omitted output does not automatically clear an older value held in the parent.

At runtime, a finished flow carries an outcome ID and separate outputs. Tests must assert both when outputs drive subsequent steps rather than only asserting which end-state was reached. See [FlowExecutionOutcome API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionOutcome.html).

## 7. Verifying Binding and Validation at the Right Boundaries

MVC `view-state` excerpt illustrating allowed fields:

```xml
<view-state id="details" model="form">
    <binder>
        <binding property="displayName"/>
        <binding property="email"/>
    </binder>

    <transition on="next" to="saveDraft"/>
    <transition on="cancel" to="cancelled" bind="false" validate="false"/>
</view-state>

<view-state id="review" model="form">
    <transition on="edit" to="details" bind="false" validate="false">
        <set name="flowScope.eligibilityToken" value="null"/>
        <set name="flowScope.submissionId" value="null"/>
    </transition>
    <transition on="confirm" to="confirmRegistration"
                bind="false" validate="false"/>
    <transition on="cancel" to="cancelled" bind="false" validate="false"/>
</view-state>
```

An explicit binder restricts which properties bind at the view. Web Flow supports model validation and disabling binding/validation per transition where appropriate. See [Binding and Validation in the Web Flow Guide](https://docs.spring.io/spring-webflow/docs/current/reference/).

Setting `validate="false"` on `review` makes sense only when `review` accepts no edits and data was already validated and persisted in the preceding step. It never excuses skipping permission, version, eligibility, or idempotency checks inside the confirmation service.

Tests must distinguish:

- String cannot convert to target type: conversion error.
- Value has valid type but breaks form rules: validation error.
- Form values valid, yet record changed in another tab: version conflict.
- Current data fails business eligibility: eligibility service outcome.
- Extra `ownerId`, `draftVersion`, or `eligibilityToken` injected in request: must never replace authoritative server values.

A Cancel test should start with invalid form values to prove the exit path is genuinely unblocked by validation. A confirm test must assert the service receives the canonical persisted data rather than client-tampered hidden fields.

## 8. Defining Service Contracts, Side Effects, and Unknown Outcomes

Application-design-level Java contract example:

```java
public record ConfirmationCommand(
        String draftId,
        long expectedVersion,
        String submissionId,
        String eligibilityToken) {}

public enum ConfirmationStatus {
    COMMITTED,
    STALE_DRAFT,
    VERIFICATION_REQUIRED,
    UNKNOWN
}

public record ConfirmationResult(
        ConfirmationStatus status,
        String receiptId) {}
```

These types describe the example's protocol, not built-in Spring Web Flow classes. They do not enforce invariants by themselves; implementations should use factories or stricter result types to prevent invalid combinations.

| Outcome | Required Data | Flow Behavior |
| --- | --- | --- |
| `COMMITTED` | Receipt belonging to the right owner/intent | Moves to `completed` or returns existing result |
| `STALE_DRAFT` | Error info sufficient for safe reload | Moves to `conflict` without overwriting newer data |
| `VERIFICATION_REQUIRED` | Displayable reason for re-verification | Re-runs eligibility step |
| `UNKNOWN` | Intent identifier for reconciliation | Moves to `recovery` without faking success or business failure |

The confirmation service must enforce:

1. Actor is authenticated and authorized for the draft.
2. For an already-completed valid intent, return the prior receipt per replay contract.
3. For a new intent, verify version, draft status, and valid eligibility token.
4. Write data with transactions and unique constraints strong enough across concurrent requests/instances.
5. Never create a second registration for the same draft if exercise rules allow only one.
6. When the same key is reused with a different payload/version, report a conflict per contract.

Replays of an already-committed outcome must be handled differently from a fresh request carrying an expired token. Always checking version/token before looking up an existing receipt can cause a retry after a successful commit to fail even though the result exists. Keep enforcing read authorization on every receipt lookup path.

### Distinguishing Errors by Phase

| Phase | What Is Known | Required Policy |
| --- | --- | --- |
| Draft load fails due to infrastructure | Insufficient data to edit | Allow reload retry or exit; never fake an empty draft |
| Draft save rolls back | Edits were not committed | Retain valid input safely, explain, and allow retry |
| Eligibility service unreachable | No valid conclusion yet | Keep dedicated technical error path; never treat as `verified` |
| Confirm fails definitively before commit | No registration created | Retry per contract with the same intent if still valid |
| Uncertain whether confirm committed | Outcome undetermined | Query/reconcile; never blindly issue a new intent |
| Execution lost after commit | Transient flow lost, yet business op may have succeeded | Look up outcome by durable ID and ownership |

The Web Flow repository manages saving, restoring, and locking executions. That contract does not prove business transactions commit at most once; separate proof is required at the service/database layer. See [FlowExecutionRepository API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html).

## 9. Picking the Right Test Layer for Every Claim

| Layer | What It Proves Well | What It Does Not Prove |
| --- | --- | --- |
| Validator/action unit tests | Local rules, mapping outcomes to events | Registry wiring, real HTTP requests, or database commits |
| Flow execution tests with stubs | States, transitions, subflow contracts, and scripted scopes | MVC mappings, filters, real snapshots, or JavaScript |
| MVC/Web Flow integration tests | Requests, events, binding, validation, session, and adapters wired properly | Dynamic browser UI unless a real client runs |
| Service/database integration tests | Constraints, transactions, versions, and idempotency | Screens or browsers sending the right requests |
| Browser tests | Buttons, DOM, Ajax, and user journeys | Every concurrency schedule or every service invariant |

`AbstractXmlFlowExecutionTests` supports building flows from XML and registering dependencies. If a flow uses inheritance, load parent models accordingly; loading only a child flow omits part of the definition. See [AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html).

`AbstractFlowExecutionTests` provides start/resume operations, state forcing, and state/outcome assertions. When verifying startup evidence, prefer real start paths; forcing a state skips the very `on-start` actions or input mappings you need to test. See [AbstractFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html).

At the MVC layer, `MockMvc` dispatches through `DispatcherServlet` with mocked Servlet APIs. Test contexts must still include the real Web Flow runtime rather than instantiating a lone controller and assuming the entire journey was tested. See [MockMvc Overview](https://docs.spring.io/spring-framework/reference/testing/mockmvc/overview.html).

### Minimum Evidence Catalog for the Exercise

| Test | Scenario | Key Assertion | Requirement |
| --- | --- | --- | --- |
| E01 | Open another user's draft | Zero data leaked, confirm not called, zero registrations written | R1 |
| E02 | `next` with invalid email | Stays in `details`, field error present, save/eligibility skipped | R2 |
| E03 | Subflow `verified` | Exact draft/version passed; parent receives output token; reaches `review` | R3, R4 |
| E04 | Subflow `rejected` or `cancelled` after prior `verified` | Old token discarded, returns to expected state, no confirm | R3, R4 |
| E05 | `review` then `edit` and save changes | Version increments, stale token cleared, re-verification required | R3, R7 |
| E06 | Sequential duplicate confirms | Same receipt returned; single registration after commit | R5 |
| E07 | Two concurrent confirms | Outcomes collected for both; zero duplicate registrations | R5, R8 |
| E08 | Response lost after commit | Lookup/retry retrieves the existing receipt | R5, R6 |
| E09 | Cancel with invalid form | Ends in `cancelled`, unblocked by validation, zero registrations written | R7 |
| E10 | Two tabs editing old version | Newer data not overwritten; second tab sees `conflict` | R3, R8 |
| E11 | Session/execution expired | Response follows policy; draft/result still accessible when authorized | R6, R7 |
| E12 | Request injects internal fields | Server-side owner/version/token unaffected by request | R1, R3 |

This is an implementation checklist, not a list of already-passing tests. In a real dossier, each entry must link to a concrete test name and execution run.

## 10. Test Evidence Requires Inputs, Assertions, and Provenance

Evidence sufficient for peer review requires at minimum:

- Source revision and configuration executed.
- Fixtures and initial conditions.
- Which layers the call traversed and which layers were stubbed/mocked.
- Event/request sequence or concurrency schedule exercised.
- Which states, data, or durable outcomes were asserted.
- Execution outcome and traceable artifact.
- Limitations of the conclusion.

### 10.1. Example Specification for Test E05 Before Implementation

```gherkin
Given draft D owned by user U is at version 7
And eligibility check for D/version 7 returned token T7
And flow is currently at review
When user selects edit
And modifies email and saves version 8
Then token T7 is not used for confirming version 8
And subflow is invoked with D/version 8
And confirmation service is not called before a new verified outcome
```

This spec clarifies the data and boundaries to observe. It is not execution evidence yet. If a test merely sets `draftVersion=8` manually and asserts a variable is `null`, it has not tested the edit path, draft saving, or real subflow mapping.

### 10.2. Example Unrun Evidence Record

```yaml
evidenceId: E05
requirementIds: [R3, R7]
transitionIds: [T04, T05, T07]
testName: editRequiresVerificationForSavedRevision
level: FLOW_EXECUTION_WITH_SERVICE_STUBS
sourceRevision: TO_BE_RECORDED
fixture: owned-draft-version-7
controlledDependencies:
  - draftService
  - eligibilityService
assertions:
  - savedVersionIs8
  - previousTokenIsNotUsed
  - subflowReceivesVersion8
  - confirmationIsNotCalledBeforeNewVerification
executionStatus: NOT_RUN
resultArtifact: null
limitations:
  - doesNotProveDatabaseCommit
  - doesNotProveBrowserBinding
```

This is a practice dossier template, not a Web Flow configuration or pre-generated test result. Change `NOT_RUN` to a passing status only after an actual, traceable run.

### 10.3. For Durable Data, Assert Across the Real Transaction Boundary

A `verify(save, times(1))` assertion only counts mock invocations. Reading an entity still inside the same persistence context may not even force SQL and constraints to execute.

When claiming no duplicate writes after commit, tests must execute real transactions and query committed results. With ORMs, flush when checking SQL/constraints—remembering flush is not commit. Spring test transactions roll back by default and bind to the calling thread, so worker threads do not automatically join an outer test transaction. See [Transaction Management in Spring TestContext](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

For E07, collect results or exceptions from every worker before concluding. Seeing a single row while the second worker crashed unexpectedly does not pass the test. A barrier at entry creates concurrency, yet still does not prove every cross-node schedule; document that limitation in your evidence.

## 11. Evaluating Consistency and Logging Actionable Findings

### 11.1. Cross-Checking Along Traceability Chains

```text
R3: token must match exact version
  -> diagram: edit returns to details, save precedes eligibility
  -> data: token bound to draftId/version; version issued by service
  -> config: edit clears token, parent maps input/output explicitly
  -> service: confirm verifies token and live version
  -> E03/E04/E05/E10/E12: test valid path and invariant-breaking paths
  -> result artifact: attach only after real execution
```

If any link is missing, document the gap explicitly. For instance, if the service checks versions while the diagram lacks a conflict path, orchestration design is incomplete. Conversely, having a `conflict` state while the service never detects stale data means the diagram was never implemented.

A helpful coverage ratio for the exercise:

```text
Evidence-backed requirement coverage
  = count of requirements with appropriate PASSing tests and traceable artifacts
    / total requirements in scope
```

Never count a stubbed test as proof of real database commits, nor reuse one happy path to tick off every requirement. Transition coverage complements evaluation, yet never replaces verifying data, permissions, and side effects.

### 11.2. Template for Writing Findings

Each finding should state its trigger, faulty behavior, violated invariant, evidence, and verifiable fix.

Example:

> When the user clicks `edit` after a `verified` check and saves a new version, the parent retains the stale version's token. This violates R3 if confirm fails to validate the token against the live version. Add token clearing on the edit/revision-save path and enforce it in the service; verify using E05 and E12.

Avoid vague comments like "wrong scope" or "needs more tests". Those remarks fail to state the failure trigger or what outcome proves the fix.

### 11.3. Reference Scoring Rubric

| Category | Weight |
| --- | --- |
| Consistent diagram and transition table with forward and recovery paths | 20 |
| Clear data contract, ownership, versioning, and lifecycle | 20 |
| Appropriate binding, validation, and scoping | 15 |
| Subflow/service with explicit inputs, outputs, outcomes, and invariants | 15 |
| Layer-appropriate, repeatable, traceable test evidence | 20 |
| Session policies, unknown outcomes, and operational readiness | 10 |

Score each category from 0 to 3:

- **0:** missing or severely contradictory.
- **1:** described, yet missing implementation or matching evidence.
- **2:** implemented and evidenced for core paths, with limitations clearly noted.
- **3:** consistent, evidenced across both valid and key failure paths, and repeatable.

Weighted score per category equals `weight × level / 3`. This is an illustrative lesson rubric, not an official Spring standard.

Never let a high total score mask an unfulfilled core invariant. If another user's draft can still be read, duplicate confirms create two registrations, or `completed` is shown while outcome is unknown, fix the flaw or narrow your claims before marking the design acceptable.

## 12. Evaluation Practice and Deliverables

### Problem Statement

Evaluate a registration flow design containing these initial flaws:

```text
- Diagram only shows details -> review -> done.
- Review allows binding all form properties.
- Subflow returns verified without specifying outputs.
- Token is preserved when the user goes back to edit data.
- Confirm generates a new submissionId on every call.
- Test suite forces current state to review and checks only outcome completed.
- When a request times out, the controller automatically retries confirm.
```

These are hypothetical exercise defects. Never assume a live application suffers from these bugs merely because it uses similar state names or patterns.

### Execution Steps

1. Write invariants matching R1–R8 and flag missing details.
2. Expand the diagram to include draft saving, the subflow, version conflicts, and unknown-outcome recovery.
3. Author the transition table and field catalog with source, scope, mutability, and versioning.
4. Finalize contracts for the subflow, confirmation service, and result lookup path.
5. Restrict binding, specify validation, and define Cancel/Edit behavior.
6. Build an E01–E12 matrix or equivalent test suite, distinguishing real layers from mocked ones.
7. Run tests in the practice project, linking results to exact revisions and fixtures.
8. Record remaining findings, fix issues within scope, and update diagrams/contracts/evidence in sync.

### Required Deliverables

| Artifact | Mandatory Contents |
| --- | --- |
| Diagram | States, events/outcomes, subflows, service boundaries, and recovery paths |
| Transition table | Conditions, actions, mutated data, and target states |
| Data contract | Inputs/outputs, types, scopes, ownership, versions, mutability, and lifetimes |
| Traceability matrix | Requirement → design/config → test → outcome |
| Run evidence | Test names, revision, fixtures, participating layers, results, and artifacts |
| Evaluation report | Concrete findings, impact severity, fix guidance, and remaining limitations |

A design can receive a strong evaluation even before supporting every deployment topology, provided its scope is stated honestly and claims never outrun evidence. For example, "deduplication verified with two independent transactions on the target database" is far more accurate than "handles all double-clicks across every cluster node".

A design achieves its goal when an evaluator can trace cleanly from requirements to states/transitions, from states to authoritative data, and from data to assertions backed by real runs. Having all three artifacts describe the same journey catches orchestration flaws, broken contracts, and test gaps before they turn into hard-to-recover production incidents.
