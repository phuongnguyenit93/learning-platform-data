# Error Guessing from Defect History and Domain Knowledge

In **VALIDATION_TESTING_TEST_DESIGN**, techniques such as equivalence partitioning, boundary value analysis, and decision tables help systematically turn known rules into test cases. However, specifications do not always describe every way a system can fail. Defects often appear in places where documentation is unclear, integrations behave differently, data is unusual, or scenarios occur that the team has previously encountered in similar products.

Error guessing is an experience-based test design technique for predicting defects that are likely to occur, then creating tests to find or prevent them. Defect history, operational incidents, user feedback, domain knowledge, and architectural knowledge can all provide clues. This technique complements specification-based testing: it helps raise questions in areas where requirements may be incomplete.

After this lesson, learners can:

- Explain error guessing and distinguish it from specification-based testing or random testing.
- Leverage defect history and incidents to identify areas with a risk of recurrence.
- Use domain and architectural knowledge to predict failure scenarios.
- Turn defect hypotheses into test cases with clear inputs, actions, and expected results.
- Prioritize hypotheses by impact, likelihood, and exposure.
- Combine error guessing with equivalence partitioning, boundary values, decision tables, and state models.
- Record evidence, assumptions, results, and regression links for reuse.

## 1. What is error guessing?

Error guessing is the practice where testers use knowledge and experience to predict:

- Which inputs may cause the system to process incorrectly.
- Which states or event sequences are likely to expose defects.
- Which integrated components may disagree.
- Which business rules are prone to misunderstanding or incomplete implementation.
- Which environmental conditions may alter behavior.

For example, if history shows the system previously miscalculated shipping fees when an order was edited after payment, a tester can predict a similar defect when changing the address, quantity, or delivery method after order creation. From that hypothesis, they design tests checking the total amount, fee, payment status, and delivery record after each update.

Error guessing is not unfounded guesswork. A good hypothesis should indicate:

1. The clue or experience leading to the suspicion.
2. The condition that may trigger the defect.
3. The incorrect behavior that may occur.
4. The evidence to observe in order to confirm or refute the hypothesis.

This technique is often highly valuable when requirements do not fully describe error cases, the system has operational history, or the team deeply understands the processes and data of the business domain.

### How does error guessing differ from random testing?

Random testing selects data or actions without necessarily having a specific hypothesis. Error guessing selects cases based on reasoned indicators, such as past defects, recent changes, or known weak points.

For example:

- Random: enter an arbitrary string into the quantity field.
- Error guessing: enter a quantity of 0 because previously the system accepted 0 and created an empty order.
- Random: click the pay button multiple times.
- Error guessing: resend the same payment request after a timeout because history recorded transactions being charged twice when users retried.

Random testing remains useful for broad data exploration, but error guessing helps focus on substantiated risks.

### How does error guessing differ from specification-based testing?

Specification-based testing starts from requirements, acceptance criteria, or published rules. Error guessing starts from the question "where could the system go wrong?" based on evidence and understanding.

The two approaches should complement each other:

- Specifications indicate the expected correct behavior.
- Error guessing helps find special cases or gaps that specifications have not explicitly stated.
- When an important assumption is discovered, it must be confirmed with the requirement owner and the specification updated if needed.

## 2. Sources of clues for predicting defects

The quality of error guessing depends on the quality of input information. Do not rely solely on personal memory if the team can access recorded evidence.

### Defect history and defect tracking systems

This is the most direct source:

- Defect description, reproduction steps, and data causing the defect.
- First affected version and fixed version.
- Root cause or trigger condition.
- Related components, APIs, data tables, or flows.
- Tests that detected the defect and regression tests after the fix.
- Whether similar defects have appeared in other areas.

Do not read only the defect title. Descriptions of causes and fixes often suggest untested variants.

### Operational incidents and production data

Production incidents can point to scenarios hard to reproduce in a test environment:

