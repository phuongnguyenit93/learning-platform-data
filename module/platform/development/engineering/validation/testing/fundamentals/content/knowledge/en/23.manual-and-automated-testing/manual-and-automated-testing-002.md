# Distinguishing Automated Action Execution from Automated Conclusion Making

## 1. A Script Finishing Without Error Does Not Mean the System Is Correct

A team tests a meeting room booking flow automatically. Browser automation opens the page, logs in, selects ROOM-A, enters the time, clicks the Confirm button, and waits for the page to finish loading. The script exits with code 0. The pipeline shows green.

However, the test never checks whether the booking was actually created. The Confirm button might have sent a failing request; the UI might still display the next page. The script only automated performing actions and waiting for a technical condition—it did not automate reaching a conclusion about business behavior.

Another test sends an API request, receives HTTP 201, and marks it Pass. However, the contract also requires the response to include a booking ID, Confirmed status, and for the record to be persisted. If only the status code is checked, the test can still Pass when data or state is wrong.

To interpret test results properly, four activities must be distinguished:

1. **Execution:** automatically or manually triggering the behavior under test.
2. **Observation:** collecting responses, states, events, logs, metrics, or UI output.
3. **Evaluation:** comparing observations against expected results and an oracle.
4. **Decision:** determining Pass, Fail, Blocked, Inconclusive, or needing further investigation.

Automating actions does not equate to automating observation; automating observation does not automatically produce a valid evaluation. For a machine to make a reliable conclusion, the team must provide clear oracles, assertions, thresholds, and classification rules.

Within the **Manual and Automated** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you distinguish automation layers, identify tests that merely perform actions without verifying behavior, and design workflows combining machines and humans to make evidence-based quality decisions.

After this lesson, you can:

1. Distinguish automated action execution, observation collection, evaluation, and decision making.
2. Explain why a script completing successfully or a green pipeline is not enough to prove the product is correct.
3. Identify the oracle, expected result, and assertions needed for an automated conclusion.
4. Classify Pass, Fail, Blocked, Inconclusive, and Infrastructure Error outcomes.
5. Design automated tests with appropriately scoped observation points and assertions.
6. Identify false passes, weak assertions, flaky tests, and wrong wait conditions.
7. Choose work suitable for automation, manual testing, or hybrid workflows.
8. Organize human review and triage of automated results.
9. Assess coverage and remaining risk rather than just looking at green test counts.
10. Write reports stating what was executed, observed, evaluated, and not yet verified.

**Running scenario (learning assumption):** a room booking system has a web UI, Booking API, database, message queue, Calendar Provider, and Notification Worker. Rules, IDs, and thresholds in this lesson are teaching examples; real projects must use approved requirements, contracts, and criteria.

## 2. Four Layers of a Testing Activity

### 2.1. Execution — Performing Actions

Execution is triggering behavior:

- Clicking a button on the UI.
- Sending an API request.
- Running SQL or querying test data.
- Sending a message to a queue.
- Starting a service or worker.
- Creating fixture data.
- Controlling a simulated clock.
- Running a workload or fault simulation in an authorized environment.

An automation framework can execute these steps quickly and repeatably. However, a successful click only proves the click action was sent to the browser; it does not prove the system processed it correctly.

### 2.2. Observation — Observing Results

Observation is data collected after or during execution:

- DOM or UI content.
- HTTP status and response body.
- Database records.
- Message queue state.
- Trace spans.
- Logs and audit events.
- Metrics such as latency or error rate.
- Created or downloaded files.
- External state such as a Calendar event.

Machines can collect observations automatically. However, observed data can be incomplete, from the wrong source, captured too early, or unrelated to the claim.

### 2.3. Evaluation — Evaluating Observations

Evaluation compares observations against expected results and oracles:

- Does the status code match the API contract?
- Does the booking state satisfy the business rule?
- Are there no duplicate records?
- Is p95 within the approved threshold?
- Is a Viewer denied access to another tenant?
- Was the event processed within the committed deadline?

Evaluation can be automated using assertions, schema validators, invariant checkers, thresholds, or rule engines. However, evaluation rules must be defined beforehand and come from an authoritative source.

### 2.4. Decision — Concluding

Decision classifies the result and determines the next action:

