# Maintaining Specification by Example Across Multiple Teams

When a product is built by multiple teams, each team typically owns a functional domain, a service, or a technical layer. An Enrollment team may manage course registrations, a Payment team handles transactions, a Notification team sends messages, and a Learning Catalog team manages courses. These components communicate through APIs, events, messages, or shared data. A change in one team can invalidate assumptions held by another team even when the second team's source code never changed.

When rules live only in scattered documents, chat threads, or tribal knowledge, teams easily implement conflicting interpretations. One team might assume the `EnrollmentConfirmed` event emits only after payment completes; another team emits it right after seat reservation. Both implementations can pass local tests while the overall system fails.

**Specification by Example** describes rules and behaviors through concrete examples containing inputs, conditions, and expected outcomes. Across multiple teams, examples must be maintained as a shared contract: with an authoritative source, an owner, change history, a review workflow, versioning, and verification mechanisms. Examples can be turned into automated tests or contract tests to detect when implementations drift from agreements.

The goal is not churning out huge numbers of Gherkin scenarios. The goal is keeping teams aligned on a shared understanding of behavior, identifying who is affected by changes, agreeing on migration paths, and maintaining proof that all parties remain compatible. This lesson shows how to organize living specifications by example in a multi-team environment: defining ownership, scoping contracts, managing changes, versioning, compatibility testing, updating examples, and preventing documentation drift.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role of specification by example in multi-team coordination.
- Distinguish illustrative examples, normative examples, and executable examples.
- Identify the authoritative source and owner of each rule or contract.
- Organize specifications along business boundaries and team responsibilities.
- Use examples to clarify requests, responses, events, states, and side effects.
- Establish workflows to propose, review, approve, and release changes.
- Manage versions and compatibility between producers and consumers.
- Coordinate specification updates when multiple teams deploy in parallel.
- Use contract tests, consumer-driven contracts, and CI to detect contract drift.
- Distinguish compatible changes, breaking changes, and semantic changes.
- Handle outdated, conflicting, or unowned examples.
- Trace decisions, examples, tests, versions, and releases.
- Design transition processes when contracts change.

## 1. Specification by Example in Multi-Team Development

Specification by example uses concrete examples to express rules instead of relying solely on abstract prose. Examples clarify conditions, actions, and outcomes, allowing business analysts, test designers, and developers to verify a shared understanding.

For instance, the statement "learners are enrolled when the course has seats" leaves unclear whether pending reservations occupy seats. A concrete example:

~~~gherkin
Scenario: Reject enrollment when the last seat is reserved
  Given course COURSE-10 has capacity 30
  And there are 29 confirmed enrollments
  And an active reservation holds the last seat
  When learner LEARNER-17 requests enrollment
  Then the system rejects with code COURSE_FULL
  And no new enrollment is created
~~~

This example forces teams to decide whether reservations count toward capacity. Once confirmed, it becomes a normative example and a basis for tests.

### 1.1. Three Forms of Examples

| Form | Purpose | Usage |
|---|---|---|
| Illustrative example | Explains a concept or rule | Can be simplified, need not cover everything |
| Normative example | Defines behavior agreed upon by stakeholders | Authoritative basis for implementation and review |
| Executable example | Automated to verify implementation | Runs in CI or appropriate test suites |

An example can be both normative and executable. However, clearly flag examples meant solely for illustration; unconfirmed examples must not serve as PASS/FAIL criteria.

### 1.2. Why Multiple Teams Need Shared Specifications?

When teams operate on different lifecycles and release cadences:

- Producers may alter payloads before consumers are ready.
- Consumers may rely on fields producers consider optional.
- Business teams may alter status meanings while the API keeps the same structure.
- Operations teams may need new data for incident response.
- Data teams may alter schemas or storage rules.

Shared specifications make changes visible before they cause integration failures.

### 1.3. Shared Specification Does Not Mean One Team Decides Everything

Each team owns a bounded context or service and is accountable for internal correctness. Cross-team contracts require clear ownership and decision mechanisms whenever changes impact multiple parties.

## 2. Defining Authoritative Sources