- Timeouts, latency, or connection errors.
- Duplicate or out-of-order events.
- Resource exhaustion, growing queues, or stalled background jobs.
- Legacy data incompatible with new versions.
- Discrepancies between source and target systems.
- Configuration differences across environments.

Use sanitized or synthetic data in accordance with security policy. Do not put personal data or production secrets into tests without an approved mechanism.

### User feedback and support teams

Users often describe symptoms in business language rather than technical language:

- "I paid, but the order is still pending."
- "The discount code disappeared when I went back to the cart."
- "I received two confirmation emails for one transaction."
- "Today's report differs from the downloaded figures."

These descriptions may suggest state, synchronization, session persistence, calculation, or data export defects. Information must be verified and reproduced under controlled conditions before concluding the cause.

### Domain knowledge

People who understand the domain can predict cases rarely appearing in typical examples:

- Orders created right near a promotion's expiration time.
- Refund transactions after part of the goods has already been delivered.
- Corporate profiles changing tax IDs between two reconciliation periods.
- Users holding multiple roles or having permissions transferred while a login session is still active.
- Holidays, timezones, or accounting periods changing how deadlines are calculated.

These cases are often not purely technical defects. They arise when business rules have exceptions or time dependencies.

### Architecture and technical changes

Component diagrams, data flows, API contracts, deployment history, and recent changes help predict error-prone areas:

- Data converters between two formats.
- Caches or data replicas that may be stale.
- Queues and asynchronous consumers.
- Retry tasks or scheduled jobs.
- Schema, migration, or enum changes.
- Calculations duplicated across multiple services.
- Feature flag or access permission configurations.

A small change in a shared contract can affect many consumers. In that case, error guessing should expand along data paths and dependent parties.

### Defects from similar products or domains

Experience from other products can generate useful hypotheses, such as currency rounding errors, leap-day handling, large file uploads, or duplicate callbacks. However, behavior in another product must not be treated as evidence about the current system. Record this as a hypothesis to be verified.

## 3. Reading defect history to find recurring patterns

An isolated defect may just be a special case. Multiple defects of the same kind often point to a systemic weakness.

### Grouping defects

Defect history can be categorized by:

- Component or service.
- Business process.
- Data type and input type.
- State before and after the defect.
- Timing or event order.
- Root cause.
- Version or change that introduced the defect.
- Impact level and frequency.

For example, an "inconsistent order total" defect group may include:

- Shipping fee not updated when the address changes.
- Discount code applied twice when resending a request.
- Line-item rounding differing from order-total rounding.
- Reports using pre-tax values while invoices use post-tax values.

Looking at patterns helps recognize commonalities such as multiple places calculating totals, lack of a single source of truth, or non-atomic updates.

### Finding the root cause instead of only repeating reproduction steps

Once a defect is fixed, ask:

1. What condition actually caused the defect?
2. Why did existing tests not detect it?
3. Could the same cause exist in other endpoints or flows?
4. Which data, states, or event sequences have not been tried?
5. Which neighboring branches could the fix introduce regressions into?

For example, a defect caused by comparing dates in the server timezone could affect coupon expiration times, closing dates, and delivery schedules alike. A regression test that only repeats one specific date may not cover the common cause.

### Signs that test scope should be expanded

- The same type of defect appears across multiple versions.
- The same rule is implemented across multiple services.
- A defect recurs after being fixed.
- The test that found the defect depends on specific data or environment conditions.
- A recent change touched a shared component.
- An incident has high impact despite low occurrence probability.

## 4. Using domain knowledge to form defect hypotheses

Domain knowledge helps uncover conditions that technical documentation may not emphasize.

### Time and calendars

Common risks:

- Start or end dates right on the boundary.
- Different timezones between user, service, and database.
- Day or month transitions.
- Leap days and months with different numbers of days.
- Holidays or closing periods.
- Deadlines calculated in hours, calendar days, or business days.

