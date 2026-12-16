# Updating Models, Data, and Traceability Alongside Test Cases

Changing requirements trigger cascading updates. When a course's capacity increases, enrollment rules, test data, boundary values, decision tables, test cases, and coverage reports may all need updating. Editing only the expected result in a single test risks leaving behind outdated business models, fixtures, historical data, or other tests relying on the old rule.

Change-driven test design starts by understanding exactly what changed, tracing affected artifacts, and synchronously updating models, data, test cases, and traceability links. The aim is to keep the test suite aligned with the active requirement version while preserving history to explain why tests were added, modified, or retired.

This lesson explains how to manage changes in test design: change intake and classification, impact analysis, updating requirements and models, adjusting test data, modifying test cases, maintaining traceability, risk-based regression selection, and measuring coverage deltas. Examples illustrate handling course capacity changes, schema updates, and payment workflow changes.

## 1. What Is Change-Driven Test Design?

Change-driven test design organizes test design and maintenance activities around changes to requirements, rules, data, interfaces, architecture, or deployments.

Every change acts as a signal to re-examine potentially affected artifacts:

- Requirements and acceptance criteria.
- Business rules and decision tables.
- Data domains, equivalence partitions, and boundary values.
- State models, events, and transitions.
- API contracts and schemas.
- Test data, fixtures, and seed data.
- Test cases, expected results, and assertions.
- Test automation, mocks, and environments.
- Coverage items, traceability, and regression suites.

Not every change requires editing every artifact. Impact analysis is needed to determine what is genuinely affected, what needs verification, and what remains untouched.

### 1.1. Why Update Synchronously?

Suppose course capacity increases from 30 to 40. If only a single test case checking 30 is edited, the following may remain stuck on the old rule:

- Boundary items still treat 30 as the upper limit.
- Fixtures generate at most 30 enrollments.
- Decision tables still reject when enrollments equal 30.
- Load test data still creates 31 learners to test overselling.
- Coverage reports still link tests to the old requirement version.
- Model documentation still lists capacity = 30.

The test suite might keep passing while failing to prove the system meets the new requirement. Synchronous updates prevent false coverage and stop old tests from producing misleading conclusions.

### 1.2. Distinguishing Product Changes From Test Changes

| Change Type | Example | What to Review in Tests |
|---|---|---|
| Requirement change | Add condition that only verified learners may enroll | Update rules, decision tables, and test cases |
| Data change | Change `amount` field from integer to decimal | Update schema, fixtures, data classes, and assertions |
| Workflow change | Add `Refund Pending` state | Update state model, transitions, and stateful test data |
| API change | Rename a response field | Update contracts, adapter tests, and fixtures |
| Architecture change | Extract payment service | Re-evaluate integration boundaries and dependencies |
| Internal refactor | Rename function while keeping behavior identical | Check structural mappings; do not alter business oracles arbitrarily |
| Environment change | Upgrade database version | Review compatibility, fixtures, queries, and integration tests |

An implementation change does not automatically equate to a requirement change. Separate external semantics from internal structure to avoid unnecessary expected-result edits.

### 1.3. Goals of the Update Activity

After processing a change, the team should be able to answer:

- What is the active rule?
- Which models changed?
- Which test data remains valid?
- Which test cases must be updated, added, split, merged, or retired?
- Which tests must run for regression?
- Do coverage items and traceability reflect the new version?
- Which assumptions or risks remain unconfirmed?

## 2. Change Intake and Documentation

Do not start modifying tests from a brief message like "raise enrollment limit" or "change payment status." Document the change clearly enough to analyze impacts.

### 2.1. Change Record Fields

A change record may contain:

| Field | Content |
|---|---|
| Change ID | Unique change identifier |
| Title | Short descriptive title |
| Source | Ticket, requirement, decision, or incident |
| Owner | Person responsible for clarification |
| Reason | Reason for change |
| Current behavior | Behavior before the change |
| Target behavior | Behavior after the change |
| Affected scope | Modules, APIs, data, or workflows |
| Effective version | Applicable version or release |
| Compatibility | Backward compatibility requirements |
| Risk | Impact and priority |
| Acceptance criteria | Acceptance conditions |
| Status | Proposed, approved, implemented, verified, or rejected |

Projects do not need identical templates, but they must capture before/after differences and decision sources.

### 2.2. Comparing Before and After States

Write the change as a clear pair of statements:

**Before:** Course allows up to 30 active enrollments.

**After:** Course allows up to 40 active enrollments. Existing enrollments are not cancelled when the limit changes. New requests are accepted only when active enrollments are below 40.

This description clarifies what must be tested:

- The new limit value.
- Conditions right at the threshold.
- Behavior when existing data already has 30, 31, or 40 enrollments.
- Remaining seat updates.
- Impact on concurrent requests.
- Behavior if capacity is reduced in a future change.

### 2.3. Clarifying Undefined Details

A change may lack details. For example, if capacity drops from 40 to 25 when 32 learners are already enrolled, what should the system do?

Possible options include:

- Keep existing enrollments while blocking new ones.
- Cancel excess enrollments by priority rule.
- Put the course into an action-required state.
- Reject the configuration change.

This is a business decision, not a choice test designers should guess. Log an open question and hold finalizing expected results until an authoritative decision is made.

## 3. Classifying Changes Before Impact Analysis

Classification guides selection of appropriate models and design techniques. A single change request may span multiple categories.

### 3.1. Business Rule Changes

Examples:

- Adding an eligibility condition.
- Changing fee thresholds.
- Changing priority ordering.
- Changing refund policies.
- Changing role permissions.

