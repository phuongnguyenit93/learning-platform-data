# Aligning Business, Development, and Testing Perspectives

A single requirement can be interpreted differently by business analysts, developers, and testers. Business people think about policy and the outcomes users need; developers think about data, state, and processing logic; testers look for boundary conditions, exceptions, and ways to prove behavior. If each role works in isolation and merges results only at the end, differing assumptions often surface only during testing or after the product is in production.

**Specification by Example** is a way to clarify requirements using concrete examples that illustrate rules and expected results. Examples are built through conversation among people who understand the business, developers, and testers. They create a shared understanding of behavior, expose ambiguities before implementation, and can serve as the basis for acceptance tests or executable specifications.

The value of this approach lies in the quality of the conversation and the precision of the examples. A long data table or a set of test cases written after requirements are finalized does not automatically constitute Specification by Example. Examples must explain rules, clarify decisions, and be confirmed by stakeholders.

## Learning Objectives

After this lesson, learners will be able to:

- Explain Specification by Example and the role of collaboration across business, development, and testing.
- Turn broad requirements into rules and concrete examples with expected results.
- Facilitate discussions focused on clarifying behavior rather than debating technical solutions.
- Use Given - When - Then phrasing and example tables where appropriate.
- Identify typical cases, exceptions, boundary values, and unresolved questions.
- Convert agreed examples into test cases or automatable acceptance tests.
- Keep specifications, tests, and requirements consistent as the business evolves.

## 1. What Is Specification by Example?

Specification by Example is a method for discovering and describing system behavior through concrete examples co-created by stakeholders. Each example specifies an input situation or initial state, an action performed, and an expected outcome. Together, the examples must clarify the key rules of a feature.

For instance, the requirement "learners can enroll when eligible" is not sufficient for testing. The team needs to clarify:

- What criteria define eligibility?
- Must the course have available seats, or can learners be placed on a waitlist?
- Can an already-enrolled learner submit another enrollment request?
- What happens if course registration is closed?
- When rejected, does the system create a record, hold a seat, or send a notification?

A concrete example helps answer part of these questions:

| Initial State | Action | Expected Result |
|---|---|---|
| Learner has completed prerequisites; course has 2 seats left; registration is open | Learner submits an enrollment request | Create an enrollment record in Pending Confirmation status and reduce remaining seats to 1 |

This example is more specific than the general requirement, but it still does not describe the entire feature. Additional examples are needed for learners missing prerequisites, full courses, closed registration, and duplicate requests.

### 1.1. Examples Differ from Random Test Data

A dataset is meaningful only when it illustrates a rule or a decision. For example:

- Random data: a learner name, a course code, and an arbitrary seat count.
- Specification example: when a course has exactly one seat left and two enrollment requests arrive concurrently, total enrollments must not exceed capacity.

The second example expresses a rule about consistency and resource contention. It suggests the setup condition, triggering action, and observable outcome.

A good example typically:

- Has a clear purpose tied to a business rule or question.
- Uses specific data sufficient for all roles to picture the same situation.
- States an observable or verifiable expected result.
- Contains no unconfirmed assumptions.
- Adds new information or tests an important aspect of the rule.

### 1.2. Specification, Examples, and Testing

These three components relate to one another:

| Component | Question Answered | Example |
|---|---|---|
| Business rule | What principle must the system follow? | Only learners who completed the prerequisite course may enroll |
| Example | How does that rule apply in a specific situation? | A learner who completed course A can enroll in course B if seats remain |
| Test | How do we prove the system implements the example? | Set up a learner with A completed, submit a request for B, and verify the enrollment record is created |

Rules state the general scope; examples clarify how they apply; test cases turn examples into executable steps and evidence. Do not confuse a single example with the entire rule: one passing case does not prove that rejection cases also behave correctly.

## 2. Why Align Business, Development, and Testing?

Specification by Example is commonly built through discussions involving three perspectives, often called the Three Amigos:

| Role | Primary Contribution | Typical Questions Asked |
|---|---|---|
| Business or product owner | Goals, policies, priorities, exceptions, and rule interpretation | What outcome does the user need? Which cases are allowed or rejected? |
| Development | How the system represents data, state, integrations, and technical constraints | Which data drives behavior? Are there concurrency issues or dependency failures? |
| Testing | Testability, data variations, boundary values, risks, and oracles | How do we distinguish right from wrong outcomes? What cases have not been considered? |