When multiple documents describe the same rule, teams cannot tell which version is active. Before maintaining specifications, designate an authoritative source for each information type.

### 2.1. Authoritative Sources by Content Type

| Content | Suggested Authoritative Source | Owner |
|---|---|---|
| Business rules | Business rule or domain specification | Domain owner / product |
| API requests/responses | API contract and schema | API provider |
| Events/messages | Event contract and schema registry | Event producer or domain owner per governance |
| User behavior | Acceptance criteria and executable examples | Product/domain owner |
| Persistence behavior | Data contract and migration specification | Data/service owner |
| Operational policies | SLOs, runbooks, and operational contracts | Operations/SRE |
| Security requirements | Security policies and threat/control requirements | Security owner |

Not every organization needs the same tool or repository. What matters is designating one source of truth per content type while linking copies back to it.

### 2.2. Avoid Multiple Competing Sources of Truth

A rule might appear in wikis, API docs, READMEs, tickets, design slides, test cases, and code comments. If all are treated as authoritative, updates easily land in only one place. Designate a single canonical source and treat others as references or generated artifacts.

### 2.3. Storing Source Alongside Version

An example should identify:

- Specification ID.
- Version or revision.
- Effective date.
- Owner.
- Service or consumer scope.
- Status: draft, approved, deprecated, or retired.

When a test fails, teams must know which specification version it ran against.

### 2.4. Do Not Treat Code as the Sole Source of Rules

Implementation reflects the current state, not automatically the policy. Generating tests directly from code behavior without checking requirements can legitimize defects. Rules must be confirmed by authorized owners, after which both examples and implementations align with them.

## 3. Defining Boundaries and Ownership

Multiple teams need clarity on who can edit what, who must be notified, and who must confirm compatibility.

### 3.1. Bounded Contexts and Responsibilities

Example in a learning platform:

- Learning Catalog owns course metadata and enrollment-open status.
- Enrollment owns reservations, enrollments, and capacity rules.
- Payment owns transactions and payment statuses.
- Notification owns message delivery.
- Identity owns user identities, roles, and account states.

Clear boundaries prevent teams from defining the same status with conflicting meanings.

### 3.2. Responsibility Matrix

| Artifact / Decision | Responsible | Consulted | Informed |
|---|---|---|---|
| Reservation rules | Enrollment | Product, Payment | Notification, Operations |
| Payment result contract | Payment | Enrollment, Finance | Notification |
| Enrollment event schema | Enrollment | Consumer teams, Architecture | Operations |
| Email notification behavior | Notification | Product, Enrollment | Support |
| API version lifecycle | API provider | Consumers, Architecture | Release management |

A real matrix must name individuals or roles holding approval authority. Never treat RACI as decorative; know who breaks ties when opinions differ.

### 3.3. Producers and Consumers

For each contract:

- Producers are accountable for delivering published behaviors and schemas.
- Consumers are accountable for using supported contract versions properly.
- Contract owners coordinate cross-team changes.
- Product/domain owners decide business semantics.
- Operations confirms operational impact where relevant.

A single team can simultaneously be a producer for one contract and a consumer for another.

### 3.4. Do Not Expose Unnecessary Implementation Details

Consumers typically need to know field meanings, when events emit, possible statuses, retry and delivery semantics, unknown-field handling, versioning, and compatibility policies. Consumers rarely need internal class names, private table schemas, or how producers organize internal modules. Specifications should expose stable contracts without coupling consumers to implementation details.

## 4. Modeling Contracts With Examples

Examples must accurately depict what teams exchange across boundaries.

### 4.1. API Examples

~~~http
POST /v1/enrollments
Content-Type: application/json
Idempotency-Key: enroll-req-901

{
  "learnerId": "LEARNER-17",
  "courseId": "COURSE-10"
}
~~~

Success response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "enrollmentId": "ENR-501",
  "status": "CONFIRMED",
  "courseId": "COURSE-10"
}
~~~

Examples must clarify:

- Required and optional fields.
- Data types, formats, and constraints.
- Error codes and semantics.
- Request idempotency.
- When the status is considered confirmed.
- Guaranteed side effects.

### 4.2. Event Examples