Review equivalence partitions, boundaries, decision tables, logical conditions, scenarios, and risk items.

### 3.2. Data Domain or Schema Changes

Examples:

- Integer changed to decimal.
- Optional field becomes required.
- Adding an enum value.
- Renaming or splitting a field.
- Changing precision or length.
- Changing unique keys or data relationships.

Review schema contracts, data classes, boundaries, fixtures, migrations, historical data, and reader/writer compatibility.

### 3.3. State or Workflow Changes

Examples:

- Adding `Payment Review` state.
- Allowing cancellation within a new time window.
- Changing transitions after timeout.
- Adding retry or reconciliation events.

Update state models, transition tables, transition pairs, event ordering, invalid transitions, and stateful fixture data.

### 3.4. Integration Interface Changes

Examples:

- API field changes.
- Status code changes.
- Adding an idempotency header.
- Webhook schema changes.
- Provider error code changes.

Update consumer/provider contracts, adapter tests, mock responses, sandbox tests, and compatibility matrices.

### 3.5. Non-Functional Changes

Examples:

- Lowering target latency.
- Changing RTO/RPO.
- Increasing concurrent load.
- Adding audit requirements.
- Changing retention or security policies.

Update workloads, thresholds, fault scenarios, test data, metrics, and acceptance criteria.

### 3.6. Refactoring or Internal Changes

If external behavior stays constant, business tests generally remain unchanged. Still check:

- Do unit tests depend on implementation details?
- Did test hook or mock interfaces change?
- Did branch mappings change?
- Did integration boundaries shift?
- Did tests deleted along with old code remove needed evidence?

Do not assume every test failing after a refactor is a bad test. Internal changes may have accidentally broken real behavior.

## 4. Impact Analysis Using Traceability Graphs

A change often ripples through many artifact types. A traceability graph visualizes relationships across change, requirement, model, data, tests, and evidence.

Example:

~~~text
Change CHG-042
    |
    v
Requirement REQ-ENR-07
    |
    +------> Decision table DT-ENR
    |             |
    |             v
    |         Coverage items
    |             |
    |             v
    |         Test cases
    |             |
    |             v
    |         Execution evidence
    |
    +------> Capacity model
    |             |
    |             v
    |         Boundary items
    |
    +------> Enrollment data schema
                  |
                  v
              Fixtures
                  |
                  v
              Integration tests
~~~

This graph can be maintained via links in test management tools, issue trackers, repositories, or traceability tables.

### 4.1. Finding Direct Relationships

Start from modified artifacts:

- Requirement IDs.
- Rule IDs.
- Fields or API endpoints.
- States or events.
- Model components.
- Configuration keys.
- Test data builders.
- Directly linked test cases.

Direct links uncover immediately impacted areas.

### 4.2. Tracing Indirect Impacts

Follow dependency relationships further:

- Requirement change impacts decision table.
- Decision table change impacts test cases for individual rules.
- Test case change requires new fixtures.
- New fixtures impact setup and cleanup.
- API schema change impacts mocks and contract tests.
- New state impacts event consumers and status reports.
- Coverage item change impacts denominators and release reports.

Do not stop at test cases sharing keywords with the change request. A shared fixture or helper can impact many unlinked tests.

### 4.3. Classifying Impact Status

Statuses you can use:

- **Directly affected:** modified directly.
- **Indirectly affected:** depends on modified components.
- **Needs verification:** impact unknown; must be executed or inspected.
- **Unaffected with rationale:** analyzed with evidence confirming no impact.
- **Out of scope:** outside approved change scope.

Never mark `Unaffected` merely because no linked test was found. Provide rationale, e.g., independent component, unchanged contract, or data never traverses the new path.

## 5. Defining Blast Radius and Regression Scope

Blast radius is the extent of components, users, data, or features potentially impacted by a change.

### 5.1. Functional Scope

Ask:

- Which users or roles are affected?
- Which APIs change?
- Which workflows use this rule?
- What data is read or written?
- Do any background jobs, reports, or exports use this field?
- Do any partner systems consume this data?
- Are any migrations or backfills needed?

### 5.2. Technical Scope

Examine:

- Dependent services and modules.
- Database tables, views, indexes, and constraints.
- Message schemas and topics.
- Cache keys and serialization.
- Search indexes or data warehouses.
- Feature flags and configurations.
- Test harnesses, mocks, and test data builders.
- CI jobs and environment profiles.

### 5.3. User and Data Scope

A change may apply only to:

- New users.
- Existing users.
- Specific tenants.
- Data created in the new version.
- Historical data.
- A specific region or account type.

Tests must use data representing every group with distinct behavior. Testing solely with newly created accounts can miss legacy data bugs.

## 6. Updating Requirements and Acceptance Criteria

Requirements are the source of expected behavior. If requirements remain un-updated, test designers may edit tests per tickets while traceability continues pointing to stale rules.

### 6.1. Versioning Requirements

Record:

- Requirement ID.
- Previous revision.
- New revision.
- Change details.
- Effective date or release.
- Confirmer.
- Related requirements.
- Added or removed acceptance criteria.

Never overwrite history without preserving previous revisions. When investigating an older defect, teams must know which rule applied to that release.

### 6.2. Testable Acceptance Criteria

An acceptance criterion should specify:

- Initial conditions.
- Action or event.
- Expected outcome.
- Data effects.
- Error code or response on rejection.
- Time or ordering constraints if applicable.

Example:

**Given:** Course is open, has 39 active enrollments, and capacity is 40.

