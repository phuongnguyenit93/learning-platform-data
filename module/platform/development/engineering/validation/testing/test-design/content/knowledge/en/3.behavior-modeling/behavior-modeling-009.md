# Keeping Models and Requirements Consistent When Changes Occur

Business requirements, data models, behavior models, and test suites are always interconnected. When a rule changes, editing only a sentence in the requirements document is not enough. Data limits, state transition conditions, decision tables, test data, expected results, and traceability links may all be affected together. If one part is left un-updated, the team ends up with multiple versions of truth: documentation says one thing, the system does another, and tests verify a third.

Maintaining *consistency* means preserving accurate alignment across artifacts throughout the product lifecycle. Each change must be evaluated for impact scope, updated in a controlled manner, and verified with evidence. This lesson presents how to manage those relationships so test cases continue to reflect current requirements accurately.

## 1. Artifacts That Must Stay Consistent

A single requirement is typically reflected across multiple places. Key artifacts include:

| Artifact | What it must reflect | Example |
|---|---|---|
| Requirements and acceptance criteria | Approved business rules | Maximum guests in a booking is 12 |
| Data domain model | Types, value domains, units, and constraints | `party_size` is an integer from 1 to 12 |
| Behavior model | States, events, conditions, and actions | Booking is confirmed only when seats remain available |
| Decision table | Condition combinations and outcomes | Valid guest, seat available, and payment succeeded |
| Test conditions / test cases | What to verify, data, and expected results | Value 12 accepted; 13 rejected |
| Source code and configuration | Implemented behavior | Guest-limit validation |
| Execution evidence | Results of a specific run | Logs, API responses, test reports, and defects |

These artifacts do not have to live in a single tool. They may be managed across requirement docs, model repositories, test management systems, source code, and issue trackers. What matters is that identifiers and links across them remain stable enough to trace the origin of a rule.

### Models are structured interpretations of requirements

Requirements are often written in natural language. Data models convert descriptions into types, value domains, and relationships. State models convert processes into states, events, and transitions. Decision tables clarify outcomes when multiple conditions combine.

For example, the requirement "a booking has from 1 to 12 guests" is interpreted as:

\[
1 \le party\_size \le 12
\]

From this model, data classes, boundary values, and test cases can be derived. If the requirement changes to "from 1 to 16 guests", the data domain model, boundary tests, sample data, validation messages, and any other rules depending on the 12-guest limit all need review.

Models do not invent business policy. When a requirement statement is ambiguous, designers must log the open point and confirm with the requirement owner before treating any interpretation as standard.

## 2. Establishing Bidirectional Traceability

Bidirectional traceability answers two questions:

- Starting from a requirement, which models, test cases, implementation components, and evidence are affected?
- Starting from a test case or model, which requirement explains why that artifact exists?

A traceability chain typically looks like:

```text
Requirement ID
    ↓
Business rule / acceptance criterion
    ↓
Model element / constraint / transition
    ↓
Test condition and test case ID
    ↓
Test run, build, result and evidence
    ↓
Defect or change record (if any)
```

Each artifact type should have a stable identifier. For example:

| ID | Meaning |
|---|---|
| REQ-BOOK-04 | Requirement limiting guest count in a booking |
| DM-BOOK-02 | Domain constraint of `party_size` |
| STATE-BOOK-05 | Transitioning booking from Pending to Confirmed |
| TC-BOOK-DOM-012 | Boundary value test for guest count |
| RUN-2026-1208-03 | Test suite execution on a specific build |
| BUG-BOOK-91 | Defect found when validation did not apply the new limit |

Identifiers in the example are illustrative only. Projects should adopt their own convention and preserve uniqueness within management scope.

A traceability table can have columns such as:

| Requirement ID | Model element | Test case ID | Implementation reference | Latest run / evidence |
|---|---|---|---|---|
| REQ-BOOK-04 | DM-BOOK-02 | TC-BOOK-DOM-012 | Booking validation | RUN-2026-1208-03 |
| REQ-BOOK-07 | STATE-BOOK-05 | TC-BOOK-STATE-006 | Booking workflow | RUN-2026-1208-03 |

