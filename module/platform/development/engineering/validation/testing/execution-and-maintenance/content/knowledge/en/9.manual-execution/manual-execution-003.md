# Cross-Checking Expected Results and Handling Ambiguous Descriptions

During manual test execution, testers must compare what the system actually does against what is specified in the test case or acceptance criteria. Comparison is reliable only when the **expected result** is sufficiently clear, the **actual result** is observed and backed by evidence, and the environment and data match test conditions. If descriptions use words like "fast," "valid," "user-friendly," or "displays an appropriate message" without specific criteria, testers should not invent their own interpretation and conclude pass/fail.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, expected/actual cross-checking is part of test execution, evidence collection, and failure analysis. When requirements or descriptions are unclear, testers must pinpoint the exact ambiguity, locate authoritative sources, record questions and decisions, and proceed to evaluate only when there is sufficient basis. This approach avoids creating defects from personal expectations and keeps test results traceable.

## 1. Expected Result, Actual Result, and Test Oracle

**Expected result** describes the state or behavior the system must produce under test conditions. It is derived from agreed-upon sources such as requirements, acceptance criteria, API specifications, business rules, approved designs, or recorded clarification decisions.

**Actual result** is what the tester observes when executing steps on a specific build, environment, and dataset. Actual must describe the event that occurred, not a hypothesis of the cause. For example: "API returns HTTP 500, response body contains code `ORDER_TOTAL_ERROR`" is an observation; "billing module failed due to database" is a hypothesis needing investigation.

**Test oracle** is the source or mechanism used to determine which result is considered correct. An oracle can be acceptance criteria, an approved formula, an API contract, a data state, a business rule, or an independent reference source. If the oracle is unclear or contradictory, the tester lacks a solid basis to conclude.

| Component | Question to Answer | Example |
|---|---|---|
| Initial condition | What state is the system in? | Account is active with permission to create orders. |
| Action | What does the tester do? | Submit an order containing one in-stock product. |
| Expected result | According to which source, what must the system do? | Create order in `PENDING` status and return order ID. |
| Actual result | What was observed? | API returns `201`; response contains `orderId` and `status=PENDING`. |
| Evidence | What can be used to verify the result again? | Redacted response, run log, and order record in test tenant. |
| Conclusion | Does actual meet expected? | Pass if all defined conditions are met. |

Expected and actual must be compared under the same conditions. If expected is based on one version of a requirement while actual was observed on a different build or configuration, clearly record the difference before concluding.

## 2. Writing Verifiable Expected Results

Good expected results describe something observable or measurable. Avoid descriptions expressing feelings or vague intent.

An expected result should typically state:

- **Target:** which screen, data field, API, record, message, or behavior is checked.
- **State or value:** specific value, status, response code, or condition that must hold.
- **Applicable conditions:** data, permissions, prior state, or context under which the result applies.
- **Scope:** where the result must appear and which components it affects.
- **Limits or thresholds:** time, quantity, size, format, or tolerance if specified by requirements.
- **Reference source:** requirement, acceptance criteria, specification, or approved decision.

Examples of turning vague descriptions into verifiable criteria:

| Ambiguous Description | Verifiable Expected Result |
|---|---|
| "Page loads fast." | "In the staging environment with standard dataset X, time from sending the request until main content renders does not exceed 2 seconds using the defined measurement method." |
| "Appropriate error message." | "When the email is already registered, the system displays `Email is already in use` next to the email field and does not create a new account." |
| "User enters valid data." | "Quantity field accepts integers from 1 to 99; 0, negative numbers, decimals, and alphabetic strings are rejected per approved validation rules." |
| "Total is accurate." | "Total equals the sum of line-item subtotals plus shipping fee and tax, minus discounts; rounding rules to the currency unit are defined in the pricing specification." |
| "User only sees their own data." | "Account A receives records belonging to A; requests to read records belonging to account B are denied per the defined response code and access policy." |

Numbers in the example column are illustrative only, not default standards for every system. Testers only use such values when confirmed by the requirement source or an authorized owner.

## 3. Preparing Reference Sources Before Running

Before execution, identify which sources govern expected results. Common sources include:

