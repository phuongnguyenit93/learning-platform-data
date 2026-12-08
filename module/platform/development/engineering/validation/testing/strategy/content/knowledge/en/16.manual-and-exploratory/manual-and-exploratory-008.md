# Manual and Exploratory: Evaluating Exploratory Coverage and Information Gaps

## 1. Why evaluate exploratory testing coverage?

Exploratory testing is an activity that combines learning about the product, designing experiments, and executing checks simultaneously based on newly gathered information. Testers do not merely follow a fixed list of steps; they ask questions, form hypotheses, test different conditions, observe responses, and adjust exploration direction.

This flexibility uncovers issues that scripted tests might miss. However, without recording scope and results, the team struggles to know:

- Which journeys, rules, roles, and states have been explored?
- Which areas were only touched lightly, and which were tested deeply?
- Which critical conditions remain untested?
- Are there points that cannot yet be concluded due to missing requirements, data, permissions, or environment?
- Where should the next exploratory session focus to reduce risk?

Within **VALIDATION_TESTING_STRATEGY**, evaluating exploratory coverage turns flexible manual work into a traceable source of evidence. The goal is not forcing every exploratory session into a rigid script or producing a single percentage figure. The goal is honestly describing what was explored, evidence quality, and remaining gaps.

A good report distinguishes clearly among “tried and no defect found”, “tried and finding observed”, “not yet tried”, and “could not try”. These four states carry different meanings for quality decisions.

## 2. Understanding coverage properly in exploratory testing

### 2.1. Coverage is not just the count of tests executed

In automated testing, teams track passed test counts, line coverage, or branch coverage. Those metrics are useful within their scope, yet they do not fully reflect behavioral and risk exploration in exploratory testing.

One session might perform many clicks while repeating the exact same path. Another session might take few actions yet test a critical business rule across multiple states, roles, and failure conditions. Action counts or duration alone do not establish coverage quality.

Exploratory coverage must answer: **what scope was explored, to what depth, under which conditions, and with what evidence?**

### 2.2. Distinguishing types of coverage

| Coverage type | What is tracked | Example |
| --- | --- | --- |
| Code coverage | Lines, branches, or code conditions executed | Branch coverage of the pricing module |
| Requirement coverage | Requirements or acceptance criteria verified | Cancellation rules within cutoff window |
| Workflow coverage | Business journeys and steps explored | Create, pay, look up, and cancel booking |
| Risk coverage | Risks and failure modes investigated | Duplicate callbacks, double-booking, wrong access permissions |
| State/transition coverage | States and transitions exercised | PENDING to CONFIRMED or CANCELLED |
| Data coverage | Data groups, boundaries, and data quality tested | Missing, duplicate, huge, or malformed data |
| Role/permission coverage | Roles and authorization boundaries explored | Regular user, admin, cross-tenant user |
| Environment/platform coverage | Environments, devices, browsers, or configs tried | Mobile, desktop, time zones, and feature flags |
| Integration coverage | Boundaries and dependencies explored | Payment API, queue, email provider |

Not every dimension applies to every feature. Choose coverage dimensions based on risk, product goals, and how the system works.

### 2.3. Distinguishing explored from proven

During exploration, a tester may open a screen, try a few inputs, and observe no defects. That only demonstrates the specific actions and conditions performed.

Do not over-generalize:

- Opening a page does not mean every page state was tested.
- Testing one role does not mean the permission matrix was verified.
- Completing one successful transaction does not mean timeouts, retries, and duplicate callbacks were confirmed.
- Finding zero defects in a session does not mean the area carries no remaining risk.

Explicitly record exploration depth and conditions. When evidence is insufficient to conclude, mark the gap instead of inflating coverage with assumptions.

## 3. Building an exploratory coverage map

### 3.1. Start from goals, journeys, and risks

Before a session, determine:

1. Which capability or journey is under exploration?
2. Which users or roles use that capability?
3. Which business outcomes need confirmation?
4. Which risks could cause major consequences?
5. What recent changes or defect-prone areas exist?
6. Are there limits in environment, data, or dependencies?

Goals should be specific. “Explore the booking page” is too broad; “explore how the booking page reacts when a slot runs out while the user is confirming” creates a far clearer investigation direction.

### 3.2. Choose dimensions to track

A simple map can use these dimensions:

- **Feature:** feature or component to explore.
- **Journey:** user path from start to outcome.
- **Role:** identities, permissions, and user types.
- **State:** initial states, transitions, and end states.
- **Data:** common, boundary, abnormal, and historical values.
- **Operational conditions:** timing, load, network, timeouts, and dependencies.
- **Platform:** browser, device, OS, locale, or configuration.
- **Risk:** consequences, likelihood, and detectability.

