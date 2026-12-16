# Expected Results, Actual Results, and Accompanying Evidence

> **Chapter: Results and Bug Reports** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A test case yields a trustworthy conclusion only when the executor knows beforehand what is expected, accurately observes what happened, and stores enough evidence for others to verify. Vague expected results leave pass/fail open to personal interpretation; actual results stating only "does not work" do not help reproduction; screenshots or logs lacking context can lead to wrong conclusions. This lesson teaches how to define expected results from an authoritative oracle, collect actual results at the right observation point, select and preserve evidence, assess discrepancies against acceptance criteria, and record results to support triage and quality decisions.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish expected results, actual results, acceptance criteria, and test evidence.
2. Define expected results from approved requirements, contracts, business rules, or oracles.
3. Describe actual results using observed facts, without mixing hypotheses and conclusions.
4. Select appropriate observation points for responses, state, side effects, UI, events, and asynchronous behavior.
5. Collect contextualized evidence: build, environment, data, timestamp, execution steps, and correlation IDs.
6. Distinguish real discrepancies from permitted differences, measurement error, eventual consistency, or environment conditions.
7. Record pass, fail, blocked, and not run results accurately within scope.
8. Organize evidence so others can verify and reproduce without exposing secrets or sensitive data.
9. Write clear, actionable, and traceable test results and bug reports.

## 2. Four Components of a Test Conclusion

A grounded test conclusion typically links four components:

| Component | Meaning | Question |
| --- | --- | --- |
| **Test basis / oracle** | Source defining correct behavior | Which rule or contract is this based on? |
| **Expected result** | What must happen under test conditions | Given this data and state, what is the right outcome? |
| **Actual result** | What was actually observed during execution | What did the system return, store, or do? |
| **Evidence** | Data supporting the conclusion | From which source can the result be re-verified? |

These components must connect together. A screenshot does not create an expected result; a requirement does not prove an actual result; a passing test does not mean the whole feature has been verified.

### 2.1. Short Example

Approved requirement: standard domestic orders qualify for free shipping when the post-discount total is greater than or equal to 500,000 VND.

| Component | Content |
| --- | --- |
| Test condition | Domestic order, standard shipping, post-discount total exactly 500,000 VND |
| Oracle | Currently active shipping policy version |
| Expected result | Shipping fee equals 0 VND |
| Actual result | Quote API returns shipping fee 30,000 VND |
| Evidence | Sanitized request/response, build ID, environment, policy version, and correlation ID |
| Conclusion | Fail if test conditions and oracle have been confirmed |

Writing only "wrong shipping fee" leaves readers unaware of what value was sent, which threshold applied, and what basis defined the right outcome.

## 3. What Is an Expected Result?

An **expected result** is the outcome defined prior to test execution, based on an authoritative reference source. It describes what the system must do or which state it must reach given specified preconditions, data, and actions.

Expected results may describe:

- Return values or HTTP responses.
- Domain object states or persisted records.
- Permitted or prohibited state transitions.
- Events, messages, or side effects to be created.
- Interactions with collaborators, when those interactions belong to the contract.
- Displayed content, messages, and task completion capability.
- Non-functional limits such as latency, throughput, or resource consumption.
- Behavior under errors, timeouts, invalid data, or lack of permissions.

### 3.1. Sources of Expected Results

Prioritize sources by authority and applicability scope:

1. Approved and currently effective requirements or acceptance criteria.
2. Agreed API, event, schema, or integration contracts.
3. Business rules, policies, or decisions with an owner and version.
4. Applicable technical, security, accessibility, or operational standards.
5. Independent reference models, reference spreadsheets, or reviewed manual calculations.

Do not derive expected results solely from:

- Current application behavior.
- A response copied from a previous run.
- An old test not yet confirmed valid.
- Personal opinion of the test author.
- An arbitrarily configured mock.

If sources conflict, pause concluding and ask the owner to clarify. Do not pick whichever source makes the test pass.

### 3.2. Flow from Test Basis to Conclusion

The diagram below illustrates how expected, actual, and evidence connect before concluding:

