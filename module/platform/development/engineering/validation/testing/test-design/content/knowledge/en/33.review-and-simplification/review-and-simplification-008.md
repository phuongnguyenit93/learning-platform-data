# Cross-Reviewing with Domain Experts and Implementers

A test suite can appear comprehensive yet still verify the wrong thing relative to what the product must guarantee. A test author might misunderstand a business rule, omit an exception, or assume a state that cannot exist. Conversely, a test might describe the business logic accurately yet be impossible to execute because there is no way to create the data, observe the outcome, or control dependencies in the real system.

Cross-reviewing catches both classes of problems before tests are relied upon as evidence. Domain experts verify the correctness of rules, conditions, exceptions, and user-facing outcomes. Implementers verify technical feasibility, data states, system boundaries, observability, and execution mechanics. Test designers bridge both perspectives into clear, runnable, and traceable test cases.

**Cross-review** is an activity where people with complementary expertise examine the same requirement, model, or test design from distinct perspectives. Its goal is to uncover wrong assumptions, omissions, contradictions, and hard-to-verify phrasing, then record decisions and update documents. It is neither a rubber-stamp sign-off step nor someone skimming and saying "looks fine."

This lesson focuses on organizing cross-reviews with domain experts and implementers during test case design. Topics include preparing materials, assigning roles, asking questions, checking examples and exceptions, assessing feasibility, logging findings, resolving disagreements, tracking actions, and verifying changes. A running example uses the course enrollment feature of a learning platform.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why test designs must be reviewed from both business and implementation perspectives.
- Distinguish responsibilities among domain experts, implementers, and test designers.
- Prepare requirements, rules, models, test cases, and questions ahead of a review session.
- Check completeness, consistency, and traceability of a test design.
- Ask targeted questions to clarify conditions, exceptions, states, and expected results.
- Assess feasibility of data, environments, tools, and oracles.
- Classify findings into defect, clarification, assumption, risk, or improvement.
- Record disagreements and well-grounded decisions.
- Track follow-up actions after reviews and verify changes.
- Select review formats suited to complexity and risk.
- Avoid biases, ceremonial reviews, and unapproved requirement changes.
- Produce review minutes usable for traceability and release decisions.

## 1. Why Is Cross-Review Necessary?

Test design typically passes through several layers of interpretation:

1. User needs or product goals.
2. Business rules and policies.
3. Requirements, acceptance criteria, and behavior models.
4. Test conditions, test scenarios, and test cases.
5. Test implementation, data, and observation mechanisms.

At each step, meaning can accidentally narrow, expand, or drift. Cross-review checks whether the chain of interpretation preserves the original intent and remains executable.

### 1.1. Risks of Single-Person Self-Review

Test authors may:

- Carry unstated personal assumptions without realizing it.
- Interpret a term technically when business uses a different meaning.
- Test only the happy path while missing exception policies.
- Base expected results on the current implementation instead of the contract.
- Design test steps incapable of constructing the required state.
- Overlook side effects such as payments, emitted events, or audit logs.

Implementers may:

- Explain how the system currently behaves without confirming whether that matches policy.
- Treat current code limitations as business rules.
- Miss required behaviors not yet implemented.
- Suggest dropping hard tests rather than solving how to verify them.

Domain experts may:

- Describe goals at a high level without defining boundary conditions.
- Be unaware of technical states that affect outcomes.
- Assume operations happen instantaneously when the system processes asynchronously.
- Overlook provider errors or intermediate transition states.

Cross-review combines perspectives to expose these blind spots.

### 1.2. Two Core Questions

- **Is it business-accurate?** Does the test reflect the policies, rules, entitlements, exceptions, and outcomes users need?
- **Is it executable?** Can we prepare the state, trigger the behavior, observe the outcome, and distinguish PASS/FAIL in the system?

A test is only good when it answers both questions.

### 1.3. Review Does Not Replace Test Execution

Reviews can uncover wrong, missing, or infeasible test cases. They do not prove the implementation works. After review, tests must still be executed, evidence collected, and defects resolved.

## 2. Participants and Their Perspectives

Participant composition depends on the organization. One person may wear multiple hats, yet responsibilities and decision authority must be explicit.

