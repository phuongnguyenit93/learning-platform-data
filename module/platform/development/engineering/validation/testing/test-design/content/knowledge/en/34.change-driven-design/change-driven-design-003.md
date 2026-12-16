# Preserving Change History of Expected Results and Rationale

## Objectives and Scope

An expected result is the criterion used to decide whether a system behavior is correct. When requirements, business rules, API contracts, or product decisions change, expected results may also change. If a team directly overwrites an old test to reflect new behavior without preserving history, past evidence loses context: reviewers can no longer tell which rules earlier software versions were evaluated against, why results were accepted at that time, who approved the change, or when the new expectation took effect.

In change-driven test design, every expected result must have provenance and history. An execution run must be tied to the exact version of the requirement, test case, data, and oracle used at runtime. When expectations change, the team must create a new revision or a linked successor, documenting the rationale, impact, effective date, and approval. A PASS result from an earlier run must still be interpreted against the old expected result; it must never be reinterpreted using the new expectation.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on how to maintain the change history of expected results and their rationale. Learners will examine baselines, versioning, decision logs, traceability, test oracles, golden data, snapshots, API contracts, test data, approvals, and audits. The goal is to ensure changes can be explained, verified, and traced from requirements to tests, execution results, and release decisions.

After this lesson, learners will be able to:

- Explain why expected results must be versioned.
- Distinguish requirement changes from test oracle or test implementation changes.
- Preserve evidence of previous runs when expectations change.
- Record business rationale, decision sources, approvers, and effective dates.
- Link revisions across requirements, test cases, test data, and expected results.
- Analyze the impact of changes on the test suite and coverage objectives.
- Handle changes taking effect by time, tenant, API version, or feature flag.
- Manage snapshots, golden files, and reference data without losing history.
- Distinguish intentional behavior changes from regressions.
- Design migration and compatibility tests for old/new behaviors.
- Trace defects, waivers, release decisions, and retests.
- Establish a review process so change history is complete, verifiable, and auditable.

## 1. Why Preserve Expected Result History?

### 1.1. Expected Results Are Part of the Test Contract

A test case is not just inputs and steps. The expected result expresses what the system must do under the active requirement. For example, when a customer cancels an order:
- Previously, the cancellation fee was a flat rate.
- After a product decision, the fee depended on cancellation timing.
- After a regulatory change, a customer segment was exempted from fees.

If a test retains only the latest expectation, the team can no longer tell why an earlier build was marked FAIL or PASS. Editing execution history to replace old expected results with new values compromises the integrity of previously generated evidence.

### 1.2. Changing Expectations Does Not Automatically Mean Fixing a Bad Test

Expected results can change because:
- A business rule changed.
- A requirement was clarified.
- An API contract changed schema or semantics.
- Pricing, tax, or access policies changed.
- Legal regulations or standards were updated.
- A product owner approved an exception.
- A defect was confirmed and the original expected result was actually wrong.
- The test oracle or reference data had a bug.
- The system transitioned to a different version or configuration.

Distinguish the cause. An approved behavior change can be a valid update; an expected result modified to hide a defect is an invalid change.

### 1.3. History Supports Release Decisions

When evaluating a release, the team may need to answer:
- Which rule was the previous build tested against?
- Which rule is the current build tested against?
- Which decision drove the expectation change?
- Which tests have been re-executed?
- Which tests have not run against the new revision?
- Are any customers or tenants still using the old rule?
- Are there backward compatibility risks?
- Who accepted unverified portions?

Without history, answers rely on memory or scattered chats, weakening explainability and auditability.

### 1.4. Never Rewrite the Past

A key principle is preserving completed execution records. If test `TC-ORDER-014` version 1 ran on build `B100` with expected result `ER-1` and PASSED, that record must continue to show:
- Test version: 1.
- Expected result version: `ER-1`.
- Requirement revision: `R3`.
- Build: `B100`.
- Actual result and evidence at that time.

When the rule changes, create test version 2 or a new revision with expected result `ER-2`. New runs reference the new version. Do not mutate old records to make it look as if build `B100` was evaluated under `ER-2`.

### 1.5. History Must Carry Meaning, Not Just Timestamps

A line saying "updated at 10:32" fails to explain:
- What changed?
- Why did it change?
- Which old results were affected?
- When does the change take effect?
- Who approved it?
- Which tests must be rerun?

Useful history requires change details and relationships between versions, not just file modification times.

## 2. Distinguishing Requirements, Test Cases, Oracles, and Actual Results