- Pass: evidence meets criteria within the test scope.
- Fail: evidence shows a criterion was violated.
- Blocked: cannot execute due to missing preconditions or dependencies.
- Inconclusive: observations are insufficient to conclude.
- Infrastructure Error: tooling or environment failure invalidating the run.

A pipeline can assign status automatically, but ambiguous cases, severe defects, flaky tests, or disputed oracles usually require human triage.

### 2.5. Overall Model

~~~mermaid
flowchart LR
    A["Test basis / risk"] --> B["Execution"]
    B --> C["Observation"]
    C --> D["Evaluation: oracle + assertion"]
    D --> E{"Decision"}
    E -->|"Pass / Fail"| F["Result with evidence"]
    E -->|"Blocked / Inconclusive"| G["Triage / collect more"]
    G --> B
    F --> H["Reporting and release decision"]
~~~

A reliable automated testing system needs all four layers. Without evaluation, it is only a robot clicking and recording. Without observation, assertions have no data source. Without a decision policy, results are hard to use consistently.

## 3. Distinguishing Automation Levels

### 3.1. Action Automation

The machine performs steps on behalf of a human:

- Browser click, type, select.
- API client sending requests.
- Data generation scripts.
- Tools starting containers.
- Load generators producing traffic.
- Test runners invoking functions.

Example:

~~~typescript
await page.getByLabel("Room").selectOption("ROOM-A");
await page.getByLabel("Start time").fill("09:00");
await page.getByLabel("End time").fill("10:00");
await page.getByRole("button", { name: "Confirm" }).click();
~~~

This code shows that browser automation performed the actions. It does not prove the booking was confirmed.

### 3.2. Observation Automation

The machine collects state after actions:

~~~typescript
const statusText = await page.getByTestId("booking-status").textContent();
const response = await api.getBooking(bookingId);
const saved = await repository.findById(bookingId);
~~~

Observation must use the right source at the right time. For example, the UI might show stale cache; an API response might report the request was accepted without confirming persistence.

### 3.3. Evaluation Automation

The machine compares observations against an oracle:

~~~typescript
expect(statusText).toContain("Confirmed");
expect(response.status).toBe(200);
expect(saved.status).toBe("Confirmed");
~~~

Assertions must reflect the test basis. Checking only UI text when the claim requires committed data is insufficient evaluation.

### 3.4. Decision Automation

The system can aggregate multiple assertions and rules:

- If all required assertions Pass, the test case Passes.
- If a critical assertion Fails, the test case Fails.
- If preconditions are not met, Blocked.
- Observation timeout while a dependency is unresponsive must be classified according to contract.
- A run without valid results is Inconclusive or Infrastructure Error.

A decision policy must avoid turning every tooling error into a product defect or turning every timeout into a Pass after retries.

### 3.5. Comparison Table

| Layer | Question | Example output | What cannot yet be concluded |
| --- | --- | --- | --- |
| Execution | What actions were taken? | Click, request, command, workload | Correct behavior |
| Observation | What was seen? | Response, DOM, DB state, trace | Observation meets expected |
| Evaluation | Does actual satisfy the oracle? | Assertion Pass/Fail | Out-of-scope risks |
| Decision | How is the run classified? | Pass, Fail, Blocked, Inconclusive | Release is certainly safe |

One test might automate all four layers. Another might automate only execution and observation, leaving evaluation to a reviewer. The label "automated test" does not reveal the actual level of automation.

## 4. Example: Green Pipeline With Unverified Behavior

### 4.1. Script That Only Executes Actions

~~~typescript
test("create booking", async ({ page }) => {
  await page.goto("/bookings/new");
  await page.getByLabel("Room").selectOption("ROOM-A");
  await page.getByLabel("Start").fill("09:00");
  await page.getByLabel("End").fill("10:00");
  await page.getByRole("button", { name: "Confirm" }).click();
});
~~~

The test runner may report Pass if no exceptions are thrown by automation commands. Yet the script has not checked:

- Whether the response succeeded.
- Whether a booking ID was generated.
- Whether the status is Confirmed.
- Whether the record exists.
- Whether an event was emitted.
- Whether duplicates or wrong side effects occurred.

### 4.2. Adding Observation