**When:** An eligible learner submits an enrollment request.

**Then:** Request succeeds, active enrollments become 40, and remaining seats equal 0.

**And:** Subsequent requests are rejected due to full capacity; no additional enrollment is created.

### 6.3. Recording Decisions and Assumptions

When multiple interpretations exist, save a decision record:

- Question to resolve.
- Options.
- Final decision.
- Rationale.
- Approver.
- Effective date.
- Affected requirements and test items.

This prevents test cases from becoming the sole place storing an unconfirmed assumption.

## 7. Updating Data Models and Input Domains

Data changes often reach beyond a single field. Changing one field's type can affect serialization, validation, databases, APIs, fixtures, reports, and calculations.

### 7.1. Comparing Before and After Schemas

Example:

| Attribute | Before | After | Impacts to Verify |
|---|---|---|---|
| `amount` | Integer | Decimal(12,2) | Precision, scale, rounding |
| `currency` | Optional | Required | Null, absent, and default |
| `status` | 3-value enum | 4-value enum | Old readers and new mappings |
| `learner_id` | Nullable | Not null | Historical data and migration |
| `created_at` | Local datetime | UTC instant | Timezone and conversion |

### 7.2. Updating Equivalence Partitions

When a data domain changes, re-examine equivalence classes:

- Are old valid classes still valid?
- Are there new classes?
- Have invalid classes changed?
- Do null and absent carry new semantics?
- Is the old data type still accepted during transition?
- Must legacy and new data be distinguished?

For instance, changing `amount` from integer to decimal can introduce new classes:

- Decimal with scale 0.
- Decimal with scale 1 or 2.
- Decimal exceeding scale 2.
- Negative numbers.
- Null.
- Invalid strings.
- Values exceeding precision.

### 7.3. Updating Boundary Items

If the `amount` cap shifts from 999,999 to 999,999.99 or precision changes, boundary items must be recalculated for the new type and unit.

Check:

- Minimum value.
- Maximum value.
- Just below and above limits.
- Valid and invalid scales.
- Half-unit rounding.
- Overflow during type conversion.
- Negative or zero values if business-relevant.

Do not merely swap numbers in tests. Re-examine how data is generated, serialized, stored, and read.

### 7.4. Constraints and Data Relationships

Changes may add or remove:

- Unique constraints.
- Foreign keys.
- Check constraints.
- Default values.
- Nullability.
- Cascade behaviors.
- Partition keys.
- Tenant keys.

Tests must verify both acceptance and rejection behaviors as well as post-error data states. A rejected request must not leave partial records behind.

## 8. Updating State Models and Decision Models

Workflow changes must be reflected in models before updating test cases. Otherwise, tests might use new state names while missing transitions or guards.

### 8.1. State Changes

Suppose a payment workflow previously had:

~~~text
Pending -> Succeeded
Pending -> Failed
Succeeded -> Refunded
~~~

After the change, the provider can return a review-required state:

~~~text
Pending -> Review
Review -> Succeeded
Review -> Failed
Succeeded -> Refund Pending
Refund Pending -> Refunded
~~~

Items to review:

- State coverage for `Review` and `Refund Pending`.
- Transition coverage for incoming/outgoing paths.
- Transition pairs involving late events.
- Invalid transitions such as `Failed` to `Succeeded` if disallowed.
- Timeouts when `Review` lasts too long.
- Duplicate events.
- Reconciliation when provider and internal system fall out of sync.

### 8.2. New Guards and Conditions

A transition may retain its name while changing its guard. For example, previously cancellation was allowed anytime; after the change, cancellation is allowed only up to 24 hours before the course start date.

Update:

- Time boundaries.
- Permission conditions.
- Decision tables.
- State transitions.
- Data near the deadline.
- Expected responses and side effects.

### 8.3. Decision Tables After Change

When adding a condition, do not add just a single test column. Review affected rules and see which combinations must be added or become invalid.

For example, adding condition `learnerVerified`:

| Learner active | Learner verified | Course open | Has capacity | Result |
|---|---|---|---|---|
| Y | Y | Y | Y | Allow |
| Y | N | Y | Y | Reject verification |
| N | Y | Y | Y | Reject account |
| Y | Y | N | Y | Reject course closed |
| Y | Y | Y | N | Reject full capacity |

With many conditions, use rule reduction or constrained combinatorial testing while preserving rules with distinct behaviors or risks.

## 9. Updating Test Data and Fixtures

Test data must reflect current schemas, rules, and states. Old fixtures may become invalid after a change.

### 9.1. Categories of Data to Review

- Static fixtures stored in the repository.
- Data factories or builders.
- Seed data for integration tests.
- Snapshots and golden files.
- Mock responses.
- Contract examples.
- Randomly generated data.
- Datasets for performance or load tests.
- Legacy and migration data.
- Sandbox accounts or external resources.

### 9.2. Data Must Carry Version or Source

For key fixtures, record:

- Fixture ID.
- Schema version.
- Requirement/model version if applicable.
- Builder version.
- Owner.
- Intended usage.
- Cleanup conditions.
- Relation to test cases.

Not every JSON fixture needs lengthy metadata, but the team must be able to tell which fixtures are impacted when a schema changes.

### 9.3. Using Builders Instead of Uncontrolled Fixture Duplication

Builders create data with valid defaults while letting tests override specific attributes.

Example:

~~~text
course = courseBuilder()
    .withStatus(OPEN)
    .withCapacity(40)
    .withActiveEnrollmentCount(39)
    .build()
~~~