### 2.1. Requirement Revision

A requirement describes a demanded behavior or constraint. Each revision needs a stable identifier and history:
- Requirement ID.
- Revision/version.
- Content or rule.
- Status: proposed, approved, superseded.
- Effective date.
- Decision source.
- Owner and approver.
- Superseded or related requirements.

Do not reuse the same ID and silently alter its meaning if the process requires version traceability. Keep the ID stable and increment the revision.

### 2.2. Test Case Revision

A test case describes how to verify one or more requirements. Revisions may change when:
- Inputs or preconditions change.
- Steps change.
- Expected results change.
- Test data or setup changes.
- Platform scope changes.
- Oracles or assertions are updated.

Minor wording edits do not necessarily alter semantics. Processes should distinguish editorial updates from behavioral updates to decide whether to increment revisions.

### 2.3. Test Oracle Revision

A test oracle is the mechanism or source used to determine the correct outcome. Examples:
- A fee calculation rule.
- A versioned tax table.
- A golden file.
- A schema contract.
- A reference model/implementation.
- An expected response set.
- A database verification invariant.

Oracles can change independently of test steps. If an oracle changes without changing test steps, still record the oracle version to interpret execution outcomes.

### 2.4. Actual Result

The actual result is what was observed during execution. It must never be altered just because a new expected result emerges. If the old actual result was 100,000 VND and the new expectation is 95,000 VND, the old record keeps actual 100,000 VND alongside expected 100,000 VND from the old revision. Runs against the new revision compare against 95,000 VND.

### 2.5. Evidence and Verdict

Evidence is the data supporting a verdict:
- Request/response.
- Database snapshot.
- Event or audit record.
- Logs and traces.
- Screenshots or videos.
- Metrics.
- Artifact hashes.
- Results from external providers.

A PASS/FAIL verdict is determined against a specific expected result and oracle. When an oracle is confirmed faulty, log a test correction decision, re-evaluate related results, and preserve the original verdict history.

## 3. Versioning Models for Expected Results

### 3.1. Using Explicit Revisions

A simple model:
- Requirement `REQ-FEE-01` revision 3.
- Test `TC-FEE-014` revision 2.
- Oracle `OR-FEE-2026-04`.
- Test data set `DATA-FEE-07`.
- Execution `RUN-2026-0421-03`.

Execution records store references to all relevant versions. Organizations can define their own ID conventions; what matters is avoiding ambiguity between requirement, test, and oracle revisions.

### 3.2. When to Create a New Revision?

Create a new revision if a change alters:
- Verified behavior.
- Input domains or equivalence classes.
- Expected values, statuses, or side effects.
- Pass/fail conditions.
- Role, tenant, platform, or API version scope.
- Thresholds, units, or metric formulas.
- Reference data sources.
- Post-conditions or invariants.

Edit history alone can suffice if the change does not affect semantics—such as fixing typos or improving clarity without changing actions or expected outcomes. When unsure, review to assess impact.

### 3.3. Immutable Execution References

Each run should save a snapshot or immutable reference to:
- Test case revision.
- Expected result/oracle revision.
- Requirement revision.
- Test data version.
- Build artifact.
- Environment/configuration.
- Automation script version.
- Dependency/provider contract version if relevant.

If a test management system only links to "latest," that link cannot reproduce historical outcomes. Store revision IDs, artifact IDs, or snapshot hashes.

### 3.4. Version Numbers and Semantic Changes

You may use:
- Major revision: changes semantics or broad impact scope.
- Minor revision: adds compatible conditions or test scenarios.
- Patch revision: edits descriptions without changing semantics.

This is only a convention. If tools only support incrementing revision numbers, record the change type in the changelog. Avoid semantic versioning if it introduces unnecessary complexity for the team.

### 3.5. Supersede Instead of Delete

When a test or expected result no longer applies:
- Mark as superseded/retired.
- Record the replacing revision.
- Record the retirement date.
- Preserve execution history.
- Keep requirement and defect links.
- State the reason for retirement.

Hard deletion breaks traceability, especially when investigating past releases or incidents.

## 4. Recording Change Rationale Verifiably

### 4.1. What Questions Does a Good Change Rationale Answer?

Every semantic change should document:
1. What changed?
2. What was the old behavior?
3. What is the new behavior?
4. Why is the change needed?
5. Which requirement source or evidence supports it?
6. Who proposed it and who approved it?
7. When does it take effect?
8. Which components, tenants, API versions, or releases are impacted?
9. Which tests and evidence need updating?
10. Are any risks or exceptions accepted?

