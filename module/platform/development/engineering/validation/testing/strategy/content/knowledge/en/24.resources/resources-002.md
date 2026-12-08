# Estimation Using Experience, Analogous Work, and Team Consultation

Testing resource estimation is the process of predicting the effort, duration, skills, and conditions needed to complete a scope of work at an agreed level of quality. Estimation helps a team plan, balance capacity, identify dependencies, and align expectations with stakeholders. It is not a guaranteed promise of a completion date, because outcomes also depend on requirement clarity, complexity, environments, data, incidents, and unknowns.

When detailed calculation data is lacking, a team can combine three sources of knowledge: experience from past work, data from analogous work, and consultation with the people directly involved. Each source has strengths and limitations. Experience helps surface commonly overlooked tasks; analogous work provides realistic benchmarks; team consultation tests assumptions and uncovers differences in understanding. Combining them methodically yields a more reliable estimate than a single number picked by one person.

## 1. Identify the Exact Object Being Estimated

Before asking "how long will it take?", clarify exactly what will be performed. A test plan can include many types of work:

- Clarifying requirements, acceptance criteria, and risks.
- Designing strategies, test cases, charters, and test data.
- Preparing environments, accounts, tools, and access permissions.
- Writing or updating automated tests.
- Executing manual, exploratory, and specialized checks.
- Analyzing results, reproducing defects, and gathering evidence.
- Reporting, triaging, and coordinating resolution of findings.
- Retesting after bug fixes and running regression checks.
- Completing documentation, handoff, and release support.

If you estimate only test run time while omitting data preparation, defect investigation, and retesting, the plan will lack real effort. Conversely, if you add all wait time into execution effort without distinguishing them, the team may misjudge staffing needs.

Agree on estimation units. **Effort** is usually expressed in person-hours or person-days; **duration** is the calendar time from start to finish; **capacity** is the actual availability that can be dedicated to the work in a period. An activity needing 4 person-days may span 8 calendar days if the assignee devotes only half their time or has to wait for an environment.

## 2. Break Down Work Before Estimating

Estimating a large item by intuition often misses tasks and increases error. Break the scope into parts with clear outputs and completion criteria.

For example, instead of estimating "test payment feature" broadly, split it into:

| Work Item | Output |
|---|---|
| Clarify payment flows and risks | List of rules, happy paths, and exceptions |
| Prepare data and sandbox | Accounts, test transactions, and initial state |
| Test design | Test cases for success, decline, timeout, and duplicate callbacks |
| API and contract testing | Verification results for requests/responses and contracts |
| Integration testing | Evidence of interaction between orders and providers |
| Automated regression testing | Updated suite running on CI |
| Investigation and retesting | Reproduced defects, verified fixes, and reports |
| Acceptance summary | Criteria status and residual risks |

The breakdown should be fine-grained enough that domain experts understand how to execute and estimate it. Do not split every task into few-minute operations. Too-small items raise management overhead; too-large items hide dependencies and uncertainty.

For each item, document included scope, exclusions, inputs, outputs, owner, and definition of done. If parts remain unclear, log them as assumptions or items needing clarification rather than silently adding an unexplained time cushion.

## 3. Use Experience Evidence-Based

Personal experience is a valuable source when the estimator has previously performed similar work. Experienced engineers notice commonly forgotten steps such as environment configuration, waiting for access permissions, handling bad data, investigating flaky tests, or coordinating with dependent teams.

However, experience is vulnerable to selective memory. One unusually fast completion or one abnormal incident can lead an estimator to underestimate or overestimate the next task. To use experience better:

- Recall several recent executions, not just the standout success.
- Separate actual execution time from wait time.
- Note emergent work and its root causes.
- Compare past conditions against the new scope.
- Consider the skills of the actual assignee and their system familiarity.
- Explicitly state which factors in the estimate rely on personal experience.

For instance, an engineer who has written API tests for simple services can quickly estimate endpoint checks. However, if the new work involves multi-role authentication, multi-tenant data, asynchronous callbacks, and an unstable sandbox, past experience only partially applies. Involve people who understand the business domain, security, and integration to challenge assumptions.

