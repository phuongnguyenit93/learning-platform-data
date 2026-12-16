# Recording Hypotheses, Data, Observations, and New Questions

Exploratory testing combines product learning, test design, and test execution into one activity. Testers do not merely execute a predefined list of steps; they observe the system, form hypotheses about how it behaves, experiment with appropriate data, record what happens, and use results to ask the next question.

Because testing direction can shift with new findings, note-taking is part of testing itself. Remembering only vague outcomes like "tested payments and it looked fine" makes it hard for the team to know what data was used, which states were traversed, what was directly observed, which assumptions went unverified, and how to reproduce issues.

Good notes separate **hypotheses**, **data and test conditions**, **actions**, **observations**, **evidence**, and **new questions**. This format lets others follow the line of reasoning, repeat experiments, judge conclusion reliability, and continue exploration without starting over.

After this lesson, learners can:

- Write concrete, testable, and falsifiable hypotheses.
- Record environments, initial states, data, and data sources.
- Distinguish performed actions from actual observed results.
- Separate observable facts from interpretations or speculation.
- Save sufficient evidence for reproduction and investigation without exposing sensitive data.
- Turn unexpected observations into follow-up questions and experiments.
- Summarize exploration sessions into traceable findings, limits, and recommendations.

## 1. Note-taking makes exploration verifiable

Exploratory testing is adaptive: testers can pivot upon spotting new signals. That does not mean the activity should be haphazard or rely on memory. Notes preserve the link among objectives, data, actions, and evidence.

Useful notes should answer:

- What am I trying to learn or verify?
- Which assumptions am I relying on?
- What state were the system and data in before the test?
- What specific action did I perform?
- What happened and where did I observe it?
- What evidence supports that statement?
- What remains unclear or untested?
- Which follow-up question or experiment does this finding lead to?

If any key element is missing, readers may mistake assumptions for facts, fail to reproduce the scenario, or overestimate the tested scope.

### 1.1. Notes are more than an action log

An action log merely lists a sequence of clicks, inputs, or API calls. Exploration notes must add the rationale and meaning of each experiment.

| Plain action log | Useful exploration notes |
|---|---|
| Open cart page | Test hypothesis that cart retains prices after discount code expires |
| Enter code `SAVE10` | Use a code with known status, expiration date, and applicability rules |
| Click Checkout | Record order status, total, response, and data changes after the action |
| Page shows error | Record exact message text, response code, timestamp, and related evidence |
| Try again | State new question and which variable was changed to distinguish causes |

Notes do not need to be verbose. The goal is saving enough information to understand, evaluate, and continue the work.

### 1.2. Tying notes to the session objective

An exploration session should have a sufficiently clear scope and objective. Example:

> Explore how the system applies, retains, and removes discount codes when the cart changes before checkout.

This objective lets the tester actively try multiple paths while keeping the topic bounded. If an unrelated login issue appears during testing, log it as an out-of-scope question or finding to handle later rather than losing track of the initial objective.

## 2. Writing testable hypotheses

A hypothesis is a substantiated prediction about system behavior under a concrete condition. It guides experimentation and clarifies what counts as evidence supporting or refuting the prediction.

A good hypothesis typically includes:

- **Subject:** feature, data, or state under examination.
- **Conditions:** initial state and relevant factors.
- **Prediction:** expected system behavior.
- **Basis:** requirements, rules, documentation, experience, or prior observations.
- **Evaluation criteria:** what evidence will support or refute the hypothesis.

### 2.1. Vague vs. concrete hypothesis examples

| Formulation | Assessment |
|---|---|
| "Discount codes work properly." | Too broad; states neither conditions nor behavior to observe |
| "Discount codes seem buggy when the cart changes." | An initial signal, not yet a concrete prediction |
| "When code `SAVE10` is valid and the cart meets the minimum threshold, reducing item quantity below that threshold before checkout must recalculate the discount and total." | Concrete, has conditions, and has verifiable outcomes |

A hypothesis is not a conclusion. If test results differ from the prediction, record that the hypothesis was refuted or needs adjustment; do not edit notes to make the initial prediction look right.

### 2.2. Using the "If – When – Then – Because" structure

An easy-to-use structure:

```text
If [initial state/condition],
when [action or data change],
then I predict [observable behavior],
because [supporting rule, requirement, or evidence].
```

Example:

```text
If the order is in Draft state and the discount code is valid,
when I add an item outside the eligible category,
then the system applies the discount only to eligible items,
because promotion rules specify ineligible-category items receive no discount.
```