```mermaid
flowchart TD
    A["Requirement / contract / policy"] --> B["Expected result + oracle"]
    C["Precondition + test data"] --> D["Execute test"]
    D --> E["Actual result"]
    D --> F["Evidence with run context"]
    B --> G{"Compare against criteria"}
    E --> G
    F --> H["Verify and support conclusion"]
    G --> H
    H --> I{"Sufficient and matching?"}
    I -->|Yes| J["Pass within tested scope"]
    I -->|No| K["Fail / blocked / inconclusive triage"]
```

### 3.3. Expected Results Must Be Specific Enough

Phrases like "fast", "correct", "valid", "user-friendly", or "no data loss" are usually not enough to write assertions.

Make them concrete:

| Vague Description | Testable Expected Result |
| --- | --- |
| Page loads fast | p95 does not exceed approved threshold under defined workload and environment |
| Valid order is created | Response contains order ID; order is saved in the status defined by the state model |
| Locked account cannot log in | Request is rejected per contract and no valid session is created |
| Event is sent | Event with correct type/schema and identifier is recorded at the specified observation point |
| Data is not lost | In-scope records/fields remain intact or update per defined postconditions |

Do not invent numeric thresholds when requirements lack them. Quantification must be confirmed by the owner or applicable standard.

### 3.4. Expected Results Can Include Multiple Assertions

One action can have multiple postconditions. For example, creating an order:

- Response returns the order ID.
- Order is saved with the right total.
- Reservation is created if stock is sufficient.
- Payment request is sent per contract.
- Event is recorded per workflow.

Each assertion should link to a claim. If a test checks multiple claims, ensure failure reports specify which claim failed.

## 4. What Is an Actual Result?

An **actual result** is a fact observed during test execution in a specific context. It must describe what happened, not what the tester thinks the system intended to do.

Actual results may include:

- Status codes, response bodies, and headers.
- Return values, exceptions, or errors.
- Records/states read back.
- UI content, loading states, messages, and actual interactions.
- Events, messages, audit records, or transaction references.
- Response times and measured metrics.
- Logs, traces, metrics, and dependency details.

### 4.1. Record Facts Before Interpreting

Distinguish three layers:

- **Observation:** API returned HTTP 500 with error code PAY-DEPENDENCY-TIMEOUT.
- **Hypothesis:** payment provider may have timed out.
- **Conclusion:** confirmed only after cross-checking traces, transaction status, and contract.

Do not write hypotheses as facts. For example, "database lost data" is a causal conclusion; if you only saw that the response lacked the record, record that exact observation and continue investigating.

### 4.2. Actual Results Should Follow Step-by-Step

When a scenario has multiple steps, record results at key points:

1. Whether preconditions were met.
2. Whether the action was sent successfully.
3. What the immediate response was.
4. What the post-processing state is.
5. Whether side effects appeared.
6. Whether asynchronous processing completed within the deadline.

If the setup step fails, the test may need to be marked blocked rather than failing the target feature.

## 5. What Is Test Evidence?

**Test evidence** consists of data, records, or artifacts supporting verification that the test ran and the actual result was recorded accurately.

Evidence may include:

- Test run ID, test case ID, and execution result.
- Build number, commit, image digest, or version.
- Environment ID, relevant config, and dependency versions.
- Filtered requests/responses, payloads, or data.
- Screenshots, videos, or interaction recordings.
- Logs, traces, correlation IDs, and timestamps.
- Database/read-model snapshots or authorized query results.
- Event/outbox records, transaction references, or message metadata.
- Output files, checksums, or generated reports.
- Performance measurements and workload configuration.

### 5.1. Evidence Must Prove the Right Claim

| Claim | Appropriate Evidence | Insufficient Alone |
| --- | --- | --- |
| API returns right response | Request/response, contract assertion | UI screenshot not showing response |
| Data is persisted | Read-back via API/repository or authorized DB | HTTP 201 alone |
| Event is written to outbox | Outbox record and transaction result | "publish started" log |
| Broker received message | Broker acknowledgement/record at observation point | Mock publisher invoked |
| Email accepted by provider | Provider sandbox response/reference | Notification command created |
| User sees right content | Screenshot/DOM and display conditions | API response if UI transforms content |
| Latency meets target | Measurement results, workload, environment, and percentile | Single manual click |

