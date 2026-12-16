# Linking Expected Results to Requirements or Agreed Behavior

A test can only conclude pass or fail when it knows which result counts as correct. If an expected result is written from the test author's memory, inferred from the current UI, or copied from a previous run, the test may mistakenly validate a defect as standard behavior. When requirements change, the test may also keep enforcing old rules even after the team has agreed on new handling.

**Linking expected results to requirements or agreed behavior** means identifying the authoritative source for the expected outcome, expressing that outcome as a verifiable condition, and linking it to the test case, test data, evidence, and requirement version. Expected results must reflect what the product *ought* to do under specific conditions, not merely describe what the current implementation happens to do.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, expected results form the basis for test execution, failure analysis, defect logging, and regression test selection. When each expected outcome has a clear reference source, the team can explain why a test failed, identify which requirement is impacted, and avoid modifying tests merely to turn the pipeline green.

## 1. What is an expected result?

An expected result is the state, value, response, or side effect that a test anticipates observing after an action under defined conditions. It may be:

- A return value from a function or API.
- The state of an entity after an operation.
- Response content and structure.
- An error message or error code.
- Whether an event is emitted or not emitted.
- Whether access is allowed or denied.
- UI behavior, focus, notifications, and navigation.
- Response time or resource limits.
- Data state before and after a transaction.
- Behavior when a dependency fails, times out, or loses connectivity.

An expected result is not just a single text string. For an order-creation operation, expected results may include HTTP status, order status, persisted records, emitted events, and post-creation access rights. Each condition must be defined according to the relevant requirement or contract.

A well-defined expected result answers:

1. Under what conditions is the behavior tested?
2. Which action or event triggers the behavior?
3. What outcome must occur?
4. Where and how is the outcome observed?
5. When must the outcome appear?
6. Which rule is the authoritative source?
7. Which version of the requirement or contract applies?

Without these key details, two engineers reading the same test may arrive at different expectations.

## 2. Expected results must have an authoritative source

A source of truth is a document or decision recognized by the organization as having authority to define product behavior. Depending on the feature, the source may be:

| Source | Typically defines | Information to reference |
|---|---|---|
| Product requirement | Product goals and behavior | Requirement ID, version, approval status |
| User story and acceptance criteria | Behavior from the user's perspective | Story ID, AC ID, revision |
| Business rule | Business logic, conditions, and limits | Rule ID, owner, effective date |
| API/schema contract | Requests, responses, errors, and compatibility | Contract version, operation, schema |
| Domain model/state machine | Valid states and state transitions | Entity, state, transition ID |
| UX/content specification | Copy, navigation, and UI interactions | Design/spec ID, revision |
| Non-functional requirement | Performance, availability, accessibility, security | NFR ID, threshold, measurement method |
| Architecture/technical decision | Agreed technical behavior | ADR/decision ID, status |
| Regulation/policy | Legal obligations or internal policies | Policy ID, scope, effective version |
| Approved defect/change decision | Adjusted behavior after issue discovery | Defect/change ID, approval, and release |

Not all documents carry equal authority. A mockup may clarify layout, but it is not necessarily the source of truth for a business rule. A production log showing the system currently returns HTTP 500 does not prove 500 is the expected behavior.

Before writing tests, identify the authoritative source for each type of outcome. If two sources conflict, resolve and document the decision rather than silently picking whichever source is more convenient.

## 3. Order of handling conflicting sources

During a project, requirements, design docs, API contracts, implementations, and production behavior can drift out of sync. For example, acceptance criteria say an order must transition to CONFIRMED, while the current API returns PENDING; or a new design changes a button label while business docs have not been updated.

Follow this resolution workflow:

1. Identify the conflicting sources and the version of each.
2. Check approval status, effective date, and applicability scope.
3. Identify the authorized decision owner: product owner, business owner, API owner, architect, or policy owner.
4. Record the specific question and impact if no decision exists yet.
5. Obtain a traceable decision, such as a requirement revision, decision record, or change request.
6. Update expected results and test mappings according to the decision.

Do not assume the current implementation is right merely because it runs. Equally, do not assume an older document remains valid after a newer approved decision takes effect.

If the conflict remains unresolved, mark the test as blocked, pending clarification, or inconclusive per project convention. Do not invent an expected result just to move forward, and do not report a pass based on unagreed behavior.

## 4. Distinguishing requirements, acceptance criteria, and expected results

These three elements are connected yet play distinct roles:

- **Requirement:** what the product or system must satisfy.
- **Acceptance criteria:** specific conditions confirming that a requirement or story is accepted.
- **Expected result:** the observable outcome a test case uses to verify one or more conditions.