Do not merely mark a requirement as "covered by tests". Links must show which test case checks which part of the requirement. One integration test may serve multiple requirements, but it must explain which observable outcome proves each requirement.

Traceability should also expose gaps. An untested requirement, an unlinked test, or an unconfirmed model are all useful risk signals. Never create superficial links merely to leave no empty cells in a table.

## 3. Managing Versions and Approval Status

When requirements change, teams need to know which version underpins the active models and tests. A straightforward way to manage this is recording versions or change IDs alongside each artifact's status.

| Status | Meaning | How to use |
|---|---|---|
| Draft | Being drafted or analyzed | Not yet used as an official test baseline |
| In review | Awaiting review | Collect feedback and open ambiguities |
| Approved | Approved by an authorized stakeholder | Can serve as baseline for implementation and test design |
| Superseded | Replaced by a newer version | Keep for historical lookup; do not use for new tests without reason |
| Retired | No longer applicable | Clearly mark scope and retirement date |

Do not delete the history of an old rule as soon as a new rule arrives. History helps explain why a test case changed and identifies which product release followed which rule.

Each change record may capture:

- Requirement ID or change request.
- Proposer, approver, and effective date.
- Content before and after change.
- Business rationale and objective.
- Affected models, components, test cases, and data.
- Compatibility decisions, data migration, and regression test scope.

For systems supporting multiple active versions, specify which version a change applies from. A single test case may yield different outcomes across product versions; in that case, tie test runs to the corresponding build and requirement set.

## 4. Classifying Changes Before Assessing Impact

Not all changes share the same blast radius. Classifying changes helps pinpoint which artifacts need review.

| Change type | Example | Commonly affected artifacts |
|---|---|---|
| Data domain change | Increase max guests from 12 to 16 | Domain model, validation, equivalence partitions, boundary tests, fixtures |
| Format change | Additionally accept hyphenated codes | API contract, string model, format tests, error messages |
| Relationship change | Allow email and phone number to coexist | Cross-field constraints, decision tables, combination tests |
| Calculation rule change | Change fee rounding method | Formulas, units, precision, expected results, regression tests |
| State change | Add `ON_HOLD` state | State model, events, transitions, action permissions, workflow tests |
| Rule priority change | Change error message ordering | Decision tables, validation order, error-outcome tests |
| Integration change | External service adds response code | Adapters, error models, retry handling, contract tests |
| Non-functional change | Tighten target response time | Performance criteria, measurement thresholds, load data, reports |

One change can span multiple categories. For instance, adding a new state can simultaneously affect persisted data, access permissions, reporting, integrations, and notification flows.

## 5. Dependency-Based Impact Analysis

Impact analysis (*impact analysis*) identifies parts that may be directly or indirectly affected by a change. Start from the modified requirement ID, then follow outgoing and incoming links.

### Impact analysis process

1. Pinpoint the exact requirement, rule, or model element that changed.
2. Compare before and after content, noting which conditions are added, removed, or modified.
3. Trace model elements that depend on that condition.
4. Locate related test conditions, test cases, and test data.
5. Identify implementation components, APIs, configs, reports, and integrations using the rule.
6. Evaluate new risks, increased/decreased risk, and required regression scope.
7. Record update decisions, owners, and verification evidence.

Overall diagram:

```mermaid
flowchart TD
    A[Change request proposed] --> B[Compare before and after requirements]
    B --> C[Identify affected model elements]
    C --> D[Trace test cases and data]
    C --> E[Trace source code, APIs, and integrations]
    D --> F[Assess risks and gaps]
    E --> F
    F --> G{Change approved?}
    G -- Not yet --> H[Clarify or refine proposal]
    H --> B
    G -- Yes --> I[Update requirements, models, and tests]
    I --> J[Review and execute tests]
    J --> K[Cross-check results, store evidence]
    K --> L[Release new baseline]
```

Impact analysis does not search solely by field names or keywords. Logical dependencies must also be followed. If `party_size` is an input to room allocation, fee calculation, and capacity checks, changing that field's domain can affect all three rules even when the field name does not appear in their test cases.