1. Approved requirements and acceptance criteria.
2. Business specifications, calculation rules, or approved design documents.
3. Versioned API contracts, schemas, communication standards, or integration docs.
4. Recorded clarifications linked to requirements.
5. Reviewed test cases, provided they trace back to valid requirement sources.

Do not assume the current UI, behavior of an old build, or word of mouth is an authoritative oracle. They can be clues for raising questions, but do not automatically replace approved requirements. If two supposedly authoritative sources conflict, record both and ask the requirement owner or product decision-maker to confirm the applicable source.

Save the source version or link alongside the test result. For requirements that change mid-cycle, clearly record before/after versions and the effective date of the decision. Do not silently update expected results between test runs.

## 4. Workflow for Cross-Checking Expected and Actual

Follow a fixed sequence to reduce conclusions based on gut feeling:

1. **Confirm conditions:** check test case, preconditions, accounts, permissions, data, environment, build, and configuration.
2. **Read expected before acting:** understand the result to check and reference source; clarify undefined terms or thresholds.
3. **Execute exact steps:** record actual actions taken; do not skip steps or alter data mid-run without recording it.
4. **Observe actual:** check the right result layer specified—such as UI, API response, database state, or emitted events.
5. **Collect evidence:** save screenshots, logs, responses, values, timestamps, or resource links with sensitive information masked.
6. **Compare each criterion:** cross-check each expected condition; do not use one passing result to ignore another condition.
7. **Conclude:** choose status per team convention and record reasons, evidence, and limitations if unable to conclude.

For example, an order creation test has three expected criteria: response returns order ID, order is saved with status `PENDING`, and total matches the formula. If the response is right but the record is not saved, the test does not pass. Record each observation separately to show which criteria passed and which failed.

## 5. Cross-Checking Multiple Result Layers

A single action can produce multiple results across different layers. Choose the right inspection layer per test objective and avoid inferring one layer from another.

| Observation Layer | Collectibles / Evidence | Notes When Cross-Checking |
|---|---|---|
| UI | Content, control state, messages, navigation, screenshots | Do not infer data was saved solely from a success message. |
| HTTP/API | Status code, headers, response body, schema | Cross-check API contract; do not only check 2xx codes. |
| Data | Records, fields, relationships, post-action state | Use approved queries or tools; verify correct tenant and timestamp. |
| Events/Async | Messages, event ID, processing state, correlation ID | Wait using condition with timeout; distinguish undelivered event from wrong payload. |
| External integration | Sandbox/mock response, callback, test transaction state | Record mock/sandbox version and correlation ID. |
| Performance | Time, throughput, percentiles, resources | Use defined measurement method, load, and thresholds; a single measurement may not be representative. |

For example, the UI shows "Saved," but the API returns an error and the database has no record. Do not conclude pass based solely on the toast message. Conversely, if the requirement only verifies the message text, do not overextend the conclusion to data integrity; check within the defined scope and record other relevant observations separately.

## 6. Handling Qualitative Terms and Ambiguous Descriptions

Common qualitative terms can be interpreted differently by testers, developers, and users. When encountering them, determine which aspect needs to be measured or observed.

| Word or Phrase | Questions to Clarify |
|---|---|
| Fast, slow | Measured from which milestone to which milestone? What threshold? Which environment, load, and percentile apply? |
| Easy to use, user-friendly | Who is the target user? What action must be completed? Are there specific usability or content criteria? |
| Valid | What are the format, value domain, mandatory fields, and cross-field rules? |
| Appropriate, accurate | Cross-checked against which data source, formula, rounding rule, or criterion? |
| Soon, recent, expired | What are the reference timestamp, timezone, allowed tolerance, and boundary handling? |
| Accessible | Which role, from which network, on which platform, and according to what standard? |
| Clear message | What are the text, position, language, appearance timing, and behavior after dismissal? |
| Not too many | What count limit or condition defines acceptability? |

Do not unilaterally convert these words into thresholds chosen by the tester. You can propose a measurement approach for the authorized owner to decide, but clearly distinguish a proposal from an approved requirement.

## 7. Classifying Ambiguity Severity

Not every unclear point requires halting the entire test run. Determine the affected scope:

- **Ambiguity not affecting conclusion:** phrasing is awkward, but expected can still be uniquely determined from an authoritative source. Record the interpretation and continue.
- **Local ambiguity:** only one branch or criterion is unclear. Flag the relevant test or check as needing clarification; continue independent cases.
- **Gate-affecting ambiguity:** unclear which criteria decide pass/fail or release readiness. Escalate before drawing conclusions for that gate.
- **Conflict between sources:** two documents or decisions yield different results. Record versions, scope, and ask the owner to confirm.
- **Missing environment/data conditions:** requirement description is clear, but execution is impossible because endpoints, accounts, fixtures, or dependencies are unready. This is a setup/blocked issue, not requirement ambiguity.

When a case is affected, specify which part cannot yet be evaluated. Do not mark the entire suite blocked if other tests do not depend on that ambiguity.

## 8. Asking Effective Clarification Questions

A good question pinpoints the exact ambiguity and requests a decision applicable to the test. Avoid sending generic questions like "this requirement is unclear, please explain more."

Question template:

```text
Requirement/Test Case ID:
Context and conditions:
Current text:
Undefined point:
Possible interpretations:
Impact on test/result/gate:
Question for authorized decision-maker:
Verifier:
Decision and effective date:
Link to updated source:
```

Example:

```text
Test case: TC-CHECKOUT-014
Context: Order has subtotal equal to the free shipping threshold.
Current text: "Orders at or above the specified threshold get free shipping."
Undefined point: Unclear whether threshold is compared before or after applying discounts.
Interpretations: (A) subtotal before discount; (B) value after discount.
Impact: The two interpretations produce different expected results at the boundary value.
Question: Which value is compared against the free shipping threshold?
Verifier: Product owner / pricing rules owner.
Decision: Pending confirmation; this case lacks sufficient basis to conclude.
```

If possible, provide concrete data examples so the responder clearly sees how different interpretations lead to different outcomes. Do not force the responder to choose only among constrained options if a third possibility exists; questions should remain open enough to clarify the real rule.

## 9. Choosing a Status When Unable to Conclude

When the expected result is unclear, do not force a pass or fail result. Use the status per the test management tool's convention and record the reason.

| Status | When Used | How to Record |
|---|---|---|
| `Passed` | Expected is clear, conditions are valid, and actual meets all criteria. | State evidence and expected source. |
| `Failed` | Expected is clear, test execution is valid, and actual deviates. | Record expected/actual, reproduction steps, and evidence. |
| `Blocked` | Cannot execute or evaluate due to missing conditions, dependencies, or required decisions. | Record cause, blocked scope, and person/team needed for support. |
| `Inconclusive` | Executed or observed, but evidence is insufficient to conclude. | State undefined point and missing evidence. |
| `Not run` | Case has not been executed. | Record reason not run and coverage impact. |
| `Skipped` | Case intentionally bypassed per recorded decision or rule. | Record reason, decision-maker, and impacted scope. |

Status names and meanings may vary across tools. The team must agree on definitions. If ambiguous descriptions make it impossible to determine expected, `Blocked` or `Inconclusive` is usually more appropriate than `Failed`; do not file a product defect simply because the correct behavior is not yet known.

## 10. Distinguishing Ambiguity, Defect, and Test/Setup Error

An observed discrepancy can stem from multiple causes. Classify before creating a defect:

| Situation | Initial Handling |
|---|---|
| Clear expected, actual contradicts approved requirement | Record `Failed`; create or link defect after verifying conditions and evidence. |
| Unclear expected or conflicting sources | Create clarification/question; keep case in appropriate pending status. |
| Wrong test steps or data fails preconditions | Fix test/data setup and re-run; do not attribute error to product. |
| Environment or dependency unavailable | Record setup failure/blocked and investigate environment. |
| Missing or insufficient evidence to determine actual | Re-collect evidence; use `Inconclusive` if still unable to conclude. |
| Actual differs from expectation, but requirement recently changed | Verify version and effective date; update baseline/case per approved decision. |

A defect must describe behavior deviating from a grounded expected result. An unanswered question is not a defect. If a subsequent clarification confirms the system violates requirements, then there is basis to create a defect with the linked clarification decision.

## 11. Recording Actual Results and Objective Evidence

Actual results should be brief, concrete, and verifiable. Separate observation from speculation:

**Do record:**