Do not build a massive matrix for every combination. Select dimensions that alter behavior or risk levels. For high-cardinality dimensions, group via equivalence partitions or pick representative combinations.

### 3.3. Use meaningful coverage statuses

Use a consistent descriptive scale:

| Status | Meaning | Minimum evidence |
| --- | --- | --- |
| Not explored | No exploratory activity yet for this scope | Optional rationale or priority level |
| Touched | Viewed or lightly interacted without targeted checking | Note action and limitations |
| Partially explored | Some conditions or paths tried, with clear gaps remaining | Note tested and untested conditions |
| Explored per goal | Executed charter, reviewed outcomes, and logged evidence within defined scope | Log charter, data, environment, results, and notes |
| Needs re-exploration | Change, new finding, or evidence suggests old results no longer hold | Note cause and affected scope |
| Blocked | Cannot explore due to missing conditions, permissions, data, or dependencies | Log blocker, impact, and needed support |

These statuses describe exploration extent, not pass/fail judgment on the product. A scope may be “explored per goal” yet still contain defects; conversely, “not explored” does not mean a defect definitely exists.

### 3.4. Illustrative coverage matrix

Suppose you need to explore a booking journey:

| Scope | Role / data | Coverage status | Evidence or gap |
| --- | --- | --- | --- |
| Find time slot | Regular user, available slots | Explored per goal | Search results and filters accurate |
| Confirm booking | Regular user, available slots | Partially explored | Tried happy path; not yet tried two users confirming concurrently |
| Checkout | Sandbox approval | Explored per goal | Transaction linked to booking |
| Payment callback | Duplicate or late callbacks | Not explored | Need to create duplicate-event data and scenarios |
| Cancel booking | Paid user | Touched | Viewed UI; refund rules not yet verified |
| Access booking | Non-owner user | Blocked | Missing account with different role to test |

This matrix shows what scope was tried while highlighting two critical gaps: duplicate callbacks and cancellation/refund rules. The team can prioritize the next session by risk rather than continuing easy paths.

## 4. Designing charters for exploratory sessions

### 4.1. A charter is an investigation target

A charter describes the question or risk to explore, scope, and testing direction. It gives focus while letting the tester adapt as new information emerges.

A charter should contain:

- **Goal:** what to understand or confirm.
- **Scope:** features, journeys, roles, or boundaries.
- **Risks/hypotheses:** what could go wrong and why.
- **Exploration direction:** data, states, actions, or conditions to try.
- **Boundaries:** environment, accounts, data, and time constraints.
- **Evidence:** information to store for evaluating outcomes.

Example:

> Explore the possibility of double-booking a slot when two users confirm almost simultaneously. Test with two accounts and the same resource, observing responses to both requests, final booking state, and data consistency.

This charter is sharper than “test booking”, while leaving the tester free to choose how to generate concurrency or vary action order within environment limits.

### 4.2. Time-boxing and session-based testing

An exploratory session can be time-boxed to maintain focus and create a feedback rhythm. Session-based testing commonly combines:

- Agreed charter.
- Session duration.
- Notes on actions, observations, and emerging questions.
- List of defects or issues needing investigation.
- Debrief to review coverage and missing information.

Duration is an organizational boundary, not a quality metric. A long session does not automatically yield good coverage; a short session can produce critical findings if aimed at the right risk.

### 4.3. Adjusting charters when new information emerges

Exploration can expose unexpected behavior. For instance, while testing duplicate callbacks, the tester notices the system fails only if the callback arrives after an expiration job runs. You can:

1. Record the initial finding.
2. Update the hypothesis about root cause or condition.
3. Split out a new charter to investigate event ordering.
4. Maintain links between the original and new charters.
5. Update the coverage map once evidence arrives.

Do not expand one session endlessly for every finding. If a new direction has its own goal and evidence needs, log it as a follow-up task or charter.

## 5. Recording information gaps

Information gaps are missing data or understanding needed to evaluate behavior, select tests, or reach risk conclusions. A gap is not merely an unanswered question; it can be a technical blocker, missing oracle, or unverified assumption.

### 5.1. Common gap categories