All three roles participate to form a shared understanding. This does not mean every business decision is put to a vote. The business owner remains responsible for confirming policies; developers are responsible for the implementation; testers provide evidence and point out gaps.

With business alone, examples may overlook data, state, and integration failures. With developers alone, the team may accidentally treat current system behavior as the intended business rule. With testers alone, examples may focus on technical failures without reflecting user priorities. Collaboration lets each perspective complement the others.

## 3. Preparing the Discussion Session

An effective clarification session starts with a sufficiently small story or feature scope. Before the session, the facilitator should prepare:

- User goals and the problem to solve.
- Active requirements, acceptance criteria, rules, and related documents.
- Feature scope and what is explicitly out of scope.
- Realistic data or examples with sensitive information masked if needed.
- The person authorized to confirm business rules.
- Open questions, known defects, or assumptions needing verification.

There is no need to prepare full test cases in advance. The goal of the session is to explore rules and agree on examples before deciding how tests will be implemented.

### 3.1. Choosing the Right Scope

If a story contains several independent decisions, split it into smaller parts. For example, "manage course enrollment" might include:

- Checking prerequisites.
- Checking the registration window.
- Checking capacity.
- Handling duplicate enrollments.
- Handling waitlists.
- Canceling enrollment and releasing seats.

Each part can have its own rules and examples, then link back into the overall flow. Too broad a scope causes the discussion to drift into architecture design or premature questions.

### 3.2. Establishing Shared Terminology

Participants should align on key terms before writing examples. For instance:

- Does "register" mean submitting a request or successfully completing enrollment?
- Does "available seats" include temporarily held seats or only confirmed enrollments?
- Which result status counts as "completed prerequisite"?
- Does "waitlist" preserve request timestamp order?

A term may mean different things to the business and in source code. Record agreed definitions in the specification or glossary so everyone uses the same meaning.

## 4. Discovering Rules and Examples Together

A useful approach is to start from a user story, then uncover rules and illustrative examples. The facilitator can ask:

1. What is the normal successful behavior?
2. What conditions change the behavior?
3. When a condition is not met, how must the system respond?
4. Are there limits, thresholds, or timing constraints to check?
5. What happens if multiple conditions fail at the same time?
6. What data or state must remain unchanged upon failure?
7. What happens with repeated, late, or concurrent actions?
8. What outcome must the user or another system observe?

You do not need to ask every question for every feature. Pick the questions that match the rules and risks of the current scope.

### 4.1. Example Mapping

Example Mapping is a technique that supports discussion by grouping information into four card types:

| Card Type | Content | Enrollment Example |
|---|---|---|
| Story | Goal or feature being clarified | Learner wants to enroll in a course |
| Rule | Principles governing behavior | Allow enrollment only when registration is open and seats remain |
| Example | Concrete situation illustrating a rule | 1 seat left, eligible learner, request accepted |
| Question | Unclear point needing an authorized answer | If two learners request the last seat simultaneously, who gets enrolled? |

Sticky notes, online boards, or shared documents can be used. Colors are merely a visual convention; what matters is clearly separating confirmed rules, illustrative examples, and open questions.

An Example Mapping session typically follows this sequence:

1. Read the story and agree on scope.
2. Capture known rules.
3. Add concrete examples under each rule.
4. Capture unanswered questions.
5. Check for rules without examples, unattached examples, or questions blocking confirmation.
6. Assign owners and due dates for open questions.

If there are too many rules or questions, the story may be too large or the requirement insufficiently clear. In that case, split the story or clarify business sources before moving to implementation.

### 4.2. Starting from a Happy Path and Expanding

A practical progression is:

- Pick one simple success example to align on the main flow.
- Vary one condition at a time to see how outcomes change.
- Try values at or right next to limits.
- Try missing, invalid inputs, or invalid states.
- Try two or more conditions failing together.
- Consider retries, timeouts, concurrency, and side effects where relevant.

Changing one factor at a time helps everyone see what drives each outcome. Afterward, combine factors to explore complex interactions.

## 5. End-to-End Example: Specifying Course Enrollment

Suppose an online learning platform lets learners enroll in courses. Business, development, and testing agree on the following illustrative rules:

- **ENROLL-01:** The learner must be signed in and have completed the course prerequisites.
- **ENROLL-02:** Requests are accepted only while registration is open.
- **ENROLL-03:** When seats remain, a valid request creates an enrollment record in Enrolled status.
- **ENROLL-04:** When full, a valid request is added to the waitlist if waitlisting is enabled; otherwise, the system rejects it.
- **ENROLL-05:** A learner cannot have two active enrollment records for the same course.