Example hypothesis: a coupon code expires at 00:00 local time, but the service checks against UTC. Tests need to check moments immediately before, exactly at, and immediately after the expiration mark according to the confirmed time contract.

### Money, quantities, and rounding

Risks:

- Decimal numbers with more digits than currency precision.
- Line-item rounding differing from total rounding.
- Exchange rates changing between quote time and payment time.
- Partial or multiple refunds.
- Negative numbers, 0, or values exceeding limits.
- Inconsistent units of measure or currency units.

Example hypothesis: the displayed total and the amount sent to the payment gateway differ by one smallest currency unit because two components apply different rounding rules. Tests need to use data producing fractional remainders at rounding boundaries and compare all related values.

### Roles and permissions

Scenarios worth checking:

- Users with multiple roles.
- Permissions just revoked while a token is still valid.
- Users switching groups while a screen is open.
- Users accessing resources belonging to another organization.
- Inherited permissions or delegated permissions expiring.

Example hypothesis: a user has permissions revoked, yet an old session still allows downloading documents. Tests need to determine whether the system checks permissions at login, on every request, or according to a specified caching mechanism.

### Workflows and states

Scenarios:

- Actions submitted repeatedly.
- Events arriving late or out of order.
- Two people editing the same object concurrently.
- Canceling while payment or background processing is running.
- One step succeeding and the next step failing.
- An intermediate state lasting longer than expected.

Example hypothesis: a user clicks cancel while a successful payment callback is being processed. Tests need to determine the final state, financial impact, and how the system handles late-arriving events.

### Data and integrations

Scenarios:

- Referenced records do not exist or have been disabled.
- Optional fields omitted, null, or empty.
- A new enum sent to an old consumer.
- Duplicate or out-of-order data.
- One service saving successfully while another times out.
- Legacy data not meeting the new schema.

Example hypothesis: a new field is added to a message, but an old consumer rejects the entire payload. Tests need to verify the published compatibility policy for unknown fields.

## 5. From defect hypothesis to test case

A suspicion only becomes a useful test when it can be reproduced or verified with concrete evidence.

### Step 1: Record the clue

State the information source:

- Defect ID or incident ID.
- Verified user feedback.
- Recent change.
- Business rule or architectural weak point.
- Experience from a similar product.

### Step 2: Write a falsifiable hypothesis

Use the structure:

"When [condition or event], component [X] may [incorrect behavior], because [predicted cause or weakness]."

For example:

"When the same charge request is resent after a timeout with the same transaction code, the service may record two charges because the idempotency check is not applied to callback retries."

A hypothesis must be specific enough to design a test and determine evidence.

### Step 3: Identify trigger conditions

Record:

- Initial state.
- Input data.
- Timing or event sequence.
- Roles and permissions.
- Configuration or environmental conditions.
- External dependencies and how they are simulated.

### Step 4: Identify the predicted incorrect behavior

For example:

- Two charges occur instead of one.
- Total amounts do not match.
- Order status transitions incorrectly.
- Data is lost during format conversion.
- Unauthorized users can still access resources.
- The system fails to recover after a timeout.

### Step 5: Define the expected result and oracle

The expected result must be based on confirmed requirements or rules. The oracle is the evidence used to determine pass/fail, which may be:

- API response.
- Record state.
- Transaction count.
- Emitted events.
- Audit log.
- Calculation output.
- Behavior observable through the UI.

Do not use the defect hypothesis itself as the expected result. If the rule is unclear, record a question for confirmation instead of inventing behavior.

### Step 6: Create neighboring variants

After the primary reproduction test, create variants to test the scope:

- Values immediately below, exactly at, and immediately above the boundary.
- Varying one parameter while keeping others unchanged.
- Events sent once, repeatedly, and late.
- Users with permission, without permission, and with newly revoked permission.
- New, legacy, missing, or incomplete data.

### Step 7: Evaluate and save results