Experience should never be used to dismiss input from less senior members. Newcomers often spot unclear requirements or convoluted workflows that veterans assume are normal.

## 4. Find Analogous Work as a Reference Benchmark

Analogous estimation uses data from completed work to predict new work. This approach is especially helpful in early stages when full breakdown is not yet possible or not all conditions are known.

A good reference task has:

- Similar testing objectives and types.
- Comparable complexity.
- Similar numbers of flows, APIs, roles, or configurations.
- Similar stability of requirements and architecture.
- Comparable environment, data, and dependency conditions.
- Equivalent team composition and execution capability.
- Actual recorded data for effort, duration, and emergent work.

Do not pick an analogous task just because its name or test case count matches. Two features may both have 20 test cases, yet one uses isolated data while the other requires multiple roles, asynchronous transactions, and reconciliation; effort can differ dramatically.

When using a reference benchmark, record:

1. Which historical task was selected.
2. What similarities exist.
3. Which differences have an impact.
4. Upward or downward adjustments and why.
5. Confidence level of the comparison.

For example, a previous API test cycle needed 5 person-days for 12 endpoints with one role and stable data. The new task has 10 endpoints but adds three roles, callbacks, and multi-tenant data. Do not scale the estimate down proportionally by endpoint count; adjust for authorization, integration, and data preparation complexity.

## 5. Adjust Analogous Work for Complexity

An adjustment factors table helps avoid mechanical comparisons.

| Factor | Increases Effort When | Decreases Effort When |
|---|---|---|
| Requirements | Many ambiguities or frequent changes | Criteria are confirmed and stable |
| Architecture | Multiple services, dependencies, or async flows | Simple boundaries, stable interfaces |
| Data | Requires large, sensitive, or heavily relational data | Reliable fixtures and data generators exist |
| Environment | Needs provisioning, approvals, or specialized setup | Environment is ready and reproducible |
| Security | Multiple roles, tenants, sensitive assets, or deep checks | Low-risk scope with existing controls |
| Automation | New framework, hard-to-stabilize tests, or CI setup needed | Reusable libraries, patterns, and pipelines exist |
| Team capability | Missing skills or need to learn new tech | Team is already familiar with system and tools |
| External dependencies | Sandboxes, vendors, or other teams are hard to coordinate | Stubs, contracts, and clear schedules exist |
| Regression scope | Many consumers or affected flows | Localized impact and clear dependency graph |

You do not need to convert every factor into a numerical multiplier. Qualitative adjustments like "higher than the reference task because multi-tenant authorization must be verified" paired with expected extra effort are sufficient. If multipliers are used, calibrate them with historical data to avoid creating false precision.

## 6. Consult the Team to Validate Assumptions

Team consultation gathers insights from people viewing the work from different angles. One person understands business logic, another knows infrastructure, and another understands release processes or defect history.

Invite the roles actually involved:

- QA or test lead who understands test scope and methodology.
- Developers who understand code structure, changes, and dependencies.
- Product owner or domain expert to confirm rules and priorities.
- DevOps, platform, or SRE who understands environments and deployment.
- Security specialist to assess risks and security checks.
- DBA or data engineer to support data and migrations.
- Integration or vendor owner when external dependencies exist.

Consultation does not mean everyone must attend every estimation meeting. Select participants based on the questions needing answers to avoid oversized, time-wasting meetings. If key expertise is missing, note the remaining uncertainty in the estimate and plan how to gather input later.

## 7. Run Structured Estimation Sessions

An effective estimation session requires advance preparation so discussion focuses on assumptions and differences.

### Before the Session

- Share objectives, scope, and relevant documents.
- Break work into deliverable items.
- Provide analogous task data if available.
- State time, environment, and skill constraints.
- Highlight unanswered questions.

### During the Session

1. Confirm everyone understands the same scope.
2. Clarify completion criteria and exclusions.
3. Review each item and its dependencies.
4. Estimate independently before discussion if anchoring bias from the first opinion is a risk.
5. Ask those with the highest and lowest numbers to explain their assumptions.
6. Record unclear items and risks.
7. Agree on an estimate range or how to resolve disagreements.