These rules are assumptions for this example. In a real project, the team must obtain thresholds, states, policies, and responses from sources confirmed by the business owner.

### 5.1. Building Concrete Examples

| Example ID | Conditions | Action | Expected Result |
|---|---|---|---|
| EX-01 | Signed in; prerequisites met; registration open; seats available | Submit enrollment request | Create an Enrolled record; reduce seat count by 1 |
| EX-02 | Not signed in; course open, seats available; prerequisites met | Submit enrollment request | Reject request and prompt authentication; create no enrollment |
| EX-03 | Signed in; prerequisites not met; registration open and seats available | Submit enrollment request | Reject due to ineligibility; do not hold a seat |
| EX-04 | Signed in; prerequisites met; registration closed | Submit enrollment request | Reject because registration period has ended |
| EX-05 | Eligible; registration open; no seats left; waitlist enabled | Submit enrollment request | Create a waitlist entry; do not create a confirmed enrollment |
| EX-06 | Eligible; registration open; no seats left; waitlist disabled | Submit enrollment request | Reject because the course is full |
| EX-07 | Signed in; prerequisites met; registration open; learner already has an active enrollment | Resubmit enrollment request | Do not create a second active record; return already-enrolled result or duplicate error per contract |

These examples show how the same submit action leads to different outcomes depending on conditions. They also identify side effects to verify: do not hold seats on rejection, do not create duplicate enrollments, and do not create both a waitlist entry and an Enrolled record simultaneously unless permitted by policy.

### 5.2. Identifying Open Questions

During discussion, the team may uncover questions:

- If two learners submit requests when only one seat remains, what rule determines who gets enrolled?
- If registration closes while a request is being processed, is the decision based on request receipt time or data write time?
- If a learner has an enrollment in Pending Payment status, how is a duplicate request handled?
- When a learner completes a prerequisite after submitting a request, does the system re-evaluate automatically?
- Does the waitlist have a size cap and a priority order?

Do not pick answers based on the current implementation. Record each question, the person responsible for answering, and when a decision is needed. Questions affecting test oracles or data correctness must be resolved before considering the specification complete.

## 6. Expressing Examples with Given - When - Then

Given - When - Then structures a scenario into three parts:

- **Given:** initial state and preconditions.
- **When:** triggering action or event.
- **Then:** observable outcome.

This structure helps readers understand the context before examining the action and result. A scenario may have multiple Given conditions and multiple Then assertions, but its scope should stay focused so readers know what it is verifying.

Eligible enrollment example:

    Scenario: Eligible learner enrolls when seats are available
      Given the learner is signed in
      And the learner has completed the prerequisites
      And the course registration is open
      And the course has 2 seats remaining
      When the learner submits an enrollment request
      Then the system creates an enrollment record in Enrolled status
      And the remaining seat count is 1

Rejection example:

    Scenario: Reject enrollment when prerequisites are incomplete
      Given the learner is signed in
      And the learner has not completed the prerequisites
      And the course registration is open with seats available
      When the learner submits an enrollment request
      Then the system rejects the request due to ineligibility
      And no enrollment record is created
      And the remaining seat count does not change

The Then clause should describe observable business behavior, not internal details such as function names, class names, or SQL statements. Those details belong in automation step implementations or separate technical documentation.

### 6.1. Scenario Outline and Examples Tables

When the same rule must be tested across multiple datasets, a Scenario Outline and Examples table can be used. Data rows substitute parameter values into the same scenario template.

Seat-count example:

    Scenario Outline: Handle enrollment requests across seat capacities
      Given the course has <seats> seats remaining
      And the learner meets enrollment prerequisites
      When the learner requests <requested> seats
      Then the result is <outcome>

      Examples:
        | seats | requested | outcome |
        | 3     | 1         | Accepted |
        | 1     | 1         | Accepted |
        | 0     | 1         | Waitlisted or rejected per policy |

The last row in this example still has an ambiguous expected outcome because the waitlist policy could be enabled or disabled. Never put such an ambiguous expectation into an executable test suite. Either split it into two scenarios or add a waitlist-policy column so each row yields a single deterministic outcome.

