# Exploratory Testing and the Relationship Between Learning, Design, and Execution

A tester can begin testing before knowing every behavior of a product. During exploration, the tester learns business workflows, tries different data and usage patterns, observes responses, asks new questions, and adjusts the next test. That process is called **exploratory testing**.

The core of exploratory testing is that **learning, test design, and test execution occur concurrently and continuously influence one another**. Testers do not necessarily have to finish writing all test cases before running them. The result of one test can expose a wrong assumption, a new risk, or an unthought-of path; new information then leads to the next test. Therefore, exploratory testing both produces evidence about quality and helps the team better understand the product and what has not been specified.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, exploratory testing complements test design based on requirements, equivalence partitioning, boundary values, decision tables, state transitions, and risk-based testing. It is especially useful when requirements are incomplete, features are new, integrations are complex, or actual behavior is hard to predict entirely from documentation. For results to be reviewable and traceable, testers need an exploration goal and must record what was learned, the tests performed, collected evidence, and open questions.

## 1. What is exploratory testing?

Exploratory testing is a testing approach in which the tester actively explores the system while simultaneously designing and executing tests based on information gathered during interaction.

An exploration cycle typically takes the form:

1. Ask a question or form a hypothesis about product behavior.
2. Choose actions and data to test the hypothesis.
3. Execute on an appropriate system or environment.
4. Observe results and collect evidence.
5. Compare against requirements, business rules, reasonable expectations, or known behavior.
6. Record what was learned, risks, and unclear points.
7. Choose the next direction of exploration.

These steps are not a one-pass linear process. The result at step 4 may immediately prompt the tester to ask a new question.

### 1.1. Three activities running in parallel

<box border radius="lg" padding={3} gap={3}>
  <title size="lg">Exploration Loop</title>
  <box background="rgba(59,130,246,0.10)" radius="md" padding={3} align="center">
    **LEARNING**

    <text color="secondary" size="sm">Understand product, users, data, rules, and risks</text>
  </box>
  <box align="center">
    <icon name="arrow-down-up" color="secondary" size="lg"/>
  </box>
  <box background="rgba(16,185,129,0.10)" radius="md" padding={3} align="center">
    **TEST DESIGN**

    <text color="secondary" size="sm">Ask questions, select data, actions, and verification method</text>
  </box>
  <box align="center">
    <icon name="arrow-down-up" color="secondary" size="lg"/>
  </box>
  <box background="rgba(245,158,11,0.10)" radius="md" padding={3} align="center">
    **EXECUTION**

    <text color="secondary" size="sm">Interact, observe, compare, and gather evidence</text>
  </box>
  <text color="secondary" size="sm" textAlign="center">Execution outcomes generate new information for the next learning and design cycle.</text>
</box>

- **Learning:** understanding goals, users, terminology, processes, data structures, integrations, limits, and actual behavior.
- **Test design:** deciding what to test, why, with what data, through what actions, and on what basis to evaluate results.
- **Test execution:** interacting with software, observing behavior, verifying results, and saving evidence.

There are no rigid boundaries among the three activities. When an action produces an unexpected outcome, the tester simultaneously learns something new, adjusts design, and executes the next test.

### 1.2. Short example

When exploring a shipping address change feature:

- The tester learns that a paid order still allows changing the address before warehouse picking.
- From that information, the tester designs a test changing the address in the paid-but-unpicked state.
- During execution, the system updates the address on screen, yet the waybill still keeps the old address.
- The tester discovers a new question: at what point should the address be synced to the shipping service?
- The next test focuses on sync events, retries, and waybill state.

If the tester only followed a pre-written script without adjusting when discovering a contradiction, the synchronization issue might be missed.

## 2. Exploratory testing is not ad hoc clicking

Exploratory testing is often misunderstood as opening an app and clicking randomly. In reality, a good exploration session has a goal, scope, hypotheses, strategy, and sufficient notes so others understand what the tester did.

| Approach | Characteristics | Limitations or value |
|---|---|---|
| Exploratory testing | Learn, design, and execute concurrently; adapt based on evidence | Flexible and uncovers issues outside pre-planned scripts |
| Ad hoc testing | Actions with little planning, often without clear goals or notes | May find bugs by chance, but hard to repeat and assess scope |
| Scripted testing | Executes pre-defined steps and expected results | Consistently repeatable, suited for regression and known rules |
| Random testing | Selects inputs or actions randomly using a defined generator | Can broaden input space, but needs an oracle and seed to explain results |