| Gap type | Symptom | Example |
| --- | --- | --- |
| Unclear requirement | Expected outcome unknown in a scenario | Unclear whether booking stays held or releases on payment timeout |
| Missing business rule | Exception handling undefined | No policy for last-minute cancellations |
| Missing oracle | No basis to judge right/wrong | UI reports success, unclear which final state must be persisted |
| Insufficient data | Lack data or identities to create condition | Missing cross-tenant test accounts |
| Unrepresentative environment | Cannot reproduce condition needing exploration | Sandbox does not support duplicate callbacks |
| Unavailable dependency | Provider, queue, or other service unreachable | Notification service down in test environment |
| Lack of observability | Cannot trace state or execution path | No correlation ID between API and worker |
| Unclear scope | Unsure which components or roles belong in target | Undefined whether admin API is within UAT scope |
| Time/permission limits | Cannot perform needed activity | Lack permission to seed data or toggle feature flags |

Proper classification routes the issue to whoever can resolve it. QA cannot invent refund policies if the business owner has not defined them; developers may need to add telemetry if runtime evidence is missing.

### 5.2. Recording gaps as actionable questions

Avoid vague notes like “need more info about checkout”. Record:

- Specific question needing an answer.
- Why the answer affects testing or decisions.
- Affected scope and risks.
- Person or team able to supply the information.
- Required evidence or decision.
- When the answer is needed.

Example:

| Field | Content |
| --- | --- |
| Question | When a success callback arrives after the slot-hold window expires, should the system confirm the booking or send the transaction to reconciliation? |
| Impact | Cannot determine oracle for late callbacks; risk of confirming a slot already booked by someone else |
| Owner | Booking product owner and payments team |
| Required evidence | Approved business rule and final processing state |
| Priority | High because it affects both bookings and transactions |
| Next action | Clarify policy, update state model, and create exploratory charter |

### 5.3. Distinguishing unknown from untested

These two must be tracked separately:

- **Unknown:** missing information to define right behavior or how to test. For example, no rule exists for late callbacks.
- **Untested:** rule is known, yet testing has not been performed. For example, policy exists, yet no suitable account is available to test it.

Merging them risks wasting time running tests without an oracle, or repeatedly asking business questions when only test data setup is needed.

## 6. Assessing depth and evidence quality

### 6.1. Do not equate interactions with depth

An area is deeply explored when the tester examines conditions fitting the goal, observes outcomes, tries significant variants, and notes limits. Simply opening a screen or running one happy path does not prove depth.

Assess depth with these questions:

- Were main paths and key risk branches tried?
- Were data, roles, or states that alter behavior varied?
- Were relevant error, boundary, duplicate, delay, or interruption cases checked?
- Is there a clear enough oracle to determine right outcomes?
- Can results be reproduced using recorded data and conditions?
- Is evidence sufficient to distinguish product bugs from environment or dependency faults?

### 6.2. Evaluating evidence confidence

| Evidence level | Description | Interpretation |
| --- | --- | --- |
| Preliminary observation | UI or response noted without confirmed oracle | Use only to form questions |
| Conditional observation | Action performed and conditions noted, though outcome evidence is limited | Points to investigation direction; insufficient for broad conclusions |
| Reproducible evidence | Charter, data, environment, actions, and repeatable outcomes recorded | Can confirm a specific scope |
| Cross-checked evidence | Outcome verified across multiple appropriate sources, e.g., API and business state | Raises confidence for critical risks |

Not every exploration needs multi-source evidence. Raise cross-checking rigor when consequences of a wrong conclusion are high or initial observation sources are unreliable.

### 6.3. Distinguishing findings, suspicions, and confirmed defects

- **Finding:** unusual observation needing recording and evaluation.
- **Suspicion:** sign of a possible defect lacking sufficient evidence.
- **Confirmed defect:** actual behavior violating agreed requirements, rules, or properties.
- **Requirement question:** lacking criteria to decide whether behavior is right or wrong.

Do not turn every suspicion into a defect without checking; equally, never ignore a high-impact finding simply because it was not immediately reproduced. Record certainty level and missing evidence.

## 7. Prioritizing exploration gaps by risk

You cannot explore every combination in finite time. Prioritize by consequence, likelihood, difficulty of detection, and extent of missing evidence.

### 7.1. Signals requiring priority

- Flows handling revenue, transactions, access permissions, or critical data.
- Recent changes in areas with defect history.
- Integrations with providers or systems outside team control.
- Asynchronous processing, concurrency, timeouts, retries, and out-of-order events.
- Roles or tenants with distinct permissions.
- Boundary conditions, rare data, or historical data.
- Areas lacking an oracle or lacking telemetry.
- Key unverified assumptions.

