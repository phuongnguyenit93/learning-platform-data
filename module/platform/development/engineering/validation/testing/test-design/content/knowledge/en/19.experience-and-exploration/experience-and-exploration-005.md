# Test Charters, Objectives, and Boundaries of an Exploration Session

Exploratory testing is an approach in which the tester learns about the product, designs tests, and executes checks in the same process. Rather than following a fully pre-prepared fixed list of steps, the tester uses current understanding to choose the next action, observe feedback, and adjust exploration direction.

This flexibility requires clear objectives and boundaries. If someone simply opens an application and interacts arbitrarily, the team cannot tell what the test session was looking for, which scope was examined, or what the results mean. A **test charter** provides direction for an exploration session: stating the objective, areas to investigate, questions or risks to clarify, boundaries, and evidence to collect.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, a charter helps turn requirements and business rules into a purposeful test session. A charter is not a step-by-step script. It defines what to investigate and bounds the work, allowing the tester to select appropriate experiments while maintaining traceability and result reporting.

## 1. What is a test charter?

A **test charter** is a concise description guiding an exploratory testing session. A charter defines:

- The area, feature, or business flow to explore.
- The objective or testing question to answer.
- Risks, hypotheses, or behaviors of interest.
- Permitted in-scope items and out-of-scope exclusions.
- Required conditions, data, and environment.
- Time limits, access permissions, and stop conditions.
- Evidence and outcomes to record after the session.

Short charter example:

> Explore the discount code flow in the shopping cart to find cases where the system miscalculates the total when users change quantity, shipping address, or promo code. Focus on stacking rules, minimum thresholds, and recalculating totals after each change. Use test accounts and data; do not execute real payments. The session lasts 45 minutes and concludes by recording defects, open questions, and untested areas.

The charter is concrete enough for the tester to know where to focus, yet open enough for them to select data, action sequences, and next tests based on observations.

### How does a charter differ from a test case?

| Test charter | Scripted test case |
|---|---|
| States objective, scope, risks, and questions to explore | States preconditions, data, execution steps, and specific expected results |
| Allows the tester to adapt actions based on findings | Usually has a pre-defined execution sequence |
| Aims toward learning, finding risks, and uncovering unexpected behavior | Aims toward verifying a defined condition or outcome |
| Outcomes may include new findings, hypotheses, and clarification questions | Outcomes are typically pass/fail or execution status |
| May generate new test cases after the session | Usually prepared prior to execution |

The two approaches complement each other. Exploration can uncover an undocumented rule, from which the team writes regression test cases to protect the confirmed behavior. Conversely, existing test cases help the tester know basic flows and already-verified rules.

## 2. Objectives of an exploration session

The objective must describe what the tester wants to learn or verify. Good objectives target observable behaviors, risks, or questions rather than simply naming a screen.

Examples of overly broad objectives:

- Test the checkout page.
- Explore user functionality.
- Check the orders API.

More specific alternatives:

- Find cases where totals change inconsistently when updating quantity, shipping fee, and discount code.
- Determine API behavior when the same order-creation request is resent after a timeout.
- Explore how user permissions change when an account transitions between active, suspended, and restored.
- Find cases where input data with Unicode, whitespace, or long formats corrupts search results.

### Common types of objectives

- **Defect hunting:** detect incorrect, inconsistent, or unintended side-effect behavior.
- **Risk verification:** check a specific risk such as data loss, miscalculated money, or unauthorized access.
- **Behavior discovery:** clarify features, states, rules, or how the system responds.
- **Usability checking:** observe whether users understand and can complete tasks.
- **Resilience probing:** check how the system reacts to unusual data, rapid actions, interruptions, or unstable dependencies.
- **Integration checking:** find discrepancies across components, APIs, external services, or event flows.
- **Change verification:** explore regression-prone areas after bug fixes or configuration changes.

A session can have multiple related objectives, yet should pick one primary objective and limit secondary ones. If a charter tries to cover every facet of a large system, testers struggle to prioritize and struggle to conclude whether the session achieved its purpose.

## 3. Writing objectives as investigable questions

A useful technique is converting objectives into questions:

- What happens if the user alters data after the system already computed a result?
- Does the system maintain the same rule across UI and API actions?
- When one step fails, is prior data partially modified?
- Can a user perform an action when state or permission changes mid-session?
- When resending a request, does the system create duplicate effects?
- Are results consistent across pagination, filters, or sorting options?

A good question helps the tester choose data and tests. It also helps the debrief evaluate which questions were answered, what evidence is missing, and which new questions emerged.

### Combining objectives with risk

Objectives should be prioritized by impact if a defect occurs, likelihood, and detectability. For instance, a layout defect on a minor icon may carry lower priority than miscalculating checkout totals or allowing an unauthorized account to access data.

A simple table can be used:

| Risk | Impact | Likelihood | Exploration priority |
|---|---|---|---|
| Total miscalculated when changing discount code | High | Medium | High |
| User views another person's order | Very high | Low to medium | High |
| Secondary label misaligned on small screens | Low | Medium | Lower |

Scores only aid discussion. If a defect can expose data, lose money, or breach permissions, impact alone may justify priority even when probability is low.

## 4. Scope and boundaries of a session

**Scope** defines which parts of the system the session is permitted and expected to explore. **Boundaries** clarify starting points, ending points, and items outside the session.

A charter should state:

- **In scope:** features, flows, roles, data, or conditions to examine.
- **Out of scope:** items not tested in this session and why.
- **Entry points:** starting pages, APIs, events, accounts, or states.
- **Exit points:** outcomes or states to reach to conclude the flow.
- **Dependency boundaries:** external services, environments, permissions, or data outside session control.
- **Mutation boundaries:** what may be modified in the test environment and what must not be touched.

Example:

| Item | Scope |
|---|---|
| In scope | Apply, replace, and remove discount codes; recalculate totals; check minimum thresholds |
| Out of scope | Real bank payments; refunds; heavy load testing |
| Entry point | Cart containing at least one item |
| Exit point | Total and discount code status displayed consistently |
| Dependencies | Pricing and promotions services in test environment |
| Impact limits | Do not create real financial transactions or send notifications to real customers |

Out of scope does not mean the feature is unimportant. It indicates that part will be tested in another session, plan, or test type.

### Avoiding overly broad scope

"Explore the entire ordering workflow" may span search, cart, inventory, promotions, payment, shipping, cancellation, and refunds. In a short session, this scope rarely yields deep evidence.

It can be split into smaller charters:

- Price and promotion consistency in the cart.
- Inventory reservation when two users order the last item.
- Retry handling when creating orders after timeouts.
- Order cancellation behavior before and after payment confirmation.

Smaller scope helps testers track states, data, and oracles more effectively.

## 5. Boundary between exploration and scripted testing

Exploratory testing does not mean ignoring requirements or working without a plan. Testers still need to know objectives, confirmed rules, permitted data, and risks. The difference is that the action sequence can adapt as new information arrives.

A session can combine:

- A few existing test cases to set up baseline state.
- Exploratory tests to check undocumented variants and interactions.
- Re-verification of findings with reproducible action sequences.
- Recording regression test cases after defects are confirmed and fixed.

Do not turn a charter into a list of dozens of fixed steps. If every step and outcome is pre-determined, it is likely a test case or test procedure. A charter should preserve enough room for testers to learn and pivot.

### What should not be considered structured exploration

- Random clicking without objectives or notes.
- Repeating already-automated steps without investigating new risks.
- Checking only the UI without observing data or business outcomes when the objective requires that evidence.
- Continuing past the time limit or agreed safety boundaries.
- Recording "no bugs found" without stating scope, data, and session limits.

## 6. Timebox and time limits

Exploration sessions are typically timeboxed to maintain focus and establish clear stopping points. A timebox can be 30, 45, 60, or 90 minutes depending on complexity and objectives.

A timebox does not mean stopping abruptly in the middle of an unsafe operation. The tester should halt or bring the system to a safe state first, then record remaining work.

### Structure of a timebox

Example 60-minute session:

| Activity | Suggested duration | Objective |
|---|---:|---|
| Preparation | 5 minutes | Check environment, accounts, data, and charter |
| Primary exploration | 40 minutes | Perform experiments toward objective, adapt to observations |
| Finding verification | 10 minutes | Reproduce notable behaviors, collect evidence |
| Debrief | 5 minutes | Summarize results, residual risks, and next steps |

This allocation is for reference. If setup takes long, it can be done ahead of time outside the timebox per project workflow. Record actual time spent so readers understand the depth of investigation.

### When to stop early?

A session can end early when:

- The objective has been answered with sufficient evidence.
- A severe defect is discovered where continuing could cause unintended impact.
- The environment or dependent service is unavailable.
- Necessary permissions, data, or conditions are missing.
- Emergent risks exceed permitted scope.
- Continuing requires modifying the system beyond session authority.

When stopping early, record the reason and untested portions. Do not mark "complete" if the objective was only partially investigated.

## 7. Safety constraints and impact limits

Charters must clarify which actions are allowed, especially when the system touches real data or integrations. These boundaries protect data, accounts, customers, and dependent services.

Examples of limits that may need to be stated:

- Use only test accounts and test data.
- Do not send emails, SMS, or notifications to real users.
- Do not perform real payments, refunds, or money transfers.
- Do not delete or modify data outside the granted dataset.
- Do not generate heavy load or infinite loops against shared services.
- Do not test accessing other users' data without a proper environment and authorization.
- Do not alter configurations, feature flags, or admin permissions out of scope.

If an action may cause irreversible effects, the charter should identify who approves it and the recovery mechanism. Without proper permissions or a safe environment, move that action out of scope and log it as a risk requiring separate testing.

## 8. Preparing data and starting states

Exploration can be flexible, yet input data must be controlled enough for results to be understood and reproduced.

A charter should indicate:

- Required accounts or roles.
- Initial object states.
- Pre-prepared data versus data that may change during the session.
- Relevant configurations, locales, timezones, or feature flags.
- Boundary data or representative data.
- Permitted data sources.
- How to clean up or restore data after the session.

Example for a promotions charter:

| Data type | Preparation |
|---|---|
| Accounts | Regular buyer and loyalty-tier buyer |
| Products | Eligible items, ineligible items, and limited-stock items |
| Discount codes | Valid code, expired code, usage-capped code, and minimum-spend code |
| Cart | Single-item cart, multi-item cart, and near-threshold total |
| Addresses | Supported region and unsupported region |
| Time | Test clock or controlled expiration data if needed |

Do not prepare every variant upfront if the goal is exploration. Prepare enough data to start, then craft targeted data as findings emerge.

## 9. Environment and dependencies

Exploration outcomes can be influenced by the environment. Charters must record application version, environment, configuration, and relevant external services.

Items to identify:

- Dev, test, staging, or sandbox environment.
- Build version or commit under test.
- Key feature flags and configurations.
- Real or stubbed external services.
- Whether data was seeded or reset.
- Whether background jobs, syncs, or queues affect state.
- Rate limits, timeouts, or quotas to respect.
- How to collect logs, request IDs, traces, or screenshots.

If a dependent service fails, distinguish product defects from environment errors. Record timestamps, request IDs, and service status if possible. Do not conclude a feature is broken solely from an unstable environment error response.

## 10. Heuristics and exploration directions

Charters define objectives; heuristics help testers pick the next action. Heuristics are systematic suggestions, not mandatory lists to run completely.

### Exploring by data

- Empty set, one item, many items.
- Minimum, maximum, and near-threshold values.
- Missing fields, `null`, empty strings, and default values.
- Unicode, whitespace, special characters, and long lengths.
- Duplicate data, different ordering, and inconsistent data.

### Exploring by state

- Initial state, in-progress state, and final state.
- Repeated actions or out-of-order actions.
- State transitions after permissions or data change.
- Cancel, timeout, retry, and recovery.
- Multiple users or processes acting concurrently on one resource.

### Exploring by flow

- Walk the normal path, then change one factor.
- Start mid-flow if a valid state can be prepared.
- Try going back, refreshing, opening another tab, or resending requests.
- Act rapidly or change data while a request is processing.
- Check consistency across UI, API, data, and events.