Exploratory testing can use test cases, checklists, prepared data, and automation tools. The distinguishing point is that the tester actively learns from results and adapts tests rather than only executing a fixed sequence of steps.

### 2.1. Structured yet not rigid

A structured exploration session typically defines:

- Objective or question to answer.
- Functional and environmental scope.
- Prioritized risks or hypotheses.
- Duration or work boundary.
- Data and accounts to use.
- Evidence to record.
- Stop or pivot conditions.

Structure keeps scope under control and makes results explainable. Flexibility allows the tester to change direction when new information emerges.

### 2.2. When to choose exploratory testing?

Exploratory testing is especially useful when:

- Features are new or heavily changed with sparse documentation.
- Requirements contain ambiguities or multiple interpretations.
- There are many interactions across data, roles, states, and systems.
- The team needs to quickly understand risks before writing a regression suite.
- Defects are hard to reproduce or appear only in realistic action sequences.
- Usability, error messages, and less-predicted flows need evaluation.
- A feature has many configurations that fixed scripts do not yet cover.

Exploratory testing does not replace repeatable testing for stable rules, regression testing, or compliance requirements needing quantitative criteria evidence.

## 3. Relationship between learning, design, and execution

The relationship among the three activities is a feedback loop. Each activity feeds inputs into the other two.

### 3.1. Learning guides design

Testers need enough context to choose meaningful tests:

- What goal is the user trying to achieve?
- Which business conditions govern behavior?
- Which data carries special significance?
- Which states allow or forbid an action?
- Which component supplies data and which is the authoritative source?
- Which behaviors could cause harm if wrong?
- Which assumptions are unconfirmed?

For example, before testing payments, a tester needs to know a transaction can be in PENDING, SUCCEEDED, FAILED, or EXPIRED; callbacks may arrive late or duplicated; and at which step an order is confirmed. Without understanding these states, choosing high-value tests is difficult.

### 3.2. Test design generates new learning questions

Designing a test often reveals missing information. For example:

- If a customer changes quantity after applying a voucher, is the voucher recalculated?
- If the login session expires during payment, does a pending transaction continue?
- If two staff members edit the same record concurrently, how does the system resolve conflict?
- If the inventory service responds slowly, does the order remain in a pending state?

New questions identify what must be discussed with the product owner, developer, or domain expert before concluding a behavior is a defect.

### 3.3. Execution verifies hypotheses and updates the model

Execution results can:

- Confirm a hypothesis.
- Refute a hypothesis.
- Show the hypothesis lacks conditions.
- Reveal behavior differing across environments.
- Generate further questions about states, data, or integrations.

Testers must update notes and adjust subsequent tests. Do not cling to the original plan when new evidence shows it rested on a wrong assumption.

### 3.4. Feedback loop

~~~mermaid
flowchart TD
    L["Learn: understand product and risks"] --> Q["Ask questions / form hypotheses"]
    Q --> D["Design test and oracle"]
    D --> E["Execute on environment"]
    E --> O["Observe and collect evidence"]
    O --> A{"Did known understanding change?"}
    A -->|Yes| U["Update understanding, risks, and scope"]
    A -->|No| N["Record results and gaps"]
    U --> Q
    N --> Q
    N --> R["Synthesize, report, and decide next steps"]
~~~

The diagram emphasizes that learning does not happen only at the start of a session. It continues throughout execution and result analysis.

## 4. Building goals and charters for an exploration session

A **test charter** describes what to explore and why. A charter is not a detailed step list; it sets boundaries and focus so testers can design appropriate tests themselves.

### 4.1. Components of a charter

A charter can include:

| Component | Question to answer |
|---|---|
| Objective | What do we want to learn or verify? |
| Scope | Which features, flows, or components are tested? |
| Risks | What could cause severe consequences? |
| Perspective | Which user roles or scenarios are tested? |
| Data | Which accounts, records, and states are needed? |
| Environment conditions | Which build, configuration, dependencies, and devices? |
| Exploration direction | Questions or heuristics to try |
| Evidence | Which logs, screenshots, requests, responses, or data to save? |
| Limits | Duration, out-of-scope items, and stop conditions |

A charter should be specific enough to prevent wandering, yet open enough for testers to react to what they just learned.

### 4.2. Example charter

**Charter EX-CHK-01 — Explore cart changes before checkout**