- "After clicking Save, UI displays banner `Unable to save changes`."
- "Request `POST /orders` returned HTTP 500 in 430 ms; response body has code `ORDER_TOTAL_ERROR`."
- "Record `order-test-8421-17` does not appear in tenant `qa-run-8421` after API returned HTTP 201."
- "Error message disappeared after page reload; observed at 09:14:22 UTC+7."

**Avoid recording:**

- "Backend is broken."
- "Database error."
- "Developer made a mistake."
- "System is unstable."

The latter statements are hypotheses or general judgments, not descriptions of what was observed. If there is a hypothesis, record it in a separate "initial assessment" section and state the evidence needing verification.

Evidence may include screenshots, videos, logs, requests/responses, record IDs, trace IDs, timestamps, exported files, or approved query results. Each piece of evidence should link to the test case, run ID, build, environment, and relevant data. Mask passwords, tokens, cookies, real personal data, and sensitive information before saving or sharing.

## 12. Cross-Checking Boundary Values, Times, and States

Small discrepancies often lie in boundary values or comparison rules. Testers must know whether conditions use `>`, `>=`, `<`, `<=`, rounding methods, and timezones before concluding.

For example, with a free shipping threshold of 400,000 VND, assuming the specification confirms `subtotal >= 400000`:

| Subtotal | Expected |
|---:|---|
| 399,999 | Shipping fee applies |
| 400,000 | Free shipping |
| 400,001 | Free shipping |

If the specification does not state whether subtotal is calculated before or after discounts, there is insufficient basis to determine expected for scenarios with discounts. Record a clarification question before evaluating that case.

For time, clearly record timezone and measurement baseline. "Session expires after 30 minutes" requires clarifying when counting starts, whether idle time counts, and handling at the exact 30-minute mark. For monetary amounts, clarify currency unit, decimal places, rounding rules, and order of tax/discount application. For states, define valid transitions and transition conditions rather than checking only display labels.

## 13. Multiple Results or Asynchronous Behavior

An action may trigger background processing; results do not appear immediately. Testers must distinguish "not yet occurred" from "did not occur" using defined timeouts and wait conditions.

For example, after creating an order, the system emits an event to send a confirmation email. Expected might specify that the event is written to the outbox during the request and the email is sent within a certain window. If the requirement merely says "send confirmation email" without specifying timing, channel, or retry conditions, clarify the parts affecting conclusions.

When checking asynchronous behavior:

1. Identify the final event or state to observe.
2. Identify the correlation ID or key linking to the initial action.
3. Wait by polling with a finite timeout; do not use an arbitrary `sleep` duration as an oracle.
4. Record request send time, event receipt time, and observed state.
5. On timeout, distinguish between event not yet arrived, event arrived with wrong payload, and consumer unavailable.

Do not blindly retry write operations without knowing whether the previous request was processed. Use an idempotency key or check state before retrying to avoid creating duplicate records or transactions.

## 14. Process After Receiving Clarification

When the authorized person answers the question, the tester must bring the decision back into the documentation and test run:

1. Record the verifier, timestamp, scope, and decision link.
2. Determine whether the decision applies to the current version or only the next release.
3. Update requirements, acceptance criteria, or test cases via the change management process.
4. Update expected results and related boundary data; do not edit only test execution notes if the authoritative source needs updating.
5. Evaluate whether other cases use the same rule.
6. Re-run blocked/inconclusive cases on the appropriate build and configuration.
7. Link the new result to the clarification ID and preserve old result history.
8. Update coverage and residual risk reports.

Do not delete questions or old results after a decision is made. History shows why a case was previously blocked and from what point expected became defined.

## 15. End-to-End Example: Handling "Displays an Appropriate Message"

Suppose a user registration test case has a step entering an already existing email and clicking Register. Expected result only states: "System displays an appropriate message." The tester observes a generic message "Unable to process request," but does not know if this is the desired text.

1. **Confirm conditions:** email exists in test tenant; account, endpoint, and build are right; registration action followed exact steps.
2. **Find oracle:** acceptance criteria only state email must be unique, without specifying message content or display position.
3. **Record actual:** UI displays "Unable to process request"; no new account created; screenshot and timestamp saved.
4. **Identify unclear part:** rejecting registration is grounded in the email uniqueness rule, but message content lacks concrete criteria.
5. **Ask question:** ask the requirement owner what content, position, language, and timing the message needs; also confirm whether avoiding disclosing existing emails for security reasons is required.
6. **Record status:** if the test case treats message content as a mandatory criterion lacking an oracle, mark that part blocked/inconclusive. Independent criteria such as not creating an account can be evaluated separately.
7. **Update decision:** after receiving clarification, update expected, link the decision, and re-run the corresponding check.