~~~typescript
const confirmation = page.getByTestId("booking-confirmation");
await expect(confirmation).toBeVisible();

const bookingId = await page.getByTestId("booking-id").textContent();
~~~

Now the test observes the UI and retrieves the booking ID. However, if the test only checks that confirmation is visible, it still does not prove the full claim regarding persistence or integration.

### 4.3. Adding Properly Scoped Evaluation

~~~typescript
await expect(confirmation).toHaveText("Booking confirmed");

const saved = await repository.findById(bookingId!);
expect(saved).toMatchObject({
  roomId: "ROOM-A",
  status: "Confirmed"
});
~~~

If the test objective includes the booking being saved, the persistence assertion adds evidence. If the test only checks UI behavior, querying the database may be an unnecessary detail.

### 4.4. Stating Limitations Explicitly

Even when the assertions above Pass, the test does not by itself prove:

- The Calendar Provider received the event.
- A notification was sent.
- The flow works in every browser.
- There are no race conditions under high load.
- Backup/restore preserves the data.

The conclusion should only state that the booking was created and saved according to the observation points in the run.

## 5. Oracles Determine What Machines Can Conclude

### 5.1. An Oracle Is the Basis for Evaluation

An oracle determines whether actual is right or wrong. Oracle sources can include:

- Requirements and acceptance criteria.
- API/event contracts.
- Business rules.
- State transition models.
- Invariants.
- Approved examples.
- Independent formulas.
- Approved thresholds.
- Authoritative reference implementations.

Without a clear oracle, a machine can collect data but cannot know whether that data is correct.

### 5.2. Expected Must Be Independent of Actual

A common mistake is deriving expected from actual:

~~~typescript
const actual = await calculateFee(order);
const expected = await calculateFee(order);
expect(actual).toBe(expected);
~~~

Both sides use the same implementation, so if it is wrong, both match and the test still Passes.

Expected must be determined independently, for instance from an approved formula or test data with known ground-truth results.

### 5.3. An Oracle Can Be a Rule, Not Just a Fixed Value

Example invariant:

> No two Confirmed bookings overlap in the same room.

Automation can read the set of bookings and check every pair against the approved overlap rule. This is property-based evaluation rather than checking a single fixed output.

### 5.4. Ambiguous Oracles Require Human Clarification

If a requirement says "must cancel promptly" without a time limit, automation cannot arbitrarily pick 120 minutes as expected. An authorized owner must confirm the rule. While unclear, the appropriate outcome may be Inconclusive or Blocked per workflow.

### 5.5. Do Not Use AI or Heuristics as a Default Oracle

A model or heuristic can assist with log classification, anomaly suggestions, or result summaries. However, if it decides Pass/Fail, you must define:

- Evaluation criteria.
- Accuracy and limitations.
- How uncertain results are handled.
- Review mechanisms.
- Model/rule versions.
- Re-auditable evidence.

Do not let an automatically generated judgment replace approved expected results in critical testing.

## 6. Designing Assertions for Each Observation Type

### 6.1. UI Observation

Can check:

- Visible components.
- Content and state.
- Enabled/disabled controls.
- Navigation.
- Accessibility attributes.
- Data displayed per role.

Example:

~~~typescript
await expect(page.getByTestId("booking-status"))
  .toHaveText("Confirmed");
~~~

Only check UI when UI is within the claim scope. Text saying "Confirmed" does not by itself prove a database commit.

### 6.2. API Observation

Check:

- HTTP status.
- Schema/version.
- Error codes.
- Required fields.
- Resource IDs.
- Authorization behavior.
- Response headers if part of the contract.

~~~typescript
expect(response.status).toBe(409);
expect(response.body.code).toBe("ROOM_TIME_CONFLICT");
~~~

Do not extrapolate a standalone status code into persistence or side effects.

### 6.3. Database Observation

If the claim includes persistence, check:

- Record exists.
- Fields and state are accurate.
- Relationships and foreign keys are valid.
- No duplicates were created.
- Transactions and invariants hold.

~~~typescript
const rows = await repository.findConfirmedByRoom("ROOM-A");
expect(rows).toHaveLength(1);
~~~

Observation points must fit the test level. Unit tests can use a Fake repository; integration tests must verify the actual data store in a test environment.