When schemas or defaults change, builders can be updated in one place. However, builders must not hide test-critical values. Conditions determining the outcome must remain explicit in the test case.

### 9.4. Do Not Let Fixtures Undermine Test Meaning

A shared fixture can contain many default attributes. If a test alters only one field without awareness of other fields, it may inadvertently test extra rules or create inconsistent data.

Ensure you:

- Name builders after meaningful states.
- Allow explicit overrides.
- Validate fixtures after creation.
- Avoid sharing mutable fixtures across parallel tests.
- Clean up data after execution.
- Maintain minimal, readable fixtures for critical boundaries.

## 10. Historical Data and Backward Compatibility

A schema or rule change typically must handle existing data. Testing only newly created data misses migration and compatibility bugs.

### 10.1. Grouping Data by Version Source

Examples:

- Data created before migration.
- Backfilled data.
- Data created during dual-write.
- Data created by the new version.
- Data missing new fields.
- Data holding legacy values no longer generated.

Each group may need distinct coverage items and fixtures.

### 10.2. Reader/Writer Compatibility

During rolling deployments, old and new application versions coexist.

Verify:

- New readers can read old data.
- Old readers do not break on new data during the compatibility window.
- New writers do not emit data old consumers cannot process before cutover.
- New fields have proper defaults or nullability.
- New enums have safe handling for consumers unfamiliar with the value.
- Migrations can rerun safely if required by contract.

### 10.3. Invalid Historical Data

Never assume all legacy data is clean. You may find:

- Nulls in fields previously considered required.
- Duplicates caused by old bugs.
- Timestamps with wrong timezones.
- Unsupported legacy enum values.
- Orphan foreign keys.
- Rounded or overflowed decimals.

Migration tests must decide which data is repaired, quarantined, skipped, or reported as errors. Expected results must follow approved policies.

## 11. Controlled Updating of Test Cases

Once impacts are understood, classify each test case to decide the action.

### 11.1. Actions on Test Cases

| Action | When to Use | Example |
|---|---|---|
| Keep | Unaffected and verified | Login test does not use capacity field |
| Update | Same objective, rule or data changed | Change expected capacity from 30 to 40 |
| Add | New untested behavior exists | Add `learnerVerified = false` test |
| Split | One test checks multiple distinct rules | Split payment success and timeout tests |
| Merge | Multiple duplicate tests cover same item and oracle | Merge representative tests of same equivalence class |
| Retire | Item or behavior no longer applies | Remove test for deleted state after preserving history |
| Replace | Old test no longer fits model or layer | Replace mock-only test with contract test |

### 11.2. Updating a Test Case Is More Than Editing Expected Results

When editing a test, review:

- Test ID and objective.
- Requirement link.
- Preconditions.
- Actors and permissions.
- Input data.
- Fixtures and builders.
- Execution steps.
- Expected results.
- Side-effect assertions.
- Timeouts and retries.
- Cleanup.
- Automation hooks.
- Evidence and status.

A test with a new expected result whose setup still creates the old state can fail falsely or miss behavior.

### 11.3. Preserving Test Case History

Do not completely erase an old test if it served as evidence for a previous release. You can:

- Mark as retired.
- Record the last effective version.
- Link to the replacement test case.
- Keep execution history.
- Record reason and change ID.

If the test management tool lacks native versioning, save revisions or snapshots to preserve traceability.

### 11.4. Do Not Change Test IDs Arbitrarily

Keep the ID when the test objective targets the same item and only data or steps update. Create a new ID when semantics or objectives change significantly.

If a test is split, record parent/derived relationships. If tests are merged, record source IDs and rationale. This keeps historical reports continuous.

## 12. Updating Expected Results and Test Oracles

Expected results express correct behavior. When requirements change, oracles must be re-evaluated independently of test data.

### 12.1. Verifying the Oracle Source

Oracles may be derived from:

- Approved requirements.
- Decision tables.
- State models.
- API contracts.
- Data invariants.
- Calculation rules.
- Reference models.
- Outputs from an independent system.

Never copy current product output as expected results when the product itself may be buggy.

### 12.2. Updating Assertions for New Behavior

For example, previously the system returned an error at capacity = 30. After the change, capacity = 40 is the limit.

Update all relevant checks:

- Response code and error body.
- Final enrollment count.
- Remaining slots.
- Emitted events.
- Audit records.
- Caches or counters.
- Behavior of subsequent requests.

Merely editing the response assertion to success fails to prove the system updated data and upheld invariants.

### 12.3. Conditional Expected Results

Some tests must allow multiple valid outcomes, e.g., two concurrent requests competing for the last seat. When rules change, update the predicate or allowed outcome set rather than hardcoding which actor wins.

The oracle should verify:

- Number of successful requests.
- Number of created records.
- Capacity invariant.
- No duplicates.
- Failed requests leave no partial side effects.

## 13. Maintaining Bidirectional Traceability

Traceability links requirement sources and test evidence. Upon changes, update links so no test points to outdated requirements and no new requirement lacks tests.

### 13.1. Traceability Dimensions

You can maintain the chain:

~~~text
Change ID
   |
   v
Requirement / Rule ID
   |
   +------> Model / Decision / Data schema
   |                 |
   |                 v
   |            Coverage item
   |                 |
   |                 v
   |             Test case
   |                 |
   |                 v
   |             Test run
   |                 |
   |                 v
   +------------> Evidence / Defect
~~~

From a change request, trace down to tests and outcomes. From a failed test, trace back to the requirement and change that created or affected it.