A reason like "per new requirement" is insufficient without an accessible requirement ID, decision record, or authoritative source.

### 4.2. Distinguishing Cause and Resolution

Example:
- Cause: free cancellation policy extended to unconfirmed orders.
- Decision: cancellation fee is 0 for `CREATED` and `PENDING` statuses.
- Expected result change: from 20,000 VND to 0 VND for those two statuses.
- Scope: new orders from the effective date, per defined region.
- Tests to add: boundaries by state, region, and time.

Do not record the rationale simply as "change expected fee to 0." That describes the test edit, not the business reason.

### 4.3. Decision Logs

A decision log may contain:
- Decision ID.
- Creation date and effective date.
- Context.
- Problem to decide.
- Options considered.
- Chosen decision.
- Rationale and trade-offs.
- Approver.
- Affected requirements and tests.
- Migration/rollback plan.

Decision logs help others understand why an option was chosen even after original decision-makers leave the project.

### 4.4. Distinguishing Change Request, Defect, and Clarification

- **Change request:** request to change previously accepted behavior.
- **Defect:** current behavior fails to meet the active requirement.
- **Clarification:** resolves ambiguity in an existing requirement, potentially confirming originally intended behavior.
- **Test correction:** original test oracle or test implementation was faulty.
- **Environment/data correction:** test setup did not match defined conditions.

Each type can lead to editing an expected result, yet their causes and impacts differ. Proper classification prevents logging defects as feature changes or vice versa.

### 4.5. Do Not Use Rationale to Legitimize Bad Results

If a test FAILS, never edit its expected result just to make it PASS. Before modifying, prove one of these conditions:
- The official requirement changed.
- The original requirement was misunderstood and an official clarification decision exists.
- The oracle has a confirmed bug.
- Test setup failed to reflect required conditions.

Without evidence, keep the status FAIL and open a defect or requirement question.

## 5. Impact Analysis When Expected Results Change

### 5.1. Starting From the Source of Change

Identify:
- Requirement ID and revision.
- Changed rule or decision.
- Affected components and APIs.
- Effective date.
- Release/version.
- Tenant, region, role, or feature flag.
- Whether existing data is affected.

Do not only grep for expected value strings in test files; one rule can span multiple tests, services, and test data fixtures.

### 5.2. Finding Directly and Indirectly Dependent Tests

A change can impact:
- Directly linked test cases.
- Tests sharing the same oracle.
- Tests using fixtures or golden data.
- Regression tests for related behaviors.
- API contract tests.
- State transition tests.
- Report/export tests.
- Integration tests with downstream consumers.
- Tests across other platforms or configurations.

Traceability must uncover both direct relationships and dependencies via data or components.

### 5.3. Evaluating Coverage Objectives

After a rule changes, new objectives may emerge:
- New input classes.
- New boundaries.
- New decision rules.
- New state transitions.
- Effective-date boundaries.
- Compatibility paths for legacy data.
- Rollback behaviors.
- Tenant-specific exceptions.

Do not merely update the expected value of a single existing test if the change introduces new conditions to verify.

### 5.4. Classifying Affected Tests

| Impact Level | Meaning | Action |
|---|---|---|
| Direct | Expected result or test steps change | Create revision and re-review |
| Indirect | Shares affected rule/data/component | Analyze and select for regression |
| Compatibility | Old behavior still supported within a scope | Add tests by version/tenant/date |
| Unaffected | Evidence shows no dependency on the change | Keep unchanged, document rationale if needed |
| Unknown | Dependency not yet determined | Do not declare unaffected; investigate |

### 5.5. Risk-Based Prioritization

Prioritize re-testing based on:
- Impact if behavior is wrong.
- Likelihood of regression.
- Propagation scope of the rule.
- Volume of affected data or users.
- Rollback capability.
- Financial, security, or legal sensitivity.
- Size and complexity of the change.

A one-line change can carry high risk if it sits inside pricing or authorization rules. Line count is not an adequate measure of regression scope.

## 6. Changes Effective by Time and Scope

### 6.1. Effective Date

A new rule may apply starting from a specific timestamp. Tests must distinguish:
- Requests just before effective time.
- Requests right at effective time.
- Requests just after effective time.
- Data created before but processed after effective time.
- Retries of old operations after the effective date.
- Batches running across the time boundary.

Expected results must specify whether policy selection uses creation time, transaction time, processing time, or commit time.

