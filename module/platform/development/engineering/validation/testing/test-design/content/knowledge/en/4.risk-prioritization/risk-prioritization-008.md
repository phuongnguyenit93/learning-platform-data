# Recording Residual Risks and Reasons for Not Designing Tests

In **VALIDATION_TESTING_TEST_DESIGN**, a test plan does not only list the test cases to execute. The team must also explain which risks remain untested, why tests were not designed, who is accountable, and what conditions trigger revisiting the decision. Explicit documentation prevents risks from slipping away silently and helps decision-makers understand the boundaries of test evidence.

Residual risk is the risk remaining after controls or treatments have been applied. Testing can uncover defects and provide evidence of behavior, but testing alone does not guarantee complete elimination of risk. Some risks cannot yet be tested due to unclear requirements, missing environments, external dependencies, or disproportionate testing cost. Those cases must be documented with rationale, evidence, handling plans, and an authorized decision-maker.

After this lesson, learners can:

- Distinguish inherent risk, controls, and residual risk.
- Document risks lacking test cases along with rationale and evidence.
- Distinguish deferring tests, using alternative verification, and accepting risk.
- Identify risk owners, approvers, and review triggers.
- Maintain traceability from requirements and risks to test decisions and results.

## 1. What Is Residual Risk?

When identifying a risk, the team typically evaluates likelihood and consequences before applying controls. This is **inherent risk**. After adding permission checks, data limits, safe retry mechanisms, monitoring, or testing, risk may decrease but usually does not vanish completely. What remains is called **residual risk**.

For example, a payment service may fail to respond after recording a transaction. The team adds transaction IDs, status lookups before retrying, and periodic reconciliation. These measures reduce the chance of double billing and help detect discrepancies. However, risk can still persist if the provider fails to return reliable statuses or reconciliation lags.

Distinguishing the concepts:

| Concept | Meaning | Question to Answer |
|---|---|---|
| Inherent risk | Risk before applying control measures | Without controls, what could happen? |
| Control | Action reducing likelihood, impact, or propagation | What is the system or process doing to prevent/detect the incident? |
| Residual risk | Risk remaining after control measures | After controls, what can still happen and what is the consequence? |
| Secondary risk | New risk introduced by the treatment itself | Does the retry or transaction locking mechanism introduce new defects? |
| Accepted risk | Residual risk that an authorized person agrees to bear under defined conditions | Who accepted it, based on what evidence, and until when? |

Do not call a risk "resolved" merely because test cases exist. A passing test case proves behavior under tested conditions; it does not prove all operating conditions are safe.

## 2. Why Are Some Risks Not Covered by Designed Tests?

Not every risk can or needs to be tested with a dedicated test case at the same time. However, reasons for not designing tests must be concrete, reviewable, and never used to conceal a major gap.

### Requirements Too Unclear to Define Expected Results

If it is unknown what the system must do in a scenario, the designer cannot construct a reliable oracle to conclude pass or fail. For example, a requirement states "transactions will be processed fast" without specifying latency thresholds, load conditions, or measurement rules.

The proper action is to log clarification questions, assign a decision owner, and mark the test blocked. This is a **requirement gap**, not proof that the risk is low or already accepted.

### Lack of Suitable Environment or Data

Some scenarios require external providers, high data volumes, special configurations, dedicated devices, or permissions absent from current environments. For example, the team cannot accurately reproduce an incident where the payment provider recorded a transaction but dropped the response.

Clearly record the missing environment or data, the limitation's impact, and alternative options. Controlled mocking, integration contract testing, vendor-supported test environments, or reconciliation checks may be used. State explicitly which behaviors remain unverified by the alternative.

### External Dependencies Outside Our Control

An external system may lack a sandbox, error simulation data, or timing controls. In that case, the team can test interface contracts, mocked responses, timeouts, duplicate handling, and monitoring on its own side.

Do not extrapolate mock results into proof that the real provider always behaves like the mock. Document responsibility boundaries and unverified dependency aspects.

### Duplicate Tests Adding No New Evidence