Evidence does not need to be massive; it needs to be right, contextualized, and sufficient for others to verify.

## 6. Choosing the Right Observation Point

The observation point is where the actual result is captured. Choose an observation point close to the claim and appropriate to the test level.

| Observation Point | Suitable For Checking | Limitations |
| --- | --- | --- |
| Function output | Function rules and return values | Does not prove external side effects |
| API response | Response contract | May not yet reflect commit or background processing |
| UI/DOM | Content and interactions visible to user | Does not by itself prove persistence |
| Repository/database | Saved state | Needs right transaction, read model, and permissions |
| Event store/outbox | Event created/written | Does not prove broker/consumer processed it |
| Broker/consumer | Message received/processed | Must clarify ack point and final state |
| Provider sandbox | Provider accepts request in sandbox | May differ from production |
| Logs/traces/metrics | Diagnostics and processing flow | Sampling, lag, or missing instrumentation can limit evidence |
| File/output artifact | Generated content or file | Must verify path, encoding, checksum, and permissions when relevant |

### 6.1. Avoid Inferring Beyond the Observation Point

- A mock recording a call does not prove a real provider processed it.
- An outbox record does not prove a consumer ran.
- A provider accepting an email send does not prove the email reached the inbox.
- An API returning success does not prove all side effects completed.
- A screenshot does not prove backend data committed.

In reports, describe accurately which milestone was observed. If the claim requires a downstream milestone, add the corresponding test or evidence.

## 7. Comparing Expected and Actual

Comparison is not always strict equality. The comparison method must fit the contract, data type, and requirements.

### 7.1. Exact Comparison

Suitable when the contract mandates exact values:

- Status codes.
- Currency or enums.
- Integer counts.
- IDs or keys.
- Mandatory fields.
- Schema-defined event payloads.

Example: inventory count after an operation must be 0 if it was 1 previously and one order reserved 1 unit.

### 7.2. Comparison with Tolerance

Some measured outputs have permitted error margins:

- Floating-point calculations.
- Processing duration.
- Sensor values.
- Performance measurements.
- Algorithmic approximations.

Tolerances must have clear justification, units, and scope:

| Attribute | Example Specification |
| --- | --- |
| Floating-point values | Absolute/relative error per specification |
| Latency | p95/p99 under defined workload and measurement window |
| Timestamps | Maximum skew per clock precision |
| Approximate outputs | Permitted error per algorithm criteria |

Do not widen tolerances just to make tests pass. If actual error exceeds the threshold, record actual and investigate.

### 7.3. Structural Comparison Instead of Full String Matching

For JSON/XML or objects, verify:

- Mandatory fields.
- Data types.
- Business values.
- Fields that must not appear.
- Schema compatibility rules.

Avoid full-string comparison if field order, whitespace, or metadata are outside the contract. Conversely, do not omit critical fields just to make assertions pass easily.

### 7.4. Asynchronous Outcomes

If the system uses eventual consistency, expected results may specify a state reached within a time window:

- Message processed within SLA.
- Read model updated within deadline.
- Notification accepted by provider within defined window.

Use contract-bounded polling with timeout, recording start/end timestamps and correlation IDs. Do not use arbitrary fixed sleeps or infinite waits.

### 7.5. Indeterminate Outcomes

Some tests may yield an inconclusive status:

- Dependencies not ready.
- Test environment does not meet preconditions.
- Oracle awaiting clarification.
- System still processing and within SLA.
- Evidence missing due to instrumentation or permissions.

In those cases, do not force pass/fail without sufficient basis. Use blocked/pending per team workflow and state conditions needed to proceed.

## 8. Pass, Fail, Blocked, and Not Run

Result statuses must accurately reflect what was verified.