| Role | Primary perspective | Core question |
|---|---|---|
| Domain expert / business SME | Policies, rules, terminology, exceptions | Is this outcome accurate for the business? |
| Product owner / business analyst | Scope, priority, acceptance criteria | Which requirements are mandatory and what is out of scope? |
| Developer / implementer | Processing flow, states, APIs, data, dependencies | Can this test be executed and observed? |
| Architect / technical lead | Boundaries, transactions, consistency, architecture | Are any system interactions or constraints missed? |
| Tester / test designer | Coverage, oracles, data, independence | Will this test catch wrong behavior and stay traceable? |
| Operations / SRE | Operations, recovery, metrics, environments | Can operational conditions be observed and reproduced? |
| Security / privacy specialist | Permissions, sensitive data, abuse | Does the test cover relevant security risks? |

Not every review needs every role. Choose participants by topic and risk. For example, tuition calculation tests need someone who understands pricing policy; concurrent enrollment transaction tests need database and implementation expertise.

### 2.1. What Does the Domain Expert Confirm?

- Meanings of terms and statuses.
- Conditions permitting an action.
- Precedence rules when multiple conditions occur simultaneously.
- Exceptions, waivers, and rare situations.
- User-facing outcomes.
- Business side effects required or forbidden.
- Ordering and effective dates of policies.
- Applicability scope across roles, products, tenants, or timeframes.

### 2.2. What Does the Implementer Confirm?

- Which components receive and process actions.
- Where state is stored and through which steps it changes.
- Which APIs, events, queues, or jobs are involved.
- Transactions and atomicity boundaries.
- How to construct input data and precondition states.
- How to observe outcomes and side effects.
- Which dependencies must be real, can be faked, or need contract tests.
- Timeouts, retries, idempotency, and eventual consistency.
- Environment constraints and automation feasibility.

### 2.3. Test Designers Bridge the Gap

Test designers do more than take notes. They must:

- Bring ambiguous questions into the open.
- Translate answers into concrete test conditions.
- Verify expected results do not contradict one another.
- Distinguish confirmed rules from assumptions.
- Propose additional tests when gaps emerge.
- Update traceability and record decisions.

Reviews do not transfer policy approval responsibility from business owners to testers or developers.

## 3. Artifacts to Bring into Review

Cross-review works well when participants inspect a structured artifact package and know which parts need verification.

### 3.1. Input Artifacts

- Source goals or requirements.
- Business rules and glossary.
- Acceptance criteria.
- Process or state models.
- Decision tables.
- Related API, event, or interface contracts.
- Risk register or defect history.
- Supported versions and platform scope.

### 3.2. Test Design Artifacts

- Test conditions.
- Test scenarios.
- Test cases with preconditions, data, execution steps, and expected results.
- Traceability matrix.
- Equivalence partitions and boundary values.
- Decision tables and state transitions.
- Test data and fixtures.
- Test oracles and evidence sources.
- Environment, dependency, and cleanup plans.

### 3.3. Do Not Ask Reviewers to Read Everything

Send the exact sections needing review and highlight questions. For long documents, provide:

- Scope summary.
- Key rules.
- Changes since the previous review.
- Undecided open questions.
- Representative test cases.
- Known risks or findings.

Reviewers still need links to authoritative sources to check context when needed. Summaries do not replace source requirements.

## 4. Preparing Before the Review Session

Reviews should not start with the group reading a document on screen for the first time. Facilitators must prepare so meeting time is spent verifying and solving issues.

### 4.1. Defining Review Objectives

Examples:

- Confirm enrollment rules are interpreted accurately.
- Check rejection cases and exceptions.
- Verify concurrency tests have proper oracles.
- Assess feasibility of tests against the database and event broker.
- Verify traceability from acceptance criteria to tests.

Avoid overly broad goals like "review the entire test design" if time and expertise are insufficient.

### 4.2. Locking Scope and Versions

Record:

- Module or feature.
- Release or build.
- Requirement version.
- Test design version.
- In-scope and out-of-scope items.
- Known dependencies.

If reviewers read an old draft while the test designer has updated it, findings may no longer apply.

### 4.3. Distributing Materials Ahead of Time