A test case may already cover the same rule, same conditions, and same outcome as another. If a new test adds no detection value or evidence, the team may choose not to design another one.

This decision must link to the existing covering test case and specify equivalent conditions. Do not merge two cases merely because they share a feature name if data, permissions, states, or consequences differ.

### Testing Cost Disproportionate to Expected Benefit

Some low risks may demand expensive environments or hard-to-build datasets. The team may choose alternative controls, sampling, or monitoring rather than building a dedicated test suite.

Cost, expected benefit, residual risk level, and approver must be recorded. If consequences could be severe, high cost alone is not sufficient reason to skip testing. Alternative mitigations and a decision from proper authority are required.

### Outside Agreed Scope

A scenario may belong to another system, another version, or another phase. Document scope boundaries, external owners, and where the risk is tracked. "Out of scope" does not mean the risk does not exist; it merely identifies where handling responsibility lies.

## 3. Distinguishing Deferring Tests, Alternative Verification, and Risk Acceptance

These three decisions carry different consequences and must be recorded separately.

| Decision | When to Use | What to Record |
|---|---|---|
| Defer testing | Test is needed but execution conditions are not yet met | Blocker reason, owner, target date or event awaited, resumption criteria |
| Use alternative verification | Planned test cannot run, but another method yields partial or full required evidence | Alternative method, evidence scope, limitations, unverified parts |
| No separate test designed | Existing test covers equivalently or added benefit is negligible and reviewed | Linked test, non-duplication rationale, residual risk |
| Accept risk | Authorized person decides to proceed despite remaining risk | Approver, decision basis, expiration, conditions, monitoring measures |
| Eliminate or reduce risk via change | Modify requirements, design, or process to remove cause or reduce consequence | Change implemented, verification evidence, post-change risk |

**Deferring testing** is a temporary state. Reopening conditions must exist, such as when the integration environment is provisioned or the business owner confirms the rule.

**Alternative verification** may include design reviews, API contract checks, configuration analysis, fault simulation, log inspection, or data reconciliation. State what the method proves and what it does not prove.

**Risk acceptance** is a governance decision, not the technical outcome of a test case. Test designers can propose and supply evidence, but do not accept risks beyond their authority.

If a risk relates to legal, contractual, safety, or mandatory security policies, do not treat testing cost or difficulty as grounds to waive obligations. Escalate to the proper authority to determine compliance measures.

## 4. Required Contents in a Residual Risk Record

A good record must contain enough detail for others to understand the decision without having to ask the record creator. Depending on project process, use these fields:

| Field | Content |
|---|---|
| Risk ID | Unique, stable identifier across updates |
| Requirement source | Requirement ID, rule, version, or business decision |
| Risk description | Condition, potential defect, and consequence |
| Impact scope | Affected users, transactions, data, services, or workflows |
| Inherent risk | Probability, impact, and baseline assessment before controls |
| Control measures | Checks, limits, monitoring, recovery mechanisms, or operational procedures in place |
| Existing evidence | Test cases, results, reviews, mocks, logs, incidents, or related docs |
| Residual risk | Probability, impact, and limitations after controls |
| Testing status | Tested, deferred, blocked, substituted, no separate test, or pending decision |
| Reason test not designed | Concrete rationale and supporting evidence |
| Treatment plan | Mitigation, alternative verification, monitoring, transfer, or acceptance |
| Owner | Person accountable for tracking and handling the risk |
| Approver | Person authorized to accept or decide scope |
| Review trigger / deadline | Date, release milestone, or event requiring reassessment |
| History | Update date, updater, and reason for change |

Not every project uses these exact field names. What matters is preserving traceability of the risk, decisions, evidence, accountability, and review conditions.

### Writing Evaluable Reasons for Not Designing Tests

A weak reason: "No test needed because probability is low."

An evaluable reason: "Direct integration test not yet designed for the case where the provider records a transaction but drops the response, because the current test environment does not support forcing this state. The team tested timeout handling via mocking, verified status lookup logic, and tested reconciliation. Actual provider behavior in this scenario remains unverified; the Risk Owner monitors reconciliation results and will revisit once the provider supplies an appropriate test environment."