### 2.3. Defining what could refute the hypothesis

A hypothesis is useful only when the tester knows which outcome would change their view.

Example:

- Prediction: total is recalculated immediately after removing an item.
- Supporting evidence: displayed total and API total both reflect remaining items.
- Refuting evidence: UI updates, yet the API still returns the old total.
- Insufficient evidence: UI shows the new total, yet server-side data was not checked.

Do not treat absence of evidence as confirming evidence. If outcomes were not observed at the necessary layer, record status as "unverified."

### 2.4. Distinguishing hypotheses from exploratory questions

A hypothesis is a concrete prediction; an exploratory question opens an area to investigate.

| Question | Testable hypothesis |
|---|---|
| What happens when the network drops during checkout? | If connection drops after the provider receives the request yet before the browser receives the response, the system will allow querying transaction status before resending |
| Where are Editor permissions enforced? | If a Viewer account calls the update API directly, the server will reject it even though the UI hides the edit button |
| How are discount codes calculated? | If a cart contains both eligible and ineligible items, only eligible items contribute to the discount base |

One question can lead to multiple hypotheses. Recording them separately distinguishes what is unknown from what is predicted.

## 3. Recording data and test conditions

Experiment outcomes are meaningful only when data and initial states are known. The same action can yield different results if accounts, orders, timing, permissions, or configurations differ.

### 3.1. Data details to record

- Test data identifiers: order ID, synthetic account ID, product ID, or test ID.
- Key values before testing: balance, total, status, quantity, expiration date.
- Data source: fixture, seeded data, setup API, UI steps, or simulated environment.
- Creation time and test time if data is time-dependent.
- Data rules or assumptions: code still valid, item active, account authorized.
- Modifications made prior to the main action.

Do not copy entire records if only a few fields affect the hypothesis. Record the fields needed to reproduce and interpret outcomes.

### 3.2. Recording environment and configuration

The environment can alter behavior. Record relevant details such as:

| Category | Information that may need recording |
|---|---|
| Application | Tested build, commit, or version |
| Environment | Local, test, staging; deployment region if relevant |
| Device | OS, device, or screen type |
| Browser/runtime | Name and version |
| Configuration | Feature flags, locale, timezone, related settings |
| Account | Role, permissions, auth state; use safe test identifiers |
| Dependencies | Stubbed/real provider, API version, or service status |

Record only factors that have impact or are needed to reproduce. Do not include passwords, access tokens, secret keys, or real personal data in notes.

### 3.3. Separating input data from initial state

Input is the value sent in the action; initial state is the system's state prior to the action. Example:

- Input: request to apply code `SAVE10`.
- Initial state: Draft order, three items, eligible total 600,000 VND, valid code, account has payment permission.

Recording only input while omitting initial state prevents others from reproducing, because the code applies only when the cart meets conditions.

### 3.4. Recording data changes during the session

During testing, data may change repeatedly. Record each relevant change:

| Time | Data before | Modifying action | Confirmed data after |
|---|---|---|---|
| T0 | 3 items; eligible total 600,000 | Create order | Draft order created |
| T1 | No code applied | Apply `SAVE10` | UI shows 60,000 discount |
| T2 | Eligible total 600,000 | Remove 200,000 item | Eligible total drops to 400,000 |
| T3 | Code currently applied | Reopen summary | Must verify whether code still applies or was removed |

Do not infer post-action data solely from performing the action. If not read back from the UI or API, mark "unconfirmed."

## 4. Recording actions and test sequences

Actions describe what the tester actually did. Record with enough specificity for others to repeat, without logging trivial actions that do not affect outcomes.

### 4.1. Recording in meaningful sequences

Example:

1. Create a Draft order with three eligible items.
2. Apply discount code `SAVE10`.
3. Record displayed total and discount amount.
4. Remove the item worth 200,000 VND.
5. Reopen order summary.
6. Read discount code status, total, and corresponding API response.

This sequence shows conditions before and after changes. Changing the order may yield different outcomes.

### 4.2. Recording failed or incomplete actions

If an operation does not complete, record the exact stopping point:

- Button unresponsive.
- Request not sent.
- Request sent yet no response received.
- API returned an error.
- UI reported success yet data remained unchanged.
- Action partially completed then interrupted.

These cases carry different meanings. For example, "no response" does not mean "server did not process the request"; the transaction may have been processed while the response was lost.