- Objective: investigate whether cart and totals stay consistent when users change items, quantities, and vouchers.
- Scope: cart page, pricing API, and order creation step.
- Risks: wrong totals, misapplied vouchers, improperly held inventory.
- Perspectives: logged-in customer, guest customer, and customer with a voucher.
- Exploration direction: add/remove items, change quantities, reload page, open two tabs, swap vouchers, let session expire.
- Evidence: request/response, displayed prices, server-side total, order record, and inventory reservation.
- Limits: one 60-minute timeboxed session; no real transactions.

### 4.3. A charter is not a commitment to full coverage

A charter focuses on one objective and set of risks. It does not claim an entire feature has been tested. If discovered scope is broader than expected, record the expansion and rationale, or create a follow-up charter.

## 5. Preparing before an exploration session

Good preparation reduces time spent troubleshooting environment issues and improves evidence quality.

### 5.1. Understand the product and scope

Before starting, review:

- Business goals and target users.
- Requirements, acceptance criteria, and existing decisions.
- Recent changes and affected areas.
- Relevant architecture or integration diagrams.
- Past defects and prior incident hotspots.
- Known limitations of the test environment.

There is no need to read every product document. Find enough information to frame hypotheses and risks in the charter.

### 5.2. Prepare environment and data

Check:

- Application build or version.
- Configuration and feature flags.
- Accounts, roles, and tenants.
- Baseline data and initial states.
- Dependencies or sandboxes.
- Tools to observe logs, network, events, and database per granted access.
- How to restore data after testing.

If using shared data, avoid disrupting others' sessions. For actions with side effects such as payments, sending emails, or creating waybills, prefer sandboxes or controlled test data.

### 5.3. Confirm test conditions

If the environment is unstable or a dependency is unavailable, note it clearly before interpreting results. An environment timeout is not necessarily a product defect. Gather evidence to distinguish functional defects, configuration errors, and infrastructure issues.

## 6. Choosing heuristics and exploration directions

A **heuristic** is a guiding rule or way of asking questions that helps testers explore purposefully. Heuristics are not business rules and do not generate expected results by themselves. They broaden perspectives when documentation is incomplete.

### 6.1. Exploring by business flow

Follow a user goal end-to-end:

- Start from the initial state.
- Execute the main flow.
- Modify data mid-way.
- Try going back or continuing from atypical states.
- Verify final results in the authoritative data source.

This works well for flows such as registration, ordering, approval, refunds, or profile management.

### 6.2. Exploring by data

Ask questions about data shapes:

- Empty, missing, null, or default values.
- Minimum, maximum, and near-boundary values.
- Unicode, Vietnamese diacritics, whitespace, and very long strings.
- Duplicate, non-duplicate, or nonexistent references.
- Stale data, expired data, and data changing between steps.
- Decimals, rounding, timezones, and formatting.

Equivalence partitioning and BVA can be used to craft intentional data groups, then explore unclear interactions.

### 6.3. Exploring by state

Examine:

- Initial and final states.
- Permitted actions in each state.
- Disallowed actions.
- Repeated state transitions.
- Cancel, undo, expire, and recovery.
- Concurrent operations or late-arriving events.

A useful question is: "What happens if the user goes back to a previous step after the system has already recorded the current step?"

### 6.4. Exploring by role and permissions

Try the same action with different roles:

- Data owner.
- Non-owner in the same tenant.
- User in another tenant.
- User with read-only access without edit rights.
- Administrator.
- Locked account or user with newly revoked permissions.

Check both the UI and API. Hiding a button in the UI does not prove the backend rejects unauthorized actions.

### 6.5. Exploring by integration

Focus on boundaries between components:

- Malformed or incomplete requests.
- Timeouts, retries, and duplicates.
- Late or out-of-order events.
- Unsynchronized data.
- Dependency going down and recovering.
- Technical success response when business processing is incomplete.

This direction is valuable for distributed systems or multi-service workflows.

### 6.6. Using tours for systematic exploration

"Tours" can organize perspectives:

| Tour | How to explore | Example question |
|---|---|---|
| Feature tour | Walk through each feature group | What does each button and primary action do? |
| Data tour | Follow a record from creation to deletion/archival | Where does data change and how long is it kept? |
| Role tour | Use different identities and permissions | Who can view, edit, approve, or export data? |
| Error tour | Deliberately trigger failure conditions | How does the system recover when a dependency fails? |
| Time tour | Try expiration, waiting, retries, and late actions | How do results change when timing shifts? |
| UI tour | Explore navigation, display, and accessibility | Where might users get lost, confused, or fail to finish? |

Tours help bound exploration, yet every session still needs a charter and concrete questions.