The second reason identifies the scenario, limitations, existing evidence, remaining gap, accountable owner, and review conditions. It does not claim the risk has vanished.

## 5. Example: Recording Residual Risk in Payments

Suppose an ordering workflow has this scenario:

1. The system sends a payment request to the provider.
2. The provider may record the transaction, yet the response fails to reach the system due to a timeout.
3. If the system resends the charge request as a new transaction, the customer could be billed twice.

### Illustrative Record

| Field | Value |
|---|---|
| Risk ID | R-PAY-07 |
| Source | Indeterminate payment outcome handling rule, current requirement version |
| Description | When provider has recorded a transaction but response is lost, the system may resend the request and create duplicate charges |
| Impact | Customers billed multiple times; order status and reconciliation ledger inconsistent |
| Inherent risk | Estimated low probability; critical impact |
| Controls | Stable transaction ID, status lookup prior to retry, periodic reconciliation, and anomalous transaction alerts |
| Existing evidence | Timeout simulation tests, retry with same transaction ID checks, verification of no duplicate orders or charges in simulation |
| Residual risk | Can still occur if provider returns incomplete status or reconciliation data arrives late |
| Testing status | Alternative verification; direct testing with provider is blocked |
| Reason direct test not designed | Current test environment cannot induce a state where transaction is recorded while dropping the response |
| Plan | Continue simulation testing, monitor reconciliation, request provider confirmation on testability of the scenario |
| Owner | Payment integration owner |
| Approver | Role authorized to accept release risk per project process |
| Review trigger | When suitable sandbox becomes available, integration contract changes, or anomalous reconciliation transactions occur |

This example shows how to separate **existing evidence** from **missing evidence**. Simulation can confirm system-side logic, but does not verify all real provider behaviors. If residual risk exceeds the organization's acceptance threshold, the release should be held or another approved mitigation put in place.

### Another Example: No Separate Test Designed Because Already Covered

Suppose test case TC-PAY-12 already checks rejecting transactions with unsupported currency codes through the same handler, same conditions, and same outcome. A newly proposed test only renames the scenario without changing data, conditions, path, or evidence to collect.

The team may record "no separate test designed" after confirming TC-PAY-12 fully covers that requirement. The record must link to TC-PAY-12 and explain the scope equivalence. If another path calls an API directly, uses a different role, or alters data differently, do not conclude it is a duplicate based solely on defect name.

## 6. Decision Matrix When No Test Case Exists

Before deciding to skip or defer a test, answer these questions in order:

| Question | If the Answer Is Yes | Suggested Action |
|---|---|---|
| Are requirements and expected results clear? | Yes | Continue evaluating feasibility and benefit of designing the test. |
| Can the test be executed in the current environment? | No | Identify blocker conditions, alternatives, and owner. |
| Does an existing test cover the same conditions and results? | Yes | Link existing test and document non-duplication rationale. |
| Is residual risk low and within approved thresholds? | Yes | Record evidence, monitoring measures, and approver if needed. |
| Could consequences be severe or fall under mandatory requirements? | Yes | Make a separate priority decision; do not waive simply for low probability. |
| Does an alternative verification method yield useful evidence? | Yes | Record method, scope, and evidence limitations. |

If requirements are unclear, clarify them before locking expected results. If a test is blocked by environment, log a deferred status and reopening criteria. If equivalent coverage exists, maintain the link to that test. If proposing risk acceptance, escalate to the proper authority for approval.

Avoid using a generic status like "N/A" for every reason. Specific statuses help reports distinguish completed work, blocked work, and accepted risk.

## 7. Tracking Residual Risk Across the Lifecycle

Risks and testing decisions evolve with the product. A risk once rated low can grow as user volume increases, integrations change, or new incidents emerge. Conversely, a new control can lower risk and alter required test depth.

### Events Triggering Reassessment

