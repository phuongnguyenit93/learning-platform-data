# Critical Thinking, Questioning, and Recognizing Confirmation Bias

> **Learning Objectives:** After this lesson, learners will be able to (1) explain critical thinking in software testing; (2) distinguish observations, interpretations, hypotheses, and conclusions; (3) ask open-ended, clarifying, and disconfirming questions to test assumptions; (4) recognize confirmation bias alongside other common cognitive biases in defect analysis; (5) design evidence-collection methods capable of falsifying their own hypotheses; (6) participate in reviews, triage, and disagreements respectfully and with justification; and (7) document conclusions along with confidence levels, limitations, and next verification steps.

This lesson belongs to the **Roles and Collaboration** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds a foundation in software testing from distinguishing *error – defect – failure* and *verification – validation*, testing levels and types, through test case design, data/environment preparation, manual vs. automated testing choices, defect logging, and risk-based coverage evaluation. In team work, testing quality depends not only on tools and test counts. It also depends on how we think, ask questions, and evaluate evidence. **A strong tester does not only look for evidence supporting what they think; they actively look for evidence that could prove them wrong.**

## 1. Opening Scenario: "Definitely User Error"

A customer reports that the ordering app displays "Payment failed," yet their bank account was debited. The triage team begins discussing:

- Developer: "Our API returned 200; the payment gateway must be broken."
- Tester: "I re-ran it three times and it passed; maybe the customer clicked wrong."
- Support: "Two more customers have reported the same thing."
- PO: "The campaign is running; can we temporarily close the ticket so it doesn't delay the release?"

Each opinion may stem from a real observation, yet none fully explains the situation. HTTP 200 might only confirm request acceptance; passing tests might not have simulated timeouts; the customer might have acted properly; the payment gateway might have captured funds while the callback arrived late; the system might be displaying the wrong status.

If the team immediately settles on the hypothesis "the payment gateway is at fault," they may miss a defect in state synchronization. If they immediately choose "customer error," they may skip reconciling the transaction. If they merely re-run the old tests, they may keep seeing passes without touching the failure-triggering condition.

A critical-thinking approach asks:

1. **What has been observed?** Which transaction ID was debited, what was the app status, and what were the callback timestamps?
2. **What is merely an interpretation?** Does "API returned 200 so payment succeeded" align with the contract?
3. **Which hypotheses could explain the data?** Delayed callback, lost callback, wrong status mapping, duplicate retry, or non-representative tests?
4. **What evidence distinguishes the hypotheses?** Sandbox reconciliation, trace ID, payment provider status, backend logs, and state-transition history?
5. **What would change the team's conclusion?** A transaction captured at the provider while the order remains pending is critical evidence requiring investigation.

**Critical thinking does not mean doubting everyone or arguing to win.** It is a way to inspect the quality of reasoning, data, and assumptions before making decisions that affect the product.

## 2. What Is Critical Thinking in Testing?

**Critical thinking** is the ability to examine information systematically: identifying questions, analyzing sources and quality of evidence, spotting assumptions, comparing explanations, evaluating certainty, and revising conclusions when new data arrives.

In testing, this mindset shows up in concrete behaviors:

- Not assuming requirements are complete merely because a document was approved.
- Not assuming passing tests mean the product meets needs.
- Not assuming a single test failure proves a product defect.
- Not cherry-picking data just because it makes your hypothesis look right.
- Not dismissing rare failures merely because they are hard to reproduce.
- Not treating a higher-ranking person's opinion as technical evidence.
- Not clinging to an old conclusion when new data contradicts it.
- Not turning professional disagreements into personal judgments.

### 2.1. Distinguishing Four Layers: Observation, Interpretation, Hypothesis, Conclusion

| Information Layer | Meaning | Example |
|---|---|---|
| **Observation** | What is directly measured, read, reproduced, or recorded. | Provider sandbox shows transaction PAY-101 in CAPTURED status at 10:02; order remains PENDING_PAYMENT at 10:05. |
| **Interpretation** | An explanation of observations based on current understanding. | The callback may have been lost or the order service failed to update status. |
| **Hypothesis** | A testable explanation with signals that confirm or refute it. | If the callback was lost, the transaction trace will show no `PaymentSucceeded` event reaching the order service. |
| **Conclusion** | A judgment made after checking sufficient evidence within a stated scope. | For this test transaction, the provider captured funds but the callback was not processed; the fault lies in the callback reception path per collected traces. |