~~~json
{
  "eventId": "evt-7001",
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 2,
  "occurredAt": "2026-12-10T09:30:00Z",
  "enrollmentId": "ENR-501",
  "learnerId": "LEARNER-17",
  "courseId": "COURSE-10"
}
~~~

Specifications must clarify:

- When the event emits.
- Whether duplicate emissions can occur.
- Which field consumers use for deduplication.
- Whether event ordering is guaranteed.
- Which instant the timestamp represents.
- Whether consumers may ignore unknown fields.
- How schema versions are managed.

### 4.3. Examples Are More Than Payloads

A single JSON sample does not fully specify a contract. Include examples for success, validation errors, authorization failures, conflicts or resource exhaustion, retries and duplicates, pending/in-flight states, missing optional fields, and unknown enums or versions.

### 4.4. Given-When-Then Examples

~~~gherkin
Feature: Enrollment confirmation

  Scenario: Emit event after enrollment commits
    Given an eligible learner
    And the course has available seats
    When the enrollment request succeeds
    Then the enrollment status is CONFIRMED
    And the EnrollmentConfirmed event is emitted per contract
    And the event contains the persisted enrollmentId
~~~

Phrases like "exactly once" must be defined at the observable boundary. If the broker provides at-least-once delivery, the contract can guarantee logical events with stable IDs and idempotent consumer handling rather than promising physical exactly-once delivery.

## 5. Examples Must Be Categorized and Purposeful

An example set should not be a random pile of payloads. Every example must state what it verifies.

### 5.1. Example Categories

- Happy path: normal successful behavior.
- Negative: rejection conditions.
- Boundary: threshold values or timing boundaries.
- State transition: state changes.
- Interaction: interplay across multiple conditions.
- Compatibility: behavior across old/new versions or fields.
- Failure and recovery: timeouts, retries, duplicates, or dependency failures.
- Security: permissions, authentication, and sensitive data.

### 5.2. Each Example Should Carry Metadata

| Field | Meaning |
|---|---|
| Example ID | Stable identifier |
| Name | Scenario title |
| Rule / requirement | Source rule |
| Owner | Responsible team |
| Producer / consumer | Involved parties |
| Preconditions | Initial state |
| Input / event | Triggering data |
| Expected behavior | Outcomes and side effects |
| Version | Contract version |
| Status | Draft, approved, executable, deprecated |

You do not need to duplicate metadata inside every file if management tools link them; however, reviewers must be able to locate all these details.

### 5.3. Do Not Turn Examples Into Code Copies

Examples should describe observable behavior. Including class names, method names, or internal table schemas makes examples brittle to refactoring even when contracts stay unchanged. Include implementation details only when they are genuinely part of the verified contract.

## 6. Cross-Team Specification Change Process

A small change in a producer can ripple across many consumers. Teams need a shared workflow to propose, assess, decide, and deploy changes.

### 6.1. Change Steps

1. Create a change proposal with intent and before/after examples.
2. Identify affected contracts, rules, and consumers.
3. Classify the change: compatible, breaking, or semantic.
4. Assess technical, business, data, and operational impacts.
5. Send to owners and affected teams for review.
6. Finalize decision, version, and effective date.
7. Update normative examples and schemas.
8. Update contract tests and consumer/provider verification.
9. Deploy using a compatibility strategy.
10. Monitor rollout, deprecation, and retirement of old versions.

### 6.2. Change Proposal

A proposal should contain:

~~~text
Change ID:
Contract / rule ID:
Current version:
Proposed version:
Reason and business outcome:
Current example:
Proposed example:
Behavioral differences:
Affected producers:
Affected consumers:
Compatibility classification:
Migration plan:
Test and evidence plan:
Owner and approvers:
Target release / effective date:
Rollback or fallback:
~~~

### 6.3. Before and After Examples

Currently the enrollment event only contains:

~~~json
{
  "eventType": "EnrollmentConfirmed",
  "enrollmentId": "ENR-501",
  "courseId": "COURSE-10"
}
~~~

Proposal adds `learnerId` so Notification avoids calling back into the Enrollment API:

~~~json
{
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 2,
  "enrollmentId": "ENR-501",
  "courseId": "COURSE-10",
  "learnerId": "LEARNER-17"
}
~~~

Adding a field may be schema-compatible if old consumers ignore unknown fields. Yet it can still break consumers using closed-schema generated code or strict validators rejecting extra fields. Verify against actual consumers before concluding safety.

### 6.4. Do Not Implement Before Finalizing Semantics

If teams disagree on whether an event emits when payment is authorized vs. captured, changing the schema does not resolve the discrepancy. Finalize business meaning first, then define payloads and tests.

## 7. Classifying Changes and Compatibility

Changes must be evaluated both structurally and semantically.

### 7.1. Typically Compatible Changes

Depending on the contract:

- Adding an optional field with a valid default.
- Adding metadata that leaves existing field meanings unchanged.
- Adding a new endpoint without modifying existing endpoints.
- Adding a new enum value if consumers are required to handle unknown values safely.

These changes still require checking real consumers and schema validation rules.

### 7.2. Potentially Breaking Changes

- Removing a field used by consumers.
- Renaming a field.
- Changing data types.
- Making an optional field required.
- Changing units or semantics.
- Removing enum values.
- Changing error codes or status codes.
- Changing state transition ordering or semantics.
- Changing event emission conditions.

### 7.3. Structural Preservation Can Still Break Semantics

For example, `occurredAt` previously meant the time enrollment committed, but now means the time the request arrived. The schema stays identical, yet consumers computing notification deadlines can behave incorrectly.

Every change review should ask:

- Did the payload change?
- Did field meanings change?
- Did timing and ordering change?
- Did errors and retries change?
- Did side effects change?
- Do consumers rely on any implicit behavior?

## 8. Versioning and Contract Lifecycle

Versions tell teams which rule set they follow; they do not automatically solve compatibility.

### 8.1. At What Level to Version?

You can version:

- API paths or headers.
- Event schemas.
- Message envelopes.
- Domain specifications.
- Consumer contracts.
- Executable example suites.

Everything does not need to bump versions together. Clarify relationships across API, schema, and semantic versions.

### 8.2. Versioning Rules

A policy may define:

- Patch: fix documentation or examples without altering semantics.
- Minor: compatible extensions per published rules.
- Major: incompatible changes requiring migration.

SemVer fits only when contracts and versioning follow its exact rules. If schema versions use a different convention, state it clearly rather than applying labels formally.

### 8.3. Deprecation

When retiring an old contract:

1. Mark as deprecated.
2. Publish the replacement version.
3. Notify consumers.
4. Provide migration guides and examples.
5. Track consumers still on the old version.
6. Set an end-of-support milestone.
7. Confirm no critical consumers remain before retiring.

Never delete old-version examples from history. They remain valuable for legacy data, message replay, and incident investigations.

### 8.4. Versions Must Have Lifecycle States

Examples:

- Draft.
- Proposed.
- Approved.
- Active.
- Deprecated.
- Retired.

States should carry effective dates and supported consumer scopes.

## 9. Coordinating Producers and Consumers

Teams often deploy in parallel. Contracts must help consumers prepare before producers release changes.

### 9.1. Consumer-Driven Contracts

A consumer-driven contract documents the portion of a contract a consumer actually depends on:

- Endpoints or events used.
- Fields read.
- Expected responses or events.
- Error handling behaviors.
- Conditions and versions.

Consumers author contract tests or artifacts; providers verify their implementation meets accepted contracts.

### 9.2. Provider Verification

Providers must verify:

- Response/event schemas and semantics.
- Success and error states.
- Required, optional, and null fields.
- Headers, authentication, and versions.
- All supported consumer contracts.

Provider verification does not mean accepting every idiosyncratic consumer assumption. Contracts must be reviewed and agreed with owners.

### 9.3. Contracts Do Not Replace End-to-End Tests

Contract tests prove a single boundary matches defined examples. They do not prove entire cross-service workflows, production data, operational permissions, or recovery behaviors. Complement them with integration and end-to-end tests for those risks.

### 9.4. Consumer Matrix

