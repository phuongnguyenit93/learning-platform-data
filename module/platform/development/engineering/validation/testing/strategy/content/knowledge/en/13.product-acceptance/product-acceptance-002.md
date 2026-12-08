# Agreeing on Acceptance Criteria Before Development

Acceptance criteria describe the conditions that a feature, change, or work product must meet to be considered suitable for agreed needs. They help product owners, user representatives, developers, QA, and stakeholders share the same understanding of the target outcome before the team invests effort in building it.

In a validation testing strategy, acceptance criteria connect user needs with testing evidence. They answer the question: **What must be true for the authorized party to accept the result?** If only a feature name or general idea description is agreed upon, each person may interpret behavior, exception cases, and required quality levels differently. Differences often surface only after the feature has been implemented, making rework time-consuming and increasing risk.

Agreeing on criteria before development helps the team uncover ambiguities early, bound scope, design targeted tests, and avoid disputes over expectations after the product is built. Criteria can be adjusted as understanding evolves, provided every change is communicated and assessed for impact.

## 1. What Are Acceptance Criteria?

Acceptance criteria are a set of observable or verifiable conditions used to decide whether a requirement, user story, or feature satisfies agreed needs. They focus on required outcomes and behaviors in the context of use.

For example, the statement "users can reset their password" is not clear enough for development and testing. A team also needs to agree on:

- What information does the user use to initiate a password reset request?
- How does the system respond when the account exists or does not exist?
- How long is the reset link valid, and how many times can it be used?
- What happens when the link expires or has already been used?
- After a successful reset, how are existing login sessions handled?
- How does the user receive confirmation?

These answers form concrete acceptance conditions. As a result, the team can construct corresponding test scenarios and evaluate outcomes against agreed expectations.

Acceptance criteria should describe:

- **Outcome the user needs to achieve:** The supported task or business objective.
- **Applicable conditions:** Roles, initial state, data, and relevant context.
- **Expected behavior:** How the system must respond or change state.
- **Important exception cases:** Invalid data, insufficient permissions, dependency failures, or repeated actions.
- **Verification method:** Evidence or observation sufficient to conclude pass or fail.

Criteria do not need to describe every internal implementation detail. They need to be specific enough for parties to agree on behavior while preserving space for the technical team to choose an appropriate solution.

## 2. Why Must Criteria Be Agreed Upon Before Development?

If expectations are only clarified after coding is finished, the team may discover they built the right thing according to one interpretation, yet the wrong thing for actual needs. At that point, changes often affect design, source code, data, documentation, test cases, and release schedules.

Early agreement brings the following benefits:

1. **Creates shared understanding:** Product owners, user representatives, developers, and QA share the same definition of the target outcome.
2. **Exposes ambiguity:** Questions about rules, data, permissions, and edge cases are raised before they become defects.
3. **Supports estimation and planning:** The team clearly understands scope and can identify dependencies or unaccounted-for work.
4. **Guides design and testing:** Developers know the behavior to build; QA can prepare test scenarios and data.
5. **Reduces late changes:** Disagreements over expectations are resolved when the cost of change is still low.
6. **Establishes an acceptance baseline:** Results are evaluated against agreed conditions rather than subjective impressions or last-minute expectations.

For example, if the team only knows "apply discount code," they might overlook expired codes, exclusions for certain products, non-stackability, or per-customer limits. If these rules are discussed upfront, the team can design data, logic, and tests from the start.

## 3. Distinguishing Acceptance Criteria from Related Concepts

Acceptance criteria are often used alongside requirements, user stories, test cases, and Definition of Done, yet each concept serves a distinct purpose.

| Concept | Question Answered | Example |
|---|---|---|
| Requirement | What does the product or system need to provide? | Customers can cancel an order before it is handed over to the shipping carrier |
| User story | Who needs what capability and why? | As a customer, I want to cancel an eligible order so I do not receive items I no longer need |
| Acceptance criteria | What specific conditions prove the requirement/story meets the need? | An order in pending confirmation status can be canceled; the system updates status and displays confirmation |
| Test case | What steps with what data are executed to check a criterion? | Create a pending confirmation order, select cancel, check order status and history |
| Definition of Done (DoD) | What general completion standards must work meet? | Code is reviewed, automated tests pass, documentation is updated, and no critical unresolved defects remain |
| Test exit criteria | When is there enough evidence to conclude a testing phase? | High-priority scenarios have been executed and residual risks are documented |

Acceptance criteria typically attach to a specific feature or requirement. Definition of Done applies broadly across many work items in the team. Test cases turn criteria into execution steps and concrete evidence. Test results can support the acceptance decision, though the final decision still belongs to the authorized person per the process.

## 4. Who Participates in Agreeing on Criteria?