Avoid writing reports claiming "the payment gateway is broken" when current evidence only shows the order has not updated. A more accurate phrasing is: **"Provider status is captured; order remains pending at check time. The team is verifying callback delivery and the status-update step."**

### 2.2. Distinguishing Facts from Judgments

- "The test failed three times in CI" is a verifiable fact.
- "This test is useless" is a judgment requiring proof.
- "The API returned 202" is an observation.
- "The transaction succeeded" is an interpretation, which may be wrong if 202 only means accepted.
- "Customers don't understand the UI" is a hypothesis until supported by task observations or contextual feedback.
- "The developer was careless" is a personal judgment, not root-cause analysis.

Precise language reduces pointless arguments and lets others verify conclusions independently.

## 3. What Is Confirmation Bias?

**Confirmation bias** is the tendency to preferentially seek, notice, remember, or interpret information in ways that support an existing belief or hypothesis, while discounting contradicting information.

In testing, this bias can appear in any role:

- A tester thinks "the bug only happens on Safari," so they re-run only on Safari and overlook logs showing invalid input data.
- A developer believes "the fix solved the problem," so they only run the newly added test without running regressions on related flows.
- A PO believes "customers don't use this feature," so they downplay reports from users with specific accessibility needs.
- A QA lead thinks "the external service is the cause," so they skip requesting checks on internal state.
- A reviewer picks only favorable examples to show acceptance criteria are complete.

Bias is not necessarily deliberate. It arises naturally because humans want to reduce uncertainty, save time, and defend decisions they have invested effort into.

### 3.1. Example of Confirmation Bias in Test Design

Initial hypothesis: "Login fails only when the password contains Unicode characters."

The tester creates five accounts with Unicode passwords, runs the test, and sees three failures. The tester concludes the hypothesis is proven.

However, those accounts were created before a schema change; newly created accounts with the same passwords pass. The real cause may be legacy data or the migration process, not Unicode.

A sound check requires controlled comparison:

| Test Group | Data | Account Version | Purpose |
|---|---|---|---|
| A | ASCII password | Newly created | Baseline |
| B | Unicode password | Newly created | Test Unicode hypothesis |
| C | ASCII password | Legacy | Test legacy data impact |
| D | Unicode password | Legacy | Test Unicode and migration interaction |

If only Group D is run, we cannot tell which variable caused the error. Designing control groups helps distinguish competing explanations.

### 3.2. Signs of Confirmation Bias

Ask yourself when reading test results or joining triage:

- Am I only selecting data that supports my initial opinion?
- Is there a test that could falsify my hypothesis that I haven't run yet?
- Can I account for contradicting evidence?
- Did I change my criteria after seeing the results?
- Am I treating one pass as sufficient while demanding multiple failures before accepting a defect?
- Am I using "it always worked before" instead of current evidence?
- Am I ignoring an independent data source because it conflicts with my conclusion?

A particularly telling sign is **asymmetric standards of evidence**: favorable evidence is accepted immediately, while unfavorable evidence is forced through repeated re-verification.

## 4. Other Cognitive Biases Common in Testing

Confirmation bias is one of several factors that can skew judgment.

| Bias | Manifestation at Work | How to Reduce Its Impact |
|---|---|---|
| **Anchoring** | The first ticket mentions "cache issue," so the whole team investigates only cache despite contrary trace signals. | List multiple hypotheses before choosing a direction; inspect raw data and independent sources. |
| **Availability** | A major incident last week pushes the team to prioritize every related test even though current risks differ. | Use multi-period data, frequency, and impact; do not rely solely on vivid recent incidents. |
| **Authority bias** | A manager's or architect's conclusion is treated as true without verification. | Evaluate reasoning and evidence; keep challenge psychologically safe. |
| **Sunk cost** | Continuing to use a poor test framework because months were already invested. | Evaluate costs and benefits from the present forward. |
| **Halo effect** | Assuming every change from a strong developer is safe. | Review against criteria and scope, not personal reputation. |
| **Framing** | "Only 1% of transactions fail" sounds small, yet it could mean thousands of customers. | State both percentages, numerators, denominators, and absolute impact. |
| **Survivorship bias** | Analyzing only passing tests while ignoring deleted tests or unexecuted cases. | Inspect failed, blocked, skipped, and excluded tests along with their reasons. |
| **Overconfidence** | Assuming a single E2E test proves the entire user journey. | State scope limits and certainty level; gather complementary evidence. |
| **Confirmation through repetition** | Running the same test 100 times with the same data and treating it as 100 independent proofs. | Evaluate condition diversity and the independence of observations. |
| **Recency bias** | Prioritizing only the latest bug while overlooking high-impact long-term risks. | Use a risk register and historical trends over clear measurement windows. |