| Consumer | Contract Version | Dependent Fields | Verification Status | Owner |
|---|---|---|---|---|
| Notification | v1 | `enrollmentId`, `courseId` | PASS | Notification |
| Learning Analytics | v1 | `enrollmentId`, `occurredAt` | PASS | Analytics |
| Student Portal | v2 | `enrollmentId`, `learnerId`, `status` | Pending | Portal |

The matrix reveals which consumers need migration when producers change.

## 10. Compatible Changes via Expand-Contract

In independently deployed systems, producers and consumers rarely release simultaneously. Expand-Contract reduces transition risk.

### 10.1. Expand

- Extend schemas or APIs to support both old and new forms.
- New consumers can read the new field.
- Producers continue emitting the old field during transition.
- Normative examples cover intermediate states.

### 10.2. Migrate

- Update consumers one by one.
- Run contract verification.
- Monitor adoption rate of the new version.
- Verify data and events during the mixed phase.

### 10.3. Contract

- Drop old fields or endpoints only after consumers have migrated.
- Check telemetry or registries to verify zero remaining callers.
- Update specifications, examples, and migration records.
- Preserve old version history.

### 10.4. Field Rename Example

Suppose `learnerId` must be replaced by `studentId`.

1. Producer emits both fields with identical values.
2. Consumers switch to reading `studentId`.
3. Contract tests verify both versions during transition.
4. Telemetry confirms no consumer reads `learnerId`.
5. Producer removes `learnerId` at the announced milestone.

Renaming directly would break old consumers immediately upon producer deployment.

## 11. Managing Examples When Multiple Teams Make Parallel Changes

Multiple change proposals can touch the same contract. Prevent independent merges from producing an inconsistent state.

### 11.1. One Change Can Involve Multiple Owners

For instance, Payment shifts from `AUTHORIZED` to `CAPTURED` before Enrollment emits its event. This affects:

- Payment: capture status and timing.
- Enrollment: confirmation prerequisites.
- Notification: message content.
- Finance: transaction reconciliation.
- Operations: metrics and alerts.

Each team must confirm impacts within its ownership boundary.

### 11.2. Change Coordination

When concurrent changes occur:

- Use distinct change IDs.
- Link dependent proposals.
- Define rollout ordering.
- Lock target versions.
- Confirm contract ownership.
- Prevent two PRs from modifying the same normative example with conflicting meanings.

### 11.3. Documentation Conflicts

If two teams edit the same example:

1. Compare changes by meaning, not merely text diffs.
2. Identify the authoritative source rule.
3. Identify the accountable team.
4. Request owner arbitration if semantics changed.
5. Update examples and tests after the decision.
6. Record conflict resolution rationale.

Never pick the newest version by timestamp if content lacks approval.

### 11.4. Synchronization Does Not Mean Blocking Every Team

Teams do not need to wait on each other for every change. If contracts stay stable and edits stay inside one context's implementation details, teams can release independently. Coordinate only when changes touch contracts, shared data, semantics, or cross-team risks.

## 12. Normative Examples and Executable Examples

Executable examples shrink the gap between documentation and implementation. Yet only well-chosen examples with clear oracles yield useful evidence.

### 12.1. Gherkin

~~~gherkin
Feature: Payment callback processing

  Scenario: Successful callback is delivered twice
    Given payment PAY-900 is captured
    And callback event evt-pay-900 has already been processed
    When the provider resends callback evt-pay-900
    Then payment status remains CAPTURED
    And only one payment record exists for the transaction
    And no duplicate business event is emitted
~~~

This example clarifies business-level idempotency. Specify which event ID or idempotency key identifies duplicates.

### 12.2. Data Tables

~~~gherkin
Scenario Outline: Reject enrollment based on course status
  Given course status is "<courseStatus>"
  And remaining seats is <seats>
  When learner requests enrollment
  Then outcome is "<outcome>"

Examples:
  | courseStatus | seats | outcome   |
  | OPEN         | 2     | CONFIRMED |
  | OPEN         | 0     | REJECTED  |
  | CLOSED       | 2     | REJECTED  |
~~~