### Impact matrix

A matrix helps reviewers see links between changes and artifacts. Example for increasing maximum guests from 12 to 16:

| Artifact | Action status | Reason |
|---|---|---|
| REQ-BOOK-04 | Update | Approved limit change |
| DM-BOOK-02 | Update | Data domain changed to 1–16 |
| API schema | Check and update if `maximum: 12` exists | Contract may block data before the business layer |
| UI validation | Update if client-side limit exists | Prevent UI from rejecting valid inputs |
| TC-BOOK-DOM-012 | Update | Old boundary tests no longer reflect new limit |
| Capacity tests | Review | Allocation rules may use guest limit |
| Sample data / fixtures | Update | May assume max 12 guests |
| Reports and integrations | Review | May have dependent columns, limits, or formats |

Statuses such as *Update*, *Review*, *No impact*, or *Blocked* can be used. When marking *No impact*, document the reason so others know the artifact was examined and intentionally left unchanged.

## 6. Updating Data and Behavior Models in Sync

One change frequently touches multiple model types. Update them together against the same approved rule.

### Data domains and constraints

When a limit changes, update the domain, representations, and related messages. For example, raising `party_size` max from 12 to 16 may require:

- Domain model: `1 ≤ party_size ≤ 16`.
- API schema: update `maximum` constraint if declared.
- UI: update quantity selector and client-side validation.
- Sample data: add cases 16 and 17.
- Boundary tests: test 15, 16, and 17.
- Relationships: revisit `child_count ≤ party_size` and capacity rules.

Do not mechanically replace every number 12 across documents. Some 12s belong to other rules, such as hour limits, months, or item counts in an independent domain. Rely on rule IDs and traceability links to decide.

### Decision tables

When a new condition appears or changes, review combinations and actions. For example, if large groups of 13 or more guests require manual confirmation, the decision table needs a `party_size ≥ 13` condition and corresponding action. Tests must cover values right around the split, such as 12, 13, and 14, while keeping other conditions appropriate.

### State models

When adding a state, do not merely add a state name to an enum. Determine:

- Which event brings the entity into the new state?
- Which states may transition into the new state?
- Where can the entity go from the new state?
- Which actions are forbidden while the entity is in that state?
- Which roles are allowed to trigger transitions?
- Which side effects occur: sending notifications, holding resources, recording payment, or updating external systems?
- What happens if events repeat, arrive out of order, or fail mid-way?

For instance, adding `ON_HOLD` to the booking lifecycle requires reviewing transitions from Pending, Confirmed, and Cancelled, along with confirm, cancel, and seat-release actions. A new state lacking exit rules can leave records stuck.

### Formulas and timing rules

If a formula changes, update the single source of truth, precision, units, and rounding order. If a deadline changes, clarify calendar days vs. duration, time zone, and exact-expiration handling. Small differences between `<` and `≤` operators can alter outcomes at boundaries.

## 7. Updating Test Cases While Preserving Historical Value

When models change, test cases fall into one of four groups:

| Group | Handling |
|---|---|
| Still valid | Keep unchanged and update version links if needed |
| Needs adjustment | Edit data, preconditions, steps, or expected results |
| No longer applicable | Mark deprecated/retired and record reason |
| Needs addition | Create new tests for new rules or risks |

Do not silently delete old tests when they served as evidence for released versions. Preserving run history and test statuses helps investigate regressions or incidents in older releases. Retired tests must be marked clearly to avoid accidentally running and reporting them as current tests.

### Example: updating boundary tests

Before change:

| `party_size` value | Result |
|---:|---|
| 11 | Accept |
| 12 | Accept |
| 13 | Reject |

After max limit 16 is approved:

| `party_size` value | Result |
|---:|---|
| 15 | Accept |
| 16 | Accept |
| 17 | Reject |

Tests 11 and 12 can still be useful to confirm legacy values remain valid, but no longer suffice to prove the new boundary. Test 13 also flips from reject to accept. Therefore, version the old test or create new tests and mark applicability scope clearly.

### Updating preconditions and shared data