### After the Session

- Record results, assumptions, participants, and estimation date.
- Assign owners to verify open questions.
- Update estimates when scope or conditions change.
- Preserve initial estimate history for comparison and learning.

An estimation session should not turn into a debate to find one number that pleases everyone. The goal is to clarify the basis and uncertainty so the team can plan responsibly.

## 8. Use Independent Estimation and Planning Poker

When one person speaks the first number, others may subconsciously anchor to it. Independent estimation surfaces differences in understanding.

Planning Poker is a consultation technique commonly used in Agile teams:

1. The facilitator presents the item and completion criteria.
2. Team members ask clarifying questions.
3. Each member selects an estimate independently, often using an increasing sequence like Fibonacci or a team scale.
4. Everyone reveals their selection simultaneously.
5. The highest and lowest estimators explain their assumptions.
6. The team discusses differences, clarifies scope, and re-estimates if needed.
7. Record results alongside open risks or assumptions.

Planning Poker does not create precision by itself. Relative points are not person-days and should not be converted directly into schedule commitments unless the team has calibrated data. This technique helps expose gaps in understanding, especially when work involves many dependencies or differing approaches.

If an item is too large or lacks information, split it or run a short discovery spike rather than forcing the team to pick a number.

## 9. Use Three-Point Estimation to Express Uncertainty

A single number often hides uncertainty. Three-point estimation captures three scenarios:

- **Optimistic (O):** work proceeds smoothly under reasonable favorable conditions.
- **Most likely (M):** the most probable outcome under stated conditions.
- **Pessimistic (P):** work encounters justifiable difficulties, though still short of catastrophic scenarios.

The PERT formula can compute the expected value:

\[
E = \frac{O + 4M + P}{6}
\]

For example, a team estimates a testing item as O = 2 person-days, M = 4 person-days, P = 8 person-days:

\[
E = \frac{2 + 4(4) + 8}{6} = 4.33 \text{ person-days}
\]

This value is a weighted estimate, not a guarantee that the work will certainly finish in 4.33 days. The range from 2 to 8 days still reflects substantial uncertainty. If P is large due to an unconfirmed dependency, look for ways to reduce uncertainty rather than simply adding a multiplier.

All three points must rest on assumptions and data. Do not pick an overly rosy O or treat P as an unrelated disaster. Record which events would push the work toward P.

## 10. Distinguish Effort, Duration, and Capacity When Planning

Effort estimates do not directly dictate completion dates. Convert effort into a schedule based on available capacity and dependencies.

Example:

- Total estimated effort: 12 person-days.
- Two people can participate, each dedicating an average of 50% of their time.
- Theoretical daily capacity: 1 person-day.
- Minimum theoretical duration: roughly 12 working days, excluding dependencies and wait times.

Adding more people does not always reduce duration proportionally. Some tasks have mandatory sequences; newcomers need ramp-up time; multiple people editing a single resource can cause conflicts. Consider:

- Are people with the required skills actually available?
- Can the work be split independently?
- Do items have sequential dependencies?
- Do environments or devices limit concurrent users?
- Is time allocated for review, handoff, and coordination?
- Do participants have other operational or support duties?

Capacity should reflect actual working time after subtracting leave, meetings, support, and routine tasks. Never plan assuming 100% dedication to one project if that is untrue.

## 11. Factor Dependencies and Wait Time Into Estimates

Some testing tasks cannot begin as soon as an executor is free. They depend on:

- Approved requirements or designs.
- Builds or APIs from the development team.
- Environments, accounts, and access permissions.
- Datasets or data copies.
- Sandboxes and vendor schedules.
- Shared devices, licenses, or specialists.
- Bug fixes and new builds.
- Scope or exception decisions.

Distinguish **effort to handle a dependency** from **dependency wait time**. For example, setting up an account may take 2 hours of effort, while the approval workflow takes 3 calendar days. Recording only 2 hours fails to reflect when testing can actually start.