### 4.3. Recording changes between attempts

When retrying, explicitly state which variable changed. If the first run used Viewer and the next used Editor, log it as a separate run with different conditions. Without tracking changes, the team cannot tell which factor caused the difference.

A concise note format:

```text
Attempt 1: Viewer, Standard resource, MFA verified.
Attempt 2: keep data and resource unchanged; change only role to Editor.
Purpose: determine whether difference stems from role.
```

## 5. Recording observations separately from interpretations

This is the most critical rule for trustworthy notes.

- **Observation:** what can be directly seen or measured.
- **Interpretation:** meaning or cause the tester infers from the observation.
- **Conclusion:** judgment after comparing evidence against requirements and alternatives.

Do not merge all three into one statement like "API is wrong due to bad cache" without evidence proving cache was the cause.

### 5.1. Example separating observation and inference

| Record type | Content |
|---|---|
| Observation | After removing item, UI displays total 400,000 VND; order read API still returns total 600,000 VND at check time |
| Interpretation | UI and API may use two data sources or one layer has not updated |
| Question | Does the API serve cached data? Did an update request fail? |
| Provisional conclusion | UI and API are inconsistent in this run; cause undetermined |

Observations are bounded to what was tested. Testing once does not justify concluding the entire system is always inconsistent.

### 5.2. Using appropriate certainty language

| Certainty level | Appropriate phrasing |
|---|---|
| Directly observed | "Response returned 409"; "order status remains Draft" |
| Verified across multiple sources | "UI, API, and test record all show total 400,000" |
| Suggestive evidence | "Evidence suggests cached data was not refreshed" |
| Undetermined | "Unclear whether the update request was processed by the server" |
| Hypothesis to test | "Hypothesis: stale callback overwrote newer data" |

Avoid absolutes like "always," "never," or "all users" when test scope cannot prove them.

### 5.3. Recording non-failing outcomes too

Normal outcomes are also useful if they answer a hypothesis. For instance, a properly rejected request can refute the hypothesis that the API allows Viewers to edit resources. Record what was checked and its evidence; do not record only anomalies.

## 6. Saving verifiable evidence

Evidence supports an observation or conclusion. It can be screenshots, videos, logs, requests/responses, post-save data, transaction IDs, trace IDs, or test query results.

### 6.1. Choosing evidence that matches the claim

| Claim to verify | Appropriate evidence |
|---|---|
| UI displays wrong total | Screenshot or video with context, cart data, and timestamp |
| API returns stale data | Request/response, record ID, timestamp, and version if available |
| Transaction was created | Transaction ID and status queried from an authoritative source |
| Permissions bypassed | Test account/role, direct request, response, and verification data stayed unchanged |
| Old callback overwrote data | Correlation ID, sequence/version, and comparable event order |

A screenshot proves what the UI displayed, not that data persisted in the DB. Choose evidence sources matching what you want to conclude.

### 6.2. Attaching identifiers and timestamps

When saving evidence, record:

- Evidence ID.
- Timestamp or time range.
- Related test/session ID.
- Request ID, transaction ID, or correlation ID if present.
- Application version and environment.
- Brief description of what the evidence shows.

Do not rely on filenames like `screenshot-final.png` without descriptions. Names or IDs should link cleanly to notes and test cases.

### 6.3. Protecting sensitive data

Before sharing evidence:

- Mask tokens, cookies, passwords, API keys, and credentials.
- Use synthetic accounts and test data when possible.
- Redact unnecessary personal data.
- Do not capture or attach entire logs when only a relevant snippet is needed.
- Follow environment access controls and retention policies.

Evidence must suffice for verification without introducing security or privacy risks.

### 6.4. Preserving context of screenshots and logs

A screenshot showing only an error message may lack context. Where appropriate, include the URL or screen, prior step, relevant data, and timestamp. For logs, save lines before and after the target event while avoiding sensitive data exposure.

## 7. Raising new questions from observations

Exploration adds value when each observation guides what to investigate next. New questions should stem from observed evidence or recognized gaps.

### 7.1. Common question categories

- **Cause:** What could explain this observation?
- **Scope:** Does the issue appear for all roles, platforms, or just one combination?
- **Condition:** Does changing one factor alter the outcome?
- **State:** How do prior or subsequent states affect it?
- **Data:** Which values are stored, normalized, or recalculated?
- **Timing:** Does the issue depend on timestamps, timeouts, or event ordering?
- **Impact:** Are any data, transactions, or permissions affected?
- **Recovery:** After an error, can the user continue safely?