### 6.2. Timezone and Clock

If effective time is defined in local time:
- Document the authoritative timezone.
- Specify inclusive/exclusive boundaries.
- Test daylight saving transitions if applicable to the region.
- Use a controllable clock in tests.
- Record both the instant and local representation.
- Do not rely on the test runner machine's clock.

Test oracles should record the policy version and timezone rule if they affect outcomes.

### 6.3. Tenant, Region, and Customer Segment

Changes may apply to:
- A specific tenant.
- A country/region.
- A customer segment.
- A subscription plan.
- A transaction type.
- An API version.

Tests must verify both in-scope and out-of-scope groups. Testing only the new tenant can miss cases where the new rule leaks into legacy tenants.

### 6.4. Feature Flags and Staged Rollout

If new behavior is controlled by a feature flag:
- Flag OFF keeps old behavior.
- Flag ON applies new behavior.
- Enabling a flag for specific tenants isolates scope properly.
- Toggling a flag mid-session or mid-workflow has clear semantics.
- Flag rollback has defined expected behavior.
- Test data and runs record the flag configuration.

Do not conclude new behavior is tested if the actual test run executed with the flag OFF.

### 6.5. API Version and Compatibility

If API v1 retains old behavior while v2 applies new behavior:
- Test v1 with old expected results.
- Test v2 with new expected results.
- Test consumer compatibility.
- Verify response schemas and error semantics.
- Check data shared between the two versions.
- Define sunset dates or support policies.

An internal change must not silently alter published contracts when compatibility is a requirement.

## 7. Managing Test Oracles and Reference Data

### 7.1. Oracles Can Reside Outside Test Cases

Expected results can come from:
- Approved decision tables.
- Pricing/tax catalogs.
- API schemas.
- Reference implementations.
- Golden files.
- Database snapshots.
- Rule engines.
- Standards or policy documents.

Every source requires a version, owner, and effective date. If a test fetches "latest policy" at runtime without storing the version, historical results may become irreproducible.

### 7.2. Golden Files and Snapshots

When using golden files:
- Store version or immutable artifact IDs.
- Record generation provenance.
- Record update rationale.
- Review diffs before accepting.
- Distinguish intentional changes from output drift.
- Preserve old files and execution references.

Do not auto-update snapshots just because current test output differs from the snapshot. Snapshots serve as oracles; accepting a new snapshot requires review.

### 7.3. Generating Expected Data Independently

If tests and production code use the same function to compute expected values, the same defect can appear in both and tests still PASS. Whenever possible:
- Use approved decision tables or independent reference data.
- Use an independent reference calculation.
- Verify supplementary invariants.
- Perform manual sample reviews for critical logic.
- Store sources and versions of expected data.

### 7.4. Versioning Test Data

Test data can also change:
- New schemas.
- New default values.
- Modified seed records.
- Updated reference data lists.
- Changed fixture cleanup.
- Changed data masking or synthetic generation.

Runs should log dataset/fixture versions. If data changes, expected results may shift even if code and requirements stay unchanged.

### 7.5. Data Migrations and Historical Records

When new rules apply to old data, clarify:
- Is historical data migrated?
- Are previously calculated values preserved?
- Is recomputation permitted?
- What must audit history retain?
- Must historical reports remain reproducible exactly as issued?

Tests must verify pre-/post-migration data and traceability indicating which rule revision produced a value.

## 8. Example: Changing Order Cancellation Fee Rules

### 8.1. Old Rule and New Rule

Suppose the old rule:
- Any confirmed, unshipped order incurs a 20,000 VND cancellation fee.

New rule:
- Orders in `CREATED` or `PENDING` cancel for free.
- Orders `CONFIRMED` but not `SHIPPED` incur a 10,000 VND fee.
- `SHIPPED` orders cannot be cancelled via self-service.
- New rule applies from July 1st in the specified timezone.

Do not simply replace 20,000 with 10,000 in a single test. The new rule introduces additional states, time boundaries, and rejection behaviors.

### 8.2. Sample Decision Log

| Field | Content |
|---|---|
| Decision ID | DEC-CANCEL-FEE-004 |
| Requirement | REQ-CANCEL-01 |
| Previous revision | R2 |
| New revision | R3 |
| Previous behavior | Flat 20,000 VND fee |
| New behavior | Free for CREATED/PENDING; 10,000 VND for unshipped CONFIRMED; SHIPPED disallows self-cancel |
| Reason | Customer care policy adjustment |
| Effective time | July 1st, approved timezone |
| Scope | Orders falling under new policy |
| Approver | Product owner and business owner |
| Impacted tests | TC-CANCEL-001 through TC-CANCEL-008 |
| Rollback | Revert to policy revision R2 per release procedure |