Clarified example:

    Scenario Outline: Handle enrollment when the course is full
      Given the course has no seats remaining
      And waitlist is set to <waitlist>
      And the learner meets enrollment prerequisites
      When the learner submits an enrollment request
      Then the result is <outcome>

      Examples:
        | waitlist | outcome |
        | enabled  | Create waitlist entry |
        | disabled | Reject as full |

Scenario Outline is useful when rows share the same structure and rule. If each row needs substantially different preconditions, actions, or outcomes, split them into separate Scenarios to avoid obscuring intent.

## 7. From Agreed Examples to Test Cases

Examples become reliable test foundations only when inputs can be set up and outcomes observed. For each example, the designer adds:

- Example ID and source rule ID.
- Preconditions, data, and initial state.
- Action or execution steps.
- Concrete expected result.
- Oracle or observation source.
- Environment and dependent data if required.
- Execution evidence and result status.

Example EX-03 can become a test case:

| Field | Content |
|---|---|
| Test Case ID | TC-ENR-003 |
| Objective | Verify that a learner missing prerequisites is rejected from enrolling |
| Preconditions | Learner is signed in; prerequisites incomplete; course is open with seats available |
| Data | Dedicated test learner_id and course_id |
| Steps | Submit an enrollment request for the course |
| Expected result | Return ineligibility error; create no enrollment record; seat count unchanged |
| Oracle | API response, enrollment state, and before/after seat count |
| Traceability | ENROLL-01, EX-03 |

A single example may generate multiple test cases if additional checks are needed for boundaries, roles, UI views, or integration levels. Conversely, one test case may verify multiple related examples if outcomes and traceability remain clear.

### 7.1. Selecting Examples for Meaningful Coverage

There is no need to list every possible value. Choose examples based on rule structure:

- Typical example for the main success flow.
- Examples for each rejection condition.
- Examples immediately below, at, and immediately above thresholds.
- Examples for multi-condition combinations.
- Examples for invalid states or transitions.
- Examples for duplicate requests, duplicate messages, or concurrency where relevant.
- Examples verifying prohibited side effects do not occur.

Equivalence partitioning, boundary values, decision tables, and state models can be combined to identify needed examples. Coverage depth should match the feature's risks and testing goals.

## 8. From Specification by Example to Automated Tests

When examples are clearly structured, the team can automate part or all of the checks. An executable specification typically connects:

1. Agreed rules and examples.
2. Given - When - Then scenarios or data tables.
3. Step definitions or test code mapping each step to system actions.
4. Required fixtures and test data.
5. An oracle verifying actual outcomes.
6. Execution reports and links back to source requirements.

Gherkin examples can be run through BDD tools once step definitions are implemented. However, Gherkin syntax alone does not make a specification an automated test. Step bindings, environments, data, and assertion mechanisms are still required.

### 8.1. Choosing the Appropriate Automation Level

| Example Type | Suitable Verification Approach |
|---|---|
| Simple calculation rules | Unit tests or component tests |
| API behavior and error codes | API tests or contract tests |
| Multi-service interactions | Integration tests |
| User journeys | UI or end-to-end tests |
| Performance or load | Non-functional tests with specific measurement thresholds |
| Unconfirmed business questions | Do not automate as official expectations yet; resolve first |

Do not automate every example through the UI. A rule can be tested faster and more reliably at the component or API level, while selected flows require end-to-end tests to verify user experience. The same rule can be tested at multiple levels for different goals.

### 8.2. Avoiding Specifications Tightly Coupled to UI or Implementation

An example should describe business behavior:

- Good: "The learner is rejected because prerequisites are incomplete."
- Overly detailed for a business specification: "Click the blue button at coordinate X and wait for EnrollmentService.validatePrerequisite to return false."

UI interaction details may be needed in UI automation code, but should not replace business rules. When the UI changes, the specification remains valid and tests at other layers do not need updating.

## 9. Managing Questions, Assumptions, and Disagreements

Not every discussion ends with an unambiguous rule. You may encounter:

- **Unanswered questions:** the source has not defined the behavior.
- **Temporary assumptions:** the team must proceed without formal confirmation.
- **Source conflicts:** requirements, contracts, or models specify different outcomes.
- **Solution disagreements:** stakeholders agree on the rule but propose different implementations.

Record the issue, its impact on the test oracle, the owner, and when a decision is required. Distinguish business questions from technical choices. For instance, "is the learner placed on a waitlist?" is a business question; "which queue should process the request?" is a technical question.

Never turn an assumption into a confirmed example. If a temporary assumption is used, flag it explicitly and update tests once an official decision is made. When two sources conflict, identify the authoritative source under the requirements process or escalate to the owner for resolution.