### 6.4. Event and Message Observation

Check:

- Event type and version.
- Aggregate/entity ID.
- Correlation ID.
- Schema-compliant payload.
- Delivery/ack semantics.
- Retry and duplicate handling.

Do not conclude the consumer processed an event merely because the producer published successfully.

### 6.5. Metric Observation

For performance or reliability:

- Define metrics and units.
- Define measurement windows.
- Define workloads.
- Define percentiles or aggregations.
- Define thresholds.
- Handle warm-up, retries, and errors.
- Record environment and sample count.

An average alone is insufficient to conclude that p95 meets requirements.

## 7. Automated Result Classification

### 7.1. Pass

Pass means all required assertions in the test case were evaluated and matched expected within the defined scope.

Pass does not mean the product has no defects. It only supports the claim that was tested.

### 7.2. Fail

Fail means valid observations show one or more criteria were not met.

Examples:

- Expected 409 but actual 201.
- Expected no record created, yet the database has a new record.
- Expected one notification, yet two were sent.
- p95 exceeded threshold under the defined measurement method.

Keep evidence, inputs, build, and oracle for investigation.

### 7.3. Blocked

Blocked occurs when a test cannot start or proceed due to missing prerequisites:

- Environment unavailable.
- Account not provisioned.
- Test data not prepared.
- Required dependency not ready.
- Preconditions cannot be established.

Blocked is neither a product Pass nor a product Fail.

### 7.4. Inconclusive

Inconclusive occurs when execution or data collection took place, but there is insufficient basis to conclude:

- Incomplete observations.
- Ambiguous oracle.
- Async operation did not reach an evaluable state within the allowed limit.
- Conflicting data sources.
- Invalid measurement results.

Do not force Inconclusive into Pass just to turn the pipeline green.

### 7.5. Infrastructure Error

Infrastructure Error occurs when testing tools or the environment fail:

- Browser driver crash.
- Runner disconnected.
- Agent out of resources.
- Corrupted test report.
- Misconfigured secrets/config.

Distinguish infrastructure errors from product defects, while not ignoring recurring infrastructure failures that erode suite trustworthiness.

### 7.6. Decision Table

| Situation | Appropriate classification | Action |
| --- | --- | --- |
| Valid assertions meeting expected | Pass | Store result/evidence |
| Valid assertions violating expected | Fail | Triage defect |
| Missing preconditions to run | Blocked | Restore conditions |
| Data available but unclear oracle | Inconclusive | Clarify test basis |
| Runner crash before evaluation | Infrastructure Error | Investigate test infrastructure |
| Timeout exceeding SLA per contract | Fail or classify per policy | Preserve trace and verify |

## 8. Automating Actions While Leaving Evaluation to Humans

### 8.1. When Is This Appropriate?

Some activities can automate execution and data collection, while final evaluation requires an expert:

- Usability testing.
- Exploratory testing.
- Content and language evaluation.
- Accessibility evaluation involving user experience.
- Anomaly analysis without established thresholds.
- Defect triage with multiple hypotheses.
- Reviewing ambiguous requirements.
- Visual checks with context-dependent tolerances.

For example, automation records action videos and collects console/network logs. Testers review them to judge whether users understand error messages. Machines assist with evidence; human reviewers apply a rubric.

### 8.2. Use a Rubric Instead of Gut Feeling

When human evaluation is needed, define criteria:

- Was the task completed?
- Did the participant need assistance?
- What errors occurred?
- From where is completion time measured?
- How is severity classified?
- How many participants and in what context?
- How is feedback recording standardized?

A rubric helps multiple reviewers evaluate more consistently. It does not turn every subjective assessment into an absolute measurement.

### 8.3. Human-in-the-Loop

A workflow might be:

1. Automation executes actions.
2. Automation collects screenshots, traces, logs, and metrics.
3. Rule-based checks evaluate parts with clear oracles.
4. System flags cases needing review.
5. Reviewer inspects evidence and makes a conclusion.
6. Decision is stored with reviewer, timestamp, and rationale.

### 8.4. Distinguish Reviewer from Expected-Result Editor

Reviewers must not change expected results just to match actuals. If a requirement is found to be wrong or missing, go through the change/clarification process and version the test basis.