### Exploring by risk

- Access control and data isolation.
- Money, prices, fees, promotions, and refunds.
- Uniqueness, idempotency, and concurrent processing.
- Data loss, partial updates, and recovery.
- Resource limits, timeouts, and retries.
- Integrations with external systems.

Testers should record which heuristics led to findings so the team can learn from the session and design subsequent ones.

## 11. Staying focused when pivoting exploration

During a session, a finding may lead to a new test direction. This is normal in exploration, yet every pivot must tie back to the charter's objective or risks.

For example, while testing discount codes, a tester notices the total only updates after refreshing the page. They can expand to check:

- Does the UI total match the API?
- If quantity changes before refreshing, on what value is the discount calculated?
- If two update requests are sent close together, does an older response overwrite a newer result?
- If the page refreshes, is the discount code status restored properly?

These directions still relate to price and promotion consistency. If a finding leads to an unrelated topic, such as marketing email configuration, record it as a question or new charter instead of letting the current session lose focus.

### Recording pivot decisions

When pivoting, record:

- Which observation triggered the new direction?
- How does the new direction relate to the primary objective?
- Are extra data, permissions, or environment changes needed?
- Does it exceed the timebox or scope?
- Should a separate charter be created for a follow-up session?

If a new direction substantially alters scope, obtain approval from the test owner or session manager before proceeding.

## 12. Complete charter example: exploring discount codes

### Context

An online store lets shoppers apply discount codes to their cart. Totals depend on eligible items, quantity, discount amount, minimum threshold, membership tier, and shipping region.

### Charter

| Field | Content |
|---|---|
| Charter ID | `CH-PRICE-01` |
| Name | Explore consistency when applying discount codes |
| Primary objective | Find cases where cart total or discount code status is inconsistent when shoppers modify their cart |
| Question | Does the system recalculate discounts accurately when quantity, items, address, or code changes? |
| Risks | Wrong charge, invalid code applied, keeping discount after losing eligibility |
| In scope | Apply, replace, remove codes; change quantities; add/remove items; change address; refresh page |
| Out of scope | Real payment, refunds, load testing, and marketing campaigns |
| Entry point | Cart with at least one test item |
| Exit point | Total, discount amount, and code status verified after actions |
| Data | Valid, expired, threshold-meeting codes; eligible/ineligible items |
| Roles | Regular shopper and member |
| Environment | Staging with test promotions service |
| Timebox | 60 minutes |
| Limits | Do not execute real payments; use test data only |
| Evidence | Request/response, screenshots, test order IDs, logs, and action notes |

### Suggested exploration directions

1. Apply a valid code to a single-item cart.
2. Change quantity to cross the minimum threshold.
3. Add an ineligible item and observe discount calculation.
4. Replace the applied code with another code.
5. Remove the code and verify total returns accurately.
6. Change address or membership tier if they affect eligibility.
7. Refresh the page or reopen the cart to check state restoration.
8. Send update actions close together if the environment allows and check the final outcome.

These are exploration suggestions, not a mandatory sequence. The tester may change order or follow other branches upon observing notable behavior.

### Session completion criteria

- Examined at least the in-scope valid and invalid code classes.
- Checked total recalculation after major cart edits.
- Recorded discrepancies, findings, and unanswered questions.
- Every major finding has reproduction steps and evidence.
- Clearly listed branches left untested due to time or missing data.

These criteria do not claim all promotion rules are covered. They define the minimum work to report for the session.

## 13. Complete charter example: retry on order creation

### Context

The order-creation API may time out while the client awaits a response. Clients may resend the same request. The main risk is creating two orders or charging twice if the first attempt succeeded yet the response was lost.

### Charter

| Field | Content |
|---|---|
| Charter ID | `CH-ORDER-RETRY-02` |
| Objective | Explore idempotency of order creation when requests are resent |
| Question | Does resending the same idempotency key create additional orders or transactions? |
| Risks | Duplicate orders, duplicate inventory holds, double charges, or inconsistent order state |
| In scope | Timeouts, retry with same key, retry with different payload, slow responses, and post-processing order status |
| Out of scope | Real bank payments, heavy load testing, production config changes |
| Data | One test cart, test account, unique key per scenario |
| Environment | Sandbox with payment stub or test payment gateway |
| Timebox | 45 minutes |
| Limits | No real financial transactions; no unbounded retry loops |
| Evidence | Idempotency key, request ID, order ID, payment reference, logs, and timestamps |