Send prior to the review:

- Links to requirements and test design.
- Objectives and scope.
- Questions needing answers from domain experts.
- Questions needing verification from implementers.
- Conventions for logging findings.
- Response deadline if conducting an asynchronous review.

### 4.4. Preparing Concrete Examples

Instead of asking "is the rule right?", bring examples:

- Course has exactly one seat left.
- Course just closed registration.
- Learner is locked after opening the enrollment page.
- Two requests arrive nearly simultaneously.
- Payment times out while the provider may have processed it.

Concrete examples expose differing interpretations faster.

### 4.5. Readiness Check

Before the session, confirm:

- Reviewers have the right expertise.
- Documents have versions and source links.
- Questions are answerable within participants' scope.
- Policy decision-makers are present or reachable via a feedback channel.
- Enough time is allocated for high risks.

If decision authority is absent, log questions without turning others' opinions into official decisions.

## 5. Step-by-Step Review Process

A straightforward workflow can consist of six steps:

1. Open and reiterate objective and scope.
2. Confirm terminology and source rules.
3. Walk through test conditions and scenarios.
4. Inspect test cases, data, expected results, and evidence.
5. Record findings, decisions, and actions.
6. Summarize agreed items, open items, and owners.

### 5.1. Opening

The facilitator reminds everyone of:

- Review objective.
- Document versions.
- Scope.
- Roles and decision authority.
- How findings will be recorded.
- Timeboxing per topic.

### 5.2. Confirming Business Language

Before reviewing test cases, align on terminology:

- Does "registration open" mean requests can be submitted or enrollment can complete?
- Is "seats available" counted by confirmed enrollments or also active reservations?
- Does "paid" mean provider confirmation or system-committed state?
- Does "cancel" release the seat immediately or via background processing?

One ambiguous term can cause multiple test cases to fail in the exact same wrong way.

### 5.3. Reviewing by Rule, Not Just Line by Line

For each rule:

- Identify conditions.
- Identify outcomes.
- Look for valid and invalid cases.
- Check boundaries and exceptions.
- Check before/after states.
- Check side effects.
- Check which tests provide evidence.

This helps reviewers spot gaps between rules and tests rather than merely wordsmithing text.

### 5.4. Reviewing Feasibility

For each test case, ask:

- Can preconditions be constructed?
- Can data be set up in the exact required state?
- Which action triggers the logic?
- Where does the test observe outcomes?
- Is there latency or eventual consistency?
- Can it re-run without pollution from prior data?
- Which dependencies must be real?
- What does the test clean up?

### 5.5. Closing the Review

Summarize:

- Confirmed rules.
- Accepted test cases.
- Findings needing fixes.
- Questions pending decision.
- Residual risks.
- Owners and deadlines.
- Document version to be updated.

Never end merely with "everyone agrees."

## 6. Business Review: Core Questions

Domain experts should focus on the accuracy and completeness of the described behavior.

### 6.1. Allow and Deny Conditions

- Who is permitted to perform the action?
- Which conditions must be satisfied?
- Does one condition take precedence over another?
- If multiple conditions are invalid simultaneously, which error is returned?
- Are there exceptions or exemptions?
- Do rules vary by tenant, course type, or user group?

### 6.2. Boundaries and Exceptions

- What are the minimum/maximum accepted values?
- What happens just below and above boundaries?
- Does a missing field differ from null or empty?
- Does behavior change with legacy or out-of-sync data?
- Are there exceptions for dates, timezones, or schedules?

### 6.3. States and State Transitions

- Which states exist?
- Which events allow state transitions?
- Are there forbidden transitions?
- Can terminal states ever change?
- Are repeated actions idempotent?
- Do cancellations, refunds, or retries alter outcomes?

### 6.4. Outcomes and Side Effects

- Which messages does the user see?
- Which data is created or updated?
- Are notifications sent or events emitted?
- Is money charged, seats reserved, or resources released?
- If a failure occurs midway, what state remains?

### 6.5. Under-Specified Example

Statement: "Learners can enroll when the course has seats available."

Needs clarification:

- Must the account be active?
- Which roles may enroll?
- Must registration be open?
- Do pending reservations occupy seats?
- Is duplicate enrollment allowed?
- At what moment is the seat held?
- Does payment failure release the seat?

Do not finalize expected results until outcome-affecting conditions are confirmed or explicitly logged as assumptions.

## 7. Implementation Review: Core Questions

Implementers verify that tests can execute against the real system and point out easily missed boundaries.

### 7.1. Processing Flow

- Which components does the request pass through?
- Where do authorization checks happen?
- Are business rules enforced in the service or database?
- Are there asynchronous steps?
- When is state committed?
- Are there post-commit events or callbacks?

### 7.2. Data and Transactions

- Can tests construct accurate baseline data?
- Which records must exist before the action?
- Are there unique or foreign key constraints?
- Which operations sit inside the transaction?
- Does isolation level affect the outcome?
- Can cleanup delete data without breaking shared data?

### 7.3. Dependencies and Integration

- Are APIs or message brokers involved?
- Which dependencies can be faked and which must be real?
- Are contracts versioned?
- How do retries and timeouts behave?
- Can tests observe requests, events, and responses?
- Can tests distinguish application errors from environment errors?

### 7.4. Observability

- Where are outcomes persisted?
- Is there a correlation ID?
- Can final state be queried?
- Can events be captured in tests?
- Which logs or metrics prove side effects?
- Is there eventual consistency delay to wait for?

### 7.5. Do Not Turn Current Implementation into Business Law

A developer might say "the current code allows X." That does not prove policy intends X. Reviews must record:

- Current behavior.
- Required behavior.
- Gap between the two.
- Authorized person to confirm the rule.

If the implementation violates requirements, tests must keep expected results aligned with confirmed requirements so they detect the defect.

## 8. Reviewing Test Case Quality

Once rules are confirmed, both perspectives inspect whether test cases can genuinely prove those rules.

### 8.1. Preconditions

- Is all required state sufficiently described?
- Is state created via API, fixture, or migration?
- Are there dependencies on other tests?
- Can any state change mid-run?

### 8.2. Inputs

- Does data represent a class or boundary?
- Are values schema-valid?
- Are missing fields, null, empty, or unexpected enums covered?
- Is data reproducible?
- Is unnecessary personal data or secret data avoided?

### 8.3. Execution Steps

- Does the action trigger the exact flow under test?
- Are any steps redundant?
- Is step ordering mandated by contract?
- Is synchronization or condition waiting needed?
- Do steps introduce races or unintended side effects?

### 8.4. Expected Results

- Are outcomes concrete and observable?
- Are both state and critical side effects checked?
- Are business errors distinguished from technical errors?
- Are final data and history checked where needed?
- Do expectations originate from requirements rather than implementation?

### 8.5. Reproducibility

- Is the test independent?
- Are clocks, randomness, and ordering controlled?
- Are there deadlines for async operations?
- Does cleanup run after both PASS and FAIL?
- Can it run in CI with the defined data and environment?

## 9. Running Example: Reviewing Course Enrollment Tests

Initial requirement:

"Active learners can enroll in a course if registration is open and seats remain. The system must never exceed capacity."

### 9.1. Initial Test Design

| Test ID | Scenario | Expected |
|---|---|---|
| ENR-01 | Valid learner, course open, seats available | Enrollment succeeds |
| ENR-02 | Course full | Rejected |
| ENR-03 | Course closed | Rejected |

This table is a starting point, yet insufficient to prove the entire requirement.

### 9.2. Business Perspective

The domain expert asks:

- Can a learner enroll if their account is locked?
- Do pending reservations count toward capacity?
- If the learner is already enrolled, what does a duplicate request return?
- If payment is declined, is the seat released immediately?
- When two people compete for one seat, who gets priority?
- If the course closes while a request is in flight, what happens?

After the owner confirms policies, we add:

- Inactive accounts are rejected.
- Valid reservations occupy seats during the hold window.
- Duplicate requests with the same idempotency key create no second enrollment.
- Failed payments release reservations per workflow.
- No winner is mandated between two competing requests absent a priority policy.

### 9.3. Implementation Perspective

The developer confirms:

- The API creates a reservation before calling the payment provider.
- Reservations have an expiration time.
- A worker updates payment status asynchronously.
- Enrollment and confirmation event commit via transaction/outbox.
- Read endpoints may lag briefly behind events.

This clarifies required tests:

- Wait for reservation creation using a deadline-bounded condition.
- Verify expiration and release.
- Send duplicate payment callbacks.
- Verify events emit only on committed state.
- Do not assert immediate state with fixed sleeps.

### 9.4. Test Cases After Review

| Test ID | Condition | Action | Expected |
|---|---|---|---|
| ENR-01 | Active account, learner role, registration open, seats available | Enroll | One enrollment confirmed |
| ENR-02 | 0 seats remaining | Enroll | Rejected; no enrollment created |
| ENR-03 | Registration closed | Enroll | Rejected with agreed error code |
| ENR-04 | Locked account | Enroll | Rejected; no seat reserved |
| ENR-05 | Active reservation holds last seat | Another user enrolls | Rejected or queued per policy |
| ENR-06 | Same idempotency key resent | Send two requests | Only one business outcome and one side effect |
| ENR-07 | Two learners compete for one seat | Send concurrently | Capacity not exceeded; at most one confirmation |
| ENR-08 | Duplicate payment callback | Deliver callback twice | No duplicate charge or enrollment |
| ENR-09 | Payment fails | Complete failed callback | Reservation released per deadline |
| ENR-10 | Course closes during processing | Concurrent state change | Outcome matches checkpoint and confirmed policy |

### 9.5. Feasibility Review

| Test | Business point to confirm | Implementation point to confirm |
|---|---|---|
| ENR-05 | Which reservations occupy seats and for how long? | Data source and reservation states |
| ENR-06 | Is idempotency key scoped per learner or request? | Unique constraint and key storage |
| ENR-07 | Is there a winner priority rule? | Transaction isolation and seat locking |
| ENR-08 | Are duplicate callbacks considered normal? | Deduplication and idempotent handlers |
| ENR-09 | When is the seat released? | Worker, timeout, and cleanup |
| ENR-10 | What is the policy when a course closes mid-request? | Check timing and transaction boundaries |

### 9.6. Review Outcomes

The review may conclude:

- Core enrollment rules are clear.
- Priority between two concurrent requests is unspecified; neither A nor B may be assumed to win.
- Reservation and callback mechanics require integration tests.
- Concurrency tests require a suitable real database, not just fake repositories.
- Certain read states have eventual consistency; deadline-bounded wait conditions are required.
- Test cases must add expected effects across enrollment, reservation, payment, and events.

These conclusions feed the next test design revision and business owner decisions.

## 10. Classifying Findings During Review

Not every comment is a defect. Classification clarifies who must act and what decision is required.

| Category | Meaning | Example |
|---|---|---|
| Requirement defect | Requirement is contradictory, incomplete, or wrong | Two docs specify different reservation durations |
| Test design defect | Test fails to check accurately or sufficiently | Full-course test does not verify no enrollment created |
| Implementation concern | Implementation approach may hinder testing or pose risk | No way to query reservation status |
| Clarification | Needs authoritative explanation | How are callbacks arriving after reservation expiry handled? |
| Assumption | Temporarily assumed yet unconfirmed | All courses share the same timezone |
| Risk | Potential consequence if ambiguity goes unresolved | Seats could be held indefinitely |
| Improvement | Suggestion to boost clarity or maintainability | Rename test case for readability |
| Out of scope | Noted issue outside current review scope | Checking profile page UI |

### 10.1. Clarifications Are Not Defects

If requirements leave a condition unspecified, reviewers should raise a question and mark it pending decision. Never rewrite expected results based on personal opinion.

### 10.2. Assumptions Must Have Owners

Each assumption needs:

- Content.
- Reason for assuming.
- Impact if wrong.
- Confirming person.
- Confirmation deadline.
- Fallback handling if undecided.

### 10.3. Improvements Must Not Mask Critical Findings

Naming or formatting suggestions must not overshadow bugs in permissions, data, or business rules. Classify by impact and prioritize accordingly.

## 11. Logging Findings and Tracking Actions

Findings must carry enough context for assignees to act without re-asking the entire background.

### 11.1. Finding Template