## 9. Choosing What to Automate

### 9.1. Suitable for High Automation

- Regression with clear inputs/outputs.
- API contract validation.
- Deterministic business rules.
- State transitions with an oracle.
- Data integrity and invariants.
- Authorization matrices.
- Repeated smoke checks.
- Load generation and metric collection.
- Migration checks with expected schemas/data.

### 9.2. Suitable for Assisted Automation

- Exploratory testing.
- Visual comparisons with tolerances.
- Usability observation.
- Accessibility reviews.
- Log and anomaly triage.
- Scenarios without fully quantitative oracles.
- Tests depending on unstable data or providers.

Automation can prepare data, run actions, record evidence, and highlight areas needing attention. Testers remain responsible for evaluation where judgment is required.

### 9.3. Requiring Human Decision or Approval

- Release risk acceptance.
- Accepting deviations from requirements.
- Interpreting conflicting requirements.
- Assessing user impact.
- Confirming root cause when evidence is insufficient.
- Deciding handling of security/privacy incidents.
- Approving oracle changes.

### 9.4. Selection Table

| Task characteristic | Recommended approach | Reason |
| --- | --- | --- |
| Repetitive, deterministic, clear oracle | Automated execution + evaluation | Stable, reusable results |
| Repetitive actions but subjective evaluation | Automated execution/observation + human review | Machines reduce effort; humans apply judgment |
| New behavior, unclear requirements | Exploratory/manual + tooling | Needs learning and test idea generation |
| Large data sets, invariant checks | Automation + rules/oracles | Machines verify large volumes |
| Release risk decisions | Automated aggregation + owner approval | Requires weighing risk and accountability |

## 10. Signs of False Pass in Automation

### 10.1. Missing Assertions

The test only calls a function or clicks UI elements. Without assertions, frameworks may consider the test successful when no exceptions occur.

Remedy: each test needs a claim and matching assertions, or must be classified as a helper/evidence-collection script rather than claiming to verify behavior.

### 10.2. Overly Weak Assertions

Example:

~~~typescript
expect(response).toBeTruthy();
expect(items.length).toBeGreaterThan(0);
~~~

These assertions can Pass when the response is wrong or the list contains unrelated records. Verify key fields, IDs, states, and business conditions.

### 10.3. Checking the Wrong Observation Point

The UI displays success while the DB did not commit; the producer log records publishing while the consumer has not processed; the API returns 202 while the job remains Pending. Pick the observation point based on the claim, not the most convenient spot.

### 10.4. Waiting on Technical Conditions Instead of Business Conditions

Waiting for a URL change or spinner disappearance does not prove a booking is Confirmed. Wait for the actual business state or contract event.

### 10.5. Deriving Expected from Actual

Do not generate expected by calling the very function under test or reading the same value from the same source without an independent oracle.

### 10.6. Ignoring Asynchronous Assertions

Unawaited promise assertions or polling without verifying the final result can cause tests to Pass before verification completes.

### 10.7. Retrying Until Pass

Retries can mask flaky behavior or real bugs. Record all attempts and apply a clear classification policy.

## 11. Reliability of Automated Results

### 11.1. Deterministic Tests

Deterministic tests produce consistent results given identical inputs and conditions. To achieve this:

- Isolate test data.
- Control clocks/random seeds.
- Avoid test order dependencies.
- Mock/stub at the right boundaries.
- Manage external dependencies.
- Use justified timeouts.
- Clean up properly.

### 11.2. Flaky Tests

Flaky tests can Pass or Fail under unchanged conditions due to timing, concurrency, shared data, environment, or dependencies.

Do not ignore flaky tests with infinite retries. Track flaky rates, causes, timestamps, builds, and impact on release signals.

### 11.3. Test Doubles Can Create a False Sense of Correctness

Stubs or Mocks can make tests verify internal logic while skipping real integration. Fakes can diverge from real database or provider behavior. Explicitly document replaced boundaries and add integration tests where contracts need verification.

### 11.4. Test Infrastructure Also Needs Verification

The automation framework needs checks on:

- Runner versions.
- Browser/driver compatibility.
- Secrets/configs.
- Test data provisioning.
- Report completeness.
- Artifact retention.
- Clock synchronization.
- Network and dependency health.