## 7. Designing tests during exploration

Once a question exists, the tester picks a small test sufficient to distinguish hypotheses. Each test should have a goal and an observable outcome.

### 7.1. From question to test

Example question: "Is the voucher recalculated when the user reduces product quantity?"

- Hypothesis H1: total and voucher recalculate for the new quantity.
- Hypothesis H2: voucher keeps the old value until page reload.
- Data: product with known price, voucher with quantity/total conditions.
- Actions: apply voucher, reduce quantity, observe total, and inspect pricing API call.
- Oracle: confirmed voucher formula and conditions.
- Evidence: UI, API response, stored value, and pricing calculation log.

If results match neither hypothesis, investigate further instead of immediately logging a defect.

### 7.2. Varying one factor when isolating cause

When a test yields an unexpected result, keep other factors stable and vary one factor at a time to pinpoint cause. This helps distinguish:

- Data defects.
- State defects.
- Role defects.
- Configuration defects.
- Operation-order defects.
- Dependency defects.

During exploration, you sometimes vary multiple factors together to test an interaction. When doing so, note the combination and run isolated tests afterward to pinpoint what caused the behavior.

### 7.3. Using small, observable tests

A small action makes results easier to interpret. If a 20-step sequence yields a wrong result, finding the faulty step is harder. Break sequences into checkpoints and record states after key steps.

This does not mean every test must have only one action. Workflows requiring long sequences must still preserve the sequence; simply add observation points and evidence at key milestones.

## 8. Oracles in exploratory testing

A **test oracle** is the basis for judging whether observed results are right or wrong. Exploratory testing often encounters incomplete requirements, so oracle selection requires care.

### 8.1. Oracle sources

You can use:

- Approved requirements and acceptance criteria.
- Business rules and policies.
- API contracts or event schemas.
- Data invariants.
- Confirmed behavior in previous versions.
- Similar behavior in related features.
- Security, accessibility, or formatting standards.
- User expectations confirmed by product owner or domain expert.

Oracle sources should have clear reliability. Behavior in an older version is not automatically right if rules have changed.

### 8.2. When no clear oracle exists

If correct behavior is unknown, testers can record:

- What was observed.
- Hypothesis on expected result.
- Missing information source.
- Impact if current behavior is wrong.
- Person or role needed to confirm.

Do not turn personal preference into a defect. For example, an alert shown in a different position than the tester expected is an issue only if UI, usability, or requirement criteria apply.

### 8.3. Invariant-based oracles

An invariant is a condition that must always hold within a defined scope. For example:

- Order total is non-negative.
- One transaction reference must not be recorded as two successful transactions.
- Users cannot read data outside their tenant.
- Reserved quantity does not exceed reservable inventory.
- A canceled order must not continue along the normal shipping flow.

Invariants are useful when not every exact result is known upfront, yet violated conditions can still be identified.

### 8.4. Cross-checking and metamorphic oracles

When exact reference results are hard to determine, relationships across multiple runs can be used:

- Calculating cart total before and after reload must be consistent if data did not change.
- Running the same query with different parameter orders must yield equivalent results if the API specifies order independence.
- Resending the same idempotency key produces no extra side effects.
- Adding a positively priced item must increase the pre-discount subtotal accordingly.

These are verification relations, not replacements for business rules. Confirm applicability conditions before concluding.

## 9. Note-taking during an exploration session

Notes are essential to turn flexible activity into work that can be reviewed and continued. Without notes, other testers cannot tell what was tried, what data was used, or how to reproduce an issue.

### 9.1. What to record

- Session charter or objective.
- Time, tester, and environment.
- Build, configuration, and feature flags.
- Accounts, roles, tenants, and baseline data.
- Questions or hypotheses.
- Actions in sequence.
- Observed results and expected results.
- Evidence: screenshots, videos, requests, responses, logs, events, or record IDs.
- Defects or suspicious observations.
- What was learned and new questions.
- Untested, blocked, or pending-confirmation scope.

Recording every single click is unnecessary. Record enough to explain tests, reproduce issues, and assess exploration depth.

### 9.2. Separating facts, interpretations, and hypotheses

Example:

- **Fact:** after reducing quantity from 3 to 2, the UI still displays the old total.
- **Interpretation:** the UI may not have refreshed pricing state.
- **Hypothesis:** the pricing API was not re-invoked after reducing quantity.
- **Verification step:** inspect network request and response after reducing quantity.

Separating these four items prevents reporting a hypothesis as proven fact.

### 9.3. Session note template