Example:

| Element | Example |
|---|---|
| Requirement | Buyers can confirm a paid order |
| Acceptance criterion | When payment is verified as valid, the order transitions to CONFIRMED and the system emits OrderConfirmed |
| Test expected result | API returns status per contract; order record is CONFIRMED; exactly one OrderConfirmed event exists for that order |

A requirement can be high-level, whereas an expected result must be concrete enough for a test to verify. Do not copy a vague requirement sentence verbatim into the expected field and treat the test as having a valid oracle.

## 5. Turning requirements into verifiable outcomes

Requirements are typically expressed in natural language. To turn one into an expected result:

1. Identify the actor, role, or component performing the action.
2. Identify initial preconditions and relevant data.
3. Identify the action or trigger.
4. Identify the primary outcome.
5. Identify side effects or related state changes.
6. Identify limits, exceptions, and boundary conditions.
7. Identify timing or ordering if the requirement is time-sensitive.
8. Identify the observation method and pass/fail criteria.
9. Link the outcome to the requirement/AC ID and revision.

Example initial requirement:

> Users can search for orders by code.

This sentence does not specify exact vs. partial matching, case sensitivity, missing-code handling, or whether users can view other users' orders.

After clarification, the criteria might be:

- Authenticated users can view only orders belonging to their own account.
- Search uses exact match on order reference.
- If a matching order exists, return exactly one result with its current status.
- If no matching order exists, return an empty list per API contract.
- Invalid codes are handled according to the agreed validation rule.

Each criterion can become one or more test cases. Do not cram every condition into a single test if doing so makes failure localization difficult.

## 6. Writing clear acceptance criteria

Acceptance criteria should describe observable behavior with explicit conditions and deterministic outcomes. A common pattern:

~~~text
Given <initial context>
When <action or event>
Then <observable expected result>
And <additional required outcome>
~~~

Example:

~~~gherkin
Feature: Confirm a paid order

  Scenario: A valid payment confirms the order
    Given order ORD-TEST-42 has status PENDING_PAYMENT
    And payment PAY-TEST-42 is verified as successful
    When the payment confirmation is processed
    Then order ORD-TEST-42 has status CONFIRMED
    And one OrderConfirmed event is recorded for the order
~~~

This is an illustrative example. In real tests, state names, event rules, and the "one" constraint must come from approved business rules or contracts. If the system processes asynchronously, add agreed deadlines or eventual-consistency rules.

Avoid phrases like "system responds quickly", "user-friendly UI", or "reasonable result" unless a measurement method or evaluation standard exists. Either translate such phrases into concrete criteria or document them explicitly as qualitative assessments.

## 7. Using requirement IDs and acceptance criterion IDs

Each requirement or criterion should have a stable identifier. For example:

- REQ-ORD-017: business requirement for order confirmation.
- AC-ORD-017-01: valid payment transitions order status.
- AC-ORD-017-02: failed payment must not confirm order.
- AC-ORD-017-03: confirmation event is not duplicated per idempotency rules.

Identifiers should be:

- Unique within the project or requirements management system.
- Independent of wording edits.
- Tracked with revision/version or change history.
- Paired with an owner and approval status.
- Used consistently across test cases, defects, and reports.

Do not use document line numbers or heading positions as unique identifiers, since document structure can change. If the requirements tool already assigns IDs, reuse them rather than inventing duplicate IDs in the test suite.

## 8. Linking expected results to test cases

A test case should clearly expose the source of its expected result:

| Field | Content |
|---|---|
| Test ID | TC-ORD-042 |
| Requirement | REQ-ORD-017, revision 4 |
| Acceptance criteria | AC-ORD-017-01 |
| Preconditions | Order is PENDING_PAYMENT; payment verified as successful |
| Action | Process payment confirmation |
| Expected result | Order transitions to CONFIRMED; one confirmation event is recorded |
| Observation point | Order API, database test view, and event test sink |
| Evidence | Response, state snapshot, event record |
| Owner/approval | Product owner or business owner who approved the AC |

A test case may reference multiple ACs when verifying an end-to-end flow, provided it clearly maps which assertion proves which AC. If one AC requires multiple independent conditions, split it into separate tests or labeled assertions so failures are easy to localize.

## 9. Traceability from requirements to execution results

Traceability connects requirements to acceptance criteria, test cases, test runs, evidence, and defects. It helps answer:

- Which requirements have been tested?
- Which tests prove a specific criterion?
- On which build and environment were the tests run?
- Which evidence supports the result?
- Which defects currently impact a requirement?
- When a requirement changes, which tests need review?