Biases are not labels to pin on colleagues. Use them as **self-check questions for your thought process**: what might be unbalancing my judgment right now?

## 5. Asking Good Questions: From Leading to Verifying Questions

A good question clarifies facts, assumptions, or conditions; it does not pressure the respondent into confirming the questioner's opinion.

### 5.1. Useful Question Types

| Question Type | Purpose | Example in Payment Triage |
|---|---|---|
| **Clarifying** | Define terms, scope, conditions. | "In the contract, does status 202 mean accepted or captured?" |
| **Open-ended** | Gather previously unknown information. | "What did you observe from clicking Pay until the screen changed status?" |
| **Closed** | Confirm a specific fact. | "Does transaction PAY-101 appear in the sandbox report?" |
| **Probing** | Dig deeper into causes or details. | "Can you share the trace ID and the timestamp when the callback arrived?" |
| **Disconfirming** | Seek evidence that could refute the current hypothesis. | "If the callback still arrived properly, what trace would prove that?" |
| **Comparative** | Compare differing conditions. | "With the same account and build, does the non-retry flow behave differently?" |
| **What-if / Boundary** | Uncover unexpected cases. | "What happens if the callback arrives twice or after the order is cancelled?" |
| **Impact** | Understand the scope of consequences. | "How many orders and customers are affected? Was money actually captured or only displayed?" |
| **Evidence source** | Check the basis of a claim. | "Does this information come from logs, sandbox, tests, or verbal reports?" |

### 5.2. Avoiding Leading Questions

| Leading Question | More Neutral Question |
|---|---|
| "Are you sure the customer didn't click twice?" | "Is there evidence of how many requests were sent and when?" |
| "Isn't this the same cache bug as last time?" | "Which components could explain the current data? How do we test each hypothesis?" |
| "This test is obviously wrong, right?" | "Which requirement does expected come from, and does setup data meet preconditions?" |
| "The fix resolved everything, right?" | "Which cases were verified after the fix? What conditions remain untested?" |
| "Did the user use it wrong?" | "What steps did the user take, how did the UI respond, and were instructions clear?" |

Neutral questions do not mean being evasive. If evidence shows wrong behavior, state it directly: **"Actual behavior differs from the approved criterion at this step."** Then ask about cause and scope.

### 5.3. 5W1H and "So What?"

5W1H can serve as an investigation framework:

- **What:** What exactly happened?
- **When:** Timing, version, frequency, and sequence?
- **Where:** Environment, service, screen, device, or data region?
- **Who:** Which role/account acted or was affected?
- **Why:** What causal hypotheses exist, and what evidence supports them?
- **How:** Under what conditions and steps can it be reproduced?

Then ask **"So what?" – what is the impact?** A reproducible bug may have no business impact; conversely, a hard-to-reproduce failure may cause severe consequences.

Not all six questions are needed every time. Pick the ones that reduce uncertainty the most.

## 6. Formulating Testable and Falsifiable Hypotheses

A good hypothesis does not just explain what happened; it predicts what will be observed if the hypothesis holds true.

Suggested structure:

> **If** the cause is [condition/mechanism], **then when** [performing a check under defined conditions], **we expect to observe** [specific result]. **The hypothesis is refuted or needs revision if** [contradicting signal].

Example:

> If payment callbacks are not processed because the callback-receiving endpoint is failing, then in a test transaction's trace, the provider will show evidence of sending the callback while our system records no corresponding request. This hypothesis weakens if gateway logs prove the callback was received and forwarded successfully to the order service.