~~~text
Finding ID:
Review session:
Artifact / version:
Location / Test ID:
Category:
Description:
Evidence / source:
Expected or rule:
Observed issue:
Impact / risk:
Suggested action:
Owner:
Due date:
Disposition:
Resolution evidence:
Reviewer verification:
~~~

### 11.2. Writing Specific Findings

Avoid:

"Enrollment tests are not good."

Prefer:

"REV-ENR-04 — ENR-07 only checks final enrollment count after both requests finish. The test does not check active reservations or confirmation events, risking missing a bug where both requests confirm yet one reservation is cleaned up later. Recommend adding assertions for reservations and event logs; source: ENR-AC-06 and seat-hold policy."

### 11.3. Prioritization

Classify as:

- Critical: can cause financial errors, data loss, unauthorized access, or breach mandatory requirements.
- High: major impact on core flows or many users.
- Medium: limited impact with workaround.
- Low: improvements to clarity, maintainability, or reporting.

Severity scales should match team conventions. Never base severity solely on difficulty to fix.

### 11.4. Status Tracking

A finding can progress through:

- Open.
- Clarification pending.
- Assigned.
- Updated.
- Ready for re-review.
- Verified.
- Accepted with rationale.
- Deferred.

Never close a finding merely because the author replies "fixed." The reviewer or delegate must verify changes and evidence.

## 12. Resolving Disagreements

Disagreements commonly surface when requirements lack clarity or when business and engineering view the same behavior from two angles.

### 12.1. Separate Three Types of Questions

1. **Current reality:** how does the system currently behave?
2. **Desired requirement:** what behavior does business want?
3. **Implementation approach:** what solution can fulfill the requirement?

Do not substitute the answer to one question for another. "The code works that way" only describes current state; it does not set policy.

### 12.2. Return to Authoritative Sources

When two people interpret a rule differently:

- Locate approved requirements or policies.
- Check the glossary and prior decisions.
- Identify who holds decision authority.
- Document the competing interpretations.
- Escalate to the owner if sources fall short.

Never vote to override business decisions when participants lack authority.

### 12.3. Use Examples and Counterexamples

If debating "does a reservation occupy a seat?", test:

- An active valid reservation.
- An expired reservation.
- Two simultaneous reservations for the last seat.
- A paid reservation without an enrollment yet.
- A failed callback arriving after reservation expiry.

Examples clarify the consequences of each interpretation.

### 12.4. Record Decisions and Impacts

Decisions should record:

- Question.
- Options considered.
- Chosen option.
- Decision-maker.
- Date and effective version.
- Affected requirements, test cases, and components.
- Residual risks.

If undecided, keep the status open or as an assumption; never close it unilaterally.

## 13. Review Formats

Select a review format based on risk, complexity, and needed interaction.

### 13.1. Asynchronous Review

Reviewers read materials and leave comments via issue trackers or shared documents.

Best when:

- Content is relatively self-contained.
- Reviewers need time to cross-check sources.
- Questions can be answered independently.
- Teams span timezones.

Limitations:

- Can drag on if questions are unclear.
- Complex disagreements are hard to settle via scattered comments.
- Participants may read different versions.

### 13.2. Walkthrough

The author guides participants through rules and test cases, explaining intent and inviting feedback.

Best when:

- New test designs.
- Context transfer is needed.
- Multiple flows or states exist.
- Reviewers are unfamiliar with the product.

Authors should leave time for questions and avoid turning walkthroughs into one-way pitches just seeking agreement.

### 13.3. Inspection

Structured review with defined roles, checklists, criteria, and formal finding logs.

Best when:

- High-risk features.
- Complex rules.
- Compliance or audit mandates.
- Mistakes carry severe consequences.

Inspections require thorough prep and a facilitator to keep focus on artifact defects rather than personal critique.

### 13.4. Pair Review

Two people inspect a test design together and ask questions directly.

Best for:

- Small groups of test cases.
- Fast clarification.
- Implementer and tester verifying observability.

If policy decisions are needed, a business owner must still weigh in.

## 14. Domain Expert Checklist