### 9.1. When Is a Specification Clear Enough for Development and Testing?

You can check for these indicators:

- Key rules are documented and confirmed by an owner.
- Each important rule has at least one concrete example.
- Important rejection branches and exceptions have been reviewed.
- Relevant boundaries, timing, and states are clear.
- Expected results are observable or measurable.
- Open questions have owners and do not obscure critical decisions.
- Examples do not conflict with other requirements, contracts, or models.

These are review criteria, not rigid rules for every story. A small story may need only a few examples; a financial or authorization flow may need deeper analysis.

## 10. Maintaining Specifications by Example as Living Documentation

Specifications by Example should evolve alongside the product. When a rule changes, the team needs to:

1. Identify affected rule IDs and examples.
2. Update examples and expected results per the confirmed decision.
3. Update related test cases, data, step definitions, or oracles.
4. Re-run relevant regression tests.
5. Record the version, approver, and execution evidence.

If automated examples are maintained alongside source code, they can run as regression checks in the pipeline. When an example fails, the team can trace which rule is impacted and consult the right business owner.

Avoid letting documentation and tests drift apart. If policy changes and only code is updated, stale examples mislead readers. If only documentation is updated without updating tests, the test suite continues verifying outdated behavior.

### 10.1. Bidirectional Traceability

A simple traceability matrix:

| Rule ID | Examples | Test Cases | Evidence |
|---|---|---|---|
| ENROLL-01 | EX-01, EX-02, EX-03 | TC-ENR-001 to TC-ENR-003 | API result and enrollment status |
| ENROLL-02 | EX-01, EX-04 | TC-ENR-001, TC-ENR-004 | Request timestamp and response |
| ENROLL-03 | EX-01 | TC-ENR-001 | Enrollment record and seat count |
| ENROLL-04 | EX-05, EX-06 | TC-ENR-005, TC-ENR-006 | Waitlist entry or rejection response |
| ENROLL-05 | EX-07 | TC-ENR-007 | Active enrollment record count |

Tracing from rules to tests reveals untested rules. Tracing from tests back to rules helps remove or update obsolete tests. Each example should have a stable identifier for easy reference in documents and reports.

## 11. Common Mistakes When Applying Specification by Example

| Mistake | Consequence | Improvement |
|---|---|---|
| Writing only success examples | Rejection branches and exceptions are missed | Add examples for unmet conditions, boundaries, and errors |
| Overly generic examples | Everyone interprets them differently | Use concrete data and observable outcomes |
| Mixing unrelated rules in one example | Hard to tell which factor caused the result | Split examples or use a decision table |
| Ignoring unanswered questions | Test oracles rely on guesses | Assign an owner and decision deadline |
| Using Gherkin as free-form prose | Scenarios become long, confusing, and hard to automate | Keep Given as context, When as action, and Then as outcome |
| Including UI mechanics in specifications | Tests break whenever layout changes | Describe business rules; keep UI actions in automation |
| Automating everything at the UI level | Slow runs, poor fault isolation, and flakiness | Choose the appropriate test level for each rule |
| Not updating examples when requirements change | Documentation and test suites go stale | Maintain traceability and update together with changes |
| Treating one example as full rule coverage | Important combinations or values are missed | Use test design techniques and assess coverage |

## 12. Checklist for Collaboration and Specification Sessions

- [ ] Participants include business, development, and testing perspectives.
- [ ] Story, scope, and objectives are agreed upon.
- [ ] Key terms have shared definitions.
- [ ] Rules are recorded separately with a source or approver.
- [ ] Each important rule has concrete examples.
- [ ] Examples cover the main flow, rejections, exceptions, and boundaries where relevant.
- [ ] Expected results are observable or measurable.
- [ ] Questions and assumptions are logged with assigned owners.
- [ ] Examples do not contradict other rules.
- [ ] Test cases link back to source examples and rules.
- [ ] Automation level matches verification goals.
- [ ] A process exists to update specifications and tests when business rules change.

## Conclusion

Specification by Example helps business, development, and testing build a clear, shared understanding of product behavior. Starting from stories and rules, stakeholders propose concrete examples, uncover exceptions, clarify questions, and agree on expected outcomes. Identified and traceable examples can become test cases or acceptance tests and be maintained alongside requirements and source code. As a result, teams catch misunderstandings earlier and obtain stronger evidence that the product enforces its business rules.