### 13.2. Links Must Carry Semantics

Do not store just a bare URL. Specify the relationship type:

- `verifies`.
- `derived-from`.
- `depends-on`.
- `covers`.
- `supersedes`.
- `invalidated-by`.
- `regression-for`.
- `implemented-by`.
- `blocked-by`.

For instance, a test case `verifies` `REQ-ENR-07` revision 3 and is `regression-for` `CHG-042`. When the requirement reaches revision 4, check whether old links remain valid or need updating.

### 13.3. Checking for Orphan Links

After every change, search for:

- Requirements without tests.
- Tests without requirement or risk sources.
- Coverage items without test cases.
- Test cases linked to retired requirements.
- Test data lacking owners or consuming tests.
- Evidence unattached to a build/release.
- Defects lacking reproduction tests.

Orphan links can signify real gaps or artifacts awaiting retirement. Do not delete automatically without analysis.

## 14. Updating Coverage Items and Coverage Baselines

Coverage items derive from rules, data domains, models, or structural criteria. When those sources change, the item register must update too.

### 14.1. Classifying Items After Change

- Unchanged: semantics intact.
- Updated: description or conditions changed.
- Added: new item.
- Split: an old item divided into multiple items.
- Merged: multiple items combined.
- Retired: no longer applicable.
- Pending clarification: insufficient info to decide.
- Invalidated: old evidence no longer proves the new requirement.

### 14.2. Preserving Baselines

A coverage baseline is a snapshot of items, tests, and statuses at a version or release.

When requirements change:

1. Preserve the pre-change baseline.
2. Create a new item register revision.
3. Record relationships between old and new items.
4. Identify which tests/evidence remain valid.
5. Recalculate the denominator for the new version.
6. Report the delta instead of overwriting old results.

### 14.3. Coverage Delta

A coverage delta shows which items a change added, removed, or invalidated.

Example:

| Delta Type | Item Count | Meaning |
|---|---:|---|
| Added | 4 | New rules or boundaries |
| Updated | 3 | Items keeping objective while conditions changed |
| Retired | 1 | Old rule no longer applies |
| Invalidated | 2 | Old evidence no longer sufficient |
| Unchanged | 18 | Unaffected per analysis |

Do not use deltas to mask Failed or Blocked items. Reports must separate scope changes from execution outcomes.

## 15. Selecting Regression Tests by Impact and Risk

Running the entire suite is not always required. Yet picking tests solely by filename or modified tests can miss indirect impacts.

### 15.1. Regression Groups

- **Change-focused:** tests directly verifying the change.
- **Impact-based:** tests linked via dependency graphs.
- **Risk-based:** tests for high-impact functions.
- **Contract regression:** tests of integration boundaries.
- **Data regression:** schema, migration, and historical data tests.
- **Workflow regression:** state, event, and sequence tests.
- **Full regression:** broader suite per release requirements.

### 15.2. Signals for Selecting Tests

- Traceability links from the change.
- Shared code or shared data builders.
- Database schema dependencies.
- API consumer/provider relationships.
- State/event dependencies.
- Defect history.
- Severity and exposure.
- Test flakiness and environment reliability.
- Changes in feature flags or configuration.

### 15.3. Stratified Regression Execution

Tests can run in stages:

1. Unit and model tests for changed rules.
2. Data and fixture tests.
3. Component tests.
4. Contract and integration tests.
5. Workflow or end-to-end tests.
6. Resilience/performance/security tests if the change affects those attributes.
7. Full regression per release criteria.

If a lower layer fails, investigate before interpreting higher-layer results. Never use a passing end-to-end test to replace full schema or invariant evidence.

### 15.4. Regression Selection Is Not Arbitrary Trimming

Every test excluded from regression needs justification that it is unaffected within the change scope. For high-risk areas or unclear dependencies, expand testing.

Record:

- Selected tests.
- Excluded tests.
- Rationale for inclusion or exclusion.
- Residual risks.
- Approver if exceptions exist.

## 16. Updating Automation and Test Infrastructure

Changes can break test automation even when business rules stay constant.

### 16.1. API and UI Contracts

Review:

- Endpoints and methods.
- Request/response fields.
- Selectors and accessible names.
- Status codes.
- Error messages if tests rely on display contracts.
- Authentication flows.
- Webhook schemas.
- Test helpers and client libraries.

Do not fix selectors by making locators overly broad just to keep tests running. Verify the new UI still represents the right behavior.

### 16.2. Mocks and Recorded Responses

When providers or APIs change:

- Update mock schemas.
- Verify mocks still reflect the provider.
- Update recorded responses when justified.
- Retain old errors and responses if backward compatibility testing is needed.
- Do not blindly overwrite every fixture with the latest response without checking versions.

### 16.3. Test Environments and Configuration

Examine:

- Feature flags.
- Environment variables.
- Timeouts.
- Retry policies.
- Database versions.
- Broker topics/schemas.
- Service endpoints.
- Credentials and sandbox accounts.
- Resource quotas.
- Cleanup jobs.

A test passing in an outdated environment may not represent the new release.

## 17. Changes With Migrations or Multi-Phase Rollouts

A change can be rolled out across multiple releases. Tests must cover intermediate states, not just the final state.

### 17.1. Expand-Contract

Example of renaming a field in an API or database:

1. Expand: add the new field while still reading the old field.
2. Dual-write: write both during transition if required by design.
3. Migrate: backfill data.
4. Switch: consumers switch to the new field.
5. Observe: verify no consumers remain on the old field.
6. Contract: drop the old field.