| Field | Content |
|---|---|
| Session ID | Unique session identifier |
| Charter ID | Exploration objective |
| Tester | Executor |
| Date / Duration | Timestamp and timebox |
| Build / Environment | Version and environment |
| Data / Accounts | Data and identities used |
| Question / Hypothesis | Question or hypothesis |
| Actions | Key actions |
| Observed result | Actual outcome |
| Expected / Oracle | Basis for evaluation |
| Evidence | Links or evidence IDs |
| Findings | Defects, risks, or items needing confirmation |
| Learning | Newly gained understanding |
| Follow-up | Next test or question |

## 10. Session-based test management

**Session-based test management (SBTM)** is a way of organizing exploratory testing into timeboxed sessions with charters and notes. SBTM balances flexibility with progress tracking.

### 10.1. Structure of a session

A session can last 45–90 minutes depending on scope and complexity. There is no mandatory duration for every project.

- **Setup:** verify build, environment, and data.
- **Charter review:** confirm objective and risks.
- **Exploration:** learn, design, and execute tests.
- **Note taking:** record actions, evidence, and findings.
- **Debrief:** summarize learnings, coverage, issues, and next steps.

### 10.2. Illustrative time allocation

| Activity | Suggested duration in a 60-minute session |
|---|---:|
| Setup and data confirmation | 5 minutes |
| Read charter and pick direction | 5 minutes |
| Exploration | 35 minutes |
| Recording, reproducing, and gathering evidence | 10 minutes |
| Debrief | 5 minutes |

This allocation is a reference. For complex defects, reproduction may take longer. If a session must be extended, note the reason and adjust scope.

### 10.3. Post-session debrief

After each session, answer:

- How far was the charter objective addressed?
- What was learned?
- Which risks were tested?
- Are there defects to report?
- Were any hypotheses refuted?
- What open questions or dependencies remain?
- Should we continue with another exploration session, scripted test cases, or a requirement change?

A debrief is not just a bug count report. It helps the team decide next steps based on evidence.

## 11. Relationship with structured test design techniques

Exploratory testing and specification-based testing are not mutually exclusive. Structured techniques provide starting points; exploration tests assumptions, interactions, and gaps that specifications leave undescribed.

| Technique | How to use in exploration |
|---|---|
| Equivalence partitioning | Pick representatives for data classes and test whether behavior is truly equivalent |
| Boundary value analysis | Explore immediately below, at, and immediately above thresholds |
| Decision tables | Use conditions and rules to find unclarified combinations |
| State transitions | Try valid, invalid, repeated, late actions and unusual state transitions |
| Pairwise / t-way | Systematically pick parameter combinations when testing all is impossible |
| Risk-based testing | Prioritize charters and tests by consequence, likelihood, and detectability |
| Data-flow testing | Track data across steps where it is created, transformed, and used |
| Structural coverage | Use node, branch, or condition reports to find unexecuted code areas |

### 11.1. Using structured techniques to ask questions

For example, a decision table governs changing addresses based on order status, payment status, and picking status. Exploratory testing can:

- Try each known rule.
- Look for unspecified combinations.
- Check how the system responds when state data is inconsistent.
- Observe side effects on the shipping service.
- Ask the product owner for expected outcomes when two conditions conflict.

Structured techniques establish scope; exploration tests assumptions and clarifies unknowns.

### 11.2. Turning findings into regression tests

When exploratory testing uncovers a defect:

1. Reproduce the issue with specific data and steps.
2. Identify the minimal trigger condition.
3. Record the expected result from confirmed requirements or decisions.
4. Create a stable test case to protect behavior after the fix.
5. Add the test to an appropriate suite and link the defect.
6. Retain the charter if broader exploratory risks remain.

Not every action in a session needs to become a regression test. Prioritize important findings, stable rules, and flows at risk of regression.

## 12. Discovering, reproducing, and reporting defects

An unusual observation becomes a high-quality defect only with evidence, reproduction conditions, and an evaluation basis.

### 12.1. Distinguishing defects from questions

| Record type | Meaning | Action |
|---|---|---|
| Confirmed defect | Behavior violates known requirement or rule | File bug with evidence |
| Suspicion | Signs of anomaly without sufficient proof | Design verification test |
| Question | Unspecified behavior or rule | Ask authorized stakeholder |
| Improvement idea | Suggestion to improve UX or usability | Record separately for evaluation |
| Environment issue | Issue caused by environment or dependency | Verify and route to responsible team |

### 12.2. Contents of a bug report