### Exploration directions

- Send a successful request and resend the same key.
- Simulate timeout after the server has recorded the order.
- Resend the same key with an identical payload.
- Resend the same key with a modified payload.
- Send two requests with the same key nearly simultaneously.
- Use a new key to verify a new request is treated as a distinct operation.
- Check final states of order, inventory, and test transactions.

### Evidence to verify

- Logical order count created.
- Inventory reservation or transaction count.
- Response for the retry attempt.
- Relationship among request ID, idempotency key, and order ID.
- Final state after asynchronous processing finishes.

If the system specifies that a different payload with the same key must be rejected, the charter should note this as expected behavior. Do not treat differing responses as bugs if the contract permits a specific outcome.

## 14. Roles in an exploration session

A session may be run by one person or multiple collaborators. Roles must be clear enough to know who decides scope, who executes, and who receives results.

- **Charter owner:** confirms objective, risks, scope, and limits.
- **Tester:** drives the session, picks experiments, observes, and records evidence.
- **Scribe:** logs actions, results, timestamps, and questions during pair testing.
- **Domain or technical expert:** helps explain rules, data, or architecture when needed.
- **Debriefer:** jointly evaluates outcomes, decides next steps, and confirms actionable findings.

In small teams, one person may wear multiple hats. What matters is avoiding ambiguity over who approves scope or external environment side effects.

### Pair testing and mob testing

In pair testing, two people explore one objective together; one may drive actions while the other observes, asks questions, and takes notes. Mob testing extends this to a group. A charter keeps the group aligned on one objective and prevents multiple people pursuing unrelated threads.

With multiple people, agree on how to log session IDs, data, findings, and owners. Avoid having two people modify the same shared data unaware of each other's impact.

## 15. Note-taking during the session

Good notes turn brief observations into reviewable evidence. There is no need to write a lengthy log of every minor action, but enough detail must be captured to reproduce key findings.

Items to record:

- Start and end times.
- Charter ID and objective.
- Version, environment, and configuration.
- Accounts, roles, and test data used.
- Exploration direction or heuristics applied.
- Notable actions and before/after states.
- Observed results and relevant expectations.
- Evidence: screenshots, request/response, logs, transaction IDs, or traces.
- New questions, hypotheses, and unclarified risks.
- Reasons for stopping or pivoting.

### Separating observations, hypotheses, and conclusions

Example:

- **Observation:** the cart page total does not change immediately after removing a discount code.
- **Hypothesis:** the UI has not updated state after the API response.
- **Next check:** reload the page and read total via API.
- **Provisional conclusion:** the API returns the new total, yet the UI shows the old total until refresh.
- **Evidence:** screenshot, API response, timestamp, and request ID.

Separating these layers avoids reporting hypotheses as confirmed defects.

## 16. Verifying and reporting findings

A finding during an exploration session may be a defect, a business question, a risk, unexpected-but-valid behavior, or an environment issue. Classify it before filing a bug.

### When is there enough evidence to file a defect?

Typically needed:

- Reproducible steps or repeatable action sequence.
- Preconditions, data, and environment.
- Actual behavior.
- Expected behavior or source rule.
- Supporting evidence.
- Impact severity and potential scope.

If expected results are unclear because rules are unconfirmed, log it as a question or finding needing clarification—do not invent a new rule.

### Finding record template

| Field | Content |
|---|---|
| Finding ID | Unique finding identifier |
| Session / Charter ID | Related session and charter |
| Summary | Observed behavior |
| Severity | Impact and suggested priority |
| Preconditions | Account, state, data, and configuration |
| Reproduction steps | Minimal action sequence |
| Actual result | Observed response, state, and effects |
| Expected result | Rule or requirement serving as oracle |
| Evidence | Screenshots, logs, requests, responses, traces, or IDs |
| Reproducibility | Always, intermittent, or unconfirmed |
| Status | Bug, question, risk, or environment issue |
| Next step | Investigation, regression test, business confirmation, or follow-up session |