Record whether the test detected a defect, which environment was required, reproducibility, evidence, and its link to the original defect. If a hypothesis does not reproduce, do not necessarily delete it; it can be lowered in priority or have its unverified conditions clearly noted.

## 6. Hands-on example: duplicate charge defect on retry

Suppose defect history shows some payment requests were recorded twice after a client timed out and resent the request. The suspected cause is that the system does not handle idempotency consistently between the API and provider callbacks.

### Hypothesis

When the same payment request is resent with the same idempotency key, the system may create an additional transaction instead of returning the result of the previous processing.

### Test conditions

- A valid order is awaiting payment.
- The provider processed the first attempt, but the response back to the client timed out.
- The client resends the same request and the same idempotency key.
- Transaction count and total charged amount are observable.

### Test case

| Field | Content |
|---|---|
| Test ID | TC-EG-PAY-01 |
| Clue source | Historical defect about duplicate charge after retry |
| Objective | Verify duplicate requests do not create a second charge impact |
| Preconditions | Order ORD-200 awaiting payment; no prior charge exists |
| Data | amount = 500,000 VND; idempotency key = KEY-ORD-200 |
| Actions | Send request; simulate timeout after provider processed it; resend same payload and key |
| Expected | Only one successful charge; retry returns consistent result per contract; total charged amount does not increase a second time |
| Evidence | Transaction ID, charge record count, order status, retry response, and audit log |

### Extended variants

- Resend the same payload and same key multiple times.
- Send the same key with a different payload.
- Send the same payload with a different key.
- Success callback arrives twice.
- Failure callback arrives after a success callback.
- Two requests with the same key arrive nearly simultaneously.

Each variant tests a different aspect. Behavior when the same key has a different payload or conflicting callbacks arrive must be defined in the payment contract. Do not guess how it is handled.

## 7. Hands-on example: coupon expiration defect by timezone

Suppose support history records that coupon codes are sometimes accepted after expiration. The team suspects the UI displays local time while the service checks against UTC without proper conversion.

### Hypothesis

A coupon code may be applied after expiration because the expiration timestamp is compared in a timezone different from the one specified in policy.

### Confirm before testing

- Is the expiration deadline stored in UTC or local time?
- Is the expiration boundary inclusive of the exact timestamp?
- Does policy use an instant timestamp or a calendar date?
- Which timezone applies to the user and market?

If these points are unclear, expected results right at the boundary cannot be finalized.

### Illustrative test cases

| Test ID | Time relative to deadline | Expected under assumption of expiration at time T where T is no longer valid |
|---|---|---|
| TC-EG-EXP-01 | T minus 1 second | Accept if other conditions are valid |
| TC-EG-EXP-02 | Exactly T | Reject |
| TC-EG-EXP-03 | T plus 1 second | Reject |
| TC-EG-EXP-04 | Same UTC instant displayed in a different timezone | Consistent outcome for the same instant |
| TC-EG-EXP-05 | Time near local midnight transition | Apply confirmed date and timezone policy correctly |

This test combines error guessing from defect history with boundary value testing. History helps select the risk area; boundary values help identify the specific points to try.

## 8. Hands-on example: permission defect after role change

Suppose an incident shows a user could still view reports after their permission was revoked. The team suspects a permission cache or stale token has not been updated.

### Hypothesis

After report-viewing permission is revoked, an active session may continue accessing reports because the system only checks permissions at login.

### Test design

1. Create a user with report-viewing permission.
2. Log in and confirm access succeeds.
3. Revoke the permission via the administrative process.
4. Use the current session to resend the report-viewing request.
5. Log in to a new session and try again.
6. Check the audit log and returned data.

Expected results must follow policy:

- If permissions must take effect immediately, the current session must be rejected after revocation.
- If a cache delay is acceptable, the system must adhere to the specified validity window.
- The new session must reflect current permissions.
- Report content must not be returned once permission is no longer valid under policy.

Do not invent a permission revocation timeout. If requirements do not specify an effective window, clarify it before evaluating.