For high-uncertainty dependencies, note the owner, needed-by date, status, and fallback option. If a sandbox is not ready, fakes can verify logic early, but real sandbox verification must remain if it is a mandatory objective.

## 12. Account for Emergent Work, Investigation, and Retesting

Testing is not just running tests the first time. When defects appear, the team must reproduce them, gather evidence, analyze them, coordinate fixes, and re-verify.

Estimates should consider:

- Expected number of test rounds.
- Likelihood of defects and triage time.
- Complexity of reproduction.
- Wait time for fix builds.
- Regression scope after fixes.
- Likelihood of related defects emerging.
- Time to update tests, data, and documentation.
- Need to retest across multiple environments or configurations.

Do not add an arbitrary buffer percentage across every project. Examine historical data from similar tasks to see where extra effort typically comes from. When data is lacking, document assumptions and use a buffer matching the uncertainty level.

Also avoid double counting. If an item's estimate already includes one round of fixes and retesting, do not add the same work again in a summary section.

## 13. Manage Uncertainty, Assumptions, and Contingency Ranges

Uncertainty is whatever cannot be pinned down accurately at estimation time. Common sources include:

- Unconfirmed requirements.
- Evolving designs or APIs.
- New technologies or tools.
- Unready data and environments.
- Unpredictable external dependencies.
- Unclear regression scope.
- Lack of historical data or specialists.

Document each uncertainty alongside its impact and mitigation:

| Uncertainty | Potential Impact | Action to Reduce Uncertainty |
|---|---|---|
| Unclear refund rules | Test cases and data may need redesign | Workshop with business owner |
| Unstable vendor sandbox | Longer wait and investigation time | Confirm schedule, quota, and prepare fakes |
| Unknown API consumer scope | Missing contract tests | List consumers and review dependencies |
| Team unfamiliar with framework | Higher setup and test maintenance time | Short spike, pairing, or training |
| Large dataset not ready | Cannot evaluate representative performance | Prepare synthetic data or suitable copy |

Contingency should tie to specific risks, not unsubstantiated "just-in-case" padding. For risks removable via a brief discovery spike, execute that spike before locking the plan. For irreducible uncertainty, use range estimates and track as new information arrives.

## 14. Record Estimates, Confidence Levels, and Rationale

A usable estimate must explain how it was derived. Records can include:

| Field | Content |
|---|---|
| Item | Work to be estimated and its output |
| Scope | Inclusions, exclusions, and completion criteria |
| Effort | Effort range or estimated value |
| Duration | Expected calendar timeframe |
| Capacity | People and percentage of time available |
| Reference basis | Analogous work, historical data, or specialists |
| Assumptions | Conditions that must hold for the estimate to remain valid |
| Dependencies | Environments, teams, data, permissions, and vendors |
| Risks | Events that could increase effort or duration |
| Confidence level | High, medium, or low with rationale |
| Owner | Person updating and tracking |
| Review date | When to revisit as new information arrives |

Confidence level should not be a gut-feel label. For example, "medium" may mean scope is clear and reference work exists, yet the integration environment is unconfirmed. Stating reasons helps readers know what is needed to raise confidence.

## 15. Track Variance Between Estimates and Actuals

After completion, compare actual effort and duration against initial estimates. The goal is to learn how to estimate better, not to judge individuals based on hitting a target number.

Analyze:

- Which parts finished faster or slower than expected?
- Which tasks were missed?
- Which assumptions held or failed?
- Which dependencies caused waiting?
- Did scope change?
- Were there environment, data, or tool issues?
- Did actual skills and staffing differ from the plan?
- Did emergent effort recur across other projects?

Separate estimation variance from scope-change variance. If requirements grew after work started, log the change and re-estimate the addition instead of treating the entire gap as an initial forecasting error.

Use aggregated data across multiple tasks to calibrate estimation practices. Do not turn one outlier into a universal multiplier. Group by test type, technology, complexity, and team experience for fairer comparisons.

## 16. Example: Estimating Testing for a Refund Feature