### 17.2. Testing Each Phase

| Phase | Items to Verify |
|---|---|
| Expand | New schema compatible with old readers |
| Dual-write | Both fields reflect identical semantics |
| Backfill | Historical data converted accurately |
| Switch | New consumers read the new field |
| Observe | No traffic or consumers still depend on old field |
| Contract | Removing old field does not break system |

Do not skip intermediate rollout phases merely because the final migration ran cleanly in a test environment.

### 17.3. Rollback and Forward Compatibility

Determine whether rollback is supported after new data has been written.

Tests may need to verify:

- Old version reading new data.
- New version reading old data.
- Rolling back code after migration runs.
- Forward migration after rollback.
- No loss of fields or values unrepresentable in the old schema.

If rollback is unsupported, document conditions and forward-fix plans per deployment decision.

## 18. Managing Test Data Migration When Schemas Change

When schemas change, fixtures and test data may need transformation.

### 18.1. Classifying Fixtures

- New fixtures matching the current schema.
- Legacy fixtures to test compatibility.
- Boundary-data fixtures.
- Faulty fixtures to test validation/quarantine.
- Multi-table relational fixtures.
- Snapshot fixtures to verify migrations.
- Rollback fixtures.

Do not delete legacy fixtures if they remain needed for testing migrations or compatible readers.

### 18.2. Verifying Data Post-Conversion

Verify:

- Record counts.
- Key mappings.
- Before/after values per rules.
- Nulls/defaults.
- Precision and rounding.
- Enum mappings.
- Referential integrity.
- Unique constraints.
- Timestamps/timezones.
- Checksums or business totals.
- Quarantined records and reasons.

### 18.3. Reusing Fixtures by Version

A fixture should indicate its schema version or generating builder. Otherwise, tests might accidentally load old fixtures into new code and fail on invalid data, or auto-updating fixtures might erase needed legacy scenarios.

## 19. Using Tests to Verify Change Impact Consistency

Beyond updating known tests, you can design checks to validate the consistency of the change itself.

### 19.1. Testing Impact Completeness

Verify that the change process identified all required artifacts:

- Every modified requirement has linked items.
- Every new item has tests or a pending decision.
- Every modified test has a change reference.
- Every affected fixture is updated or retained with rationale.
- All old links are verified.
- All gaps have owners and statuses.

This verifies process and traceability; it does not replace functional testing.

### 19.2. Verifying Out-of-Scope Behaviors Remain Intact

When adding an eligibility condition, unrelated flows like querying course listings may need regression checks to ensure no unintended breakage occurred.

Select a set of unaffected control tests justified by the dependency graph. If they fail, the change propagated farther than expected.

### 19.3. Differential Testing

When changing an implementation while semantics must stay identical, run the same inputs against old and new versions and compare results per contract.

Define:

- Which outputs must match.
- Which fields may differ.
- Which ordering is unguaranteed.
- Which timestamps or IDs require normalization.
- Which states and side effects must be equivalent.

Differential testing is unsuitable if business requirements changed and new outputs are supposed to differ. In that case, use a new oracle instead of treating the old version as ground truth.

## 20. Practical Example: Increasing Course Capacity From 30 to 40

Suppose change request `CHG-CAP-042` increases maximum course capacity from 30 to 40. Existing enrollments are preserved; new requests are accepted only when active enrollments are below 40.

### 20.1. Before and After Requirements

**Before:** Maximum capacity is 30.

**After:** Maximum capacity is 40; do not cancel existing enrollments; active enrollments must not exceed 40.

### 20.2. Coverage Items to Update

| Item ID | Before | After | Action |
|---|---|---|---|
| BVA-CAP-29 | 29 has space | 29 has space | Keep if still relevant |
| BVA-CAP-30 | 30 is limit | 30 still has space | Update |
| BVA-CAP-31 | 31 exceeds limit | 31 still has space | Update |
| BVA-CAP-39 | No item yet | One seat left | Add |
| BVA-CAP-40 | No item yet | Limit reached | Add |
| BVA-CAP-41 | Exceeds limit | Exceeds limit | Add |
| INV-CAP-01 | Active enrollments <= 30 | <= 40 | Update |

### 20.3. Test Cases to Modify or Add

- Modify the rejection test at 30 to accept when current count is 30.
- Add test for one remaining seat at 39.
- Add test reaching exact capacity at 40.
- Add rejection test at 40 for new requests.
- Update concurrency tests competing for the last seat.
- Update fixtures creating courses and enrollment counts.
- Update performance datasets if workload depends on capacity.
- Verify existing data is not cancelled when configuration changes.

### 20.4. Detailed Test Cases

**TC-CAP-042-01 — Accept the 40th Enrollment**

- **Change ID:** CHG-CAP-042.
- **Requirement:** New `REQ-ENR-CAPACITY` revision.
- **Preconditions:** Course open, capacity = 40, 39 active enrollments; new learner is eligible.
- **Action:** Submit enrollment request.
- **Expected:** Request succeeds; total active enrollments = 40; available slots = 0.
- **Additional assertions:** One enrollment record created; no duplicates; prior enrollments unchanged.
- **Evidence:** Request ID, response, enrollment records, capacity, and audit event.

**TC-CAP-042-02 — Reject the 41st Enrollment**

- **Preconditions:** Course open, capacity = 40, 40 active enrollments.
- **Action:** Submit valid enrollment request.
- **Expected:** Request rejected for full capacity per API contract.
- **Assertions:** Total enrollments stay 40; no record created; no enrollment-success event emitted.