Tests may rely on fixtures, accounts, seed data, or mocks. If models change, shared data can cause many tests to fail even before test cases themselves are edited. Locate reused data sources, update them under control, and check impact on related tests.

Do not swap in a new fixture just to make tests pass if that fixture removes an important condition. For instance, increasing default guest count to 16 could keep a small-capacity test from testing the 12-guest scenario properly. Baseline data must be set explicitly per each test's objective.

## 8. Selecting Regression Scope by Impact and Risk

After updating models and tests, define the *regression testing* scope. Running the entire suite is not always necessary, but narrowing scope must rest on evidence of dependencies and risk.

Scope can be divided into:

- **Change confirmation tests:** directly verify new or modified rules.
- **Targeted/nearby regression:** test features sharing modified fields, models, or components.
- **Integration regression:** verify contracts and flows across related services.
- **Broad regression:** verify high-risk end-to-end flows or complex dependencies.

When deciding which tests to run, consider:

1. Impact if the rule fails.
2. Number of dependent components and flows.
3. Complexity of the change and likelihood of unintended side effects.
4. Defect history of that area.
5. Reliability of automated tests and existing evidence.
6. Data and version compatibility.

A test selection matrix might look like:

| Risk / relevance level | Directly related | Has dependencies | No visible dependency |
|---|---|---|---|
| High | Run confirmation and regression | Run integration regression | Additional assessment before excluding |
| Medium | Run confirmation | Pick representative flow tests | May exclude from scope with rationale |
| Low | Run appropriate checks | Weigh cost and history | May skip in this cycle |

Matrices only aid decisions; they do not replace engineering analysis. A component lacking traceability links might still be affected via configuration, shared data, or undocumented behavior. When confidence in the dependency map is low, widen test scope.

## 9. Managing Structural Changes and Existing Data

Data model changes can affect stored records, not just new inputs. When adding a mandatory field, altering enums, changing units, or narrowing domains, determine how existing records are handled.

Example of adding a mandatory `contact_method` field to existing bookings:

- What default value will legacy records lacking the field receive?
- Does the default accurately reflect real data?
- Is a data migration required before turning on new validation?
- Will older APIs continue sending payloads without the field?
- Do reports and integrated services read the new field?
- If migration fails midway, can it be re-run safely?

For schema or migration changes, test design should cover pre- and post-migration data, counts of updated records, data preservation, relationship consistency, and error recovery. Never assume a migration succeeded merely because the new schema was created.

### Backward and forward compatibility

*Backward compatibility* examines whether the new version continues supporting clients or data from older versions. *Forward compatibility* examines how older components behave when encountering data or messages from newer versions.

For example, if a new service returns the `ON_HOLD` enum, older clients may not recognize that value. Determine whether clients must ignore unknown values, display a generic state, or reject the response. For APIs, examine adding fields, changing types, removing fields, altering field semantics, and changing error codes.

Contract tests should check payloads from old and new versions, unknown fields, missing fields, and handling of unrecognized enums if policy requires support.

## 10. Consistency Review Before Locking Changes

A review cycle should check the following question groups:

| Group | Review question |
|---|---|
| Requirements | Is the new content clear, with acceptance criteria and an approver? |
| Data model | Are types, domains, units, defaults, and relationships synchronized? |
| Behavior model | Are states, events, transitions, and side effects complete? |
| Decision table | Are new or modified condition combinations reflected? |
| Test cases | Do data, preconditions, and expected results match the new model? |
| Traceability | Are bidirectional links still valid; are there orphan requirements or tests? |
| Implementation | Have APIs, UI, config, migrations, and integrations been reviewed? |
| Regression | Is selected test scope justified by dependencies and risk? |
| History | Can old versions, decisions, and prior runs be looked up? |

After review, save the approved model version and test suite alongside the change ID. If parts cannot yet be updated due to dependencies or open decisions, record them as blockers or residual risks, along with impact and owners.

## 11. Running Example: Booking Rule Change

Suppose initial requirements specified 1 to 12 guests per booking. A new version allows up to 16 guests and requires bookings of 13 or more guests to receive manual staff confirmation.

### Change details