- Title describing incorrect outcome.
- Environment, build, and configuration.
- Preconditions and data.
- Minimal reproduction steps.
- Expected result and oracle source.
- Actual result.
- Reproduction frequency.
- Impact severity and data scope.
- Screenshots, video, request/response, logs, and correlation ID.
- Related Session ID and Charter ID.

### 12.3. Minimizing steps to reproduce

When finding a bug in a long sequence:

1. Keep relevant data and states.
2. Drop unnecessary actions.
3. Try reproducing from a state closer to the failure.
4. Vary one factor at a time to find the trigger condition.
5. Confirm the issue still occurs with the minimal sequence.
6. Record required conditions versus incidental ones.

A bug report with short steps, defined data, and clear evidence helps developers investigate faster.

## 13. End-to-end example: exploring an order payment workflow

Suppose a product has this workflow:

1. Customer creates a cart.
2. System calculates total and applies voucher.
3. Customer selects payment method.
4. Payment service creates a transaction.
5. Provider sends a callback.
6. Order service updates status.
7. Notification service sends a notification.

### 13.1. Objective and risks

The exploration objective is to understand whether totals, transactions, and order statuses remain consistent when users alter data or the provider responds unusually.

Key risks:

- Charging the wrong amount.
- Applying vouchers under wrong conditions.
- Recording payment twice.
- Confirming an order when the transaction has not succeeded.
- Late callbacks overwriting newer states.
- Notifications not reflecting true state.
- Inventory held or released incorrectly.

### 13.2. Charter

**EX-PAY-01 — Explore payment consistency**

- Scope: cart, payment intent creation, callbacks, and order status.
- Perspectives: customer with voucher, customer without voucher, and locked account.
- Data: order with known total, voucher with threshold, supported payment methods.
- Dependencies: payment provider sandbox and notification test sink.
- Exploration direction: edit cart before/after creating transaction; send success, failure, duplicate, and late callbacks; reload page; open two sessions.
- Oracle: pricing rules, payment contract, and order state model.
- Evidence: orderId, paymentId, eventId, request/response, ledger, and notification records.

### 13.3. Sample exploration sequence

| Turn | Question | Test | Learning or next direction |
|---|---|---|---|
| 1 | Does total update after changing quantity? | Create cart, apply voucher, reduce quantity | Re-check voucher conditions and pricing API |
| 2 | Does payment intent use the new total? | Create intent after editing cart | Compare amount in intent against order total |
| 3 | Does a duplicate callback record twice? | Send same eventId twice | Check idempotency and side effects |
| 4 | Failure callback arrives after success callback? | Send success then late failure | Check final-state precedence rules |
| 5 | Order canceled while payment is pending? | Create pending transaction then cancel order | Verify handling of late-arriving transactions |
| 6 | Do notifications match status? | Monitor events and notification sink | Check content, recipient, and send timing |

Each turn can spawn more questions. For example, if a duplicate callback creates no duplicate payment record yet sends two emails, the next exploration scope shifts to notification service deduplication.

### 13.4. Recording a sample finding

**Observation:** after the provider sends the same success callback twice, the order remains CONFIRMED, yet the notification sink records two confirmation notifications.

**Hypothesis:** Payment service handled idempotency, but Notification service did not deduplicate by event ID or order event.

**Verification test:**

- Save event ID and correlation ID.
- Resend the same callback.
- Count emitted OrderConfirmed events.
- Check notification records by event ID and order ID.
- Repeat with a callback having a different event ID yet the same transaction reference per contract.

**Expected result to confirm:** one confirmation notification for a single business event, per approved notification policy.

If policy allows multiple notifications across different channels, distinguish per-channel notification counts from duplicate notifications. Do not conclude a defect solely from total count.

### 13.5. Turning the finding into a scripted test

Once deduplication rules are confirmed, create a regression test:

- Preconditions: order in PENDING_PAYMENT, valid payment intent.
- Action: send success callback with fixed event ID twice.
- Expected: one successful transaction, order CONFIRMED, one confirmation event per contract, and no duplicate notifications.
- Evidence: payment ledger, order state, event log, and notification record.

The exploration session uncovered the risk; the fixed test protects the clarified rule.

## 14. Working in pairs and groups

Exploratory testing can be conducted by one tester or multiple people exploring together.

### 14.1. Pair testing

In pair testing:

- One person drives the application or tools.
- The other observes, asks questions, takes notes, and suggests test directions.
- The two rotate roles.
- Both agree on oracles and evidence before filing defects.