| Status | When to Use | Example |
| --- | --- | --- |
| **Pass** | Actual result meets all expected results within test scope | Shipping fee at threshold equals 0 VND |
| **Fail** | Verified discrepancy between expected and actual | API charges 30,000 VND at free threshold |
| **Blocked** | Cannot execute/evaluate because preconditions or dependencies are unavailable | QA cannot connect to provider sandbox |
| **Not run** | Test has not been executed | Test is in plan but has not run yet |
| **Inconclusive** | Executed, yet evidence/oracle is insufficient to conclude per workflow | Trace lacks correlation ID, transaction state undetermined |

Status names may vary by tool. What matters is consistent definitions and never merging blocked/not run into pass.

### 8.1. Distinguishing Test Fail from Environment Blocked

Examples:

- API returns wrong shipping fee when dependencies and data are ready: likely fail.
- Cannot create test order because QA database is down: blocked.
- Test has not been included in pipeline yet: not run.
- Provider returns pending status while test ended before SLA: wait or mark inconclusive per workflow, do not auto-conclude fail.

If a failure originates from the environment, still record evidence to fix the environment; do not ignore or silently retry until passing.

## 9. Evidence Needs Context

Isolated evidence is rarely sufficient. Readers need to know the conditions under which it was generated.

### 9.1. Minimum Metadata

- Test case ID and test run ID.
- Build/commit/artifact version.
- Environment and relevant config.
- Date, time, and timezone.
- Test data or anonymized data identifiers.
- Executor or automation job.
- Expected result and oracle source.
- Actual result and observation point.
- Correlation ID/request ID/transaction ID if available.
- Related evidence files and conclusion status.

### 9.2. Example Evidence Record

| Field | Illustrative Value |
| --- | --- |
| Test ID | TC-SHIP-BOUNDARY-01 |
| Run ID | RUN-20261214-0042 |
| Build | checkout-service 2.8.1, commit 8f31a2c |
| Environment | QA-2 |
| Oracle | Shipping policy v4.2 |
| Input | LOCAL, STANDARD, total_after_discount=500000 |
| Expected | shipping_fee=0 VND |
| Actual | shipping_fee=30000 VND |
| Observation | Quote API response |
| Correlation ID | corr-7a21-example |
| Result | Fail |

Values in the table are illustrative only. Do not use real identifying data in training materials or broadly shared reports.

### 9.3. Timestamps and Event Ordering

For asynchronous bugs, record:

- Request start timestamp.
- Response timestamp.
- Event creation/receipt timestamp.
- Final state observation timestamp.
- Timezone or UTC standard.

If multiple services have skewed clocks, do not conclude ordering solely from unsynchronized timestamps. Use correlation/traces and sequence metadata when available.

## 10. Collecting Screenshots, Logs, Requests/Responses, and Data

### 10.1. Screenshots or Video

Helpful when bugs involve:

- Layout, content, or display states.
- Buttons, forms, validation messages.
- Focus, responsiveness, or interactions.
- Sequence of user operations.

Screenshots should show:

- Relevant page/screen and state.
- Data needed to understand the bug.
- Timestamp or test run ID if supported by the tool.
- No out-of-scope sensitive information.

A single screenshot may lack preceding steps, viewport conditions, or backend state. When needed, attach sequential steps and images.

### 10.2. Requests and Responses

Record:

- Method, path, and API version.
- Relevant headers with tokens/secrets removed.
- Sanitized payloads.
- Status code and response body.
- Correlation/request ID.
- Send/receive timestamps and timeouts.

Do not put Authorization headers, cookies, API keys, or passwords in bug reports.

### 10.3. Logs and Traces

Collect log segments sufficient to connect events:

- Timestamp and timezone.
- Service/instance/version.
- Correlation ID.
- Relevant error codes and stack traces.
- Retry count or dependency status.

Take only the needed scope. Huge unfiltered logs can drown out the signal and leak data.

### 10.4. Database and Event Evidence

When permitted, attach:

- Record ID and relevant fields.
- Before/after states.
- Event type, schema version, and message ID.
- Outbox/consumer status.
- Transaction reference.

Prefer read-only queries or filtered exports. Do not screenshot an entire table containing personal data just to prove one field is wrong.

## 11. Quality and Integrity of Evidence

Evidence is valuable when it is:

- **Relevant:** directly tied to the claim.
- **Authentic:** clear origin and timestamp.
- **Complete enough:** enough context to understand and verify.
- **Consistent:** does not contradict the recorded test run/build.
- **Reproducible:** includes data and steps to reproduce when needed.
- **Protected:** stored and shared according to policy.

### 11.1. Preserving Evidence

For audited systems or strict processes:

- Store original artifacts from the test runner when possible.
- Do not edit original screenshots/logs and present them as originals.
- If sensitive data must be masked, create a redacted copy and keep proper traceability.
- Record source, collection time, and creator person/job.
- Use checksums or storage system integrity mechanisms when needed.
- Control access permissions and retention periods.

Not every test case requires formal chain-of-custody. Preservation rigor must match risk, regulatory requirements, and organizational policy.

### 11.2. Evidence Must Not Be Fabricated Afterward to Justify Results

Do not stage screenshots, edit logs, or fabricate responses and record them as evidence from a real run. If illustration is needed, state clearly that it is simulated data. Execution evidence and training examples must be distinguished.

## 12. Protecting Sensitive Data in Evidence

Evidence may contain:

- Names, emails, phone numbers, or addresses.
- Financial and transaction data.
- Session cookies, access tokens, and API keys.
- Internal document contents.
- Data belonging to other tenants/customers.

Before sharing:

1. Collect only the minimum necessary data.
2. Mask or replace identifying details.
3. Strip secrets, tokens, cookies, and credentials.
4. Check screenshots/videos for sensitive info in backgrounds or other tabs.
5. Restrict access to raw evidence.
6. Follow retention and deletion policies.

Redaction must preserve details needed to understand the bug. For example, keep the format and trailing characters of an ID if sufficient for correlation, without exposing full identifying data.

## 13. Expected and Actual Differ: When Is It a Defect?

Not every difference is a defect. Check conditions, oracle, tolerance, and environment.

### 13.1. Triage Questions

- Does expected match the right requirement/version?
- Did test data actually meet preconditions?
- Was actual retrieved from the right build and environment?
- Does the observation point reflect final state or only an immediate response?
- Is there a specified tolerance or eventual consistency window?
- Did an external dependency/environment fail?
- Did the test script perform the wrong action or wrong assertion?
- Is the discrepancy reproducible?

### 13.2. Preliminary Classification

| Finding | Likelihood | What to Verify |
| --- | --- | --- |
| Actual violates active requirement | Product defect | Reproduction, impact, and evidence |
| Expected taken from old requirement | Outdated test basis | Confirm version and owner |
| Input fails precondition | Test data/setup issue | Check fixtures and data |
| Dependency unavailable | Environment/dependency issue | Health, logs, network, credentials |
| Assertion compares wrong field | Test automation defect | Review script and oracle |
| Actual within tolerance | Not a defect per criteria | Verify thresholds and measurements |
| State incomplete but within SLA | Pending/async behavior | Wait per contract and observe further |

### 13.3. Do Not Edit Expected Just to Make Tests Pass

When a test fails:

- Do not alter expected results without a requirement change decision.
- Do not delete evidence or drop assertions to make pipelines green.
- Do not label "flaky" before investigating the cause.
- Do not blame the environment without evidence.

If requirements change legitimately, update test basis/version, expected result, and traceability per process.

## 14. End-to-End Example: Reporting a Shipping Fee Discrepancy

### 14.1. Test Basis

Assumed policy: domestic orders with standard shipping are free when the post-discount total is 500,000 VND or more.

### 14.2. Test Design

| Field | Content |
| --- | --- |
| Test ID | TC-SHIP-BOUNDARY-01 |
| Objective | Test free-shipping threshold |
| Precondition | Domestic order, standard shipping, policy v4.2 |
| Input | Post-discount total 500,000 VND |
| Action | Call fee calculation API |
| Oracle | Shipping policy v4.2 |
| Expected | shipping fee = 0 VND |
| Observation | Quote response and order read-back if required by claim |

### 14.3. Actual Result

API returned HTTP 200 and response had shipping fee 30,000 VND. Build and environment were recorded; request has a correlation ID.