| Component | Before change | After change |
|---|---|---|
| `party_size` domain | 1–12 | 1–16 |
| Confirmation rule | Automatic if other conditions pass | 1–12 can be automatic; 13–16 requires manual confirmation |
| State after submission | Pending or Confirmed per processing outcome | PendingReview for groups 13–16; legacy flow continues for 1–12 |
| Confirmation role | Not applicable in normal flow | Staff authorized to confirm large groups |

`PendingReview` and state names in the table are examples. If a product uses different state names or models, use the exact approved definitions.

### Parts requiring updates

1. Requirements: add acceptance criteria for groups 13–16 and confirmation role.
2. Data model: change `party_size` domain to 1–16.
3. Behavior model: add awaiting-confirmation state and valid transitions.
4. Decision table: add large-group condition and awaiting-review action.
5. Data tests: add values 15, 16, and 17.
6. Workflow tests: verify groups 13–16 are not auto-confirmed; authorized staff can confirm; unauthorized actors are rejected.
7. Regression tests: run standard 1–12 booking flows, verify capacity, notifications, and integrations.
8. Traceability: link new tests to corresponding requirements and model elements.

### Representative test suite

| Test ID | Data / action | Expected result |
|---|---|---|
| CHG-BOOK-01 | Create booking with 12 guests and other valid conditions | Follows normal confirmation flow |
| CHG-BOOK-02 | Create booking with 13 guests | Data accepted and moves to awaiting manual confirmation |
| CHG-BOOK-03 | Create booking with 16 guests | Data accepted and moves to awaiting manual confirmation |
| CHG-BOOK-04 | Create booking with 17 guests | Rejected for exceeding data domain |
| CHG-BOOK-05 | Unauthorized staff tries to confirm large-group booking | Operation rejected; state unchanged |
| CHG-BOOK-06 | Authorized staff confirms large-group booking | Moves to confirmed state per rules |
| CHG-BOOK-07 | Resend already-processed confirmation request | Does not create duplicate confirmation or side effects |

Outcomes for CHG-BOOK-02 and CHG-BOOK-03 must verify state, subsequent allowed actions, and side effects such as inventory holds or notifications. If the system does not hold spots before staff confirmation, expected results must reflect that exact policy.

The example shows how a data-limit change can alter both workflows and permissions. Updating only the numeric domain without updating the state model causes the system to accept the new input without knowing how to process it next.

## 12. Common Mistakes When Maintaining Models

- **Updating requirements but forgetting models:** docs describe the new limit while schemas or validations still enforce the old limit.
- **Updating models but forgetting tests:** old boundary tests keep asserting outdated behavior.
- **Searching only by keywords:** missing logical dependencies in formulas, workflows, or shared data.
- **Not preserving versions:** unable to tell which requirement set a test run verified.
- **Deleting test history:** losing evidence for released builds and hindering regression investigation.
- **Not testing legacy data:** new schemas work on new records yet break existing records.
- **Not evaluating integration clients:** new services emit fields or enums old clients cannot handle.
- **Choosing regression scope by gut feel:** test scope disconnected from analyzed dependencies and risks.
- **Marking no-impact without rationale:** reviewers cannot tell whether the item was actually examined.

## 13. Practical Workflow for Every Change

Use this sequence to keep artifacts synchronized:

1. Record the change request and identify source requirements to modify.
2. Compare before/after, identify rationale, effective date, and approver.
3. Follow traceability to list related models, code, configuration, data, and tests.
4. Categorize direct impacts, indirect impacts, and new risks.
5. Update data models, behavior models, decision tables, and acceptance criteria in the same version.
6. Update or add test cases, fixtures, data, and expected results.
7. Review migrations, API compatibility, and affected clients/integrations.
8. Review bidirectional consistency and justify items concluded to have no impact.
9. Run change-confirmation tests alongside risk-based regression scope.
10. Store results, evidence, build version, and the new requirement/model/test baseline.

A change is fully assessed only when the team knows which rules changed, which artifacts reflect the new rules, and which evidence confirms the corresponding behavior. Maintaining traceability and versioning keeps test design aligned with the product, reduces drift between docs and implementation, and keeps every test result explainable.