- [ ] Terms and statuses are used accurately.
- [ ] User goals are reflected in tests.
- [ ] Allow and deny conditions are complete.
- [ ] Precedence rules among conditions are defined.
- [ ] Boundary values and key exceptions are considered.
- [ ] Roles, permissions, and data scopes are covered.
- [ ] Policy effective times are specified.
- [ ] Transitional and terminal states are checked.
- [ ] Repeated actions and retries have clear rules.
- [ ] Side effects such as payments, reservations, and notifications are considered.
- [ ] Expected results align with approved policies.
- [ ] No unlogged business assumptions remain.

## 15. Implementer Checklist

- [ ] Processing flow and involved components are identified.
- [ ] State and storage locations are clearly understood.
- [ ] Preconditions can be created via supported mechanisms.
- [ ] APIs, events, queues, and dependencies are identified.
- [ ] Transactions and atomicity boundaries are examined.
- [ ] Observation methods for outcomes and side effects are feasible.
- [ ] Eventual consistency and latency are accounted for.
- [ ] Timeouts, retries, idempotency, and cancellation are considered.
- [ ] Test data and cleanup do not affect shared environments.
- [ ] Real vs. fake dependencies are chosen appropriately for the objective.
- [ ] Test execution environments are sufficiently representative.
- [ ] Logs, metrics, traces, or correlation IDs support diagnosis.
- [ ] Current implementation is not treated as a substitute for business rules.

## 16. Test Designer and Review Facilitator Checklist

- [ ] Review objective, scope, and versions are announced.
- [ ] Participants have appropriate expertise and decision authority.
- [ ] Source docs and test design are sent in advance.
- [ ] Each test case has an ID and source link.
- [ ] Preconditions, inputs, actions, and expected results are clear.
- [ ] Oracles verify both outcomes and side effects accurately.
- [ ] Tests cover key partitions, boundaries, states, and risks.
- [ ] Defects, clarifications, assumptions, risks, and improvements are distinguished.
- [ ] Findings include evidence, impact, owner, and due date.
- [ ] Disagreements are escalated to authoritative sources.
- [ ] Decisions and updates are recorded.
- [ ] Completed actions are verified before closing.
- [ ] Open questions and residual risks are reported.

## 17. Review Agenda and Minutes Templates

### 17.1. Agenda

~~~text
Review name:
Feature / module:
Release / build:
Requirement version:
Test design version:

Objective:
In scope:
Out of scope:

Domain expert:
Implementer:
Test designer:
Facilitator:

1. Confirm objective and scope
2. Confirm terminology and source rules
3. Review scenarios and conditions
4. Review data, steps, and expected results
5. Review executability and evidence
6. Log findings and decisions
7. Lock owners, deadlines, and re-review
~~~

### 17.2. Minutes

~~~text
REVIEW ID:
DATE:
ARTIFACT / VERSION:
PARTICIPANTS:
SCOPE:

CONFIRMED RULES:
- Rule ID:
- Decision:
- Decision owner:
- Source:

FINDINGS:
- Finding ID:
- Category:
- Location / Test ID:
- Description:
- Evidence:
- Impact:
- Priority:
- Owner:
- Due date:
- Status:

OPEN QUESTIONS:
- Question:
- Required decision maker:
- Due date:
- Temporary assumption (if any):

ACCEPTED RISKS:
- Risk:
- Rationale:
- Approver:
- Scope / expiry:
- Monitoring / mitigation:

REVIEW OUTCOME:
- Accepted / changes required / blocked / partial
- Re-review required:
- Next review date:
~~~

### 17.3. Example Finding

~~~text
Finding ID: REV-ENR-07
Category: Test design defect
Location: ENR-07
Description:
Test verifies final enrollment count yet does not check reservations
and confirmation events. A leftover reservation could be cleaned up later,
making final state appear right even if duplicate confirmations were emitted.
Evidence:
ENR-AC-06; enrollment event contract v2.
Impact:
Could send duplicate notifications or trigger double payment.
Suggested action:
Verify reservation, event count, and idempotency key.
Owner: Test designer
Disposition: Open
~~~

## 18. Measuring Review Effectiveness

Reviews should not be judged solely by comment count or attendance count. A review is valuable when it surfaces critical issues and clarifies decisions before fixing costs grow.