Criteria must be built with the participation of those who understand needs, rules, and feasibility. Writing criteria should not be delegated entirely to one role while asking others to merely sign off at the end.

| Role | Primary Contribution |
|---|---|
| Product owner or business representative | Explain goals, priorities, business rules, and acceptance decisions |
| User representative or domain expert | Describe actual workflows, pain points, exceptions, and usage expectations |
| QA/tester | Ask questions about testability, edge cases, data, and risks |
| Developer | Assess feasibility, technical dependencies, system states, and architectural impact |
| UX/UI or accessibility specialist | Clarify interaction behavior, displayed content, and accessibility needs |
| Operations, security, or other specialists | Add conditions on reliability, permissions, data, monitoring, and compliance where relevant |

The product owner or authorized delegate is accountable for clarifying and accepting business rules. QA helps ensure criteria are testable and cover risks. Developers confirm the understanding is implementable and highlight dependencies. User representatives help the team avoid crafting criteria that reflect only an internal perspective.

A small team may have one person wear multiple hats, but it must be documented who has decision authority when disagreements arise. If criteria affect security, finance, safety, or compliance, invite the appropriate specialists and authorities.

## 5. Process for Agreeing on Criteria Before Development

A practical process can be organized into the following steps:

1. **Define goals and users:** State the problem to solve, user groups, and desired business outcome.
2. **Review requirements and scope:** Identify related features, applicability conditions, dependencies, and out-of-scope parts.
3. **Analyze the main flow:** Describe the normal journey from initial state to desired outcome.
4. **Explore exceptions and risks:** Examine bad data, missing permissions, repeated actions, timeouts, abnormal states, and interactions with other systems.
5. **Write verifiable criteria:** Use clear language with observable conditions and outcomes.
6. **Review feasibility and completeness:** QA, developers, and relevant specialists check whether criteria have contradictions, missing info, or untestable parts.
7. **Agree and record:** The requirement owner and stakeholders confirm the criteria version, assumptions, and open items.
8. **Link to design and testing:** Translate each criterion into test scenarios, data, evidence, and responsibilities.
9. **Manage changes:** When requirements change, assess impact on design, testing, schedule, and stakeholders before updating criteria.

A long meeting is not necessarily needed for every requirement. The team can collaborate during refinement, cross-functional working sessions, or document reviews. What matters is that those who need to decide have an opportunity to raise questions and the agreed outcome is recorded.

## 6. Writing Clear and Verifiable Criteria

A good criterion allows two independent readers to read it and understand virtually the same pass condition. Avoid vague words like "fast," "friendly," "reasonable," "complete," "easy to use," or "works well" without a specific evaluation method.

Examples:

| Vague Phrasing | Verifiable Phrasing |
|---|---|
| The page must load fast | Under agreed load and environment conditions, 95th percentile response time does not exceed the required threshold |
| Users receive appropriate notifications | After successful order cancellation, the UI displays confirmation and the order appears with status "Cancelled" |
| Discount codes must work properly | Valid codes meeting order conditions and within usage limits apply the exact published discount |
| The system must be secure | Users who do not own an order cannot view or modify it via UI or API |
| Error messages are easy to understand | When an email format is invalid, the form highlights the field to fix and preserves valid inputs already entered |

For quantitative metrics, state units, measurement conditions, data, and calculation methods. "Response time under two seconds" must clarify where measurement starts and ends, under what load, in which environment, and for what percentage of requests. Without context, a seemingly concrete number can still lead to different interpretations.

### 6.1. Using the Given–When–Then Structure

For conditional behavior, the Given–When–Then structure helps clearly express initial state, action, and expected outcome.

```text
Given: The order is in "Pending confirmation" status
       and the customer is the order owner.
When:  The customer requests order cancellation.
Then:  The system transitions the order to "Cancelled",
       records the cancellation timestamp, and displays confirmation.
```

Each part has a role:

- **Given:** Conditions, data, and state required before the action.
- **When:** The triggering action or event.
- **Then:** Observable outcomes, including state, data, feedback, or permitted side effects.

This structure is especially useful for business rules with multiple states. Do not cram multiple independent behaviors into one criterion; split them into separate scenarios for readability and testability.

### 6.2. Write by Outcome, Avoid Prescribing Implementation

Criteria should describe what users or systems need to observe. For instance, "the customer receives a confirmation email within one minute after successful payment" describes an outcome. "Must use library X and insert the notification into table Y" is usually an implementation decision, unless it is an approved technical constraint.

Separating desired outcomes from solutions lets the team choose a better design while preserving quality expectations. If a specific technology, protocol, or mechanism is mandatory, record it as a justified technical constraint and link it to related criteria.

## 7. Covering Main Flows, Exceptions, and Boundaries