### 6.1. Distinguishing Hypotheses from Root Causes

| Level | Example |
|---|---|
| Symptom | Customer sees "failed" status despite being charged. |
| Hypothesis | Callback arrived late or was not processed. |
| Possible technical root cause | Worker drops callback because order already transitioned to an invalid state; or wrong status mapping. |
| Possible process root cause | Acceptance criteria did not describe indeterminate payment outcomes. |
| Confirming evidence | Trace, callback payload, state history, code path, and a reproducible sandbox test. |

Do not stop at "found the buggy line of code" if a systemic cause allows the defect to recur, such as missing contract tests or missing rules for duplicate callbacks.

### 6.2. Predicting Before Running a Test

Before executing a test to check a hypothesis, record:

- Inputs and preconditions.
- Variables that will change.
- Variables that must stay fixed.
- Expected outputs/state/side effects if the hypothesis is true.
- Expected outputs/state/side effects if the hypothesis is false.
- Evidence to retain.

This limits post-hoc rationalization after seeing the outcome to fit initial beliefs.

## 7. Actively Seeking Disconfirming Evidence

**Disconfirmation** is the habit of designing checks that give your hypothesis a fair chance to fail. It does not mean trying to prove every idea wrong; the goal is to avoid premature conclusions.

### 7.1. From Hypothesis to Discriminating Tests

Hypothesis: "The bug only happens when the user retries."

Consider competing explanations:

- H1: Client retry creates duplicate requests.
- H2: Callback is delivered multiple times.
- H3: Backend does not handle idempotency.
- H4: Test data or sandbox produces inconsistent states.

Design a matrix:

| Experiment | H1 Predicts | H2 Predicts | H3 Predicts | H4 Predicts |
|---|---|---|---|---|
| One request, one callback | Usually no error | Usually no error | May still look fine | Depends on data/sandbox |
| One request, duplicate callback | Not necessarily error | May error | May error | Depends on setup |
| Retry same key, one callback | If client is cause, may reproduce | Not necessarily | If backend idempotency is wrong, may error | Depends on setup |
| Retry different keys | May create two valid intents per contract | Not necessarily | May create two transactions if logic is wrong | Depends on setup |
| Same test on isolated fresh data | Client behavior still reproduces | Callback behavior still reproduces | Backend behavior still reproduces | If error disappears, old fixtures are suspect |

The table is a reasoning tool, not a universal predictor for every system. Adapt it to actual idempotency contracts and callback mechanisms.

### 7.2. Finding the "Non-Occurrence Case"

Once a failure reproduces, look for a closely similar case where the failure **does not** occur:

- Same account, same build, no retry.
- Same payload, different environment.
- Same environment, fresh data.
- Same transaction, callback arrives only once.
- Same workflow, changing a single factor.

The difference helps isolate the triggering condition. However, if multiple factors change together, conclusions easily go wrong.

### 7.3. Using Control Tests and Control Data

A control test establishes a baseline for comparison. Examples:

- New account vs. legacy account.
- Non-retry request vs. retry request.
- Valid coupon vs. expired coupon.
- Authorized user vs. unauthorized user.
- Build before change vs. build after change in an equivalent environment.

Not every test needs a formal scientific "control group." What matters is comparing **meaningful conditions** and noting which variable differs.

## 8. Controlling Variables and Avoiding Confusing Correlation with Causation

When a test fails after a change, that change is not necessarily the cause. Migrations, configurations, dependencies, or new data may have changed at the same time.

### 8.1. Changing One Variable at a Time When Possible

Example debugging an expiration-date bug:

| Run | Build | Coupon | Clock | Purpose |
|---|---|---|---|---|
| A | New | Valid | Fixed | Valid baseline |
| B | New | Expired | Fixed | Test expiration condition |
| C | New | Valid | Advanced past expiration | Test time dependency |
| D | Old | Valid | Same clock | Version control |

If build, coupon, clock, and environment change simultaneously, it is impossible to know which factor explains the result.

### 8.2. Distinguishing Correlation from Causation

Suppose login errors rise the same week a new UI is deployed. That alone does not prove the UI caused the errors. It could also be:

- Password policy just changed.
- The identity provider experienced an outage.
- Traffic spiked sharply.
- Improved telemetry began detecting more errors.
- A new test suite started covering older edge cases.

To conclude causation, examine sequence, affected cohorts, before/after data, related changes, and competing explanations.

### 8.3. When a Variable Cannot Be Isolated

In distributed systems or production, controlling every factor is not always possible. In that case:

- Explicitly record which variables could not be controlled.
- Collect multiple independent evidence sources.
- Compare similar cohorts/versions where justified.
- Use traces to reconstruct sequence.
- State certainty levels rather than asserting absolute causation.
- Design a more controlled follow-up experiment.

Critical thinking includes **knowing the limits of what you can conclude**.

## 9. Asking Questions Across Testing Phases

### 9.1. Requirements Review

Questions should seek gaps and conflicts:

- How are terms like "success," "completed," and "valid" defined?
- Are any edge cases left unspecified?
- Who are the users, and what usage conditions are assumed?
- Does the requirement conflict with API contracts or other rules?
- If dependent systems are slow or disconnected, what is expected?
- Are any criteria unmeasurable or lacking a verification source?

Example: "When payment succeeds, the order is confirmed" needs clarification on **what exact moment** counts as payment success, who confirms it, how late callbacks are handled, and how intermediate states appear.

### 9.2. Test Design

- Which risk is this test verifying?
- Which independent source defines expected?
- Does test data meet preconditions?
- Is there a test checking the opposite case?
- Can different causes produce the same outcome?
- Could an assertion always pass or verify the wrong thing?
- Can it be reproduced with sufficient evidence collected?

### 9.3. Test Execution

- Did the test run on the right build and environment?
- Did the test fail during setup, act, assert, or cleanup?
- What conditions differ between the previous run and this run?
- Is the result repeatable? If not, could it be a race condition, shared data, or infrastructure?
- Are logs, traces, request IDs, and state readbacks available?
- Do test retries mask initial failures?

### 9.4. Bug Triage

- Is this a product defect, test code issue, data issue, environment issue, or unclear requirement?
- What are severity and blast radius?
- Could another cause explain the same symptom?
- What evidence argues against the current hypothesis?
- Does the fix address the root cause or merely mask symptoms?
- Which regression test proves the old bug will not recur?

### 9.5. Release Decision

- Which critical risks have passing evidence?
- What remains unexecuted, blocked, or out of scope?
- Are any mandatory criteria unmet?
- What is the impact if residual risks materialize?
- Who holds authority to accept the risk?
- What would trigger a halt or rollback after release?

Good questions shift meetings from "I think" to "what data helps us decide?"

## 10. Critical Thinking in Test Case and Code Reviews

### 10.1. Test Case Review

A test case can look reasonable yet embed false assumptions. Reviewers should check:

| Review Point | Question |
|---|---|
| Objective | Which behavior/risk does this test prove? |
| Oracle | Which requirement/contract defines expected? |
| Preconditions | Are data, permissions, and state accurate? |
| Variations | Are boundary values, negative cases, and controls included? |
| Assertions | Could this pass despite wrong behavior? |
| Side effects | Does it also verify prohibited side effects did not occur? |
| Independence | Does the test depend on execution order or other tests' data? |
| Evidence | On failure, is there enough data to investigate? |

Example of a weak assertion:

~~~ts
expect(response.status).toBeLessThan(500);
~~~

It could pass on 400, 401, 404, or 409 even though the test expects order creation to succeed. Assertions must match the contract and specific goal:

~~~ts
expect(response.status).toBe(201);
expect(response.body.status).toBe("PENDING_PAYMENT");
expect(response.body.orderId).toBeDefined();
~~~

These expected values are only examples when defined by the contract. Reviewers should also inspect state and side effects if the goal requires them.

### 10.2. Product Code Review

Do not ask only "does the code run?":

- Are any state branches unhandled?
- Could callback ordering or retries corrupt state?
- Can invalid data cause side effects before validation completes?
- Are dependency errors distinguished from business failures?
- Is logging sufficient for tracing without leaking sensitive data?
- Which components or contracts does this change affect?
- Which test will fail if this logic breaks?

### 10.3. Independent and Hypothesis-Driven Reviews