## 9. Prioritizing hypotheses by risk

Not every error guessing idea needs to become a test immediately. The number of hypotheses can be large, so select according to risk and evidence.

Each hypothesis can be evaluated along three dimensions:

- **Impact:** severity of damage if the defect occurs, such as financial loss, data exposure, wrong state, or service disruption.
- **Likelihood:** frequency or evidence of prior occurrence, complexity, and number of related changes.
- **Exposure:** number of users, transactions, services, or flows affected.

A low/medium/high scale can be used for each dimension. Scores only support ranking, not exact statistical probability.

| Hypothesis | Impact | Likelihood | Exposure | Suggested priority |
|---|---|---|---|---|
| Duplicate charge on retry | High | Has historical defect | Many transactions | Very high |
| Old permission remains valid after revocation | High | Has incident | Role-based users | Very high |
| Wrong UI label when optional field is empty | Low | Possible | Single screen | Low to medium |
| Coupon expires in wrong timezone | Medium to high | Has repeated feedback | Multi-timezone markets | High |

When prioritizing, also consider:

- Can the defect recur after recent changes?
- Do existing automated tests cover it?
- Is there a reliable way to observe the outcome?
- What is the cost of reproducing and preparing the environment?
- Can the risk be checked early at the API or component level?

If a defect has severe consequences, do not lower its priority merely because probability is low or it is hard to reproduce.

## 10. Combining error guessing with other test design techniques

Error guessing produces hypotheses and points of suspicion. Other techniques help turn hypotheses into a structured test suite.

### With equivalence partitioning

If defect history shows whitespace-only strings cause errors, separate classes for empty string, whitespace, valid string, and malformed string. Select a representative for each class according to expected behavior.

### With boundary value analysis

If defects occurred at quantity or deadline thresholds, test immediately below, exactly at, and immediately above the boundary. For combined boundaries, keep remaining variables valid to isolate constraints.

### With decision tables

If a defect occurs when multiple conditions are simultaneously true, build a decision table to test combinations. For example, a valid coupon code but an excluded product, or a user with permission but an expired transaction.

### With state models

If a defect depends on event order, model the initial state, event, guard, and target state. Try duplicate, late, canceled, or out-of-order events according to policy.

### With constrained combinatorial testing

If a defect depends on multiple parameters, use constrained pairwise to cover valid value pairs, then add high-risk combinations and negative tests violating constraints.

### With exploratory testing

Error guessing can lead to an exploratory testing session. Testers use hypotheses to guide actions, observe behavior, and update questions. When a defect or valuable path is found, turn the result into reproducible test cases and regression tests.

## 11. Using exploratory testing sessions to develop hypotheses

In some situations, full test cases cannot be written immediately because behavior must be investigated first. A targeted exploration session can be organized:

- **Objective:** area or risk to investigate.
- **Clues:** past defects, recent changes, or domain knowledge.
- **Hypothesis:** incorrect behavior that may occur.
- **Data and environment:** accounts, states, configurations, and data to prepare.
- **Duration or limits:** scope of the exploration session.
- **Observations:** responses, logs, states, and data.
- **Results:** defects found, refuted hypotheses, or new questions.

Example charter:

~~~text
Objective:
Find total-synchronization defects when the cart changes after applying a coupon code.

Clues:
History recorded fees and discounts not being recalculated after cart edits.

Hypothesis:
Adding/removing items may make subtotal, fee, and discount inconsistent.

Exploratory actions:
- Apply coupon code.
- Add eligible and ineligible items.
- Remove items.
- Change quantity.
- Reload page or open cart in another session.

Evidence:
Subtotal, discount, shipping fee, total, coupon status, and order record.
~~~

An exploration session does not replace recording regression tests. When incorrect behavior is found, save data, reproduction steps, and expected results according to confirmed rules.

## 12. Managing hypotheses and traceability

A hypothesis list keeps the team from relying on memory and allows re-evaluation when the system changes.