A simple traceability matrix:

| Requirement/AC | Test case | Run/build | Result | Evidence/defect |
|---|---|---|---|---|
| AC-ORD-017-01 | TC-ORD-042 | run-8421 / build 4.8.2 | PASS | report-042 |
| AC-ORD-017-02 | TC-ORD-043 | run-8421 / build 4.8.2 | FAIL | report-043 / BUG-214 |
| AC-ORD-017-03 | TC-ORD-044 | run-8421 / build 4.8.2 | BLOCKED | dependency unavailable |

Values above are illustrative. An AC with no linked test may indicate a coverage gap; a test with no requirement or rationale may be legacy code requiring review. Traceability is not only for proving coverage—it is essential for change impact management.

## 10. Expected results must be measurable or observable

A good expected result avoids un-evaluable wording. Compare:

| Vague | More concrete |
|---|---|
| Page loads fast | Page renders primary content within the approved threshold, measured at the specified percentile and load conditions |
| Correct result | Fields and calculation rules match the formula/business rule with ID |
| Clear message | Displays a specific error-linked message discoverable by assistive technology |
| No data loss | After a confirmed operation, committed data persists across subsequent reads per consistency guarantees |
| Authorized access only | Unauthorized roles receive a denied response per contract and cannot read protected data |
| No duplicates | With the same idempotency key within the defined scope, only one business operation is recorded |

For qualitative criteria like "easy to understand", use task completion, error rates, rating scales, or moderator observations. Explicitly record methodology, participants, and acceptance thresholds; do not pretend subjective judgment is an objective metric.

## 11. Defining the oracle and observation method

A test oracle is the mechanism or source used to decide whether the actual result matches the expected result. An oracle may be:

- Assertions on return values.
- A schema/contract validator.
- Database state read via a test interface.
- Event records in a message sink.
- A state machine or domain invariant.
- UI state/accessibility tree.
- Metrics or timing measurements.
- Security policy decisions.
- Human evaluation using an agreed rubric.

Choose an oracle independent of the implementation whenever possible. For example, if production code and the test call the same buggy pricing function, the test will repeat the same flaw. Use reference data tables, approved independent formulas, or contracts as the oracle.

Record both the **expected value** and the **observation method**. A test with the right expectation observing the wrong layer can produce false failures—for instance, reading a database replica immediately when the requirement guarantees only eventual consistency via the API.

## 12. Expected results for API contracts

For APIs, expected results typically cover multiple attributes:

- HTTP status or protocol result.
- Response schema and required fields.
- Data types, formats, and nullability.
- Business values and state transitions.
- Error codes/messages per contract.
- Headers such as content type, cache control, or correlation ID if required.
- Authorization and data isolation.
- Side effects and idempotency.
- Timing/timeouts if an SLA applies.

Example contract:

~~~yaml
operation: POST /orders/{orderId}/confirm
requirement: REQ-ORD-017
acceptance_criteria:
  - AC-ORD-017-01
expected:
  success:
    http_status: 200
    body:
      order_id: same_as_path_parameter
      status: CONFIRMED
  forbidden:
    http_status: 403
  not_found:
    http_status: 404
~~~

This structure is illustrative, not a universal contract template. Status codes, bodies, and error semantics must match the approved API specification. If the contract specifies 202 for an asynchronous operation, a test must not demand 200 just because the current implementation returns it.

## 13. Expected results for business rules and calculations

For business rules, explicitly specify:

- Inputs and data types.
- Applicability conditions.
- Formula or decision rule.
- Rounding, precision, and currency.
- Boundary inclusive/exclusive rules.
- Precedence if multiple rules apply.
- Handling when inputs are missing or invalid.
- Effective date/time if the rule is time-bound.

Discount calculation example:

~~~text
Rule: BR-PRICE-008, revision 3
Condition: subtotal >= 1,000,000 VND
Discount: 5% of eligible subtotal
Rounding: nearest whole VND according to approved pricing policy
Expected for subtotal 1,200,000 VND: discount 60,000 VND
~~~

Never hard-code a calculated outcome into a test without knowing which rule produced it. For complex calculations, maintain an independent set of test vectors confirmed by the business owner.

## 14. Expected results for state transitions

Many defects occur when entities transition incorrectly or side effects fall out of sync with state. Use a state machine or transition table whenever the domain is stateful.

Example:

| Current state | Event | Condition | Expected state |
|---|---|---|---|
| PENDING_PAYMENT | PaymentSucceeded | Valid payment | CONFIRMED |
| PENDING_PAYMENT | PaymentFailed | Payment declined | PAYMENT_FAILED |
| CONFIRMED | CancelRequested | Policy allows cancellation | CANCELLED |
| CANCELLED | PaymentSucceeded | Late arrival event | Do not automatically revert to CONFIRMED; handle per late-event rule |

The last transition requires an explicit business decision. Never guess how to handle late events or race conditions.

Expected results may include:

- New state.
- Transition history.
- Emitted or suppressed events.
- Audit records.
- Side effects on other services.
- Permission to trigger the transition.
- Behavior on duplicate or out-of-order events.

Asserting only the final state can miss duplicate events or invalid side effects.

## 15. Expected results for asynchronous operations

With queues, events, background jobs, or eventual consistency, results do not appear immediately when an action returns. Expected results must define:

- What the synchronous action returns.
- The expected final state.
- Agreed deadlines or SLAs.
- Polling/wait conditions.
- Processing count or idempotency behavior.
- Behavior on delayed, duplicate, or out-of-order messages.
- Side effects to observe.

Example:

~~~text
AC-ASYNC-012:
After a valid event is accepted, the projection must reflect the new order state
within the agreed 5-second processing window under the defined test load.

Expected:
- Event acceptance is acknowledged according to the API contract.
- Read model reaches CONFIRMED within 5 seconds.
- Replaying the same event does not create a duplicate confirmation record.
~~~

The 5-second number is only an example. Use a deadline only when defined in an SLA/requirement or approved by the owner. Do not add arbitrary timeouts and treat every slower run as a product defect.

## 16. Expected results for negative and error paths

Requirements must define behavior under invalid conditions as well:

- Malformed inputs.
- Missing required fields.
- Insufficient permissions.
- Non-existent entities.
- Entity in a state that disallows the operation.
- Failing or unresponsive dependencies.
- Duplicate requests.
- Deleted or expired resources.

Expected results are not simply "request fails". Specify:

1. Error status/code.
2. Error body or user-facing message.
3. Whether data is modified or untouched.
4. Whether events/notifications are emitted or suppressed.
5. Whether audit/security logs are recorded per policy.
6. Whether retry or compensation occurs.

For instance, a request denied due to insufficient permissions may need to return 403, leave data unchanged, and generate an audit event. These details must derive from API/security requirements rather than whatever status code the implementation happens to emit.

## 17. Expected results for boundaries and equivalence classes

Tests should cover required equivalence classes and boundary values. For a maximum limit N:

- Values below N.
- Exactly N.
- Values above N.
- Empty/null values if meaningful.
- Invalid data types.
- Values in different units or formats.

Expected results must distinguish inclusive vs. exclusive boundaries. For example, "maximum 100 characters" usually means 100 is accepted and 101 is rejected, though this must be verified in the requirement.

Do not invent boundaries based on technical guesses. If the UI caps at 100 characters while the API contract permits 200, clarify whether the discrepancy is intentional or a defect.

## 18. Expected results for data and persistence

For data-focused tests, define:

- Dataset/fixture ID and version.
- Initial state.
- Which tenant/account owns the record.
- Which fields may change.
- Which fields must remain unchanged.
- Transaction commit/rollback behavior.
- Audit or event history.
- Cleanup and post-test data residue.

Example:

~~~text
Requirement: REQ-INV-022, revision 2
Action: reserve 3 units of SKU-TEST-17
Expected:
- available_quantity decreases by 3
- reserved_quantity increases by 3
- total stock remains unchanged
- reservation belongs to the requesting tenant
- invalid quantity causes no inventory mutation
~~~

This is an illustrative example. Calculations and invariants must come from domain rules. Tests must read from a layer with the appropriate consistency guarantee; do not conclude a transaction failed merely because a replica lags behind the primary.

## 19. Expected results for UI and accessibility

For user interfaces, expected results should describe observable states and behaviors:

- Displayed text/labels.
- Controls operable via supported input methods.
- Focus order and focus indicators.
- Accessible name, role, state, and relationships.
- Error messages programmatically associated with fields.
- Status messages announced when content updates.
- Layout/reflow at specified viewports and zoom levels.
- Respect for reduced motion, contrast, or text scaling.

Example:

~~~text
AC-UI-031-02:
When the form submission is rejected because the email format is invalid:
- the email field exposes an invalid state
- the error text is associated with that field
- keyboard focus remains in a predictable location
- the error is available to the supported screen reader combination
~~~

These expectations must link to UX/accessibility specifications and the standards committed to by the product. Do not merely assert that an error string appears visually on screen; verify programmatic associations and semantics where required.