This practice is useful when products are complex or require combining domain and technical knowledge. Avoid letting one person merely click while the other disengages from reasoning.

### 14.2. Mob testing

Mob testing has multiple people exploring one goal together, usually with one driver at a time. The group can include testers, developers, product owners, and domain experts.

Benefits:

- Clarifying rules immediately within the session.
- Combining diverse perspectives.
- Catching misaligned assumptions.
- Sharing ways to reproduce and observe defects.

A facilitator, clear objective, and shared notes are needed to avoid unfocused discussion.

### 14.3. Splitting charters by risk

If multiple testers work concurrently, divide charters by risk or perspective, for example:

- One person explores permissions and tenants.
- One person explores data and boundary values.
- One person explores callbacks, retries, and synchronization.
- One person explores usability and error messages.

Charters must avoid data conflicts or operating on the same account if the environment does not support parallel execution.

## 15. Measuring and evaluating exploration session quality

Exploratory testing is hard to evaluate solely by test case counts or bug counts. Look at scope, evidence quality, and new information generated by the session.

### 15.1. Useful metrics

- Number of charters completed or partial.
- Risks explored and remaining level.
- Rules or assumptions confirmed.
- Confirmed defects and severity.
- Open business questions.
- Proportion of reproducible findings.
- Time from discovery to sufficient evidence.
- Unexplored areas and reasons.
- Regression tests created from key findings.

Do not use bug count as the sole metric. A session finding few bugs yet clarifying a major risk, confirming an oracle, and uncovering requirement gaps can still create high value.

### 15.2. Evaluating note quality

A session with good notes lets others:

- Understand the objective.
- Know the build, environment, and data.
- See what the tester did.
- Distinguish observations from hypotheses.
- Reproduce defects.
- Understand what was learned and next steps.

If notes only say "tested payments, no bugs found," the team cannot assess scope or confidence level.

### 15.3. Coverage in exploratory testing

No single percentage represents every exploration session. Coverage can be tracked by:

- Features and business flows.
- Roles and permission scopes.
- States and state transitions.
- Data classes and boundary values.
- Integrations and dependencies.
- Risks and hypotheses.
- Node/branch or structural metrics when corresponding targets exist.

Clearly define each scope. Do not add heterogeneous figures into a meaningless overall coverage percentage.

## 16. Limitations and risks of exploratory testing

Exploratory testing is valuable, yet does not solve every problem by itself.

### 16.1. Dependence on tester skill and knowledge

Two testers may explore different directions based on experience. This creates diverse perspectives but also makes results hard to compare without charters and notes.

Mitigations:

- Share domain knowledge.
- Use charters and heuristics.
- Record assumptions.
- Pair or cross-review.
- Create regression tests for important confirmed rules.

### 16.2. Hard to repeat if data is not recorded

A defect may depend on state, timing, or action order. Without saved data and evidence, testers may be unable to reproduce it.

Record:

- Object and account IDs.
- Timestamps and timezone.
- Requests/responses.
- Event IDs and correlation IDs.
- Configuration and feature flags.
- Steps and before/after states.

### 16.3. Risk of missing mandatory verification requirements

Flexible exploration does not guarantee every acceptance criterion was checked. Mandatory requirements, legal rules, or release gates need separately traced and confirmed tests.

### 16.4. Hard to create expected results when requirements are vague

When oracles are unclear, testers can record questions and risks, but should not unilaterally judge behavior right or wrong. Decisions from authorized stakeholders are required.

### 16.5. Cost and time can be unpredictable

A new finding can expand scope. Timeboxes and charters keep sessions controlled, while debriefs decide whether follow-up sessions are needed.

## 17. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Starting without an objective | Aimless actions, hard to evaluate outcomes | Write a charter or exploratory questions |
| Treating exploratory testing as random clicking | No strategy or evidence | Use heuristics, risks, and notes |
| Learning only at the start of a session | Missing new information from execution | Update hypotheses after every finding |
| Sticking to plan despite changing evidence | Continuing tests on wrong assumptions | Adjust exploration direction with recorded reasons |
| Not identifying an oracle | Confusing preferences with defects | Use requirements, invariants, or business confirmation |
| Recording only bug counts | Missing learning value and residual risks | Debrief by objective, evidence, and questions |
| Not saving data and environment | Hard to reproduce | Record build, config, account, IDs, and logs |
| Mixing observations with hypotheses | Reporting unfounded conclusions | Separate facts, interpretations, and hypotheses |
| Not converting key findings into regression | Defects may recur | Create fixed tests once rules are confirmed |
| Using exploratory testing to replace all scripted tests | Hard to ensure mandatory requirements are checked | Combine exploration with traceable scripted tests |
| Running in parallel on shared data | Noisy or interfering results | Isolate accounts and data |
| Skipping session summary | Team does not know what was learned | Debrief and define follow-ups |