A test author understands their own intent clearly, yet may share blind spots. An independent review by someone uninvolved in writing the requirement/test can reveal another angle. Still, a new reviewer must be given the test basis and context; "fresh eyes" do not replace domain knowledge.

Reviews can be structured in two passes:

1. **Explanation pass:** the author describes objectives, oracles, risks, and evidence.
2. **Challenge pass:** the reviewer looks for conditions that could cause false passes or false failures, then proposes discriminating checks.

## 11. Handling Disagreements Without Turning Them Personal

Disagreements are often productive if they uncover untested assumptions. How they are discussed determines outcome quality.

### 11.1. Challenging Ideas, Not Judging People

| Defensive Phrasing | Evidence-Focused Phrasing |
|---|---|
| "You don't understand the system." | "Current traces show provider and order states diverge; let's check the sync step together." |
| "Your test is wrong." | "Where is expected coming from? Let's cross-check acceptance criteria and setup data before concluding." |
| "This bug is definitely backend." | "Available evidence narrows it to the API response; we need service and dependency traces to pinpoint the cause." |
| "Just release it, it's a tiny bug." | "What is the current impact, how many transactions are affected, and what mitigations have been tested?" |
| "The test passed, so there's no issue." | "What conditions does this test cover? Have retries, timeouts, and intermediate states been checked?" |

### 11.2. Ground Rules for Productive Discussion

- State certainty explicitly: "verified," "likely," "insufficient evidence."
- Ask others to walk through their data before countering their conclusion.
- Record competing hypotheses, not only the majority-favored one.
- Make it normal to change your mind publicly when new evidence arrives.
- Separate technical decisions from business risk-acceptance decisions.
- If consensus stalls, designate a decisive check or the authorized decision-maker; do not prolong debates without new data.

### 11.3. The "Steelman" Technique – Presenting the Strongest Version of the Other View

Before pushing back, try articulating the other person's viewpoint in its strongest, fairest form:

- "I understand you want to keep the release date because the campaign is committed and the bug only triggers under rare conditions."
- "My concern is that when it does occur, customers can be charged without receiving a ticket; we need to quantify frequency and reconciliation capability."

This helps the team accurately understand each other's concerns. It does not require agreeing with their conclusion or ignoring risk.

## 12. Documenting Conclusions and Certainty Levels

A technical conclusion should answer:

1. **What has been verified?**
2. **What evidence supports it?**
3. **Which hypotheses have been refuted or remain open?**
4. **What is the scope of the conclusion?**
5. **What are the certainty level and data limitations?**
6. **What are the next steps, owners, and timeline?**

### 12.1. Example Triage Note

~~~text
Issue: PAY-218
Symptom:
  User sees "Payment failed" while transaction has been debited.

Verified observations:
  - Provider sandbox shows PAY-T-218 as CAPTURED.
  - Order service still shows PENDING_PAYMENT after 3 minutes.
  - Trace shows callback request reaching gateway, no order-update log yet.
  - Current tests only check synchronous response, not delayed callbacks.

Hypotheses:
  H1: Callback was not forwarded to order service.
  H2: Callback arrived but was rejected due to order state.
  H3: Callback worker failed or retry did not succeed.

Missing evidence:
  - Consumer logs by correlation ID.
  - Sanitized callback payload.
  - Reproduction result with duplicate callbacks in sandbox.

Provisional conclusion:
  State mismatch exists between provider and order.
  Insufficient evidence to confirm which layer caused the failure.

Actions:
  Developer checks consumer; QA adds delayed/duplicate callback tests;
  SRE verifies alerts and reconciliation capability.

Risk:
  Customer may pay twice or fail to receive ticket.
~~~

This is a useful record because it avoids turning hypotheses into conclusions. As more evidence arrives, the team updates the conclusion and keeps the change trail.

### 12.2. Certainty Levels

Internal descriptive levels can be used:

- **Verified within scope:** direct, repeatable evidence under stated conditions.
- **Strong evidence:** multiple independent sources agree, with unverified boundaries remaining.
- **Indicative:** data suggests a pattern, yet competing explanations are not ruled out.
- **Unclear:** lacking data, oracle, or reproducibility.

Do not assign probability percentages if the team lacks reliable statistical methods. An ungrounded "90% sure" often creates false precision.