Every row needs a clear name or identifier in automated reports. If rows carry differing side effects, add an expected-effects column or split scenarios.

### 12.3. Do Not Turn Gherkin Into a Programming Language

Avoid:

- Low-level technical steps like SQL updates.
- Internal class or method names.
- Cryptic variables lacking business meaning.
- Scenarios packed with conditional branches.
- Generic step definitions hiding real behavior.

Gherkin should express observable behavior. Technical setup details belong in traceable, separately reviewable helpers or fixtures.

### 12.4. Executable Examples Must Run in Appropriate Environments

An example using a fake Payment Provider can verify Enrollment's callback logic. It does not prove the real provider sends callbacks with identical semantics. Pair it with contract or integration tests in suitable environments for that boundary.

## 13. CI and Specification Quality Controls

Living specifications need automated checks to catch drift early.

### 13.1. Checks Suitable for CI

- Validate schemas or OpenAPI specs.
- Validate JSON/XML examples against schemas.
- Execute executable examples.
- Run consumer contract tests.
- Run provider verification.
- Detect breaking changes.
- Check for duplicate example IDs.
- Check for missing requirement or owner links.
- Check for active references to deprecated examples.
- Generate documentation from canonical sources.

### 13.2. Gates by Change Type

| Change | Suggested Gate |
|---|---|
| Wording edit with unchanged semantics | Owner review and link validation |
| Adding normative example | Domain review and test/example validation |
| Adding optional field | Schema compatibility and consumer verification |
| Changing type or removing field | Breaking-change review, migration approval |
| Changing event semantics | Domain approval and consumer impact review |
| Removing old version | Consumer inventory and deprecation gate |

Do not require full end-to-end suites for wording tweaks that leave behavior intact. Gates should scale proportionally with change type and risk.

### 13.3. Blocking Unapproved Breaking Changes

CI can diff new schemas against published versions. However, tools cannot fully grasp business semantics—a schema diff won't spot `occurredAt` changing its meaning. Pair automated checks with domain reviews.

### 13.4. Storing CI Evidence

Each verification run should record:

- Commit or artifact version.
- Contract version.
- Consumer/provider versions.
- Outcome and timestamp.
- Environment.
- Test report.
- List of verified consumers.

This tells teams precisely which contracts were verified against which implementations.

## 14. Preventing Specification Drift

A specification may be accurate when written yet slowly lose value if it falls behind product changes.

### 14.1. Signs of Drift

- Automated test steps are modified to pass while source examples remain unchanged.
- Code introduces fields or statuses absent from schemas.
- Consumers rely on fields missing from contracts.
- READMEs describe outdated versions.
- Two examples contradict each other on the same rule.
- Long-skipped tests still count toward coverage.
- Nobody claims ownership of a contract.

### 14.2. Periodic Drift Audits

Periodically or per release:

- Reconcile schemas with implementations.
- Run executable examples.
- Audit contract registries and consumer inventories.
- Locate unexecuted or quarantined tests.
- Review deprecated versions.
- Confirm owners and review dates.

### 14.3. Do Not Edit Examples to Legitimize Broken Implementations

When a test fails:

1. Identify which contract version the test reflects.
2. Check approved requirements and decisions.
3. Determine whether the implementation or the specification is wrong.
4. If the contract is right, fix the implementation.
5. If business genuinely changed, file a change proposal and update examples with approval.

Never alter expected results simply to turn CI green.

### 14.4. Retire Outdated Examples Under Control

Never erase old example history if needed by consumers on older versions, historical event replays, migrations, incident investigations, or backward compatibility checks. Mark them deprecated or retired and point to replacements.

## 15. Semantic Changes and Shared Vocabulary

Many integration bugs stem from teams assigning different meanings to the same word.

### 15.1. Glossary

A shared glossary can define:

| Term | Definition to Align |
|---|---|
| Reservation | Temporarily held seat or confirmed enrollment? |
| Enrollment | Registration record in which state? |
| Payment authorized | Provider approved transaction, yet captured or not? |
| Payment captured | Funds settled under which semantics? |
| Confirmed | Data committed, event emitted, or user notified? |
| Cancelled | Cancelling request, reservation, enrollment, or payment? |