- Requirements, business rules, or acceptance criteria change.
- Severe defects, operational incidents, or new complaints occur.
- Transaction volumes, user groups, or data scopes grow significantly.
- Providers change contracts, APIs, authentication, or environments.
- Controls stop working or stop producing expected evidence.
- A deferred test gains required environment, data, or permissions to run.
- Risk acceptance expiration approaches or a new release milestone begins.

### Reassessment Workflow

1. Cross-check risk against new data and incidents.
2. Verify whether controls remain effective and evidence stays valid.
3. Re-evaluate probability, impact, and exposure scope.
4. Decide whether to design tests, add controls, keep deferred, or close the risk.
5. Update owner, approver, deadline, and decision history.

When closing a risk, document evidence showing the cause was eliminated or risk dropped to an acceptable level. Never close a risk merely because no open test cases remain.

## 8. Traceability from Risks to Tests and Decisions

Bidirectional traceability helps teams explain why a test was created, why one was not created, and what evidence supports decisions.

| Component | Information to Link |
|---|---|
| Requirement | Requirement ID, version, and owner |
| Risk | Risk ID, description, probability, impact, and controls |
| Test case | Test ID, conditions, data, expected result, and Risk ID |
| Execution result | Pass/fail, evidence, environment, and version |
| Decision not to design test | Rationale, alternative, gaps, and approver |
| Residual risk | Post-control level, owner, deadline, and review triggers |

Example matrix:

| Risk ID | Test or Evidence | Status | Residual Risk / Action |
|---|---|---|---|
| R-PAY-07 | TC-PAY-31 timeout simulation; reconciliation report | Alternative verification | Await direct testing when sandbox supports scenario; monitor anomalous transactions |
| R-PAY-08 | TC-PAY-12 unsupported currency check | Covered by existing test | Do not create duplicate test; revisit if handler or contract changes |
| R-SEC-03 | No tests yet for new role | Blocked by unconfirmed permission matrix | Business owner confirms permissions before design and execution |

When a test fails, update the related risk and evaluate whether priority changes. When a risk lacks tests, reviewers must still locate the record and see who is handling it.

## 9. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Writing "low probability" without basis | Cannot assess confidence of the decision | Document data, observed samples, or expert judgment and its limits. |
| Treating mock tests as full proof for external systems | Overestimates verified scope | Clearly state simulation boundaries and untested provider behaviors. |
| Using "N/A" or "not needed" without explanation | Risks vanish from reporting | Record rationale, evidence, status, and accountable owner. |
| Deferring tests without reopening criteria | Work is forgotten and risk persists indefinitely | Attach owner, deadline, or trigger event. |
| Designers self-accepting severe risks | Decision exceeds authority and lacks accountability | Escalate to authorized approver. |
| Closing risks when tests pass | Ignores scope limits and untested conditions | Evaluate residual risk after all controls and evidence. |
| Failing to update after incidents or changes | Rankings and test plans become obsolete | Reassess when trigger events occur. |

## 10. Checklist for Recording Residual Risk

- [ ] Risk has an identifier and links to a source requirement or rule.
- [ ] Conditions, potential defect, and consequences are described concretely.
- [ ] Inherent risk and control measures are recorded separately.
- [ ] Existing evidence and its limitations are clearly stated.
- [ ] Residual risk level is assessed after controls.
- [ ] "No test designed" status is distinguished from deferred or accepted risk.
- [ ] Rationale for not designing tests is justified and reviewable.
- [ ] Alternative or mitigation measures are documented with their limits.
- [ ] Owner and approver are assigned with proper authority.
- [ ] Review deadlines or trigger conditions exist.
- [ ] Test cases, execution results, and decisions are bidirectionally traceable.
- [ ] Severe risks or mandatory requirements are not skipped merely because testing is hard.

## Conclusion

Recording residual risks and reasons for not designing tests keeps the test plan honest about both existing evidence and unresolved gaps. Every decision requires justification, an accountable owner, a treatment plan, and review conditions. As a result, teams can prioritize the right risks, explain test scope, and prevent critical scenarios from disappearing from quality management.