Criteria describing only the happy path are usually insufficient. The team needs to consider how the system behaves when conditions change or a step cannot be completed.

For each feature, consider:

- **Main flow:** Users perform the task under normal conditions.
- **Invalid data:** Missing fields, wrong format, out of bounds, or outside allowed value domains.
- **Boundary values:** Values just below, at, and just above business limits.
- **Permissions:** Users with different roles or without permission to perform the action.
- **State:** Actions performed in valid and invalid states.
- **Repeated or concurrent actions:** Multiple clicks, resubmitting requests, or multiple users updating the same data.
- **Dependency failures:** External services are slow, unavailable, or return unexpected data.
- **Recoverability:** How the system preserves data, rolls back, or allows retries.
- **Accessibility:** Whether users can complete tasks using a keyboard, screen reader, or supported interaction methods.

Not every feature needs separate criteria for every case. Select based on risk and consequences if behavior is wrong. Scenarios with high financial, data, or access-control impact must be clarified before development.

## 8. Example: Agreeing on Criteria for an Order Cancellation Feature

Suppose the user story is:

> As a customer, I want to cancel an order before it is handed over to the shipping carrier so I do not receive goods I no longer need.

After discussing with the product owner, QA, and developers, the team may agree on the following criteria:

**AC-01 – Cancel an eligible order**

```text
Given: The order belongs to the current customer and is in
       "Pending confirmation" status.
When:  The customer selects cancel order and confirms the action.
Then:  The order transitions to "Cancelled" status and the UI displays
       a successful cancellation result.
```

**AC-02 – Prevent canceling a handed-over order**

```text
Given: The order has been handed over to the shipping carrier.
When:  The customer submits a cancellation request.
Then:  The system does not change the order status and informs the user
       that the order is no longer eligible for cancellation per policy.
```

**AC-03 – Prevent others from canceling the order**

```text
Given: A logged-in user does not own the order.
When:  The user submits a cancellation request for that order via UI or API.
Then:  The system rejects the request, leaves the order unchanged,
       and does not disclose sensitive owner information.
```

**AC-04 – Record cancellation history**

```text
Given: An order is successfully canceled.
When:  The system finishes processing the cancellation request.
Then:  Order history records the timestamp, request source,
       and new status per the audit policy.
```

The team also needs to clarify questions before starting: if the order is already paid, is the refund automatic or does it require a separate process? If the warehouse has reserved stock, when is inventory released? If two cancellation requests arrive nearly simultaneously, what result is valid? Which channels send notifications? These questions can become additional criteria if within feature scope.

From the criteria above, QA can create test cases for the rightful owner, other users, order states, repeated actions, and audit results. Developers can design state transitions and permission checks. The product owner has a basis to confirm the feature meets policy.

## 9. Including Non-Functional Requirements in Acceptance Criteria

Acceptance criteria are not just for functionality. Where appropriate, include important quality attributes in acceptance conditions or link to broadly applicable quality standards.

Groups commonly needing consideration:

| Attribute | Example Verifiable Criterion |
|---|---|
| Performance | Under agreed load and configuration, 95th percentile response time does not exceed the required threshold |
| Security | Unauthorized users cannot access data beyond their granted scope; sensitive actions are logged per policy |
| Accessibility | Core operations can be performed via keyboard and UI components have appropriate names/labels for assistive technology |
| Compatibility | Critical flows work on supported browsers and devices in the approved list |
| Reliability | When a dependency is temporarily unavailable, the system responds per error rules and recovers without duplicate side effects |
| Observability | Business flow errors can be traced via correlation IDs and required metrics |
| Privacy | Personal data is processed, displayed, and stored per agreed purpose and policy |

For requirements applying broadly across many features, reference a shared quality standard or Definition of Done rather than copying the same criterion into every story. However, feature-specific risks still require dedicated criteria.

## 10. Quality Check for Acceptance Criteria

Before agreeing, the team should self-check criteria with these questions:

- **Clear:** Do readers understand the same conditions and outcomes?
- **Verifiable:** Can pass or fail be determined via observation, data, or evidence?
- **Complete per risk:** Have the main flow and important exceptions been considered?
- **Consistent:** Do criteria contradict one another, other requirements, or business policies?
- **Feasible:** Can the team build and verify within available resources, environments, and dependencies?
- **Sufficiently independent:** Does each criterion describe an individually assessable outcome without mixing unrelated behaviors?
- **Traceable:** Can the criterion be linked to corresponding needs, stories, risks, and test cases?
- **Owned:** Who interprets and decides if differing interpretations arise?

An unverifiable criterion must be clarified before development or recorded as an assumption/risk with an owner. Do not keep vague statements merely to mark a requirement as complete.