## 20. Expected results for security and authorization

Security tests require explicit expectations for both allow and deny cases:

- Actor/role/tenant.
- Resource and operation.
- Applied policy or permission.
- Allow/deny outcome.
- No out-of-scope data leakage.
- No state mutation on denied requests.
- Audit events per policy.

Example:

~~~text
Requirement: SEC-DATA-009
Actor: user from tenant A
Resource: order owned by tenant B
Action: GET order details
Expected:
- access is denied according to the API contract
- no order details are returned
- no state change occurs
- security audit records the denied access without storing secrets
~~~

Do not check only HTTP 403 if the response body leaks data. Expectations must cover data confidentiality and side effects per the threat model/security policy.

## 21. Expected results for non-functional requirements

NFRs also need sourced expectations and measurement definitions:

| Category | Expected results to define |
|---|---|
| Performance | Percentile, workload, warm/cold state, environment, measurement window |
| Availability | Uptime/error budget, health criteria, time window |
| Reliability | Failure rate, recovery behavior, retry/duplicate semantics |
| Scalability | Throughput/latency under load and resource limits |
| Accessibility | Criteria, platforms, AT combinations, and verification method |
| Security | Policy, threat scenario, expected allow/deny, and data handling |
| Compatibility | Version/platform matrix and behavior to preserve |
| Observability | Log/metric/trace fields, alert behavior, and retention |

"The API must be fast" is not an actionable expectation. If the requirement specifies p95 below 300 ms at 200 requests/second in a defined environment, the test must specify the exact workload, percentile, sample window, and warm-up exclusion rules. Do not invent thresholds without agreement.

## 22. Expected results for time and timezones

Time-related behaviors to clarify:

- Source timezone and display timezone.
- Inclusive/exclusive start and end bounds.
- Clock source and required precision.
- DST or daylight saving transitions if applicable.
- Leap days, end-of-month, end-of-year.
- Expirations and grace periods.
- Scheduled jobs and deadlines.
- Late or out-of-order events.

Tests should use fixed clocks or injectable time sources when deterministic behavior is needed. Expected results must reference agreed time rules rather than wall-clock execution time that varies across runs.

## 23. Expected results for randomness, recommendations, and AI behavior

Not every system produces a single deterministic output. For randomized outputs, recommendations, or model-based behavior, expectations may specify:

- A required set of conditions.
- Invariants that must always hold.
- Acceptable value ranges.
- Distributions or statistical metrics over a sufficiently large sample.
- Ranking constraints or precedence rules.
- Schema and safety constraints.
- Approved golden datasets or benchmarks.
- Human rubrics for qualitative quality.

For example, a recommendation engine may not need to return the exact same static list on every run, yet it must never suggest prohibited items, must respect permissions, and must satisfy agreed constraints.

Do not write tests requiring random output to match one single run identically unless the specification guarantees it. Equally, do not use "the AI looks reasonable" as an oracle. Define criteria, datasets, sampling, thresholds, and variance handling before evaluating.

## 24. Documenting preconditions and test data

Expected results hold only when preconditions are satisfied. A payment confirmation test may behave differently if the account is locked, the currency is unsupported, or the payment method is expired.

Each test case should record:

- Actor/role and authentication state.
- Initial entity state.
- Input data and data generation source.
- Feature flags/configuration.
- Dependency state or mock responses.
- Locale/timezone.
- Permissions and tenant context.
- Influencing environment conditions.

Use fixtures or datasets with IDs/versions instead of vague phrases like "a valid order". This enables others to recreate exact conditions and understand why the expected result applies.

## 25. Distinguishing expected results from test implementation

Expected results describe the required behavior; assertions are how the test checks that behavior. The two should not be conflated.

For example, a requirement states "users may view only records belonging to their own tenant". One test may assert HTTP 404, another HTTP 403, depending on the agreed contract. The requirement defines the data boundary; the assertion checks the approved response semantics.

Do not let test helpers silently define expectations reused across tests without traceability. If a helper embeds a business rule, link the helper to the rule ID and ensure independent tests validate that rule.

Avoid calling the same implementation function to compute both expected and actual values—a shared bug in that function will pass both sides silently.

## 26. Handling ambiguous or missing requirements

Words such as "fast", "friendly", "valid", "recent", "large enough", "typical", or "not too long" must be clarified whenever they affect pass/fail decisions.

When encountering ambiguity:

1. Quote the exact requirement sentence and ID.
2. Point out possible interpretations.
3. State which test cases or decisions are affected.
4. Ask the owner a concrete question.
5. Record the answer and approver.
6. Update the requirement/AC or decision record.
7. Only then finalize the expected result and test.