### 14.4. Evidence

- Redacted request.
- Response body.
- Test run ID and build.
- Environment ID.
- Policy version.
- Correlation ID and relevant logs.

### 14.5. Conclusion

If preconditions are right and the oracle is valid, the result is fail: actual fee differs from expected fee. A boundary condition error in implementation may be suspected, though cause is not concluded before investigation.

### 14.6. Concise Bug Report

**Title:** Domestic standard-shipping order is charged fee at exact free-shipping threshold.

**Environment:** QA-2, checkout-service 2.8.1.

**Steps to reproduce:**

1. Create a domestic standard-shipping order.
2. Apply discount so post-discount total equals 500,000 VND.
3. Invoke the shipping fee calculation feature.

**Expected:** Shipping fee equals 0 VND per policy v4.2.

**Actual:** API returns shipping fee 30,000 VND.

**Evidence:** Redacted request/response, test run ID, correlation ID, and policy version attached.

**Verification scope:** Discrepancy observed in quote response; additionally check persisted fee on the order and other shipping methods if within impact analysis scope.

## 15. Writing Clear Test Results

A test result record should include:

| Field | Information to Record |
| --- | --- |
| Test ID | Test case identifier |
| Requirement/Risk ID | Grounding basis or risk tested |
| Build/Environment | Version and environment |
| Preconditions | Initial state |
| Test data | Inputs and data identifiers |
| Steps | Actions performed |
| Expected | Expected result and oracle source |
| Actual | Observed actual result |
| Evidence | Files, logs, traces, responses, or screenshots |
| Status | Pass/Fail/Blocked/Not run/Inconclusive |
| Notes | Limitations, hypotheses, and next steps |

### 15.1. Separating Actual from Root Cause

In reports:

- Actual: "Response returned 30,000 VND at post-discount total 500,000 VND."
- Hypothesis: "The condition may use greater-than instead of greater-than-or-equal."
- Root cause: recorded only after code/trace/investigation confirms it.

Separating these three layers keeps developers from being steered toward an unproven cause.

### 15.2. Linking Evidence to Test Runs

Use consistent file naming and links:

- RUN-0042-TC-SHIP-BOUNDARY-01-request.json
- RUN-0042-TC-SHIP-BOUNDARY-01-response.json
- RUN-0042-TC-SHIP-BOUNDARY-01-screen.png
- RUN-0042-TC-SHIP-BOUNDARY-01-trace.txt

Filenames are examples only. Do not include secrets or sensitive data in filenames.

## 16. Common Mistakes When Recording Expected, Actual, and Evidence

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Expected says "works properly" | No pass/fail criterion | Write specific values/behaviors per oracle |
| Expected taken from current actual | Same defect may get accepted | Use independent versioned source |
| Actual says only "does not run" | Unknown actions and system reaction | Record steps, inputs, response, and state |
| Attaching only a screenshot | Missing build, data, API, and backend state | Add metadata and evidence per claim |
| Logs lack correlation IDs | Hard to stitch events across services | Record appropriate request/run IDs |
| Exact timestamp comparison without tolerance | False failures due to precision/clock | Use contract-based tolerance |
| Concluding defect from immediate response | Ignores eventual consistency | Observe final state within SLA |
| Mock invoked so reporting provider succeeded | Over-interprets scope | Distinguish mock interaction from provider evidence |
| Putting tokens/PII in bug reports | Security and privacy risk | Redact and restrict access |
| Writing hypotheses as root cause | Misleads investigation | Separate observation, hypothesis, and confirmed cause |
| Editing expected to make tests pass | Loss of test basis control | Update only when requirements change legitimately |

## 17. Practice Exercises and Reference Answers

### Exercise 1 — Finding a Grounded Expected Result

A test case writes expected: "Page displays fast". Requirements contain no latency threshold.

**Question:** Can you set a 2-second threshold yourself to write the assertion?

**Suggested answer:** Do not assert that as a requirement on your own. Ask the owner/architect or check performance standards to define workload, percentile, environment, and threshold. Until an oracle exists, log it as a requirement needing clarification.