IDs and numbers are illustrative. Real projects should pull them from approved decisions.

### 8.3. New Test Objectives

| Objective | Input/state/time | Expected result |
|---|---|---|
| OBJ-01 | CREATED, before effective time | Fee 0 per active rule |
| OBJ-02 | PENDING, after effective time | Fee 0 |
| OBJ-03 | CONFIRMED, not SHIPPED | Fee 10,000 VND |
| OBJ-04 | SHIPPED | Reject self-service cancellation |
| OBJ-05 | Just before effective time | Apply old rule |
| OBJ-06 | Exact effective boundary | Per finalized inclusive/exclusive rule |
| OBJ-07 | Just after effective time | Apply new rule |
| OBJ-08 | Retry old request | Do not double-charge fee or duplicate cancellation effect |

### 8.4. Preserving Historical Results

A run before the effective date:
- Requirement revision R2.
- Test revision v2.
- Oracle policy R2.
- Actual fee: 20,000 VND.
- Expected fee: 20,000 VND.
- Verdict: PASS.

A run after the effective date:
- Requirement revision R3.
- Test revision v3.
- Oracle policy R3.
- Actual fee: 10,000 VND for unshipped CONFIRMED order.
- Expected fee: 10,000 VND.
- Verdict: PASS.

Do not update the old run to show expected fee 10,000 VND. The old build was evaluated under R2.

## 9. Example: Changing Expected Results Due to Faulty Oracle Discovery

### 9.1. Distinguishing Product Defects From Oracle Defects

Suppose a tax test expects 8%, but the active official policy mandates 10%. The test runs and the product returns 10%. Looking solely at the expected result, the test FAILS. After checking the authoritative source, the team finds the test oracle had a bug.

How to handle:
1. Keep the old execution record with expected 8%, actual 10%, verdict FAIL.
2. Create a defect or test correction record for the oracle.
3. Verify the policy source and effective scope.
4. Create a new oracle revision with 10%.
5. Review all tests sharing that oracle.
6. Rerun tests against the evaluated build.
7. Link new runs to the new oracle revision.
8. Note that the old FAIL was due to a faulty oracle, not proof of product error under the active rule.

### 9.2. Do Not Delete Defect History

If a defect ticket was opened due to the test FAIL, close it with classification "test oracle incorrect" once evidence is confirmed. Keep the defect and closing rationale so reviewers understand why the verdict was resolved. Do not delete the ticket or alter the actual result.

### 9.3. Assessing Impact Scope

Find all tests using:
- The same tax table.
- The same expected-tax helper.
- The same golden response.
- The same report fixture.
- The same API contract.

Rerun tests matching appropriate risk and dependencies. Do not fix only the first test where the faulty oracle was spotted.

## 10. Process for Managing Expected Result Changes

### 10.1. Change Intake

Record:
- Change ID.
- Request source.
- Affected requirements/rules.
- Rationale.
- Proposer.
- Proposal date.
- Urgency.
- Target effective date.

Do not modify tests before knowing whether the change is approved or merely proposed.

### 10.2. Verification and Approval

Verify:
- Authoritative decision source.
- Old and new content.
- Scope of application.
- Exceptions.
- Effective date/time.
- Compatibility.
- Migration/rollback.
- Risk.
- Responsible owner.

If the requirement is ambiguous, log a clarification request. Do not invent expected results on behalf of the business owner.

### 10.3. Impact Analysis

Locate:
- Test cases.
- Coverage objectives.
- Oracles.
- Test data.
- Automation.
- API contracts.
- Consumers/downstream systems.
- Platforms/configurations.
- Existing execution evidence.
- Releases using the old rule.

Tag items as direct, indirect, compatibility, unaffected, or unknown.

### 10.4. Creating Revisions and Updating Traceability

- Create a new requirement revision.
- Create a new test revision if semantics changed.
- Create a new oracle/data version if the expected source changed.
- Keep links to old revisions.
- Record change rationale.
- Update coverage objectives.
- Link defect/change decisions if applicable.

### 10.5. Test Design Review

Reviewers verify:
- New expected results match requirements.
- Whether old tests still apply in another scope.
- Boundaries and negative paths are updated.
- Test data matches effective timing.
- Oracles are independent and versioned.
- Tests are neither duplicated nor orphaned from links.
- Historical runs retain old references.