### 7.2. Turning questions into discriminating experiments

A good question leads to an experiment that distinguishes competing causes.

Example: the API returns an old total after the UI updated. Two hypotheses:

- H1: API serves from stale cache.
- H2: update request failed to persist.

Next experiment:

1. Record the update request's response and request ID.
2. Read the same record via an authorized independent read endpoint or source.
3. If available, compare version or update timestamp.
4. Read again after cache expires or is refreshed via supported means.

If the update request failed, H2 is supported. If the record saved properly yet the read endpoint still returns old data, H1 or another consistency issue must be investigated. Good discriminating experiments reduce guesswork.

### 7.3. Maintaining an open-questions list

Not every question needs an answer in the current session. Record status:

- Open: not yet investigated.
- Investigating: follow-up experiment underway.
- Answered: sufficient evidence obtained.
- Deferred: handed off to another session or team.
- Out of scope: outside current scope, with rationale.

Each question should have an owner or responsible role if tracking is needed, priority level, and links to relevant evidence.

## 8. Adjusting hypotheses during exploration

Hypotheses can evolve as new information arrives. Updating is normal, yet history must be kept so rationale for earlier decisions is not lost.

### 8.1. Do not rewrite old hypotheses as if they never existed

Example:

```text
H1 (initial): API may return old total due to cache.
Result: data stored in primary read source has not changed either.
Assessment: H1 unsupported; must inspect update request.

H2 (new): update request was not accepted or did not complete.
Next test: check update response, correlation ID, and transaction status.
```

This history shows readers why exploration direction changed.

### 8.2. Distinguishing refuted hypotheses from insufficient data

- **Refuted:** reliable observation contradicts prediction under defined conditions.
- **Supported:** observation aligns with prediction, though alternatives may not all be ruled out.
- **Inconclusive:** missing or conflicting evidence, or uncontrolled test conditions.
- **No longer relevant:** scope or requirements changed, making the hypothesis unnecessary.

Avoid claiming "proven" just because one run matched the prediction. Certainty must be proportional to scope and evidence quality.

## 9. Distinguishing findings, anomalies, and confirmed defects

During an exploration session, unexpected behavior may lack sufficient grounds to be called a defect.

| Concept | Meaning | Example |
|---|---|---|
| Observation | What was seen or measured | API returned 409 |
| Anomaly | Result differs from expectation or needs explanation | User sees "saved" message yet API returned 409 |
| Candidate issue | Anomaly likely to be a bug, needs comparison with requirements | UI reports success while data did not change |
| Confirmed defect | Sufficient evidence shows behavior violates requirement or contract | After checking, UI says update succeeded yet record is unchanged and requirements mandate saving |
| Enhancement/question | Unspecified behavior or improvement suggestion | Error message is confusing yet violates no existing criteria |

When requirements are unclear, record "needs expected behavior confirmation" rather than treating disliked behavior as a bug. This avoids filing defects based on personal preference.

## 10. From exploration notes to repeatable test cases

Exploration often begins with flexible experiments. Once a rule or bug is clearly understood, convert valuable parts into repeatable test cases.

### 10.1. Information to transfer into a test case

- Related objective or requirement.
- Preconditions and data state.
- Concrete inputs and data.
- Reproduction steps.
- Expected results.
- Assertions for outcomes and side effects.
- Key environment or configuration.
- Related evidence or issues.

### 10.2. Example converting a finding into a test

Initial exploration note:

```text
Observation: After removing an item dropped eligible total below threshold,
the UI still shows the discount code as applied.

Data: Initial total 600,000; removed item 200,000;
minimum threshold 500,000; 10% discount code.

Question: Does server-side total still include the discount?
```

After verifying the contract mandates removing the code when eligible total drops below threshold, a test can be created:

```text
Test ID: PROMO-RECALC-01
Preconditions: Valid code; Draft order with eligible total 600,000.
Input: Apply 10% code, then remove 200,000 item.
Steps: Read promotion status and total via API.
Expected result: Code is no longer applied; total equals remaining value
per pricing rules; old discount is not retained.
Assertions: promotion status, discountAmount, and payableAmount
all reflect the updated cart.
```

Regression tests must check both display state and relevant business data. Checking only the discount badge may leave the stale-total bug undetected.

## 11. Exploration session note template