This example shows a test can have both defined criteria and undefined criteria. Report each part separately so existing evidence is not discarded and ambiguous parts are not prematurely concluded.

## 16. Template for Recording Expected/Actual and Clarification Questions

The following template can be used in a test management tool or test execution sheet:

```yaml
test_case_id: "TC-ORDER-014"
test_run_id: "RUN-8421"
requirement_ref: "REQ-ORDER-008"
requirement_version: "2.3"
build: "build-rc1-109"
environment: "staging"
preconditions:
  - "Tenant qa-run-8421 is seeded"
  - "Account has role order_operator"
action: "Create order with subtotal equal to free shipping threshold"
expected_result:
  status: "Pending clarification"
  statement: "Undefined whether subtotal is before or after discount"
actual_result:
  observation: "API returns HTTP 201; shipping fee is 25000 VND"
evidence:
  - "response-RUN-8421-redacted.json"
  - "order-record-reference: order-test-8421-14"
clarification:
  question_id: "CLAR-119"
  owner: "Product owner"
  status: "Open"
execution_status: "Blocked"
```

This is an illustrative template; adjust fields to your team's tool. Actual in the example is insufficient to determine pass/fail while expected remains unclarified. Do not record real data or secrets in YAML, spreadsheets, screenshots, or artifacts.

## 17. Common Mistakes

- **Self-interpreting vague wording:** each tester interprets "fast," "pretty," or "appropriate" differently, producing inconsistent results.
- **Using old build behavior as expected:** the product may already have a bug or requirements may have changed.
- **Checking only one result layer:** a success toast does not prove the record saved; HTTP 200 does not automatically prove business correctness of the response.
- **Recording actual as causal speculation:** concluding "database error" when only HTTP 500 was observed.
- **Forcing blocked status into failed:** a missing oracle or unready dependency does not prove the product violates requirements.
- **Creating defects from unanswered questions:** defects require a deviation against a valid expected result.
- **Not saving the expected source:** others cannot verify why a result was evaluated as pass/fail.
- **Skipping boundary values:** failing to check exact threshold, timezone, rounding, or state transition conditions.
- **Retrying write operations blindly:** may create duplicate records or transactions and corrupt actual results.
- **Updating expected without preserving history:** loses decision trail and makes previous runs hard to explain.
- **Not separating clear and ambiguous criteria:** the whole case gets blocked even when some parts can be independently verified.

## 18. Checklist Before Concluding Pass/Fail

**Sources and Conditions**

- [ ] Expected result traces to an approved requirement, acceptance criterion, or decision.
- [ ] Requirement version and build match the test scope.
- [ ] Preconditions, data, permissions, environment, and configuration confirmed.
- [ ] Qualitative terms, thresholds, and boundary rules are sufficiently clear.

**Execution and Observation**

- [ ] Steps executed accurately and any deviations during the run recorded.
- [ ] Actual describes observed behavior, separated from causal hypotheses.
- [ ] Checked the exact result layer required by expected.
- [ ] Evidence exists linked to test case, run ID, build, and timestamp.
- [ ] Evidence has masked secrets and sensitive data.

**Conclusion and Tracking**

- [ ] Each expected criterion cross-checked separately.
- [ ] `Passed`/`Failed` selected only when sufficient oracle and valid conditions exist.
- [ ] Unclear parts recorded as questions with an owner and status.
- [ ] `Blocked`, `Inconclusive`, `Skipped`, or `Not run` used per convention.
- [ ] Defects created only when there is a deviation from a defined expected result.
- [ ] Clarifications and expected updates linked, history preserved, and retested when needed.

Test conclusions are reliable when expected has a clear source, actual is based on evidence-backed observations, and execution conditions are confirmed. When descriptions are unclear, isolate the ambiguity, ask concrete questions, record the decision-maker, and maintain an appropriate status for the unevaluable part. This process helps testers make consistent conclusions, support root-cause defect handling, and maintain traceable test history across runs.