**TC-CAP-042-03 — Two Requests Competing for the Last Seat**

- **Preconditions:** 39 active enrollments and two eligible learners.
- **Action:** Issue two concurrent requests.
- **Expected:** Only one request succeeds; the other is rejected.
- **Assertions:** Active enrollments equal 40; no oversell; no duplicates.
- **Not required:** A specific learner must win.

### 20.5. Regression and Traceability

Traceability chain:

~~~text
CHG-CAP-042
  -> REQ-ENR-CAPACITY rev 4
      -> BVA-CAP-39
      -> BVA-CAP-40
      -> BVA-CAP-41
      -> INV-CAP-01
      -> TC-CAP-042-01
      -> TC-CAP-042-02
      -> TC-CAP-042-03
      -> RUN-<release>-<build>
~~~

Tests covering course status, eligibility, and payment must still be included in regression if they share the enrollment flow. Unrelated tests are excluded only after checking dependencies with rationale.

## 21. Practical Example: Changing `amount` Schema From Integer to Decimal

Suppose the API previously accepted `amount` as an integer in minor units. The new version accepts decimal in major currency units with up to two decimal places.

### 21.1. Impacts

- API request schema.
- Database column.
- Serialization and deserialization.
- Currency rounding.
- Fixtures and test data builders.
- Payment adapter.
- Reports and exports.
- Historical data.
- Legacy consumers.

### 21.2. New Coverage Items

- Decimal with no fractional digits.
- Decimal with one decimal place.
- Decimal with two decimal places.
- Decimal exceeding scale.
- Negative values.
- Zero value.
- Values exceeding precision.
- Null or absent.
- Unsupported currency.
- Legacy integer values.
- Round-trip conversion.

### 21.3. Representative Test Cases

**TC-AMOUNT-01 — Save and Read Back Decimal With Two Decimal Places**

- **Preconditions:** API and database use the new schema.
- **Input:** `amount = 1250.75`, currency per test fixture.
- **Action:** Create transaction, read back via API, and query ledger.
- **Expected:** Value preserved accurately per currency policy; no scale loss or bad rounding.
- **Assertions:** Request, response, and persisted amount match in precision; ledger totals reconcile.
- **Evidence:** Payload, record ID, database value, and response.

**TC-AMOUNT-02 — Reject Scale Exceeding Limit**

- **Input:** `amount` with three decimal places.
- **Expected:** Rejected or normalized per approved rule.
- **Assertions:** No partial transaction created; clear error contract.

If the storage layer uses minor-unit integers, test the mapping between API decimal and internal representation. Never assume storage types must match API types.

## 22. Practical Example: Adding `Refund Pending` State

A payment workflow adds a `Refund Pending` state when a refund request is sent but the provider has not yet confirmed completion.

### 22.1. Before and After Models

Before:

~~~text
Succeeded -> Refunded
~~~

After:

~~~text
Succeeded -> Refund Pending
Refund Pending -> Refunded
Refund Pending -> Refund Failed
~~~

### 22.2. Items to Add

- State coverage for `Refund Pending`.
- Transition `Succeeded -> Refund Pending`.
- Transition `Refund Pending -> Refunded`.
- Transition `Refund Pending -> Refund Failed`.
- Duplicate provider events.
- Timeout while awaiting provider.
- Late-arriving events.
- Retries or reconciliation.
- Invalid transitions when payment has not succeeded.
- Ledger records refunds only when status is confirmed per contract.

### 22.3. Test Cases

**TC-REFUND-01 — Create Refund Request**

- Payment is `Succeeded`.
- User is authorized to request a refund.
- Submit refund request.
- System transitions to `Refund Pending`.
- Do not record `Refunded` status or finalize ledger before provider confirmation.

**TC-REFUND-02 — Provider Confirms Refund**

- Payment is `Refund Pending`.
- Receive valid provider confirmation event.
- System transitions to `Refunded`.
- Ledger records exactly one refund entry.

**TC-REFUND-03 — Provider Rejects Refund**

- Payment is `Refund Pending`.
- Receive failure event.
- System transitions to `Refund Failed` per model.
- No successful refund entry recorded.
- Retry permitted if policy allows.

### 22.4. Data and Automation

Update:

- Enum fixtures.
- State builders.
- Mock provider responses.
- Webhook event fixtures.
- API response snapshots.
- Report filters.
- Test helpers checking terminal states.

If consumers do not yet recognize the new enum, contract/compatibility tests are needed to verify unknown-value handling.

## 23. Handling Cancelled or Reverted Changes

Not every change request ships. Changes may be rejected, deferred, or reverted after development.

### 23.1. Change Cancelled Before Deployment

- Keep the change record with status rejected or cancelled.
- Do not add the requirement to the active baseline.
- Do not count unapproved items in release coverage.
- If draft tests were created, mark them draft or retire with links.
- Retain evidence of executed tests if needed for history.

### 23.2. Change Reverted After Deployment

A revert may restore the old state only partially. You must:

- Record the revert's change ID.
- Confirm the active requirement revision.
- Inspect data created by the new version.
- Check reverse migration or forward-fix.
- Update fixtures and test cases.
- Run regression on both before and after flows.
- Keep history of the release that had applied the change.

Do not assume reverting code automatically undoes external data or side effects.

## 24. Managing Test Debt Arising From Changes

Test debt accumulates when a change ships while tests, data, or traceability remain only partially updated.

Examples:

- New requirements lack tests.
- Old tests still use invalid legacy fixtures.
- Tests quarantined after a change.
- Mocks not yet updated to the new contract.
- New coverage items unlinked.
- Test cases retired without recording reasons.
- Partial regression run without a risk decision.