Trackable metrics:

- Finding counts by category and severity.
- Rate of confirmed valid findings.
- Number of business questions resolved.
- Time from finding to decision.
- On-time action completion rate.
- Post-review defects found later that should have been caught in review.
- Number of tests fixed due to misunderstood requirements.
- Recurrence rate of findings in subsequent reviews.

### 18.1. Do Not Optimize for Finding Count

Lots of minor comments do not equal a good review. Reviewers should not nitpick wording just to inflate counts. Prioritize findings affecting accuracy, testability, risk, or traceability.

### 18.2. Reviews Are Not Personal Evaluations

The goal is improving artifacts and decisions. Avoid tying findings to the author's competence or personality. State the issue, evidence, and required action clearly.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Inviting only developers to review tests | Risks missing business policies | Invite domain experts or relevant owners |
| Inviting only business SMEs | Tests may be unexecutable | Include implementers to verify technical feasibility |
| Reviewing without scope | Discussions wander and miss key content | Lock objective, artifacts, and versions |
| Reading only wording | Misses data and oracle gaps | Walk through rules, states, and evidence |
| Treating current implementation as requirement | Legalizes defects | Cross-check approved sources |
| Failing to log unclear questions | Assumptions turn into expected results | Create clarifications with owners |
| Verbal agreement without updating docs | Decisions lose traceability | Record minutes and versions |
| Closing findings when author says "fixed" | Residual issues slip through | Re-review and verify evidence |
| Accepting every reviewer suggestion | Scope creeps outside authority | Clarify decision authority |
| Ignoring observability | Tests run without proving outcomes | Define oracles and evidence sources |
| Using one review format for all risks | Insufficient depth | Choose walkthrough, pair review, or inspection |
| Measuring only comment count | Encourages trivial, ceremonial findings | Evaluate value, impact, and actions |

## 20. Complete Cross-Review Process

1. Define objective, scope, and artifact versions.
2. Select domain experts, implementers, and supporting roles by risk.
3. Send requirements, rules, models, and test design ahead of review.
4. Prepare questions on policies, exceptions, states, and feasibility.
5. Confirm terminology and authoritative sources.
6. Review each rule against corresponding scenarios and test conditions.
7. Check preconditions, data, actions, and expected results.
8. Check oracles, side effects, dependencies, environments, and cleanup.
9. Classify findings and assign priorities.
10. Route unclear policy questions to the right decision owners.
11. Record decisions, assumptions, risks, owners, and deadlines.
12. Update test design and traceability matrix.
13. Re-review modified parts.
14. Close findings once verified or formally accepted.
15. Archive minutes and report open items.

## 21. Summary Checklist

- [ ] Domain experts and implementers participate within appropriate scope.
- [ ] Review objective and document versions are defined.
- [ ] Requirement sources and glossary are accessible.
- [ ] Rules, exceptions, and precedence conditions are reviewed.
- [ ] Test cases have preconditions, inputs, actions, and expected results.
- [ ] Equivalence classes, boundaries, states, and risky combinations are considered.
- [ ] Side effects and final persisted data are checked.
- [ ] Data construction and outcome observation are feasible.
- [ ] Transactions, dependencies, retries, and eventual consistency are considered.
- [ ] Assumptions and undecided questions are clearly logged.
- [ ] Findings include category, evidence, impact, owner, and deadline.
- [ ] Business decisions are confirmed by authorized owners.
- [ ] Disagreements cite sources and yield traceable conclusions.
- [ ] Post-review updates undergo re-review.
- [ ] Findings close only after verification or formal acceptance.
- [ ] Residual risks and out-of-scope items are reported.

## Conclusion

Cross-reviewing with domain experts and implementers checks both the correctness and executability of a test design. Domain experts confirm rules, exceptions, and outcomes; implementers confirm states, boundaries, data, and observability; test designers synthesize feedback into test cases with clear oracles and traceability. Prepare objectives and sources, walk through rules systematically, log findings with evidence, route policy questions to authorized decision-makers, and verify changes before closing. A review succeeds when it exposes assumptions, resolves ambiguities, and drives concrete actions—not when it merely produces a sign-off checkmark.