## 13. Embedding Bias-Reduction Practices into Team Workflows

Bias cannot be eliminated completely, but workflows can be designed to curb its influence.

### 13.1. Before Running Tests

- Write hypotheses and expected results before viewing actuals.
- Record the test oracle source and approver.
- Define at least one check capable of refuting the hypothesis.
- Select control tests or comparative condition groups.
- Specify data, fixed variables, and required evidence.

### 13.2. During Triage

- Separate observations from interpretations.
- Invite reviewers from other roles.
- Read raw logs/traces, not just ticket summaries.
- Distinguish product defects from test/data/environment issues.
- Check whether evidence standards are symmetric for supporting and opposing hypotheses.
- Do not close an issue merely because it failed to reproduce once.

### 13.3. During Reviews and Decisions

- Use shared checklists to reduce gut-feel judgments.
- Record dissenting opinions and reasons, especially for high risks.
- Identify who holds authority to accept risks.
- State untested areas and conditions that require revisiting the decision.
- After release, compare predictions against actual incidents to learn from gaps.

### 13.4. Using Pre-Mortems and Retrospectives

**Pre-mortem:** before release, assume the release has already caused an incident. Each person independently writes down plausible causes, then the team synthesizes and selects controls. This technique lets participants voice risks without directly arguing against a favored hypothesis.

**Retrospective:** after a test cycle or incident, ask:

- Which team assumptions turned out wrong?
- What evidence did we overlook?
- Which tests passed without catching the failure?
- Were any failing tests misattributed?
- Did our review/triage process make raising dissenting views difficult?
- What small change will help us verify better next time?

The goal is improving systems and processes, not finding someone to blame.

## 14. Practice Exercise: Testing the "Browser-Only Bug" Hypothesis

### Context

A profile-management app receives reports: users sometimes click "Save" yet still see stale data. The team notes:

- 8 reports came from Chrome.
- 1 report came from Firefox.
- 0 reports from Safari that week.
- Some users open the same profile in two tabs.
- The API returns 200 for save requests.
- Some logs show two closely timed PUT requests for the same record ID.

One member concludes: "This is a Chrome cache bug." Another suggests: "Requests might be overwriting each other due to concurrent updates."

### 14.1. Tasks

1. Separate observed facts from interpretations.
2. List at least four competing hypotheses.
3. Write at least six neutral questions to gather more evidence.
4. Design a test matrix to distinguish browser caching from concurrent update bugs.
5. State expected outputs, states, and side effects to check.
6. Propose how to record the conclusion if reproduction is not yet consistent.
7. Name two biases that could lead the team to pick the wrong cause.

### 14.2. Analysis Hints

**Observations:**

- Eight Chrome reports, one Firefox report within a one-week window.
- Some users open the same profile in two tabs.
- API returns 200.
- Logs show two closely timed PUT requests with the same record ID.
- No data yet confirming how many writes actually failed or what content was lost.

**Competing hypotheses:**

- H1: Browser cache displays stale data even though the server saved properly.
- H2: Two requests overwrite each other in arrival order on the server.
- H3: API returns 200 before persistence completes or fails to reflect write errors.
- H4: UI sends stale payload from an unrefreshed tab.
- H5: User edits the same field in two tabs, causing a lost update.
- H6: Tests/telemetry are misrecording certain cases.

**Neutral questions:**

- "Can we get the record ID, timestamp, and request ID for one occurrence?"
- "After a full reload, is the data read back from the server accurate?"
- "Did both tabs open the same data version?"
- "Which fields differ between the two PUT request payloads?"
- "Does the server have version/ETag checks or stale-update detection?"
- "Does the bug reproduce on the same browser with only one tab open?"
- "Is there any discrepancy between the 200 response and subsequent readback data?"
- "Do the reports share the same app version and operation type?"

**Suggested test matrix:**

| Browser | Tabs | Request | Purpose |
|---|---:|---|---|
| Chrome | 1 | Single PUT, reload after save | Baseline, check simple caching |
| Chrome | 2 | Two sequential PUTs from two data versions | Check stale payload |
| Chrome | 2 | Two near-simultaneous PUTs with different content | Check lost update |
| Firefox | 1 | Single PUT and reload | Browser control |
| Firefox | 2 | Two simultaneous PUTs | Check Chrome-independent cause |
| Chrome | 1 | Disable cache in a controlled way if appropriate | Test cache hypothesis without changing other variables |

