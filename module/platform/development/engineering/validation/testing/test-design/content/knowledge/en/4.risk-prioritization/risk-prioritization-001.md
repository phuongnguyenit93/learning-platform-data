# Identifying Product Risks from Impact and Likelihood of Failure

In **VALIDATION_TESTING_TEST_DESIGN**, testing delivers value when it focuses on defects that can cause significant consequences for users, data, business operations, or related systems. A product can have hundreds of features and countless input scenarios, while testing time is always finite. Therefore, the team needs to identify product risks, assess the likelihood of failure and impact level, and use the results to decide what to test first and how deeply to test it.

Risk-based prioritization allocates effort based on potential consequences. This approach is not meant to predict every incident with certainty. It produces a rationale that can be explained, reviewed, and traced from hazards to requirements, test cases, evidence, and release decisions.

## 1. Understanding Product Risk

**Product risk** is the possibility that a product characteristic or behavior fails to meet expectations and causes harm to a stakeholder. Harm may include financial loss, data exposure, service disruption, incorrect business decisions, reduced accessibility, or loss of user trust.

Risk is typically described by two main factors:

- **Likelihood:** the chance that a failure scenario occurs under the usage conditions and time period being evaluated.
- **Impact:** the consequence if that scenario occurs, considering scope, severity, and duration of effect.

This can be expressed concisely as:

\[
\text{Risk} \approx \text{Likelihood} \times \text{Impact}
\]

This is a way to support prioritization, not an exact statistical probability. A high score does not prove an incident will certainly happen; a low score also does not guarantee safety if the team overlooks a severe consequence.

### Product Risk vs. Project Risk

The two concepts are related but answer different questions:

| Risk Type | Question | Example |
|---|---|---|
| Product risk | What defect or harm could the product cause? | The system charges twice for a single transaction |
| Project risk | What could affect the development or release work? | Shortage of testing staff delays the release schedule |

Project risk can increase product risk. For example, shortened testing time may cause the refund flow to be tested less thoroughly. However, schedule causes and product consequences should be recorded separately so appropriate measures can be chosen.

### Risk, Defect, and Incident

- **Defect/bug:** an imperfection in requirements, design, source code, configuration, or data.
- **Failure:** actual behavior that differs from expected behavior when the system runs.
- **Incident:** an operational event that causes impact and needs to be handled.
- **Risk:** the possibility that such a situation occurs and causes consequences in the future.

A defect may exist without being triggered yet. A risk can be identified before the team finds a specific defect. Therefore, risk assessment should not wait until a test fails to begin.

## 2. Structured Risk Identification

Risks should not be written as vague statements such as "the payment feature might fail." A useful description should indicate the condition, failure event, and consequence.

You can use the template:

> When **[condition or context]**, **[failure event]** may occur, leading to **[consequence for users or the organization]**.

Example:

> When the payment gateway resends a notification after a timeout, the system may record the same transaction multiple times, leading to duplicate charges for the customer.

This template helps the team discuss both likelihood and impact while suggesting the data and actions to include in tests.

### Sources for Discovering Risks

Gather risks from multiple perspectives:

- **Requirements and business rules:** billing conditions, access permissions, data limits, cancellation policies, refunds, and exceptions.
- **Behavioral models:** states, events, guards, transitions, duplicate events, out-of-order events, or late-arriving events.
- **Architecture and integrations:** external dependencies, queues, APIs, authentication mechanisms, storage, synchronization, and error handling.
- **Data:** missing, malformed, duplicate, stale, inconsistent, large-volume, or sensitive data.
- **Operational history:** past defects, support tickets, logs, monitoring metrics, incidents, and user feedback.
- **Recent changes:** new code, upgraded libraries, configuration changes, data migrations, or vendor changes.
- **Usage context:** operation frequency, user groups, devices, networks, languages, accessibility, and peak usage times.

During analysis, examine both normal paths and abnormal situations: a user clicking submit multiple times, closing the browser mid-flow, losing connectivity, session expiration, slow responses from external systems, or two concurrent operations updating the same object.

### Common Risk Categories