## 11. Linking Criteria with Requirements, Risks, and Testing

Acceptance criteria create a bridge between product goals and verification activities. The team can maintain a simple linkage as follows:

| Need or Risk | Criterion | Evidence/Test | Verifier |
|---|---|---|---|
| Customers can cancel eligible orders | AC-01 | Valid state testing and confirmation UI check | Product owner, QA |
| Handed-over orders are not wrongly canceled | AC-02 | Boundary state testing and order data check | Product owner, QA |
| Others' orders cannot be canceled | AC-03 | Authorization testing at UI and API | QA, security specialist |
| Cancellations are traceable | AC-04 | History and log verification per policy | QA, operations/business |

Linkage helps the team know whether each criterion has evidence and the impact when criteria change. If a requirement has multiple criteria, ensure all important criteria are checked. If one test case verifies multiple criteria, reporting must clearly show the result for each condition.

Do not use test case count as the sole proxy for coverage. What matters is that every important criterion and risk has appropriate evidence, under explainable and reproducible conditions.

## 12. Managing Criteria Changes After Agreement

Requirements may change due to user feedback, policy adjustments, newly discovered risks, or new technical constraints. When that happens, acceptance criteria must be updated in a controlled manner.

The change process should include:

1. Recording the reason and proposer of the change.
2. Identifying affected criteria, requirements, and user groups.
3. Assessing impact on design, source code, data, test cases, estimates, and release schedule.
4. Discussing with the business owner, QA, developers, and relevant specialists.
5. Updating the criteria version and notifying those doing the work.
6. Re-confirming evidence or test plans if scope changes.

Do not silently alter acceptance conditions after the team has started development. If new criteria increase scope or alter behavior, the team must adjust plans and re-agree on priorities.

When a criterion is relaxed due to time constraints, clearly record the accepted risk, the acceptor, and the follow-up plan. Lowering standards must not be disguised as "passed" if evidence no longer meets original expectations.

## 13. Readiness Conditions to Start Development

A team can use acceptance criteria as part of a Definition of Ready or refinement checklist. Before pulling an item into development, verify:

- Goals and relevant users are clear.
- Scope and major dependencies have been identified.
- Acceptance criteria are written and agreed upon with the owner.
- Key business questions are answered or have an owner and deadline.
- Major risks and relevant non-functional requirements have been considered.
- The team understands how to verify outcomes and can prepare needed data/environments.
- Work size is clear enough to estimate and plan.

Definition of Ready is a team practice, not a mandatory rule applied identically across every methodology. For exploratory work or concept experiments, the team may accept some open unknowns, provided learning objectives, boundaries, and decision conditions are documented.

## 14. Common Mistakes

- **Writing criteria after development:** The team misses the chance to catch expectation differences before change costs rise.
- **Using vague phrasing:** "Works well" or "easy to use" does not specify what evidence is sufficient.
- **Describing only the happy path:** Overlooking bad data, permissions, abnormal states, and dependency failures.
- **Letting one role decide alone:** Lacking QA, technical, or user perspectives can produce incomplete criteria.
- **Describing solutions instead of outcomes:** Premature implementation constraints can reduce technical options without increasing acceptance value.
- **Ignoring non-functional aspects:** Functional correctness does not guarantee the product meets performance, security, accessibility, or reliability needs.
- **Mixing multiple behaviors into one criterion:** Makes it hard to tell which part passed and which failed.
- **Not recording owners and assumptions:** When disagreements occur, the team does not know who decides or which conditions need verification.
- **Changing criteria without notification:** QA and developers may continue working against an outdated version.
- **Treating passed criteria as comprehensive quality proof:** Criteria cover only what was agreed; the team still needs to assess risks and untested areas.

## 15. Checklist for Agreeing on Criteria Before Development

Before moving a work item into development, the team can use the following checklist:

- [ ] User goals and business outcomes are clearly described.
- [ ] Scope, roles, and initial conditions are defined.
- [ ] Main flow and important exception cases have been considered.
- [ ] Each criterion has observable outcomes and a verification method.
- [ ] Quantitative thresholds specify units, measurement conditions, and applicable scope.
- [ ] Non-functional requirements and specific risks have been considered.
- [ ] QA and developers have reviewed testability and feasibility.
- [ ] The product owner or authorized person has confirmed business rules.
- [ ] Assumptions, dependencies, and open questions have assigned owners.
- [ ] Criteria are linked to requirements, risks, and the test plan.
- [ ] The process for updating criteria when changes occur is clear.

Agreeing on acceptance criteria before development helps the team turn expectations into verifiable conditions. When users, product owners, QA, and developers jointly clarify outcomes, exceptions, and required evidence, the team reduces misunderstandings, designs tests early, and makes acceptance decisions based on agreed terms.