**Expected checks:**

- Response reflects save outcome per contract.
- Server readback shows final data matching update rules.
- If a version conflict occurs, the system reports the conflict and does not silently overwrite newer data.
- If it is purely UI caching, reload/readback may show the server saved accurately.
- Audit log records actor, version, and update order as required without exposing sensitive data.

**Conclusion when reproduction is not yet consistent:**

> "Reports of stale data occurred across multiple browsers, concentrated in Chrome during a one-week observation window. API returned 200 and closely timed PUT requests on the same record ID were logged. Evidence is insufficient to conclude whether the cause is browser cache or concurrent updates. The team continues collecting request/response pairs, data versions, and post-save readbacks; owners are developer and QA; issue remains open."

**Potential biases:** anchoring from the cache hypothesis being stated first; confirmation bias if only testing Chrome; availability bias if the team recently handled another cache incident.

## 15. Self-Check Questions

1. How does critical thinking differ from always opposing other people's views?
2. Distinguish observation, interpretation, hypothesis, and conclusion using a test failure example.
3. How can confirmation bias cause a tester to design flawed tests?
4. Why does running the same test many times not necessarily produce multiple independent pieces of evidence?
5. Give three disconfirming questions useful when triaging a payment bug.
6. Distinguish correlation and causation in an example where bugs appear after a release.
7. When variables cannot be isolated in production, what should you do to avoid overstating conclusions?
8. How can you challenge a manager's opinion while keeping the conversation professional?
9. Why should expected results be recorded before viewing actuals whenever possible?
10. When should a conclusion be recorded as "indicative" rather than "verified"?

**Answer guide:** (1) Critical thinking inspects the basis of all arguments, including your own; automatic contrarianism adds no value. (2) Observation is data; interpretation is reading/meaning; hypothesis is a testable explanation; conclusion is a judgment after weighing evidence within scope. (3) Picking only favorable data, skipping disconfirming tests, altering expected to match actual. (4) Identical repeated runs may not be independent; the same bug or hidden variable still dominates. (5) If the provider captured funds yet the app didn't update, what trace shows the callback? If the callback arrived, where did the state transition happen? Without retries, does the failure still happen? (6) Co-occurrence does not prove cause; check variables and controls. (7) Record limits, use multiple sources, traces, compare similar cohorts, and state certainty levels. (8) Present data, impact, and needed checks; avoid personal judgments. (9) Reduces backward rationalization to defend a conclusion. (10) When data is missing, reproduction is unstable, or competing hypotheses are not yet ruled out.

## 16. Critical Thinking Checklist in Testing Activities

- [ ] Have I separated **what was observed** from interpretation?
- [ ] Is the hypothesis testable and does it state falsifying signals?
- [ ] Does expected have an independent source and was it defined before viewing actual?
- [ ] Have I looked for at least one plausible competing explanation?
- [ ] Is there a control test or closely similar condition where the bug does not occur?
- [ ] Are fixed variables and changing variables clear?
- [ ] Does evidence include source, timestamp, version, data, and environment?
- [ ] Am I applying different evidence standards to supporting vs. opposing views?
- [ ] Are anchoring, authority, recency, sunk cost, or overconfidence biases affecting judgment?
- [ ] Did I ask open and neutral questions before concluding?
- [ ] Has contradicting evidence been explained rather than ignored?
- [ ] Does the conclusion state scope, limitations, and certainty level?
- [ ] If data is insufficient, are needed follow-ups and owners clearly recorded?
- [ ] Are disagreements resolved through checks and evidence, not personal judgment?
- [ ] After a fix, were regressions checked and hypotheses/causes updated?

---

**Key Takeaways:** Critical thinking in testing starts with separating **observations from interpretations**, forming testable hypotheses, actively seeking disconfirming evidence, and spotting biases that can skew decisions. Good questions help teams clarify requirements, design valuable tests, triage root causes accurately, and handle disagreements responsibly. Trustworthy conclusions must state **evidence, scope, limitations, and what would change our minds**.