### 7.2. Gap prioritization matrix

Each gap can be scored by impact (I), likelihood (L), and evidence gap (G), each from 1 to 5:

\[
P = I \times L \times G
\]

This score is a sorting aid, not a probability. Teams must agree on scales and elevate priority for mandatory requirements or severe consequences.

| Gap | I | L | G | P | Suggested action |
| --- | ---: | ---: | ---: | ---: | --- |
| Duplicate payment callbacks | 5 | 3 | 5 | 75 | Prioritize charter on idempotency and final state |
| Last-minute cancellation | 4 | 3 | 4 | 48 | Clarify rules and test boundary values |
| Icon colors on rarely used page | 1 | 2 | 2 | 4 | Fold into UI exploration when changes occur |

Scores only illustrate relative comparison. Real evaluations must reflect product data, defect history, and policies.

### 7.3. Deciding next steps

Every gap should lead to one of these actions:

- Clarify requirements or rules with the business owner.
- Prepare data, accounts, or environments.
- Improve observability or establish an oracle.
- Create a targeted exploratory charter.
- Write deterministic or regression tests once behavior is clear.
- Accept residual risk under proper authority and document boundaries.

Never close a gap merely by editing a status cell in a matrix. You need an answer, evidence, or an accountable acceptance decision.

## 8. Process for executing and updating coverage

~~~mermaid
flowchart TD
    A["Define goals and risks"] --> B["Select coverage dimensions to track"]
    B --> C["Create charter and prepare data"]
    C --> D["Execute exploration, record observations"]
    D --> E["Debrief: review findings and evidence"]
    E --> F["Update coverage map"]
    F --> G{"Important gaps remain?"}
    G -->|"Yes"| H["Classify and prioritize gaps"]
    H --> I["Clarify / prepare / create new charter"]
    I --> C
    G -->|"No"| J["Report explored scope<br/>and residual risks"]
~~~

### 8.1. Before the session

- Define goals, charter, and risks.
- Select appropriate coverage dimensions.
- Prepare accounts, data, environment, and permissions.
- Identify observation sources and how to store evidence.
- Log assumptions and unanswered questions.

### 8.2. During the session

- Record actions, data, states, and notable results.
- Log hypotheses, questions, and direction pivots.
- Capture defect reproduction details: timestamps, version, role, requests, or reference IDs.
- Distinguish findings, suspicions, and requirement questions.
- Monitor whether the charter still aligns with the goal.

### 8.3. After the session

- Debrief outcomes with stakeholders as needed.
- Update coverage status for each scope area.
- Record tested conditions and conclusion limits.
- Classify gaps by category and priority.
- Create defects, questions, setup tasks, or follow-up charters.
- Link findings to requirements, risks, and regression tests where appropriate.

## 9. Measuring without creating false coverage confidence

### 9.1. Useful metrics

Track:

| Metric | Meaning |
| --- | --- |
| Priority scope explored | Ratio or list of high-risk areas with exploratory sessions and evidence |
| Open critical gaps | Conditions not yet verified or not yet tried |
| Gap resolution rate | Gaps with answers, evidence, or accepted decisions |
| Findings by risk type | Shows whether exploration finds bugs in logic, data, permissions, integration, or environment |
| Finding reproducibility | Completeness of data, steps, and evidence for others to confirm |
| Time from finding to decision | Speed of clarifying and addressing issues |
| Scope needing re-exploration | Areas impacted by changes or new findings |

### 9.2. Avoiding metric misuse

Do not:

- Judge tester performance solely by bug count.
- Use exploration hours as a proxy for coverage.
- Treat every “touched” cell as confirmed.
- Treat zero findings as proof of zero bugs.
- Compare coverage ratios across features with differing complexity and risk without context.
- Force 100% across every coverage dimension when meaningless or unfeasible.

Metrics should guide where to explore next and where to improve observability. They must never incentivize busywork or checkbox documentation.

### 9.3. Reporting coverage by scope and limitations

A useful report should answer:

1. Which goals and charters were executed?
2. Which scopes, roles, data, and environments were explored?
3. What are the key findings and risks?
4. Which conditions were tried and which were not?
5. Which gaps remain open, why, and who owns them?
6. Where is additional exploration or testing needed?
7. What limitations prevent generalizing results?

Instead of writing just “80% coverage”, state that 8 of 10 priority journeys were explored, the other 2 are blocked by missing permissions, alongside the risk list and next actions.

## 10. Applied example: exploring an appointment booking workflow

### 10.1. Exploration goal