| Category | Guiding Question | Example |
|---|---|---|
| Functional | Could the business outcome be wrong? | Order total is calculated missing a fee |
| Data | Could data be lost, corrupted, duplicated, or exposed? | Customer record is overwritten |
| Security and privacy | Could an unauthorized user access or modify data? | A user views another person's profile |
| Integration | Does the system handle responses, timeouts, and duplicate events properly? | A webhook is processed twice |
| Performance and scalability | Does the system meet load and committed response time targets? | Checkout page times out under increased load |
| Reliability and recovery | Does the system preserve consistency when a component fails? | Order is created but inventory is not updated |
| Usability and accessibility | Can users understand and complete the task? | Form cannot be operated via keyboard |
| Compatibility | Is behavior correct across supported environments? | Mobile browser renders the confirm button incorrectly |

This is a suggested list, not a mandatory checklist for every product. Select the categories appropriate to the scope and potential consequences.

## 3. Assessing Likelihood

Likelihood should reflect a specific scenario in a defined context. Before scoring, clarify:

- **Exposure:** how many users, transactions, devices, or integrations can encounter the situation?
- **Usage frequency:** does the operation happen frequently or only in rare cases?
- **Trigger conditions:** are multiple simultaneous conditions required, or can it occur in a normal flow?
- **Complexity:** are there many steps, states, external systems, or concurrent operations?
- **Historical evidence:** have there been similar defects, tickets, incidents, or alert metrics?
- **Recent changes:** does a recently modified component increase uncertainty?

Do not equate "unlikely to happen" with "not worth testing." A low-probability event that causes severe consequences may still require mandatory controls.

### Illustrative Rating Scale

When reliable metrics are not yet available, the team can use a qualitative 1–5 scale. Agree on the meaning of each level before scoring:

| Score | Level | Assessment Guidance |
|---:|---|---|
| 1 | Very low | Occurs only under special conditions, rarely encountered, and protected by multiple controls |
| 2 | Low | Can occur, but requires several uncommon conditions |
| 3 | Medium | Likely to occur in part of normal operations, or similar signs have already appeared |
| 4 | High | Easily triggered in common usage flows, or has a history of recurrence |
| 5 | Very high | Occurs frequently, is reliably reproducible, or has appeared widely |

These levels are examples. If the organization has frequency data, defect rates, or quantitative models, use that data and state the observation period, denominator, and assumptions.

When data is lacking, record an additional **assessment confidence** (high, medium, low). A likelihood score of 2 with low confidence means something different from a score of 2 backed by several months of operational data.

## 4. Assessing Impact

Impact should be evaluated from the perspective of those who bear the consequences. Do not only ask how many lines of code a defect breaks; ask what users or the organization will lose.

Aspects to consider:

- **Financial:** loss of money, incorrect charges, incorrect refunds, or additional processing costs.
- **Users and service:** users unable to complete tasks, accounts locked, or service inaccessible.
- **Data:** data loss, incorrect modification, data exposure, integrity violation, or inability to recover.
- **Security and privacy:** unauthorized access, information disclosure, or privilege escalation.
- **Operations:** disruption, work backlog, inability to reconcile, or widespread manual handling needed.
- **Legal and commitments:** non-compliance with regulations, contracts, retention policies, or service-level commitments.
- **Reputation:** loss of trust, complaints, negative media, or damage to partner relationships.

A single incident can affect multiple aspects at once. When assigning a combined score, the team should use the highest justifiable impact level or an agreed aggregation rule. Avoid arbitrarily adding scores that do not share the same unit of measurement.

### Illustrative Impact Scale

| Score | Level | Assessment Guidance |
|---:|---|---|
| 1 | Negligible | Minor inconvenience, easy to resolve, no impact on data or primary tasks |
| 2 | Minor | Limited impact on a small number of users; simple workaround exists |
| 3 | Significant | Disrupts an important function or requires manual support |
| 4 | Severe | Affects many users, causes significant loss, or disrupts primary operations |
| 5 | Critical | Can cause major loss, exposure of sensitive data, breach of obligations, or widespread impact |