### Minimal reproduction

When spotting unusual behavior, shorten the action sequence while keeping the failure intact. A short sequence helps developers find the cause and reduces noise from unrelated steps. Do not discard original evidence before saving needed data.

## 17. Post-session debrief

A debrief is a post-session discussion summarizing what was explored, key findings, and next steps. It is more than a time report.

Debrief questions:

1. To what extent was the primary objective answered?
2. Which areas were explored and which were not?
3. Which findings are confirmed and which remain hypotheses?
4. Which risks were reduced and which remain?
5. Are any business rules or behaviors unclear?
6. Which regression test cases should be created?
7. Is a follow-up charter or session needed?
8. Have data and environment been restored?

### Session value goes beyond bug counts

A session may find zero defects yet still create value if it:

- Clarifies an undocumented rule.
- Confirms a major risk is controlled within the investigated scope.
- Uncovers weaknesses in test data or environment.
- Produces test cases for previously untested behavior.
- Identifies an area needing deeper investigation.

Conversely, a high bug count does not prove session quality if findings are duplicates, lack evidence, or miss the objective.

## 18. Evaluating session completion and coverage

Do not measure exploration session quality solely by bug count or coverage percentage. Evaluate along multiple dimensions:

- How thoroughly the objective was investigated.
- Whether prioritized risks were tested.
- Whether key data classes, states, or branches were tried.
- Evidence quality and reproducibility.
- Open questions and reasons unresolved.
- New test cases or documents created afterward.
- Adherence to scope, timebox, and safety limits.

### Suggested outcome statuses

| Status | Meaning |
|---|---|
| Objective met | Sufficient evidence gathered to answer the primary question within scope |
| Partially completed | Partially explored; significant content remains untested |
| Blocked | Cannot continue due to environment, permissions, data, or dependencies |
| Stopped due to risk | Halted to avoid out-of-bounds impact or critical failure |
| Needs follow-up session | New findings or questions require another charter |

Record the status along with the reason. "Objective met" applies only to the recorded objective and scope, and does not mean an entire feature is verified.

## 19. Maintaining and improving charters

Charters can be updated before or during a session when new information arises, yet significant changes must be saved to understand actual scope. If objectives or boundaries shift substantially, version it or create a new charter.

Update a charter when:

- Business rules are clarified or change.
- New findings shift risk priorities.
- Environment or data fails initial conditions.
- A dependency becomes unavailable.
- Scope must be narrowed or expanded.
- The next session must focus on a new branch.

After multiple sessions, the team can review old charters to identify areas explored repeatedly and areas with sparse evidence. Do not treat old charters as immutable if features, versions, or risks have changed.

### Linking charters to test cases and requirements

Charters should have an ID and link to:

- Requirements, rules, or acceptance criteria.
- Risks and hypotheses.
- Executed exploration sessions.
- Generated findings and questions.
- Post-session regression or automated test cases.
- Tested product version and configuration.

This linkage lets the team trace which tests originated from exploration and why they were added to the test suite.

## 20. Reusable test charter template

```text
CHARTER ID:
SESSION NAME:
OWNER:
EXECUTOR / SCRIBE:

CONTEXT:
  Feature or change to explore.

PRIMARY OBJECTIVE:
  What to learn or risk to test.

QUESTIONS / HYPOTHESES:
  Investigable questions and evidence to seek.

IN SCOPE:
  Permitted flows, roles, data, states, and configurations.

OUT OF SCOPE:
  Items excluded from the session and reasons.

ENTRY / EXIT POINTS:
  Starting state and ending conditions.

DATA / PRECONDITIONS:
  Accounts, roles, baseline data, states, and restoration method.

ENVIRONMENT / DEPENDENCIES:
  Version, configuration, external services, and technical limits.

SUGGESTED HEURISTICS:
  Experiment directions to consider, not mandatory steps.

TIMEBOX:
  Duration and planned allocation.

LIMITS / STOP CONDITIONS:
  Prohibited impacts, stop thresholds, and blocker handling.

EVIDENCE TO SAVE:
  Requests, responses, logs, screenshots, IDs, and states.

DEBRIEF CRITERIA:
  Questions answered, residual risks, and next steps.
```