Assess risks across booking, payment, lookup, and cancellation journeys, especially consistency under concurrent actions or delayed events.

### 10.2. Suggested charters

| Charter | Exploration direction | Evidence |
| --- | --- | --- |
| Find time slot | Filters, time zones, near-current slots, and sold-out data | Request/response, displayed results, and timestamps |
| Concurrent booking | Two users confirming the same resource and slot | Outcomes of both requests, booking state, and non-overlap invariant |
| Uncertain payment outcome | Timeouts, late callbacks, duplicate callbacks, and page refresh | Transaction IDs, booking state, traces, and reconciliation |
| Cancel booking | Cutoff-boundary cancellations, already-canceled bookings, refunds, and different roles | Decision outcome, final state, and refund request |
| Data access | Non-owner accounts, other tenants, and admin roles | Responses, audit events, and zero leaked data |

### 10.3. Coverage matrix after one exploration round

| Dimension | Explored | Missing | Priority |
| --- | --- | --- | --- |
| Happy journey | Search, book, and sandbox payment | Rescheduling | Medium |
| States | CREATED, PENDING, CONFIRMED | EXPIRED and late callbacks | High |
| Roles | Regular user | Admin and cross-tenant user | High |
| Data | Available slots, valid inputs | Duplicate data and time boundaries | High |
| Integration | Successful payment | Timeouts, retries, and duplicate callbacks | Very high |
| Environment | Desktop browser | Mobile browser and other time zones | Medium |

### 10.4. Conclusions and actions

After this round, the team can conclude the happy path was explored in sandbox with one role and one platform. However, evidence is insufficient for duplicate callback handling, expired states, and cross-tenant access permissions.

Next actions:

1. Clarify the rule for callbacks arriving after a slot expires.
2. Prepare two accounts from separate tenants.
3. Create a charter testing duplicate events and retries.
4. Add correlation ID traceability across payment and booking states if missing.
5. Rerun exploration on mobile if that platform is in release scope.

This conclusion is far more actionable than a single aggregate number because it spells out current evidence, limits, and needed decisions.

## 11. Templates for sessions and information gaps

### 11.1. Charter template

~~~text
Session ID / name:
Goal:
Journey / feature:
Risk or hypothesis:

Scope:
- Roles:
- States:
- Data:
- Platform / environment:
- Dependencies:

Exploration direction:
Boundary conditions:
Expected duration:
Oracle / observation sources:
Evidence to record:
~~~

### 11.2. Session notes template

~~~text
Timestamp:
Tester:
Version / environment:
Charter:

Actions:
Data and conditions:
Observations:
Expected result:
Actual result:

Finding / suspicion:
Confidence level:
Evidence / reference IDs:
Questions raised:
Next direction:
~~~

### 11.3. Information gap template

~~~text
Gap ID:
Related scope / risk:
Type: requirement / rule / oracle / data / environment / permission / observability
Question or unknown:
Why this information is needed:
Impact if unresolved:
Owner:
Required evidence or decision:
Priority:
Next action:
Status:
~~~

### 11.4. Exploratory coverage report template

~~~text
Version / build:
Exploration round goal:
Time period:
Executed charters:

Explored scope:
- Journeys:
- Roles:
- States:
- Data:
- Environments / platforms:
- Integrations:

Key findings:
Risks with evidence:
Open gaps:
Blocked scope and reasons:
Conclusion limits:
Proposed next sessions:
Accountable owner:
~~~

## 12. Checklist for evaluating exploratory coverage

- [ ] Exploration goals tie to specific journeys, requirements, or risks.
- [ ] Coverage dimensions reflect how the product can fail.
- [ ] Clear distinction among not explored, touched, partially explored, explored per goal, and blocked.
- [ ] Every session has a charter and boundary conditions.
- [ ] Actions, data, environment, and observations are recorded enough to understand outcomes.
- [ ] Findings, suspicions, and requirement questions are classified separately.
- [ ] Gaps have specific descriptions, impacts, owners, and next actions.
- [ ] Priorities reflect consequences and evidence gaps.
- [ ] Debriefs occur and coverage maps update after sessions.
- [ ] Product changes or new findings trigger scope re-evaluation.
- [ ] Reports clearly state what was tried, untried, and conclusion limits.
- [ ] Coverage metrics are not used in place of evidence quality evaluation.

Evaluating exploratory coverage adds value when it shows what the team learned, how far it explored, and what information is still missing to make decisions. Coverage maps, charters, session notes, and gap lists keep exploration flexible while preserving focus, evidence, and traceability.