## 18. Exploratory testing record templates

The following templates can standardize recording.

### 18.1. Test charter

| Field | Content |
|---|---|
| Charter ID / Title | Identifier and objective name |
| Product / Feature | Product or feature |
| Mission | What to learn or verify |
| Risks | Prioritized risks |
| Scope | In-scope areas |
| Out of scope | Untested areas |
| Personas / Roles | Roles and perspectives |
| Data | Data and states to prepare |
| Environment | Build, config, dependencies |
| Heuristics | Exploration directions |
| Oracle | Basis for evaluating results |
| Timebox | Expected duration |
| Evidence | Proof to collect |

### 18.2. Session report

| Field | Content |
|---|---|
| Session ID | Session identifier |
| Charter ID | Executed charter |
| Tester / Pair | Participants |
| Start / End | Timestamps |
| Build / Environment | Version and environment |
| Work completed | Explored directions |
| Findings | Defects and suspicious points |
| Learning | New information |
| Coverage notes | Explored and unexplored areas |
| Blockers | Dependencies or blocking conditions |
| Open questions | Unconcluded questions |
| Follow-up | Next session or tests |

### 18.3. Exploration note

~~~text
Session: EX-PAY-01-S02
Charter: EX-PAY-01
Build: test-build-245
Environment: payment-sandbox

Question:
Does a duplicate success callback create duplicate notifications?

Setup:
ORDER-1001 in PENDING_PAYMENT
PAYMENT-1001 in pending state
Event ID: EVT-9001

Actions:
1. Send success callback EVT-9001.
2. Wait for order to transition to CONFIRMED.
3. Resend the same callback EVT-9001.
4. Check payment ledger, event log, and notification sink.

Observed:
Order has only one CONFIRMED state.
Notification sink has two confirmation records.

Interpretation:
The notification consumer may be processing duplicate events.

Next:
Check event ID at the consumer and verify deduplication policy.
~~~

### 18.4. Connecting to scripted test cases

| Finding ID | Rule / Requirement | Test Case ID | Regression suite |
|---|---|---|---|
| FIND-PAY-01 | One callback does not create duplicate transactions | TC-PAY-IDEMP-01 | Payment integration |
| FIND-PAY-02 | Notifications are not sent twice per policy | TC-NOTI-DEDUP-02 | Notification integration |
| FIND-ORD-03 | Expired orders are not confirmed by late callbacks | TC-ORD-LATE-03 | Order lifecycle |

IDs are examples. Projects should use agreed naming conventions.

## 19. Checklist before, during, and after a session

**Before the session**
- Does the charter have a clear objective and risks?
- Are build, environment, and dependencies ready?
- Are accounts, roles, and data in the right state?
- Are there oracles or sources needing confirmation?
- Is there a way to collect evidence and restore data?

**During the session**
- Does each test have a question or hypothesis?
- Are key actions and results recorded?
- Are observations, interpretations, and hypotheses separated?
- When new information appears, is exploration direction adjusted?
- Are necessary IDs, timestamps, requests, responses, and logs saved?
- Are side effects and data states checked?

**After the session**
- How far was the charter objective addressed?
- What was learned and what remains unclear?
- Are defects reproducible with minimal steps and data?
- Are oracles and expected results substantiated?
- Have residual risks been recorded?
- Which findings need to become regression tests?
- Is a follow-up charter or business decision needed?

## 20. Conclusion

Exploratory testing is a testing approach in which learning, test design, and execution occur concurrently. Testers understand the product and risks, ask questions, pick tests, observe results, and update their understanding and exploration direction. This approach is especially helpful when requirements are incomplete, systems have many interactions, or actual behavior is hard to predict entirely from fixed scripts.

For exploratory testing to produce evaluable outcomes, it needs a charter, oracles, defined data and environment, clear notes, and a post-session debrief. Techniques such as equivalence partitioning, BVA, decision tables, state transitions, pairwise, and risk-based testing help guide exploration; key findings must be reproduced, rules confirmed, and turned into appropriate regression tests. When the learn–design–execute loop is maintained with evidence and traceability, teams both uncover issues and improve product understanding and test strategy quality.