Glossaries need owners and links to contracts using each term.

### 15.2. Examples Must Share One Language

If Enrollment sets `CONFIRMED` on database commit while Notification interprets `CONFIRMED` as email delivered, teams will reason inconsistently. Separate business states from notification delivery states.

### 15.3. Semantic Shifts Count as Changes

Do not treat redefining a term as a minor documentation tweak. If consumers rely on old semantics, behavioral breakage occurs even when schemas stay intact.

## 16. Managing Example Data and Security

Examples often contain user IDs, emails, learning records, or transaction details. Use safe, consistent data.

### 16.1. Synthetic Data

Prefer:

- Synthetic IDs following clear conventions.
- Emails using test-dedicated domains.
- Monetary amounts and transactions unrelated to real accounts.
- Synthetic or generated submission content.
- Fixed timestamps when verifying time logic.

### 16.2. Never Put Secrets in Examples

Never commit API keys, access tokens, passwords, private keys, real payment info, or unjustified personal data. When an example needs an `Authorization` header, use a clear placeholder and supply secrets externally.

### 16.3. Maintaining Reproducibility

Example data should use fixed values independent of current wall-clock time or environment state. When dynamic data is needed, use seeded fixture factories and log seeds on failures.

## 17. End-to-End Example: Changing an Enrollment Event Across Multiple Teams

Suppose Enrollment emits `EnrollmentConfirmed`. Notification wants `learnerId` included so it can send emails without calling the Enrollment API back.

### 17.1. Current State

- Enrollment emits the event after enrollment commits.
- Payload includes `enrollmentId`, `courseId`, `occurredAt`.
- Notification reads `enrollmentId` and calls Enrollment API to fetch the learner.
- Analytics uses `courseId` and `occurredAt`.

### 17.2. Proposal

Add `learnerId` to the event so Notification eliminates one API callback.

### 17.3. Questions to Resolve

**Business**

- Is `learnerId` a stable identifier?
- Can the event emit while enrollment is pending?
- Is `occurredAt` commit time or emission time?
- If enrollment cancels immediately afterward, how are old events handled?

**Technical**

- Do old consumers ignore new fields?
- Does the schema registry permit optional fields?
- Are defaults needed when reading old events?
- Can event replays contain version 1 payloads?
- Does Notification still ever need to call Enrollment API?

**Operational**

- Can we track which version each consumer reads?
- Does rolling back the producer affect new consumers?
- Can both versions be emitted concurrently?

### 17.4. Contract Decisions

After owner confirmation, teams agree:

- `learnerId` is required starting from schema v2.
- Schema v1 stays supported during transition.
- Consumers must handle v1 events by fetching `learnerId` from API or using an approved fallback.
- `occurredAt` retains its meaning as enrollment commit time.
- Events carry a stable `eventId` for consumer deduplication.

### 17.5. Normative Examples

~~~gherkin
Scenario: Notification processes version 2 enrollment event
  Given enrollment ENR-501 is committed
  And v2 event includes learnerId LEARNER-17
  When Notification receives EnrollmentConfirmed
  Then notification is sent to learner LEARNER-17
  And Notification does not query Enrollment API for learnerId
  And eventId is recorded to prevent duplicate processing
~~~

~~~gherkin
Scenario: Notification processes version 1 event during transition
  Given v1 event lacks learnerId
  And event contains enrollmentId ENR-501
  When Notification receives the event
  Then Notification uses the approved fallback to obtain learnerId
  And processes the event under the same business rules
~~~

### 17.6. Rollout Plan

1. Enrollment expands schema and emits `learnerId` per v2 or agreed compatible format.
2. Notification deploys support for both v1 and v2.
3. Contract tests run against both payloads.
4. Provider verification confirms new events match schema and semantics.
5. Monitor v1/v2 event counts and consumer errors.
6. Once all consumers migrate, mark v1 deprecated.
7. After sunset window and consumer inventory verification, retire v1.

### 17.7. Evidence to Archive