### 10.6. Execution and Evidence Storage

Run tests based on risk:
- Directly impacted tests.
- Tests sharing the oracle.
- Regression tests of critical flows.
- Compatibility tests for old/new scopes.
- Migration/rollback tests.
- Platform/tenant tests.

Each run records build, environment, test revision, requirement revision, oracle revision, and dataset version.

### 10.7. Closing the Change

A change is closed only when:
- The decision is approved.
- Test design is updated.
- Impact review is complete.
- Mandatory tests have execution results or risk waivers.
- Related defects are addressed.
- Traceability is complete.
- Residual risks have owners.
- Release notes or audit records are updated if needed.

## 11. Handling Rollbacks and Coexisting Versions

### 11.1. Rollback Does Not Erase New History

If a new policy causes defects and requires rollback:
- Keep the new revision with status superseded/rolled back.
- Record the rollback decision and rationale.
- Specify which version takes effect again.
- Create or restore the appropriate test revision.
- Check data created under the new policy.
- Verify reverse migration or compatibility behavior.

Do not delete the new revision because it was active for a period of time.

### 11.2. Coexisting Policies

You may encounter:
- Tenant A using rule R2.
- Tenant B using rule R3.
- API v1 keeping the old contract.
- API v2 using the new contract.
- Pre-effective-date transactions keeping creation-time policy.

Tests must identify the policy selection key and verify the right rule is selected. Do not use a single global expected result if behavior depends on tenant, version, or time.

### 11.3. Data Migration

If old records must be migrated:
- Identify source and target revisions.
- Record migration ID/version.
- Check counts of records read/written/skipped.
- Verify idempotency when re-running migration.
- Check rollback or recovery.
- Keep audit mappings from old records to new records.
- Verify reports and downstream consumers.

A migration succeeding in record counts does not prove business values are accurate.

### 11.4. Backward Compatibility

When old and new consumers operate concurrently:
- Old consumers still receive responses per old contract.
- New consumers handle the new contract.
- New fields have clear default or optional semantics.
- New enums do not crash old consumers.
- Error mappings remain stable per version.
- Data stores support both behaviors during transition.

Tests must verify actually supported version combinations rather than assuming automatic compatibility.

## 12. History in Test Automation and Snapshot Testing

### 12.1. Versioning Scripts and Assertions

Changes to automation scripts can affect outcomes:
- Assertions added or removed.
- Tolerances widened.
- Retry wrappers modified.
- Selectors changed.
- Data setups changed.
- Comparison normalizations changed.

Each run should record the script's commit or version. If an assertion tolerance relaxes from 0.1% to 1%, the rationale must explain why the new limit complies with requirements.

### 12.2. Snapshot Updates

Snapshot update workflow:
1. Run tests and capture diffs.
2. Determine whether differences reflect intentional behavior changes.
3. Compare against the requirement revision.
4. Review each changed part.
5. Record rationale and approver.
6. Create a new snapshot version.
7. Retain the old snapshot.
8. Rerun tests and store evidence.

Do not auto-accept full snapshot diffs when unrelated or unexpected changes exist.

### 12.3. Tolerance and Rounding

If an expected result is an approximate value:
- Record tolerance.
- Record units and precision.
- Record rounding mode.
- Record comparison scope.
- Record tolerance source.
- Version tolerance alongside the oracle.

Do not alter tolerance simply to reduce flaky failures. If the environment has noise, separate measurement tolerance from business tolerance.

### 12.4. Nondeterministic Behavior

For outputs with timestamps, random IDs, or non-guaranteed ordering:
- Identify which fields require normalization.
- Preserve fields with business meaning.
- Record normalization rule versions.
- Ensure important differences are not stripped out.
- Save raw outputs when investigation is needed.

Over-broad normalization can cause tests to miss defects. All changes to normalization rules need review and history.

## 13. Quality and Integrity of History

### 13.1. Audit Fields

A change record should contain:
- Entity ID.
- Old/new revisions.
- Changed fields.
- Old/new values or diff references.
- Reason.
- Change/decision ID.
- Actor.
- Reviewer/approver.
- Timestamp.
- Effective date.
- Related requirement/test/oracle IDs.

Depending on security policies, sensitive raw values may be omitted in favor of hashes or controlled references.

### 13.2. Change Permissions