Example of a good question:

> When a user searches for a non-existent order code, should the API return 404 or 200 with an empty list? Which behavior is the official client contract?

Do not ask vaguely "is this requirement clear?". Present options and impacts so the owner can decide promptly.

While waiting, mark the test as blocked or expected pending clarification. If technical exploration is still needed, label it clearly as an exploratory check or assumption-based test and do not treat it as official acceptance evidence.

## 27. Managing assumptions and temporary decisions

Sometimes a project must proceed before every detail is settled. Assumptions can be used to prepare tests, provided they are managed explicitly:

- Assumption ID.
- Assumption content.
- Rationale and source hint.
- Owner responsible for confirmation.
- Target confirmation date.
- Affected test cases.
- Risk if the assumption proves wrong.
- Status: pending, confirmed, rejected, or expired.

Example:

~~~text
ASM-ORD-004
Assumption: duplicate payment callback is idempotent.
Reason: integration design describes a retrying payment provider.
Owner: payment domain owner
Affected tests: TC-ORD-044, TC-ORD-045
Risk if wrong: duplicate order confirmation or ledger entry
Status: pending confirmation
~~~

Never let pending assumptions linger indefinitely as official requirements. Once confirmed by the owner, convert them into business rules/ACs; if rejected, update tests and preserve decision history.

## 28. Handling multiple behavior sources in one flow

An end-to-end flow may span UI, API gateway, services, databases, queues, and notification providers. Not every outcome is governed by a single requirement.

Separate expectations by boundary:

| Boundary | Source of truth | Expected |
|---|---|---|
| UI | UX spec/AC | Displayed messages and UI states |
| API | OpenAPI/contract | Status, response schema, and errors |
| Domain service | Business rules | State transitions and invariants |
| Database | Data model/transaction requirements | Persistence, uniqueness, rollback |
| Event broker | Event contract | Schema, keys, delivery semantics |
| Notification | Notification policy | Channel, content, timing, and recipients |

An end-to-end test verifies the overall flow, yet on failure it should pinpoint which boundary missed its expectation. Contract or component tests can verify each boundary with higher precision.

Do not use UI expectations to infer database expectations if the two layers have different consistency models or mappings.

## 29. Versioning expected results

Expected results must be tied to the version of their authoritative source:

- Requirement ID and revision.
- Acceptance criteria revision.
- Contract/schema version.
- Business rule effective date.
- UX spec/design revision.
- Test case revision.
- Product build/commit.

When a requirement changes, do not overwrite old expectations without preserving history. Record which change altered the expectation, which tests were affected, and from which build the new rule takes effect.

If two releases must support differing behaviors, expectations may depend on API version, feature flag, or effective date. State those conditions explicitly rather than leaving a test with environment-dependent ambiguity.

## 30. Managing change impact

When a requirement or agreed behavior changes:

1. Identify old and new revisions of the requirement/AC/rule/contract.
2. Locate directly and indirectly linked test cases.
3. Identify affected fixtures, helpers, mocks, and oracles.
4. Identify open reports/defects relying on the old expectation.
5. Update expected results and test data.
6. Review updated tests with the requirement owner.
7. Run relevant regression tests.
8. Record the build/release where the new behavior takes effect.
9. Preserve traceability and defect open/close decisions.

Do not fix only a single failing assertion. Multiple tests may share the same rule and need synchronized updates; conversely, only one API version might have changed.

## 31. Expected results in defect reports

When logging a defect, the expected result must point to where the agreed behavior is defined:

~~~text
Defect: BUG-214
Summary: Duplicate confirmation event is emitted for one payment callback

Requirement: REQ-ORD-017, revision 4
Acceptance criterion: AC-ORD-017-03
Test case: TC-ORD-044

Precondition:
- Order ORD-TEST-44 is PENDING_PAYMENT.
- Payment callback PAY-TEST-44 is valid.

Action:
- Deliver the same callback twice with the same provider event ID.

Expected:
- One confirmation transition is recorded.
- No duplicate OrderConfirmed business event is emitted.

Actual:
- Two OrderConfirmed records are observed.

Evidence:
- run-8421 / attempt-1
- trace-payment-441
- event-diff-441.json
~~~

This is an illustrative example. Expected results in a defect must come from the confirmed idempotency rule. If the behavior has never been specified, log it as a requirement clarification or product decision needed rather than asserting the implementation is wrong.

## 32. Expected results and regression tests

Regression tests protect agreed behavior across changes. For long-term value, tests should:

- Link to an owned requirement/AC/rule.
- Record version and applicability conditions.
- Have an independent oracle decoupled from current implementation code.
- Use deterministic, resettable data.
- Assert only the behavior intended to be protected.
- Capture evidence on failure.
- Be reviewed whenever requirements change.

If a test has no supporting requirement or decision, investigate its history and purpose before deleting it. It may be protecting critical undocumented behavior that should be brought under an authoritative source before deciding.

## 33. Expected results and flaky tests

Unstable or under-specified expectations can produce flaky tests:

- Using wall-clock time instead of a fixed clock.
- Using random data against fixed expectations.
- Asserting collection order without an ordering guarantee.
- Waiting on events using arbitrary fixed sleeps.
- Reading replicas before the consistency window closes.
- Sharing mutable test data across concurrent tests.
- Relying on runner locale or timezone.

To reduce flaky behavior:

1. Identify the system's actual guarantees.
2. Use fixed seeds/clocks or dedicated fixtures where appropriate.
3. Assert invariants instead of unguaranteed order.
4. Poll on conditions with an approved deadline.
5. Isolate data and resources.
6. Record attempts and environment details on failure.
7. Never increase timeouts merely to mask unclear behavior.

If a requirement permits a range of outcomes or eventual consistency, the expected result must describe that range. Tests must not enforce a single rigid value where the contract does not guarantee one.

## 34. Expected results for reference-data-driven tests

For reporting, calculations, migrations, or analytics, manage oracle datasets carefully:

- Dataset ID and version.
- Data provenance and usage rights.
- Expected outputs or checksums if appropriate.
- Transformation and rounding rules.
- Handling of nulls, duplicates, and missing data.
- Acceptable tolerance margins.
- Dataset regeneration procedures.

Golden files are useful, provided they have a source of truth and a review workflow. Never auto-update golden files merely because actual output changed; verify the change matches requirements before accepting.

For floating-point numbers, define absolute or relative tolerances per domain rules. For timestamps, define timezone and precision. For non-deterministic outputs, compare invariants or schemas instead of byte-for-byte equality when permitted by specification.

## 35. Expected results for manual and exploratory testing

Manual testing does not mean expectations can rely on gut feel. Before executing, record:

- Objective and linked requirement/AC.
- Preconditions and data.
- Actions.
- Expected behavior or evaluation rubric.
- Observed results.
- Evidence.
- Reviewer/approver when qualitative evaluation is needed.

Exploratory testing may begin without detailed pre-written expectations. In that case, document the charter, hypotheses, and stop criteria; when significant behavior is uncovered, verify it with the owner and convert it into a traceable requirement or decision. Do not treat every surprise in an exploratory session as a defect before confirming expected behavior.

## 36. Roles and responsibilities in confirming expectations

Confirming expected results often involves multiple roles:

| Role | Typical responsibilities |
|---|---|
| Product owner | Confirm product behavior and acceptance |
| Business/domain owner | Confirm rules, states, and exceptions |
| UX/content owner | Confirm copy, interactions, and accessibility intent |
| API/service owner | Confirm contracts and error semantics |
| Architect | Confirm technical decisions and boundaries |
| Security/privacy owner | Confirm allow/deny rules, data handling, and policies |
| QA/test analyst | Translate sources of truth into testable expectations, traceability, and evidence |
| Developer | Confirm implementation details and observability; flag ambiguities |

Test authors can propose measurements and expose contradictions, yet they should not unilaterally approve business behavior outside their authority. Record who decided and when so downstream teams understand the basis of the expectation.

## 37. Template for recording traceable expected results

The following format can be used in test management tools or YAML/JSON metadata:

~~~yaml
test_case:
  id: TC-ORD-042
  title: Confirm order after successful payment
  requirement:
    id: REQ-ORD-017
    revision: 4
    status: approved
  acceptance_criteria:
    - id: AC-ORD-017-01
      revision: 2
  decision:
    id: DEC-PAY-006
    revision: 1
  preconditions:
    - order_status: PENDING_PAYMENT
    - payment_status: VERIFIED
  action:
    event: process_payment_confirmation
  expected:
    - observation: order_status
      operator: equals
      value: CONFIRMED
    - observation: confirmation_event_count
      operator: equals
      value: 1
  oracle:
    source: approved_domain_contract
    observation_points:
      - order_test_api
      - event_test_sink
  evidence:
    required:
      - api_response
      - order_state_snapshot
      - event_record
~~~

This is a reference structure. Field names, enums, and revisions must follow your organization's test/requirement management tooling. Never treat the YAML snippet as a substitute for the source of truth; requirement and decision fields must still point to authoritative records.