The following template can be used for each session. Fields do not all need to be long; write "not applicable" or "unknown" when appropriate.

```markdown
# Exploration Session: [Feature/Topic Name]

## Session Info
- Session ID:
- Tester:
- Date/time and timezone:
- Build/commit:
- Environment:
- Device/browser/runtime:
- Scope:
- Out of scope:
- Planned duration:

## Objectives and Hypotheses
- Objective:
- H1:
- Basis:
- Refutation condition for H1:

## Initial Data and State
- Test accounts/roles:
- Data identifiers:
- Initial state:
- Key values:
- Data source and setup method:
- Feature flags/configuration:

## Experiment Log
| Time | Action | Changed data | Observation | Evidence ID |
|---|---|---|---|---|

## Analysis
- Direct observations:
- Interpretations/hypotheses:
- Results vs. expected behavior:
- Limitations or uncontrolled factors:

## New Questions
- Q1:
- Q2:
- Next experiment:

## Session Outcomes
- Findings:
- Test cases to create/update:
- Issues to report:
- Open questions:
- Untested risks:
```

### 11.1. Quick note template for a single experiment

```text
Hypothesis:
Setup/data:
Action:
Expected:
Observed:
Evidence:
Interpretation:
Next question:
```

The short template suits rapid, continuous exploration. For hard-to-reproduce issues, add full version, data, timestamps, and event sequences.

## 12. Complete exploration session example

### 12.1. Objective

Explore how the system handles payment when connection is interrupted after sending a payment request.

### 12.2. Initial hypothesis

H1: If the provider receives the payment request yet the browser loses connection before receiving the response, the system will not create a second payment transaction when the user reopens the page and continues.

Basis: the transaction may already be processed at the provider even though the client missed the response. Expected behavior must be checked against the idempotency contract and status-lookup flow.

### 12.3. Data and conditions

| Attribute | Example value |
|---|---|
| Account | Test account with payment permission |
| Order | `ORDER-TEST-042`, Pending Payment state |
| Amount | 250,000 VND |
| Provider | Sandbox |
| Reference code | Synthetic code for testing |
| Environment | Staging, recorded build |
| Network simulation | Drop client-side response after request is sent |

Do not use real payment details or provider secrets in notes.

### 12.4. Actions and observations

| Step | Action | Observations to record |
|---|---|---|
| 1 | Open Pending Payment order | Initial status and amount |
| 2 | Submit payment request | Request ID, idempotency key, and timestamp |
| 3 | Simulate lost client-side response | Client displays timeout or connection lost state |
| 4 | Look up transaction via supported channel | Whether provider received it; transaction ID if present |
| 5 | Reopen order | System-side status and transaction info |
| 6 | Proceed via UI flow | Whether a new transaction is created or old one reused/queried |

### 12.5. Illustrative hypothetical results

Suppose observations show:

- Client shows timeout.
- Sandbox created one successful transaction referencing the order.
- Upon reopening the page, the system shows the order still in Pending Payment.
- When the user retries, the provider receives a new request with a different idempotency key.

This observation suggests a duplicate-transaction risk. However, check webhook processing status, idempotency rules, and order update timing before concluding the cause.

### 12.6. New questions and next experiments

- Does the system receive the success webhook yet process it slowly?
- Is the idempotency key generated per order or per click?
- If the webhook arrives before client timeout, does the state differ?
- If the user refreshes the page multiple times, does transaction count grow?
- When the provider never receives the initial request, does retry work properly?

Follow-up tests should separate two cases: provider processed it yet response was lost; and provider never received the request. Do not merge them into one "network error" test because expected behavior may differ.

## 13. Synthesizing sessions and communicating results

At the end of a session, summarize what was learned and what remains unknown. Reports should help others decide next steps.

### 13.1. Summary structure

- **Objective:** explored scope.
- **Activities:** key areas or flows tested.
- **Findings:** anomalies, confirmed defects, or notable behaviors.
- **Evidence:** evidence IDs or locations.
- **Limitations:** untested combinations, states, or conditions.
- **Open questions:** items needing clarification.
- **Next:** regression test cases, issues, new exploration sessions, or requirements needing confirmation.

### 13.2. Do not overstate scope

If you tested only one browser, do not write "browser compatibility verified." If you used only one Editor account, do not write "authorization tested." State the exact platform, role, data, and paths tested.

Example:

> Explored the discount code application flow on Chrome version X using test Viewer account and a Draft order with three items. Tested applying a code, removing an item, and reading totals via UI/API. Found UI and API inconsistent in this run. Did not test other roles, other browsers, or expired-code cases.

### 13.3. Linking to backlog and traceability

Each finding or question must link to a lookup identifier: issue ID, requirement ID, test ID, session ID, or evidence ID. If a finding produces a regression test, record the link between the new test and original exploratory evidence.

## 14. Common mistakes in note-taking

**Recording only conclusions.** "Payment is broken" tells nothing about data, state, actions, or evidence. Record facts before interpretations.

**Writing hypotheses as facts.** "Cache returned stale data" may still be a guess. Write "hypothesis: cache was not refreshed" until evidence exists.

**Omitting initial data.** Missing pre-action states and values prevents others from reproducing.

**Changing multiple factors at once.** When outcomes change, you cannot tell which factor caused it. Record which factors stayed fixed and which changed.

**Recording actions without observations.** "Clicked Save" does not prove data was saved. Read back state or data from an appropriate source.

**Screenshots lacking context.** Evidence without timestamps, data, or prior steps is hard to use.

**Omitting normal outcomes.** A test finding no bugs can still verify a hypothesis or narrow scope.

**Not updating questions.** If new findings do not trigger follow-up questions or experiments, exploration easily repeats uninformative actions.

**Recording excessive irrelevant detail.** Long logs that fail to highlight hypotheses, results, and evidence are hard to read. Prioritize data meaningful to the objective.

**Putting secrets into notes.** Tokens, passwords, and real personal data can leak when reports are shared. Use test data and mask sensitive details.

## 15. Exploration note-taking checklist

Before and during the session:

- Are session objective and scope clear?
- Do hypotheses have conditions and observable outcomes?
- Is the basis of each hypothesis recorded?
- Are environment, build, config, and test accounts sufficient to reproduce?
- Are initial data and data sources recorded?
- Are actions ordered and specific enough?
- Are observations separated from interpretations?
- Does evidence have IDs, timestamps, and context?
- Has sensitive information been removed or masked?
- Are changed factors between runs stated explicitly?
- Do new questions stem from concrete observations or gaps?

At session end:

- Is each hypothesis supported, refuted, or inconclusive?
- Have findings been checked against requirements?
- Are there candidate issues or regression tests to create?
- What remains untested and what are the risks?
- Are evidence, test IDs, requirement IDs, and issue IDs linked?
- Can the next person understand and continue exploration from the notes?

## 16. Knowledge self-check

1. How does a hypothesis differ from an exploratory question?
2. Why record initial state in addition to input data?
3. After removing an item, the UI displays the new total yet the API returns the old total. What is observation and what is only hypothesis?
4. Is a screenshot showing "Payment succeeded" enough to prove the provider recorded the transaction? What other evidence is needed?
5. If you retry while changing role, data, and browser together, why is it hard to pinpoint the cause of a difference?
6. When should exploration notes be turned into a regression test case?
7. Why keep the history of refuted hypotheses?

**Suggested answers:**

1. A question states what to find out; a hypothesis makes a specific prediction under defined conditions that can be supported or refuted by experiments.
2. Because the same input can produce different results depending on account state, order state, permissions, configuration, or reference data prior to the action.
3. Observation is that the UI shows the new total and the API returns the old total at check time. Stale cache or failed update requests are only hypotheses to test.
4. Insufficient. You need a transaction ID or status lookup from an authoritative source, plus correlation/request IDs if available.
5. Because multiple variables changed simultaneously; you cannot isolate the factor causing the different outcome. Keep other factors constant and vary one factor intentionally.
6. When behavior, preconditions, data, expected results, and reproduction steps are sufficiently clear; especially when a defect or risky rule needs regression protection.
7. So others understand the reasoning process, know which possibilities were ruled out, and avoid repeating unnecessary experiments.

## 17. Key takeaways for exploration note-taking

- A hypothesis is a testable prediction; a question is what to investigate.
- Clearly record data, initial state, environment, and data sources.
- Record performed actions; do not infer results solely from actions.
- Separate direct observations from interpretations and conclusions.
- Evidence must match the claim, have identifiers, and have enough context to reproduce.
- Record new questions and discriminating experiments to guide the next exploration step.
- Maintain history of supported, refuted, or inconclusive hypotheses.
- Turn well-understood findings into test cases with expected results, assertions, and traceability.
- Do not overstate scope and do not put secrets or sensitive data into notes.