If there are mandatory criteria such as security, safety, legal compliance, or financial integrity, define separate minimum priority thresholds. Never allow a low composite score to downgrade the handling of a risk with severe consequences.

## 5. Ranking Risks Using a Matrix

A simple approach is to multiply the likelihood score by the impact score:

\[
\text{Risk Score} = L \times I
\]

Where \(L\) is the likelihood score and \(I\) is the impact score. On a 1–5 scale, the total score falls between 1 and 25.

The following matrix illustrates how to read the scores:

| Likelihood × Impact | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| 5 – Very high | 5 | 10 | 15 | 20 | 25 |
| 4 – High | 4 | 8 | 12 | 16 | 20 |
| 3 – Medium | 3 | 6 | 9 | 12 | 15 |
| 2 – Low | 2 | 4 | 6 | 8 | 10 |
| 1 – Very low | 1 | 2 | 3 | 4 | 5 |

For example, the team may set initial priority bands as follows:

| Score | Illustrative Priority | Suggested Handling |
|---:|---|---|
| 1–4 | Low | Test according to regular schedule; record assumptions |
| 5–9 | Medium | Add representative tests and review boundary conditions |
| 10–16 | High | Prioritize testing early; add negative and integration cases |
| 17–25 | Very high | Require clear controls, strong evidence, and authorized risk acceptance decisions |

The thresholds above are illustrative examples. The team needs to adjust them based on the organization's risk tolerance, domain, user scale, and obligations. Do not use a generic scoring table to replace mandatory requirements or expert judgment.

### Ranking Example

Suppose the team is evaluating three scenarios in an ordering feature:

| Risk | Likelihood \(L\) | Impact \(I\) | Score \(L \times I\) | Illustrative Priority |
|---|---:|---:|---:|---|
| An order status notification is sent late | 3 | 2 | 6 | Medium |
| A payment webhook is processed repeatedly and charges twice | 3 | 5 | 15 | High |
| An order is accepted even though inventory is insufficient | 4 | 4 | 16 | High |

Delayed notifications may cause inconvenience but are easy to recover from. Duplicate payment processing may be less frequent than the inventory defect, but the financial and trust impact is high. Therefore, both high-scoring risks should be prioritized, with different tests: resending the same event ID, checking idempotency, and reconciling transactions; while also testing inventory quantities at boundary values and under multiple concurrent requests.

Scores help the team quickly see relative ordering, but a difference between 15 and 16 should not be treated as a definitive difference in danger. Consider the scoring rationale, confidence level, and existing controls as well.

## 6. Recording Risks in a Risk Register

A **risk register** stores identified risks along with their assessments, treatment measures, and tracking status. The register should be concise enough to update regularly and detailed enough for others to understand why a risk was prioritized.

| Field | Content |
|---|---|
| Risk ID | Unique identifier |
| Risk description | Condition, failure event, and consequence |
| Related scope / requirement | Feature, business flow, requirement, or component involved |
| Cause / trigger condition | Conditions that allow the situation to occur |
| Likelihood | Score, rationale, and assessment time period |
| Impact | Score, affected aspects, and rationale |
| Priority score | Formula or rule used for ranking |
| Confidence | Certainty level of the data and judgment |
| Existing controls | Preventive, detective, or recovery measures |
| Next action | Tests, analysis, bug fixes, monitoring, or mitigation measures |
| Owner | Person responsible for tracking and updating |
| Status | Open, in progress, mitigated, accepted, or closed |

Example of a recorded entry:

~~~text
Risk ID: RISK-PAY-01
Description:
  When the payment gateway resends a webhook after a timeout, the same transaction
  may be recorded multiple times, causing the customer to be charged twice.
Scope:
  Payment confirmation; requirement REQ-PAY-04.
Likelihood: 3/5
  The webhook has a retry mechanism; complete data on duplicate rate is not yet available.
Impact: 5/5
  Can cause financial loss and customer complaints.
Priority score: 15/25
Confidence: Medium
Existing controls:
  Provider transaction ID exists; uniqueness needs to be verified during processing.