## 38. Reviewing expected results before execution

Before admitting a test into a suite or quality gate, review:

1. Is there a requirement/AC/rule/contract ID?
2. Is the source approved and currently effective?
3. Are initial preconditions explicit?
4. Is the expected result observable or measurable?
5. Is the oracle independent and targeted at the right boundary?
6. Are negative cases, boundaries, and side effects covered?
7. Are timing, tolerances, and ordering backed by an approved source?
8. Is test data reproducible?
9. Is failure evidence linked?
10. Who owns resolution when ambiguity arises?

Reviews should go beyond wording checks. Simulate a failure: could someone else trace where the expected result came from, where the actual result was observed, and why they differ?

## 39. Troubleshooting expectation mismatches

| Symptom | Possible cause | Action |
|---|---|---|
| Test fails, yet product owner says behavior is right | Expectation relies on outdated docs | Check latest revisions and decisions |
| Two tests expect different outcomes for the same behavior | Sources or interpretations diverge | Compare traceability; align AC/rules |
| Test passes despite an existing defect | Oracle shares buggy logic with product | Build independent oracle or assert invariants |
| Test flakes on processing time | Expectation omits consistency/deadline rules | Verify SLA and wait conditions |
| Test fails in one environment only | Preconditions or configs differ | Compare environments and feature flags |
| Defect gets rejected | Expectation lacks an authoritative source | Add requirement/AC/decision reference |
| Golden file keeps changing | Allowed variance was never defined | Verify output contract and tolerances |
| Regression fails after change request | Test still references old revision | Analyze change impact and update mappings |
| Nobody knows who approved behavior | Missing owner/approval record | Record decision owner and approval status |
| Actual is right, yet assertion fails | Wrong observation point or mapping | Inspect oracle and test implementation |

Do not jump to editing an assertion when a test fails. First confirm which requirement is active, whether actual observations are trustworthy, and whether the test is observing the right boundary.

## 40. Anti-patterns to avoid

- **Using current implementation as expected:** tests end up legitimizing defects.
- **Using vague requirements directly as assertions:** leaves no clear pass/fail criteria.
- **Expectations without requirement/decision IDs:** impossible to defend during triage.
- **Copying expectations from unrelated tests:** imports hidden invalid assumptions.
- **Using the same function to compute expected and actual:** shared bugs stay green.
- **Inventing arbitrary thresholds or timeouts:** turns tester guesses into product criteria.
- **Skipping negative paths:** tests happy paths only while ignoring rejections and side effects.
- **Omitting preconditions/test data:** renders results irreproducible.
- **Packing multiple ACs into one opaque assertion:** failures hide which criterion broke.
- **Updating golden files without review:** accepts unverified behavioral drift.
- **Treating deepest exception as root cause:** confuses technical signal with business cause.
- **Letting pending assumptions become official expectations:** turns unapproved guesses into implicit standards.
- **Not versioning expectations:** regressions cannot tell which rule applies to which build.
- **Editing tests just to turn CI green:** destroys evidence of behavior needing investigation.

## 41. Checklist for linking expected results to authoritative sources

**Source and authority**

- [ ] Expected result points to an ID'd requirement, acceptance criterion, business rule, contract, or decision.
- [ ] Source has a revision/version, owner, and approval status.
- [ ] Related sources were checked for conflicts.
- [ ] Assumptions and clarifications are tracked separately with owners and deadlines.

**Verifiability**

- [ ] Preconditions, action, and expected outcome are explicit.
- [ ] Expected outcome is observable/measurable or uses an agreed qualitative rubric.
- [ ] Expected outcome covers necessary side effects, error paths, and boundaries.
- [ ] Tolerances, timeouts, ordering, and consistency guarantees have an approved source.
- [ ] Oracle does not merely mirror implementation logic.

**Traceability and operations**

- [ ] Requirements/ACs link to corresponding test cases and assertions.
- [ ] Runs, builds, commits, and evidence are recorded.
- [ ] Defects explicitly cite expected, actual, and authoritative sources.
- [ ] Each attempt retains its own result and evidence.
- [ ] Requirement changes trigger impact analysis and regression updates.
- [ ] Prior expectations are preserved in history rather than overwritten without a trace.

Linking expected results to requirements or agreed behavior ensures a test suite measures what the product actually commits to. Identify the source of truth and revision before writing assertions, translate requirements into observable conditions, link each criterion to tests and evidence, and resolve ambiguities through authorized owners. When requirements evolve, update expectations under change control while keeping traceability intact; only then can failure reports accurately reveal the gap between actual behavior and organizational agreement.