An unreliable test system can make wrong decisions even when assertions are written properly.

## 12. Handling Asynchrony and Eventual Consistency

### 12.1. Do Not Equate Response With Final State

An API may return 202 Accepted while a worker has not finished processing. Tests must understand the contract:

- Was the request received?
- Was the job enqueued?
- Did the worker process it?
- Did the provider confirm?
- Was the final state updated?

Each milestone is a distinct claim.

### 12.2. Bounded Waiting on Business Conditions

~~~typescript
await waitUntil(
  async () => {
    const booking = await repository.findById(bookingId);
    return booking?.syncStatus === "Synced";
  },
  { timeoutMs: 5000, intervalMs: 100 }
);

const finalBooking = await repository.findById(bookingId);
expect(finalBooking?.syncStatus).toBe("Synced");
~~~

This pseudocode needs a timeout aligned with the SLA/contract. If it times out, do not automatically mark Pass just because the initial API returned success.

### 12.3. Classifying Timeouts

- Timeout before request is sent: possibly Infrastructure Error.
- Timeout because API exceeded SLA: possibly Fail.
- Worker did not process within contract deadline: Fail.
- Unknown whether event was received due to lost trace: Inconclusive.
- Dependency sandbox unavailable: Blocked or Infrastructure Error depending on cause.

### 12.4. End-to-End Observation

For the room booking and Calendar flow:

1. Record request ID.
2. Verify API response.
3. Verify booking state.
4. Verify event published.
5. Verify worker received event.
6. Verify provider record.
7. Cross-check external reference and timestamp.

If the test only checks step 2, do not conclude step 6 succeeded.

## 13. Automated Pipelines and Quality Gates

### 13.1. Pipelines Have Multiple Result Layers

A pipeline may run:

- Build and static checks.
- Unit tests.
- API/component tests.
- Integration tests.
- UI smoke tests.
- Security checks.
- Performance checks.
- Report aggregation.

Each layer has its own scope and oracle. Quality gates must specify which criteria are mandatory, which are advisory warnings, and who is authorized to approve exceptions.

### 13.2. Distinguishing Job Success from Product Quality

Job success may merely mean a command exited with code 0. Verify:

- Did the test runner actually execute tests?
- Were any tests skipped?
- Was the report generated completely?
- Were assertion failures swallowed?
- Do results match the target build?
- Did the quality gate read the right report?

### 13.3. Do Not Treat Missing Reports as Pass

If the test runner fails to output a report, the pipeline must not infer there were no failures. A missing report is a state needing handling—typically Infrastructure Error or Inconclusive per policy.

### 13.4. Transparent Quality Gates

Example policy:

| Condition | Gate outcome |
| --- | --- |
| Critical test Fails | Fail |
| Critical suite did not run | Blocked |
| Report missing/corrupted | Infrastructure Error |
| Flaky tests exceed policy threshold | Needs review or Fail per policy |
| All required tests Pass and report is valid | Pass within gate scope |
| Oracle not yet approved | Inconclusive / Blocked |

Gates do not replace release decisions by accountable owners. They supply evidence to inform decisions.

## 14. Measuring Automation Effectiveness Without Confusing Quantity With Quality

### 14.1. Useful Metrics

- Percentage of tests automated within suitable scope.
- Feedback time.
- Flaky test rate.
- Rate of false passes/false fails detected.
- Percentage of assertions linked to requirements/risks.
- Percentage of tests with complete evidence.
- Suite maintenance cost.
- Triage time.
- Escaped defects or defects found at each stage.

### 14.2. Misleading Metrics

- Script count.
- Automated click count.
- Standalone line coverage percentage.
- Number of green tests without knowing their assertions.
- Automation execution hours.
- Number of defects opened without assessing finding quality.

One thousand scripts that only click and take screenshots can provide less evidence than a small suite with clear oracles and strong assertions.

### 14.3. Evaluating by Information Value and Risk

Prioritize automation when it:

- Repeats frequently.
- Has a clear oracle.
- Can isolate data.
- Reduces feedback time.
- Catches critical bugs early.
- Produces traceable evidence.

Do not automate just to hit a target ratio if maintenance costs outweigh benefits or behavior is not yet clear enough to evaluate.