Action:
  Test resending with the same transaction ID, concurrent sends, and result reconciliation.
Owner: Payment team
Status: Under assessment
~~~

Do not put secrets, real personal data, or authentication credentials into the risk register or test data. Use synthetic IDs and approved data.

## 7. Turning Risks into Testing Activities

Risk scores are only useful when they lead to concrete actions. For each high-priority risk, define:

1. **Failure scenario:** what can go wrong, and under what conditions?
2. **Related requirements and behavior:** which rules must be upheld?
3. **Observation points:** which APIs, UI elements, business states, events, or evidence show that the system handles it correctly?
4. **Test design technique:** equivalence partitioning, boundary value analysis, decision tables, state transitions, negative testing, integration testing, or load testing.
5. **Data and environment:** what initial state, data, permissions, and configuration are needed?
6. **Expected result:** what outcome and side effects must occur or must not occur?
7. **Evidence:** what run results, responses, events, reconciliation reports, or metrics are saved?

Example for the duplicate payment webhook risk:

| Component | Test Design |
|---|---|
| Scenario | The same payment confirmation webhook is sent multiple times |
| Initial condition | Order is awaiting payment; transaction has a unique identifier |
| Input | Same payload and same transaction ID sent repeatedly |
| Expected result | Order is recorded as paid only once according to the contract |
| Side effects | No additional ledger entries or duplicate debit charges created |
| Evidence | Order state, transaction data via supported channels, and reconciliation results |
| Variants | Concurrent delivery, resend after timeout, same ID with different payload |

For the insufficient inventory risk:

- Test requested quantities equal to 0, equal to available stock, and greater than available stock if these values fall within the valid domain or specified boundaries.
- Send two simultaneous requests when only one item remains to verify overselling does not occur.
- Verify both the order result and available stock after processing.
- Verify that a failed request does not alter inventory if the business rule specifies it must remain unchanged.

When a risk involves state, design tests for source state, event, true/false guards, target state, and side effects. When a risk involves input data, apply equivalence partitioning and boundary value analysis. When outcomes depend on multiple conditions, use decision tables to avoid missing critical combinations.

## 8. Prioritizing Test Cases Under Time Constraints

One risk may require multiple test cases. When there is not enough time to run all tests, select based on these factors:

- Risk score and consequences if the test is not executed.
- Degree of change in the feature and complexity of the recently modified area.
- Common paths and number of affected users.
- Ability of existing tests to detect the defect.
- Test independence and execution duration.
- Coverage of critical guards, states, boundaries, and integrations.
- Dependencies between tests and environmental conditions.

Execution order can be grouped as follows:

1. **Release-blocking checks:** security, data integrity, financial transactions, access permissions, or mandatory obligations.
2. **Critical business flows:** primary actions users need to complete.
3. **High-risk negative and boundary cases:** invalid data, invalid states, duplicate operations, contention, and integration failures.
4. **Compatibility and extended regression:** environments, less common variants, and related features.
5. **Low risk:** remaining checks according to plan and capacity.

This is a suggested ordering, not a rigid sequence. A short test that detects a severe defect early may run ahead of a long test. Mandatory checks must still be completed according to release policy.

Do not prioritize only tests that are easy to run or already exist. If a high risk lacks suitable tests, clearly document the gap, propose controls, and escalate the risk acceptance decision to the appropriate authority.

## 9. Choosing Risk Treatments

After assessment, the team may choose one or a combination of approaches:

- **Avoid:** change the scope or design to eliminate the risk-inducing situation.
- **Mitigate:** reduce likelihood or impact through technical, process, or testing changes.
- **Transfer/share:** share responsibility or impact with a vendor, partner, or appropriate insurance mechanism; monitoring responsibilities must still be defined.
- **Accept:** record the remaining risk when an authorized person understands and agrees to the risk level.

Testing primarily helps detect defects and provide evidence; running more tests does not by itself always reduce the likelihood of defects occurring in the product. A failing test can lead to a bug fix or control measure. A passing test only provides evidence within the scope of the data, environment, and criteria executed.

### Inherent Risk and Residual Risk