- Change proposal ID.
- Domain owner decision.
- v1 and v2 schemas.
- Normative examples.
- Consumer contracts.
- Provider verification reports.
- CI runs and release versions.
- Telemetry confirming consumer migration.
- Deprecation and retirement decisions.

This example shows how changing a single field touches multiple teams, requiring specification maintenance across schemas, semantics, consumers, rollouts, and evidence.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Each team keeps its own spec copy | Conflicting rules | Designate authoritative source and link to it |
| No contract owner | Nobody resolves changes | Assign owner and decision authority |
| Sharing sample payloads only | Ignores semantics, retries, and ordering | Add conditions, states, and side effects |
| Assuming added fields are always compatible | Old consumers may reject them | Verify consumers and schema policies |
| Checking schemas only | Misses semantic shifts | Review domain examples |
| Consumers guessing field meanings | Divergent team interpretations | Maintain glossary and normative examples |
| Changing producer before notifying consumers | Consumers may break | Change proposals and migration plans |
| Updating code but forgetting examples | Specification drift | CI and synchronized artifact reviews |
| Editing expected values to turn CI green | Legitimizes defects | Cross-check source and approve changes |
| Dropping old versions immediately | Breaks replays or slow consumers | Expand-contract and deprecation |
| Testing happy paths only | Bugs in duplicates, timeouts, transitions | Add failure/recovery examples |
| Failing to record decisions | Unknown why contracts changed | Record change ID, owner, and revision |
| Using real data in examples | Information leakage | Synthetic data and externalized secrets |
| Forcing every team to review every change | Slow and noisy workflows | Invite only impact-affected teams |

## 19. Process for Maintaining Specifications by Example

1. Identify rules or contracts and their authoritative sources.
2. Assign owners, producers, consumers, and decision authorities.
3. Write normative examples for success, rejection, boundaries, and key failures.
4. Attach IDs, versions, statuses, and requirement links.
5. Assess changes across structure, semantics, and consumer impacts.
6. Author change proposals with before/after examples.
7. Review with affected teams and business owners.
8. Finalize compatibility policies, versions, and migration plans.
9. Update schemas, executable examples, and contract tests.
10. Run CI, consumer contracts, and provider verifications.
11. Deploy using compatibility strategies.
12. Monitor consumers and behavior during rollout.
13. Deprecate and retire old versions per decision.
14. Audit for drift and update traceability after every release.

## 20. Multi-Team Checklist

- [ ] Every rule and contract has an authoritative source.
- [ ] Owners and decision authorities are defined.
- [ ] Involved producers and consumers are listed.
- [ ] Examples distinguish illustrative, normative, and executable forms.
- [ ] Every example has an ID, purpose, version, and status.
- [ ] Examples cover success, rejection, boundaries, and failure/recovery appropriately.
- [ ] API/event payloads accompany semantics, timing, and side effects.
- [ ] A glossary aligns terminology across teams.
- [ ] Change proposals contain before/after examples and impact analyses.
- [ ] Changes are classified structurally and semantically.
- [ ] Consumers are notified and given migration windows.
- [ ] Versioning and deprecation policies are clear.
- [ ] Expand-contract is used when producer/consumer rollouts diverge in timing.
- [ ] Consumer contracts and provider verifications are executed.
- [ ] CI checks schemas, examples, compatibility, and traceability appropriately.
- [ ] CI schema diffs do not replace semantic reviews.
- [ ] Failed tests are checked against sources before altering expected results.
- [ ] Old examples are marked deprecated or retired rather than erasing needed history.
- [ ] Example data contains no secrets or real personal information.
- [ ] Evidence links to versions, commits, environments, and test runs.
- [ ] Periodic audits detect specification drift.

## Conclusion

When multiple teams develop together, specifications by example must be maintained as contracts with clear owners, authoritative sources, versions, and change workflows. Examples must clarify conditions, payloads, semantics, states, and outcomes; affected teams must review changes before they take effect. Consumer contracts, provider verification, and CI catch discrepancies early, while expand-contract and deprecation enable safe rollouts across unsynchronized team releases. Preserve change proposals, decisions, evidence, and version histories so every team knows which agreement it relies upon. A living specification retains value when examples, implementations, and actual usage stay aligned across changes.