## 15. Process for Designing an Automated Test With Reliable Conclusions

### 15.1. Steps

1. **Define the claim:** what behavior or property needs verification?
2. **Identify the test basis:** which requirement, contract, rule, or risk supports the claim?
3. **Choose execution:** UI, API, component, database, or workload tool.
4. **Choose observation:** where is direct evidence available?
5. **Define the oracle:** what expected result, invariant, or threshold is approved?
6. **Write assertions:** check important positive and negative outcomes.
7. **Define decision policy:** Pass, Fail, Blocked, Inconclusive, Infrastructure Error.
8. **Isolate and reproduce:** data, environment, seed, clock, and dependencies.
9. **Store evidence:** run ID, build, inputs, actuals, and reports.
10. **Review:** check whether the test could Pass when behavior is wrong.
11. **Monitor:** flakiness, false results, maintenance, and coverage.
12. **Triage:** humans review ambiguous or high-risk cases.

### 15.2. Design Example for Booking Overlap

**Claim:** a request creating an overlapping booking in the same room is rejected and produces no successful side effects.

- Test basis: business rule BR-BOOK-01 and API contract API-BOOK-v2.
- Execution: API client sends request.
- Observation: response, database records, notification event.
- Oracle: overlap rule and expected error code.
- Assertions: status 409, code ROOM_TIME_CONFLICT, unchanged record count, no new Confirmed event.
- Decision: Pass when all required assertions pass; Fail if any criterion is violated; Inconclusive if database/event cannot be observed within valid limits.
- Evidence: request ID, booking IDs, event ID, build, and timestamp.

### 15.3. Properly Scoped Result Report Example

> Test AUTO-BOOK-OVERLAP-01 Passed on build RC-8 in staging. The overlapping request received error code ROOM_TIME_CONFLICT; the number of Confirmed bookings for ROOM-A remained unchanged; no new BookingConfirmed event was observed in the test queue. The test did not verify the Calendar Provider outside the sandbox and does not support conclusions about concurrency under high load.

## 16. Coordinating Manual Testing, Automation, and Human Review

### 16.1. Hybrid Testing

A hybrid workflow can divide work:

- Humans understand requirements and identify risks.
- Automation prepares data and executes repetitive actions.
- Tools collect observations.
- Assertions evaluate parts with clear oracles.
- Humans review findings, anomalies, and exceptions.
- Owners decide risk acceptance or release.

Division of responsibilities must be clear so no one mistakenly assumes scripts have automatically approved the result.

### 16.2. Automation-Assisted Exploratory Testing

Automation can:

- Reset environments.
- Create data sets.
- Capture screenshots/video.
- Record network traces.
- Collect logs and metrics.
- Replay a discovered action.
- Generate evidence reports.

Testers still ask questions, pivot exploration, assess usability, and identify new test ideas.

### 16.3. Risk-Based Review

Not every result needs the same level of review:

- Critical security/data-loss failure: review and escalation per process.
- Deterministic assertion failure: triage defect/test issue.
- Flaky failure: investigate stability, preserve history.
- Minor visual difference: review against rubric/tolerance.
- Unclear oracle: ask owner; do not silently edit expected.
- Infrastructure failure: verify runner/environment.

### 16.4. Accountability Must Not Hide Behind Automation

Define clearly:

- Who owns the test basis/oracle?
- Who maintains automation?
- Who triages results?
- Who handles defects?
- Who accepts residual risk?
- Who approves release?

Automation supports decisions; decision accountability must still rest with authorized roles.

## 17. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Script completes means Pass | No behavioral assertions | Verify outcomes against an oracle |
| Only checking status code | Misses state and side effects | Add assertions matching the claim |
| Pipeline green because no report exists | Missing results treated as no errors | Fail closed or classify infrastructure |
| Waiting for spinner disappearance | Does not prove business completion | Wait for state/outcome per contract |
| Expected derived from actual | Both sides wrong yet still Passes | Independent oracle |
| Retrying until green | Masks flakiness and failures | Keep all attempts, triage |
| Mocking every dependency | Does not test real integration | Select boundaries and add integration tests |
| Auto-deciding every finding | Overlooks ambiguity and risk | Human-in-the-loop |
| Lumping Blocked into Pass | Misreports quality | Classify statuses separately |
| High coverage equals high quality | Creates false sense of safety | Review assertions and mutation |
| Test runs properly but evidence not saved | Cannot investigate or audit | Attach run/build/input/evidence |
| Metrics without thresholds | Machine has no evaluation criteria | Approve oracle and measurement rules |