### Hypothesis record template

| Field | Content |
|---|---|
| Hypothesis ID | Hypothesis identifier |
| Clue source | Defect, incident, feedback, change, or domain knowledge |
| Area | Component, API, process, or data |
| Defect hypothesis | Condition and predicted incorrect behavior |
| Suspected cause | Weakness that may lead to the defect |
| Confidence level | Low, medium, or high, with rationale |
| Impact | Consequences if the hypothesis holds |
| Test ID | Test verifying the hypothesis |
| Result | Reproduced, not reproduced, needs more evidence |
| Defect ID | Defect created if detected |
| Regression ID | Post-fix regression test |

### Test case template

~~~text
Test ID:
Name:
Hypothesis ID:
Clue source:
Requirement / Rule / Risk ID:

Hypothesis:
Trigger conditions:
- Initial state:
- Data:
- Role:
- Timing/event order:
- Configuration/dependencies:

Actions:
1.
2.

Predicted incorrect behavior:
Expected result:
- Business outcome:
- State:
- Data:
- Side effects that must not occur:

Oracle/evidence:
Actual result:
Reproducibility:
Defect ID:
Regression ID:
~~~

### Linking from defect to regression

When a defect is confirmed:

1. Record the defect and root cause.
2. Save a reproduction test with stable data.
3. Add a regression test at the appropriate level.
4. Review components and flows sharing the same cause.
5. Update related hypotheses and the traceability matrix.

A good regression test does not merely repeat the action that once caused a defect. It must check the core condition and protect neighboring variants sharing the same cause.

## 13. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Relying entirely on memory | Missing old defects and repeating ideas | Look up defects, incidents, and verified feedback |
| Guessing without clues | Creating many low-value tests | Record source and rationale for each hypothesis |
| Only repeating old defect reproduction steps | Missing variants with the same root cause | Analyze root cause and expand affected scope |
| Treating a hypothesis as fact | Setting wrong expected results | Confirm rules and use an independent oracle |
| Focusing only on technical bugs | Missing domain exceptions | Ask domain experts about calendars, roles, and rare cases |
| Not prioritizing hypotheses | Spreading time over low risks | Rank by impact, likelihood, and exposure |
| Not saving environment conditions | Cannot reproduce results | Record version, configuration, data, and dependencies |
| Merging multiple hypotheses into one test | Hard to determine cause on failure | Split tests by primary hypothesis or condition |
| Checking only UI responses | Missing backend data or downstream effects | Observe related states, records, and events |
| Not turning fixed defects into regression | Defects may recur | Link Defect ID with Regression ID |
| Using uncontrolled production data | Risk of data exposure and poor reproducibility | Use synthetic or sanitized data per policy |

## 14. Checklist before completing error guessing

- [ ] The hypothesis has a clear clue source.
- [ ] The at-risk area or component is identified.
- [ ] Trigger conditions and predicted incorrect behavior are testable.
- [ ] Expected results are based on confirmed requirements or rules.
- [ ] Oracles and pass/fail evidence are defined beforehand.
- [ ] Neighboring variants and key boundary values are considered.
- [ ] Hypotheses are prioritized by impact, likelihood, and exposure.
- [ ] Negative tests are separated from valid-flow tests when appropriate.
- [ ] Data, state, configuration, and version are reproducible.
- [ ] No sensitive data is used outside policy.
- [ ] Non-reproduced results are recorded rather than forgotten.
- [ ] Detected defects are linked to defects and regression tests.
- [ ] Other components sharing the same root cause have been reviewed.

## Conclusion

Error guessing uses defect history, incidents, feedback, and domain knowledge to predict where a system may fail. The value of the technique lies in substantiated hypotheses, clear trigger conditions, and verifiable expected results. When combined with equivalence partitioning, boundary values, decision tables, state models, and exploratory testing, teams can turn experience into reproducible test cases, prioritize the right risks, and maintain regression tests around root causes.