### Exercise 2 — Distinguishing Observation and Hypothesis

API returns HTTP 500. Tester writes "database is broken".

**Question:** What is a better way to record the actual result?

**Suggested answer:** Record HTTP 500, error code/body, request ID, timestamp, build, environment, and relevant logs/traces. "Database is broken" is only a hypothesis until confirmed by evidence.

### Exercise 3 — Choosing Evidence

Claim: order was saved after the API returned HTTP 201.

**Question:** Is a screenshot of the response enough?

**Suggested answer:** Not yet. Perform read-back via API/repository or an appropriate persistence observation point, with order ID and status. A screenshot can support UI claims but does not prove DB commit.

### Exercise 4 — Asynchronous Events

API returns success and the outbox contains an event, yet the consumer has not processed it.

**Question:** Can you report that the email was sent?

**Suggested answer:** No. Evidence only proves the event was written to the outbox. Observe broker, consumer, provider acceptance, or inbox depending on the claim.

### Exercise 5 — Measurement Error

Expected maximum latency is 800 ms; actual measured 810 ms. The test ran once on a shared machine.

**Question:** Is there enough basis to report a performance defect?

**Suggested answer:** Not yet. Check workload, percentile, environment, configuration, warm-up, sample count, and noise. Do not relax thresholds; measure using an approved methodology.

### Exercise 6 — Blocked or Failed Test

A payment test cannot run because the provider sandbox went down before sending the request.

**Question:** Which status should be recorded?

**Suggested answer:** Blocked if dependency unavailability prevented the test from executing. Record evidence of health/timeout and timestamp. Do not report a product fail if product behavior was never observed.

### Exercise 7 — Sensitive Evidence

A bug screenshot contains a customer email and an access token.

**Question:** How should it be handled before sharing?

**Suggested answer:** Do not share the raw image broadly. Create a redacted version removing the token and PII, keep only necessary details, and restrict access to raw evidence per policy.

### Exercise 8 — Separating Actual and Root Cause

Actual: shipping fee at the 500,000 VND threshold is 30,000. The tester suspects the code uses greater-than.

**Question:** How should this be written without over-claiming?

**Suggested answer:** Record actual as fee 30,000 VND; record hypothesis that there may be a boundary condition discrepancy; confirm root cause only after inspecting implementation or appropriate traces.

## 18. Pre-Conclusion Checklist

### Expected Result

- [ ] Expected is based on active requirements/contracts/policies.
- [ ] Oracle has a clear ID/version/owner or source.
- [ ] Preconditions, data, units, and boundaries are defined.
- [ ] Tolerances and SLAs are stated if applicable.

### Actual Result

- [ ] Actual is recorded from an appropriate observation point.
- [ ] Necessary responses/states/side effects are included.
- [ ] Observation, hypothesis, and root cause are distinguished.
- [ ] Execution context is recorded sufficiently to reproduce.

### Evidence

- [ ] Evidence is linked to test ID and run ID.
- [ ] Build, environment, timestamp, and correlation ID are recorded.
- [ ] Evidence suffices to check the claim, not merely illustrate.
- [ ] Sensitive data and secrets are removed/masked per policy.
- [ ] Provenance and integrity are preserved commensurate with risk.

### Conclusion

- [ ] Pass/fail/blocked/not run/inconclusive used per definitions.
- [ ] Discrepancies compared against oracle and tolerance.
- [ ] No inference beyond the observation point.
- [ ] Limitations and next investigation steps stated clearly.

---

## Key Takeaways

Expected results must derive from an authoritative oracle; actual results must be facts observed under specific execution conditions; evidence must carry enough context for others to verify and reproduce. Link test basis, expected, actual, and observation points; compare per contract, tolerance, and SLA; distinguish pass, fail, blocked, and not run. Collect requests/responses, state, events, screenshots, logs, and traces per claim while protecting secrets and sensitive data. When discrepancies occur, separate observations from hypotheses and root causes; never edit expected results merely to make tests pass. **A trustworthy test conclusion states not only right or wrong, but also the basis, what was observed, and the evidence supporting that conclusion.**