Not everyone should be allowed to edit expected results or approve behavior changes. Roles can be separated into:
- Proposer.
- Test author.
- Test reviewer.
- Business owner approving rules.
- Release owner accepting residual risk.

For critical rules, authors should not self-approve changes when processes require separation of duties.

### 13.3. Protecting Historical Records

Consider:
- Append-only history.
- Access-controlled audit logs.
- Artifact checksums.
- Retention policies.
- Backups.
- Disallowing edits to finalized execution results.
- Correction records instead of overwrites.
- Versioned exports/reports.

If metadata of an old execution needs fixing, record a correction event while retaining the previous value.

### 13.4. Time and Event Ordering

Use timestamps with explicit timezone/offset or store standard instants. Do not rely on UI display order when events arrive asynchronously. When causal order matters, use revision numbers, sequences, or event IDs. Clock skew can prevent timestamps from reflecting true order.

### 13.5. Retention and Accessibility

History must be retained long enough per:
- Audit requirements.
- Customer contracts.
- Release lifecycles.
- Regulatory rules.
- Incident investigation timelines.
- Business data retention policies.

Do not retain sensitive data indefinitely without basis. Store minimal references and metadata when appropriate while ensuring authorized personnel can access them when needed.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Overwriting old expected results | Loses basis for evaluating historical runs | Create a new revision |
| Saving only edit timestamps | Unknown what changed or why | Record diffs, rationale, and decision IDs |
| Treating every FAIL as a product defect | Ignores faulty oracles/test data | Classify product, oracle, data, environment |
| Changing expected results to make tests PASS | Hides regressions | Require decision sources and review |
| Not versioning oracles | Cannot reproduce verdicts | Store oracle revision/hash |
| Linking "latest" in execution records | Old runs point to new expectations | Store immutable references |
| Omitting effective dates | Applies wrong rule over time | Test boundaries and policy timing |
| Testing only the changed tenant | New rule may leak to other tenants | Test both in-scope and out-of-scope |
| Auto-accepting snapshots | Golden files may embed defects | Review diffs and rationale |
| Not updating test data | Expected fails even when code is right | Version fixtures and datasets |
| Deleting old tests upon retirement | Loses traceability | Mark superseded, keep history |
| Rolling back by deleting new revisions | Cannot explain past releases | Record rollback decisions |
| Skipping compatibility tests | Old consumers may break | Test version matrix |
| Failing to separate change vs. clarification | Misclassifies defects and features | Record change type |
| Updating only one direct test | Misses tests sharing the oracle | Perform dependency-based impact analysis |
| Widening tolerances without rationale | Masks precision defects | Version and approve tolerances |
| Editing scripts without versioning | Run results cannot be reproduced | Store commit/script versions |
| Modifying finalized execution records | Compromises evidence integrity | Use append-only correction events |

## 15. Review Process for Expected Result Changes

1. **Intake:** create a change ID and record the request source.
2. **Classify:** change request, defect, clarification, oracle correction, or data/environment correction.
3. **Compare:** document old behavior, new behavior, and semantic differences.
4. **Verify:** confirm source, scope, effective date, and authority.
5. **Approve:** store decision ID, approver, and trade-offs.
6. **Analyze impact:** find related tests, oracles, fixtures, automation, platforms, and runs.
7. **Create revisions:** update appropriate requirement/test/oracle/data versions.
8. **Design additions:** add boundary, state, decision, and compatibility objectives.
9. **Review:** inspect expected results, rationale, and traceability.
10. **Execute:** run tests based on risk on specified builds and environments.
11. **Store evidence:** actual results, verdicts, logs, artifacts, and version references.
12. **Close change:** record residual risk, waivers, releases, and supersede history.

## 16. Practical Templates

### 16.1. Expected Result Revision Template

| Field | Content |
|---|---|
| Expected Result ID | ER-ORDER-014 |
| Revision | 3 |
| Test ID/version | TC-ORDER-014/v2 |
| Requirement revision | REQ-ORDER-02/R5 |
| Previous expected | Behavior before change |
| New expected | Behavior after change |
| Change type | Business change / Clarification / Oracle fix |
| Rationale | Business reason |
| Source decision | DEC-ORDER-004 |
| Effective time | Date/time and timezone |
| Scope | Tenant/API version/region |
| Approver | Authorized person |
| Supersedes | Previous ER revision |
| Impacted tests | List of related tests |

### 16.2. Change Rationale Template