### Session report template

```text
SESSION ID:
CHARTER ID:
DATE / PLANNED TIMEBOX:
ACTUAL DURATION:
ENVIRONMENT / BUILD:
PARTICIPANTS:

OBJECTIVES INVESTIGATED:
SCOPE EXECUTED:
HEURISTICS USED:
CONFIRMED FINDINGS:
OPEN QUESTIONS / HYPOTHESES:
RESIDUAL RISKS:
UNTESTED AREAS:
STOP / PIVOT REASONS:
EVIDENCE / LINKS:
REGRESSION TEST CASES TO CREATE:
SESSION STATUS:
NEXT STEPS / OWNER:
```

## 21. Common mistakes

- **Charter lists only a feature name.** Testers do not know what to investigate.
- **Overly generic objective.** Cannot evaluate whether the session achieved results.
- **Overly broad scope.** Time gets fragmented and deep evidence is lacking.
- **Omitting out of scope.** Easy to accidentally trigger actions with unintended impact.
- **Turning a charter into a fixed script.** Loses the ability to adapt to findings.
- **No timebox.** Session drags on without a clear endpoint or priority.
- **Not preparing data and state.** Testers waste time finding starting conditions or cannot reproduce issues.
- **Not stating environment and dependencies.** Environment errors can be mistaken for product bugs.
- **Not controlling side effects.** May send real notifications, create real transactions, or alter real data.
- **Pivoting without recording reasons.** Final outcomes no longer reflect the initial objective.
- **Logging hypotheses as confirmed defects.** Causes misleading reports and hard investigations.
- **Reporting only bug counts.** Ignores learning value, residual risks, and new tests.
- **Skipping debrief.** Findings fail to turn into action items or regression tests.
- **Not restoring data.** Subsequent sessions may be skewed by leftover state.

## 22. Workflow for preparing and executing an exploration session

1. **Choose objective.** Identify the feature, risk, or question to clarify.
2. **Confirm source rules.** Gather requirements, acceptance criteria, and known facts.
3. **Write charter.** State objective, questions, in scope, out of scope, and entry/exit points.
4. **Define limits.** Agree on timebox, prohibited impacts, and stop conditions.
5. **Prepare environment and data.** Confirm build, config, roles, baseline states, and restoration method.
6. **Pick initial heuristics.** Base on risks and key data/state classes.
7. **Execute and observe.** Choose next actions based on results, noting significant changes.
8. **Pivot under control.** Tie new directions to objectives; create another charter if scope changes significantly.
9. **Verify findings.** Minimize reproduction, compare against oracle, and collect evidence.
10. **Close safely.** Stop actions, restore data, and confirm no unintended side effects remain.
11. **Debrief.** Evaluate objectives, findings, open questions, and residual risks.
12. **Turn outcomes into follow-up work.** Create bugs, business questions, regression test cases, or new charters.

## 23. Charter review checklist

Before starting, confirm:

- The charter has a clear ID, context, and primary objective.
- The objective is written as an investigable behavior, risk, or question.
- In-scope and out-of-scope boundaries are explicitly stated.
- Entry points, exit points, and initial states can be prepared.
- Required data, roles, and configurations are identified.
- Environment and dependencies are ready or have a fallback plan when blocked.
- Timebox and time allocation are reasonable.
- Impact limits, permissions, and stop conditions are clear.
- Starting heuristics exist while allowing adaptation.
- Evidence to save and oracle sources are defined.
- Debrief criteria and partial-completion statuses are clear.
- Data restoration and linkage of outcomes to requirements/risks are planned.

A test charter establishes the boundaries required for focused yet flexible exploration. When objectives, questions, scope, timebox, and impact limits are clearly defined, testers can adapt experiments to findings without losing focus. Recording evidence and holding post-session debriefs help turn new insights into reproducible defects, rules needing clarification, and valuable regression test cases.