- **Inherent risk:** the risk level before considering control measures.
- **Residual risk:** the risk level after accounting for implemented controls and evidence of their effectiveness.

Do not automatically lower a risk score just because test cases have been created. Only adjust it when there is evidence that controls actually work—for instance, a deduplication mechanism has been implemented, tested under representative conditions, and appropriately monitored. Record assumptions, limitations, and who accepts the residual risk.

## 10. When to Reassess

Risks change as the product and context evolve. Reassess when:

- Requirements, business rules, or release scope change.
- Major changes occur in source code, architecture, libraries, or configuration.
- Vendors, APIs, contracts, or integration data change.
- Defects, incidents, complaints, or abnormal monitoring trends emerge.
- User volume, usage frequency, or data scale increases significantly.
- Controls are disabled, degraded, or no longer tested.
- New information alters estimates of likelihood or impact.

Each assessment should record the date, updater, reason for change, and new evidence. If a score changes, explain whether the change was in likelihood, impact, or control effectiveness.

## 11. Common Mistakes

1. **Scoring by gut feeling without recording reasons.** Two people may use the same score with different interpretations. Describe the scenario, data, and assumptions.
2. **Considering only frequency while ignoring impact.** Rare defects can still be severe if they involve money, sensitive data, or legal obligations.
3. **Evaluating impact solely from a technical perspective.** A small code defect can cause users to lose data or fail to complete critical tasks.
4. **Treating scores as absolute truth.** Multiplied scores can create a false sense of precision. Read them alongside context, confidence, and mandatory thresholds.
5. **Failing to distinguish existing controls from planned controls.** A new measure that is only in the plan cannot yet be counted as reducing risk.
6. **Testing only the happy path.** Risks often reside in incorrect guards, duplicate events, timeouts, out-of-order events, or side effects.
7. **Not updating the register.** Old scores may no longer reflect the current architecture, usage levels, and incident history.
8. **Using testing as a substitute for risk acceptance decisions.** The testing team provides evidence and assessment; the decision to accept residual risk belongs to the person with appropriate responsibility and authority.

## 12. Review Checklist for Risk-Based Prioritization

- [ ] Each risk clearly describes the condition, failure event, and consequence.
- [ ] Requirements, business flows, data, integrations, security, and operational history have been reviewed.
- [ ] Likelihood scores include a time period, context, and rationale.
- [ ] Impact scores consider users, data, finances, operations, and related obligations.
- [ ] Confidence level and assumptions are documented.
- [ ] Formulas, thresholds, and prioritization rules have been agreed upon.
- [ ] Severe or mandatory risks are handled under separate thresholds.
- [ ] Each prioritized risk has specific controls, test cases, or monitoring measures.
- [ ] Test cases specify inputs, initial state, expected results, and evidence.
- [ ] Residual risk has a clear owner and acceptance decision.
- [ ] The register is updated when requirements, the product, or operational data change.

## 13. Practice Exercise

A registration and payment feature has three scenarios:

1. A user enters a malformed email address and cannot register.
2. The system sends verification codes slowly, causing some users to request resends.
3. The payment gateway sends the same transaction confirmation multiple times, creating a risk of recording duplicate payments.

Perform the following:

1. Write each risk using the condition – failure event – consequence template.
2. Identify the data needed to estimate likelihood and confidence.
3. Score impact based on effects on users, finances, data, and operations.
4. Use a 1–5 scale to rank them, while explaining priority thresholds.
5. Select test cases for the highest risk, specifying initial state, inputs, expected result, and evidence.
6. Propose mitigation measures and determine how to evaluate residual risk after implementation.

**Self-assessment criteria:** Others can understand why a risk received its score; scores have clear justification and limits; test order reflects potential consequences; each prioritized risk is linked to controls and verifiable evidence.

Identifying risks from likelihood and impact helps the team focus testing on scenarios that can cause major consequences. When risks are clearly described, assumptions are recorded, prioritization criteria are consistently chosen, and each risk is linked to test cases and evidence, testing becomes targeted, explainable, and adaptable as the product changes.