| Field | Content |
|---|---|
| Change ID | CHG-001 |
| Context | Business context |
| Problem | Problem to solve |
| Previous behavior | Old behavior |
| Proposed behavior | New behavior |
| Reason/evidence | Source and justification |
| Alternatives | Options considered |
| Trade-offs | Impacts and risks |
| Scope | Component/tenant/version |
| Effective date | Effective time |
| Approver | Approver |
| Rollback plan | How to revert |

### 16.3. Decision Log Template

| Field | Content |
|---|---|
| Decision ID | DEC-001 |
| Decision date | Date of decision |
| Requirement IDs | Related requirements |
| Decision owner | Responsible owner |
| Options | Options evaluated |
| Selected option | Chosen option |
| Rationale | Justification |
| Rejected options | Unselected options and reasons |
| Impact | Test/system/customer impact |
| Effective revision | Effective revision |
| Review date | Next review date if needed |

### 16.4. Execution Reference Template

| Field | Content |
|---|---|
| Run ID | RUN-001 |
| Test ID/version | TC-001/v3 |
| Requirement revision | REQ-001/R5 |
| Expected result revision | ER-001/R3 |
| Oracle version/hash | OR-001/v4 |
| Test data version | DATA-001/v2 |
| Automation commit | Commit/script version |
| Build | Build/commit |
| Environment | Staging/configuration |
| Actual result | Observed output |
| Verdict | PASS/FAIL |
| Evidence | Logs, traces, snapshots |
| Timestamp | Instant and timezone |

### 16.5. Impact Analysis Template

| Dependency | Current Revision | Impact | Action |
|---|---|---|---|
| Requirement | R4 | Direct | Create R5 |
| Test case | v2 | Expected result changed | Create v3 |
| Oracle | v1 | Rule data changed | Create v2 |
| Fixture | v5 | Outdated seed values | Create v6 |
| API consumer | v1 | Compatibility risk | Contract test |
| Regression suite | Set A | Indirect | Select tests by risk |
| Historical run | RUN-001 | Unmodified | Keep R4/v2 references |

### 16.6. Review Checklist Template

| Question | Result |
|---|---|
| Is there an authoritative decision source? | Yes / No |
| Are old and new behaviors described? | Yes / No |
| Is the rationale traceable? | Yes / No |
| Are effective date and scope clear? | Yes / No |
| Was a requirement revision created? | Yes / No |
| Were test/oracle/data versions updated? | Yes / No / N/A |
| Is the impact analysis complete? | Yes / No |
| Were boundaries and compatibility considered? | Yes / No |
| Are historical executions preserved? | Yes / No |
| Are approver and residual risk recorded? | Yes / No |

## 17. Pre-Handoff Checklist

- [ ] Expected results have clear identifiers or revisions.
- [ ] Requirement revisions are linked to test revisions.
- [ ] Oracles and test data have versions or immutable references.
- [ ] Execution records preserve the expected result active at runtime.
- [ ] Old actual results and verdicts are never overwritten.
- [ ] Semantic changes have rationale and decision sources.
- [ ] Change requests, defects, clarifications, and oracle corrections are distinguished.
- [ ] Approvers and effective dates are recorded.
- [ ] Scopes by tenant, region, role, API version, or feature flag are clear.
- [ ] Time boundaries and timezones are verified if relevant.
- [ ] Impact analysis identifies both direct and indirect dependencies.
- [ ] New coverage objectives are added when rules create new conditions.
- [ ] Old tests are superseded instead of erasing history.
- [ ] Golden file/snapshot diffs are reviewed before acceptance.
- [ ] Tolerances, rounding, and normalization have rationale/versions.
- [ ] Migrations and rollbacks have appropriate tests.
- [ ] Compatibility of old/new consumers is verified.
- [ ] Reruns generate new execution records.
- [ ] Defects, waivers, and release decisions are traceable.
- [ ] Residual risks have owners and acceptance decisions.
- [ ] Reviewers can reconstruct the expected result of any historical run.

## Conclusion

Expected results must be managed as a versioned part of the test contract. When behavior changes, preserve old expectations and execution evidence, create new revisions for the relevant requirements, tests, or oracles, and record the business rationale, decision source, scope, and effective time. A test run is meaningful only when you can pinpoint exactly which versions it used.

A sound process connects change requests, decision logs, impact analyses, test revisions, oracles, reference data, and execution records. It distinguishes approved changes from regressions, uncovers impacted tests, verifies compatibility, and preserves historical reconstructibility. Never edit expected results just to make a test PASS; every semantic change requires evidence, review, and traceability so test outcomes always remain explainable.