A team needs to test an order refund feature. Scope includes APIs, authorization, payment provider integration, callback handling, and order status updates.

The team breaks down the work and uses a previous payment feature as a reference benchmark:

| Item | Estimation Basis | Expected Effort |
|---|---|---:|
| Clarify rules and criteria | Consult product and business | 1–2 person-days |
| Test design and risks | Experience testing transactions | 1–2 person-days |
| Prepare data, roles, and sandbox | Analogous integration work | 1–3 person-days |
| API, contract, and authorization | Endpoint count, roles, and permission matrix | 2–3 person-days |
| Callbacks, retries, and idempotency | Asynchronous complexity | 2–4 person-days |
| Regression and automation | Reuse level of current framework | 2–4 person-days |
| Triage, retest, and reporting | Defect history of payment flows | 2–4 person-days |

These ranges merely illustrate the analysis approach, not standard norms for all projects. Teams must substitute real data and capacity.

During consultation, developers note that callbacks may arrive before the system updates order status; the DBA confirms reconciliation data is needed; QA discovers the sandbox lacks support for some error codes; product confirms a partial refund policy. These insights alter the scope compared to the reference feature.

The team documents assumptions: the sandbox is granted in week one, API contracts are frozen before test authoring, and the environment can generate simulated transactions. If assumptions fail, effort and duration must be revisited. The team also separates execution effort from sandbox approval wait time.

After completion, the team compares actual person-days, wait time, and retest rounds against the estimate. If most variance stemmed from the sandbox, vendor dependency lead time should be scheduled earlier next time; if from missing partial-refund rules, improve refinement before starting testing.

## 17. Process Combining Three Knowledge Sources

The following workflow can be applied:

1. **Clarify scope:** define outputs, completion criteria, and exclusions.
2. **Break down work:** split into items small enough to estimate.
3. **Gather experience:** ask people who did similar work and review recent runs.
4. **Select reference benchmark:** find historical work with the closest scope and conditions.
5. **Adjust for differences:** evaluate complexity, data, environments, skills, and dependencies.
6. **Consult the team:** estimate independently, explain variances, and align on assumptions.
7. **Express uncertainty:** use ranges or three-point estimates where needed, noting risks and confidence.
8. **Convert to a plan:** distinguish effort, duration, and capacity; schedule around dependencies.
9. **Track and update:** adjust when scope or assumptions change.
10. **Learn from actuals:** compare against results, spot systematic biases, and update reference data.

~~~mermaid
flowchart TD
    A["Testing requirements and scope"] --> B["Break down into work items"]
    B --> C["Gather experience and historical data"]
    C --> D["Select analogous work"]
    D --> E["Adjust for differences and dependencies"]
    E --> F["Consult and estimate independently as a team"]
    F --> G["Agree on ranges, assumptions, and confidence"]
    G --> H["Plan by effort, duration, and capacity"]
    H --> I["Execute and record actuals"]
    I --> J["Compare, learn lessons, and update data"]
    J --> C
~~~

## 18. Resource Estimation Checklist

Before finalizing the plan, verify:

- Are scope, outputs, and completion criteria clear?
- Is work broken down sufficiently to spot omitted tasks?
- Does the estimate include design, data, environments, execution, triage, retest, and reporting?
- Is actual data from analogous work available?
- Have differences in complexity and dependencies been adjusted for?
- Have people with relevant expertise been consulted?
- Did team members have a chance to estimate independently and explain differences?
- Are effort, duration, and capacity distinguished?
- Are wait times for environments, permissions, and dependent teams reflected?
- Are assumptions, risks, and confidence levels documented?
- Are contingency buffers tied to specific risks and free of double counting?
- Are triggers defined for re-estimation?
- Will post-completion actuals be recorded to calibrate future estimates?

Estimating via experience, analogous work, and team consultation turns forecasting into an explainable, improvable process. Experience flags commonly missed work; analogous data provides realistic benchmarks; consultation validates assumptions and exposes differing understandings. When a team documents scope, dependencies, uncertainty, and compares against actual results, estimation becomes a tool for planning and learning rather than an unsupported commitment number.