## 18. Practice Exercise: Evaluating a Room Booking Pipeline

### 18.1. Scenario

A pipeline runs a browser script:

1. Open the booking page.
2. Log in with the Employee test account.
3. Select ROOM-A.
4. Enter time 09:00–10:00.
5. Click Confirm.
6. Wait for the spinner to disappear.
7. Exit with code 0.

The report only logs one test passed. There are no response assertions, no booking ID, and no checks on database, events, or notifications. The team wants to use this result as a quality gate for release.

**Tasks:**

1. Identify which layers among execution/observation/evaluation/decision the pipeline currently automates.
2. State which claims can and cannot be supported.
3. Propose oracles from the API contract and business rules.
4. Add suitable observations for UI, API, and database.
5. Write assertions for response and booking status.
6. Determine when event/notification checks are needed.
7. Propose a decision policy for Pass, Fail, Blocked, and Infrastructure Error.
8. List required evidence to preserve.
9. Identify what requires human review before release.
10. Write a bounded conclusion after the test Passes.

### 18.2. Suggested Analysis Table

| Layer | Current | Necessary additions |
| --- | --- | --- |
| Execution | Browser actions | Record build, account, inputs, and run ID |
| Observation | Spinner disappears | Response, booking ID, state per claim |
| Evaluation | Unclear | Oracles and assertions |
| Decision | Exit code 0 called Pass | Result classification policy and report completeness |

### 18.3. Self-Assessment Criteria

A strong response:

- Does not equate performing actions with verification.
- Identifies specific claims.
- Has independent sources for expected results.
- Chooses appropriate observation points.
- Has assertions sensitive enough to critical defects.
- Includes a policy for inconclusive states.
- Defines scope and owner for human review.
- Keeps conclusions within the bounds of evidence.

## 19. Record Templates Used in Projects

### 19.1. Automation Scope Record

~~~text
Test ID:
Claim / behavior:
Test basis / requirement:
Execution automated:
Observation automated:
Evaluation automated:
Decision automated:
Human review required:
Out of scope:
Owner:
~~~

### 19.2. Oracle and Assertion Record

~~~text
Test ID:
Expected result:
Oracle source / version:
Observation source:
Assertion:
Negative behavior:
Threshold / timeout:
Why the oracle is independent:
Known limitations:
Reviewer:
~~~

### 19.3. Automated Result Record

~~~text
Run ID:
Build / commit:
Environment:
Test ID:
Execution status:
Observation artifacts:
Assertion results:
Decision (Pass / Fail / Blocked / Inconclusive / Infrastructure Error):
Failure / unknown:
Evidence links:
Retry history:
Human triage:
Owner / timestamp:
~~~

### 19.4. Human Review Record

~~~text
Review ID:
Automated run:
Reason for review:
Evidence examined:
Oracle / rubric:
Reviewer:
Assessment:
Uncertainty / limitations:
Decision:
Follow-up / owner:
~~~

## 20. Summary: Automating Actions Is Not Enough to Automate Conclusions

Automation can perform actions fast, repeatably, and collect abundant data. However, right-or-wrong conclusions require quality observations, independent oracles, strong assertions, and transparent decision policies.

Keep six principles in mind:

1. **Separate the four layers:** execution, observation, evaluation, and decision.
2. **Start from the claim:** define what must be proven before writing scripts.
3. **Provide an oracle:** expected results must have a clear source and version.
4. **Verify outcomes:** assertions must reflect in-scope behavior, state, and side effects.
5. **Classify honestly:** Pass, Fail, Blocked, Inconclusive, and Infrastructure Error are not interchangeable.
6. **Keep humans in appropriate decisions:** ambiguous requirements, high risks, and unclear findings require accountable review.

A script finishing cleanly only proves the script's commands completed as recorded by the runner. An automated test only reaches a trustworthy conclusion when it gathers the right evidence, evaluates it against authoritative criteria, and bounds the conclusion to the tested scope.