### 24.1. Recording Test Debt

A debt record may contain:

- Debt ID.
- Source Change ID.
- Affected artifacts.
- Gap description.
- Risk.
- Planned remediation.
- Owner.
- Deadline.
- Status.
- Temporary acceptance decision if applicable.

### 24.2. Do Not Mask Test Debt by Altering Reports

Never:

- Remove items from the denominator to inflate coverage.
- Mark `N/A` when tests simply do not exist yet.
- Link old tests to new requirements without checking semantics.
- Turn a Fail test into Pass by weakening assertions without justification.
- Delete old tests without preserving history.

Reports must clearly display what is verified and what remains as debt.

## 25. Change-Driven Test Design Workflow

Apply this workflow to every change request:

1. **Intake:** record Change ID, source, owner, and rationale.
2. **Compare:** describe before and after behaviors.
3. **Clarify:** confirm acceptance criteria and open questions.
4. **Classify:** determine rule, data, state, API, architecture, or NFR changes.
5. **Analyze impact:** trace requirements, models, fixtures, tests, and dependencies.
6. **Assess risk:** determine blast radius and priority.
7. **Update baseline:** create appropriate requirement/model revisions.
8. **Update coverage items:** add, update, split, merge, or retire.
9. **Update data:** fixtures, builders, migration samples, and legacy data.
10. **Update test cases:** edit expected results, add tests, or retire old tests.
11. **Update automation:** mocks, contracts, selectors, and environments.
12. **Maintain traceability:** link change to requirements, items, tests, and evidence.
13. **Select regression:** change-focused, impact-based, and risk-based.
14. **Execute:** run tests at appropriate layers.
15. **Evaluate gaps:** address Fail, Blocked, and test debt.
16. **Close change:** save baseline, coverage delta, results, and residual risk.

### 25.1. Exit Criteria for Test Design Updates

Test design can be considered ready when:

- New requirements are confirmed.
- Related models are updated.
- Coverage items are reviewed.
- Test data reflects new schemas and rules.
- Test cases have expected results matching active requirements.
- Bidirectional traceability is updated.
- Regression scope is justified.
- Remaining gaps have owners and statuses.
- Baselines and history are saved.

These are completion conditions for test design and maintenance; full product passing still depends on execution and acceptance.

## 26. Common Mistakes

**Fixing only the newly failing test case:** The change may impact models, fixtures, and other tests. Trace the dependency graph.

**Editing expected results to match current product behavior:** The product itself may be wrong. Oracles must derive from approved requirements.

**Failing to keep old baselines:** Loses ability to explain tests from earlier releases. Save revisions and execution history.

**Skipping legacy data checks:** Testing solely with new data misses migration and compatibility defects.

**Only adding enum values to fixtures:** Must also update state models, consumers, unknown-value handling, and invalid transitions.

**Not updating test data builders:** New tests may inherit old defaults or build inconsistent data.

**Changing test IDs arbitrarily:** Breaks history and traceability links. Keep IDs when objectives stay intact; record derived relationships when splitting or merging.

**Retiring tests without recording reasons:** Impossible to tell if a test was dropped because a rule expired or because it was hard to run.

**Running only new tests:** Changes can break old behavior. Select regression based on impact and risk.

**Treating refactoring as a business change:** Creates unnecessary new expected results. Separate semantics from implementation.

**Skipping rollout phases:** Migrations and dual-writes can fail even when the final state works. Test each compatibility phase.

**Marking unaffected without analysis:** Not finding a link does not prove zero dependencies. Document rationale.

**Calculating coverage on a new denominator without saving baseline:** Prevents cross-release comparison. Report coverage deltas and keep snapshots.

**Ignoring test debt:** Unowned gaps are easily forgotten. Log debt and track it.

## 27. Checklist for Updating Models, Data, and Traceability

- Are the Change ID and change source recorded?
- Are before and after behaviors clearly described?
- Are acceptance criteria testable?
- Have unclear questions been confirmed by owners?
- Is the change classified by rule, data, state, API, or NFR?
- Are requirement and model versions updated?
- Does the impact graph include both direct and indirect dependencies?
- Are blast radius and affected data groups clear?
- Have equivalence partitions and boundary items been reviewed?
- Have decision tables and logical conditions been updated?
- Have states, events, guards, and invalid transitions been reviewed?
- Have schemas, constraints, and API contracts been updated?
- Have fixtures, builders, mocks, and legacy data been reviewed?
- Are expected results derived from approved oracles?
- Are test cases classified as keep, update, add, split, merge, retire, or replace?
- Are test IDs and version histories preserved?
- Does bidirectional traceability link change, requirement, item, test, and evidence?
- Are coverage baselines and coverage deltas saved?
- Is the regression scope backed by impact and risk?
- Are test automation and environments updated?
- Have compatibility, migrations, and phased rollouts been tested?
- Do test debt and gaps have owners, statuses, and deadlines?
- Are residual risks documented before closing the change?

## Conclusion

Updating tests around changes is the process of keeping requirements, models, data, test cases, and traceability aligned to a single behavior version. Designers start from the change record, compare before/after, trace dependencies, and assess risks; then update data domains, boundaries, decision tables, state models, fixtures, expected results, and test links. Baselines and coverage deltas preserve history, while regression is chosen by impact and risk. When every change has a source, owner, evidence, and tracked gaps, the test suite continues delivering reliable proof across releases rather than simply holding onto old tests that once passed.
