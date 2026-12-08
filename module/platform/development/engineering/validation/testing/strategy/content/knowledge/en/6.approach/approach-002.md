# Requirements-Based and Acceptance-Criteria-Based Testing

In the `VALIDATION_TESTING_STRATEGY` module, requirements-based and acceptance-criteria-based testing is the practice of building testing activities from what the product must satisfy. Rather than selecting test cases out of habit or relying solely on source code structure, the team starts from needs, rules, and expected outcomes, then translates them into verifiable conditions, data, actions, and evidence.

**Requirements-based testing** verifies that requirements have been implemented accurately and completely. **Acceptance-criteria-based testing** focuses on the specific conditions that must be satisfied for a requirement, feature, or user story to be accepted. The two approaches complement each other: requirements define scope and intent; acceptance criteria clarify what passing looks like in concrete situations.

A sound strategy ensures every critical requirement is traceable to tests and evidence; every acceptance criterion is interpreted consistently; and success, rejection, boundary, and exception cases are examined according to risk. This lesson explains how to read and clarify requirements, translate requirements into test conditions, write verifiable acceptance criteria, establish traceability, and manage changes.

## 1. Understanding Requirements and Acceptance Criteria

### 1.1. What Is a Requirement?

A requirement describes a need, capability, rule, or attribute that a product or system must satisfy. Requirements can originate from users, product owners, business processes, contracts, regulations, architecture, or integrated systems.

A requirement may describe:

- **Functionality:** what actions the system must perform or capabilities it must provide.
- **Business rules:** what conditions determine outcomes, permissions, or states.
- **Data:** what data must be collected, processed, stored, or exchanged.
- **Interfaces and integration:** how users or other systems interact.
- **Quality attributes:** the level of performance, security, reliability, usability, compatibility, or recoverability to achieve.
- **Constraints:** technical, operational, legal, or policy conditions the solution must obey.

Requirements may be documented as specifications, user stories, use cases, business rules, API contracts, quality standards, or contractual clauses. Regardless of format, a requirement must carry a clear meaning for both implementers and validators.

### 1.2. What Are Acceptance Criteria?

Acceptance criteria are a set of observable or verifiable conditions used to decide whether a requirement or work item meets expectations. Criteria help the team align on desired outcomes and provide a basis for testing.

For example, the requirement "users can reset their password" is not detailed enough to verify. Acceptance criteria might state:

- Registered users can request a password reset link.
- The link has a defined validity period.
- Expired or already used links cannot reset the password again.
- The new password must satisfy the current password policy.
- After a successful reset, the user can log in with the new password.
- The system does not disclose whether an email address exists via public messages, if required by security policy.

Acceptance criteria are typically more specific than requirement descriptions, though they do not necessarily replace full specifications. A large feature may have multiple requirements, each with a group of criteria. A single criterion may also require multiple test cases to cover different branches and data.

### 1.3. Distinguishing Requirements, Acceptance Criteria, and Test Cases

| Element | Answers the Question | Example |
|---|---|---|
| Requirement | Which need or rule must the product satisfy? | Users can reset their password |
| Acceptance criterion | What condition must hold for the requirement to be accepted? | An expired link cannot be used |
| Test case | What must be set up, executed, and observed to verify the criterion? | Generate a link, wait past expiration, open the link, and confirm the system rejects it |
| Evidence | Based on what data or observation is the conclusion drawn? | System response, token state, appropriate audit log, and UI message |

A single requirement statement should not be treated as a complete test case. A test case needs preconditions, actions, data, and expected results. Similarly, a criterion like "the system must be fast" cannot be tested until thresholds, measurement conditions, and evaluation methods are specified.

### 1.4. Functional and Non-Functional Requirements

Functional requirements describe what the system does. Non-functional requirements describe how well the system must operate or which quality attributes it must adhere to.

| Type | Requirement Example | Testing Direction |
|---|---|---|
| Functional | Users can search for orders by order ID | Search with valid ID, non-existent ID, invalid format, and boundary data |
| Business rule | Only the order owner or an authorized role can view details | Test valid permissions, invalid permissions, and direct API access |
| Performance | 95% of search requests complete within the agreed time threshold under defined load | Measure response time percentiles under described load conditions |
| Security | Sensitive data is accessible only by appropriate roles | Test authentication, authorization, and unauthorized access attempts |
| Reliability | Transactions are processed consistently when a dependent service is temporarily unavailable | Simulate faults, retries, and verify post-recovery state |
| Compatibility | Functionality works on supported browsers or devices | Run the test suite across the agreed platform matrix |

Non-functional requirements also need measurable acceptance criteria. For instance, "the system handles load well" must be clarified with concurrent load, run duration, response percentiles, error rate, and environmental conditions. Without such details, measurement results are difficult to use for decision-making.

## 2. Reading and Assessing Requirement Quality Before Testing

Effective testing begins with sufficiently clear requirements. Ambiguous or contradictory requirements force test authors to guess, leading to inconsistent expected results.

### 2.1. Characteristics of a Testable Requirement

A good requirement typically exhibits these characteristics:

- **Unambiguous:** has only one reasonable interpretation in the stated context.
- **Complete:** specifies necessary conditions, rules, and key exceptions.
- **Consistent:** does not conflict with other requirements or policies.
- **Verifiable:** allows collecting evidence to conclude pass or fail.
- **Traceable:** has an identifier or reference linking it to sources and tests.
- **Scoped:** explicitly states actors, roles, conditions, and applicability boundaries.
- **Feasible:** achievable within technical, data, resource, and regulatory limits.
- **Prioritized:** importance or processing order is clearly understood.

Not every requirement needs the same level of detail. However, high-risk requirements or those affecting multiple systems must be clarified before test design.

### 2.2. Identifying Ambiguous Wording

Words such as "fast," "easy to use," "reasonable," "secure," "frequently," "complete," or "optimal" are usually insufficient to establish concrete expected results.

Examples:

| Unclear Requirement | Questions to Clarify |
|---|---|
| The page must load quickly | Which timing metric is measured, at what percentile, with what data and load? |
| Users may only view appropriate data | Which role may view which objects? Are there exceptions or admin privileges? |
| The system must process transactions securely | Which aspects of integrity, deduplication, encryption, or recoverability are required? |
| Search must return accurate results | How are ranking rules, filter conditions, and match relevance defined? |
| Notifications are sent promptly | Within how long, through which channels, and how are provider outages handled? |

Translate qualitative terms into observable conditions, measurable thresholds, or rules confirmed by an authorized stakeholder. Do not invent thresholds just to write a test.

### 2.3. Checking Completeness and Consistency

For each requirement, consider these questions:

- Who is the initiating user or system?
- What are the preconditions before execution?
- Which inputs are valid and which are rejected?
- Where is the successful outcome represented?
- Are there intermediate states or state transitions?
- If it fails, how must the system respond and recover?
- What are the authorization, data, and security rules?
- Are there time, volume, or frequency limits?
- Does the requirement conflict with existing rules or other requirements?

For example, a "cancel order" requirement needs clarification on which states allow cancellation, whether a refund is needed, when inventory is released, which notifications are sent, and whether staff can cancel on a customer's behalf. Checking only that the Cancel button appears and the status changes to "Cancelled" can miss downstream business impacts.

### 2.4. Handling Missing or Conflicting Requirements

When an unclear point is discovered:

1. Record the verbatim requirement and source location.
2. Describe the current understanding and why multiple interpretations exist.
3. Ask concrete questions accompanied by scenario examples.
4. Identify the authorized person to answer, such as Product Owner, business domain expert, data owner, or architect.
5. Record the decision, timestamp, scope, and affected requirements.
6. Update related acceptance criteria and test cases.

If no answer is available yet, mark an assumption or open question. For critical requirements, do not fabricate expected results from guesswork. The team can continue preparing independent parts, but must state clearly what is blocking a conclusion.

## 3. Translating Requirements into Test Conditions

Once requirements are understood, the tester breaks them down into testable rules and conditions. The goal is to cover how the system can receive inputs, process them, and produce outputs.

### 3.1. Breaking Requirements Down into Rules

A large requirement often contains multiple smaller rules. For example, "users can create an appointment" may include:

- The user is logged in and has permission to create appointments.
- The booking time must fall within the allowed window.
- The time slot must have remaining availability.
- Duplicate bookings overlapping an already confirmed appointment for the same user are disallowed if policy forbids it.
- The system must store time zones or apply time rules consistently.
- The user receives a confirmation after successful booking.
- When two users book the last remaining slot simultaneously, only the valid capacity is confirmed.

Each rule must be linked back to the source requirement. If a rule lacks a confirmed source, explicitly flag it as an assumption needing clarification.

### 3.2. Defining Preconditions, Actions, and Outcomes

A test case can be structured as follows:

- **Precondition:** system state, data, and permissions prior to execution.
- **Input data:** provided values or generated events.
- **Action:** user or system operation.
- **Expected result:** state, response, and side effects to observe.
- **Evidence:** sources used to verify the outcome.

Example:

| Element | Content |
|---|---|
| Precondition | User is logged in; time slot has one spot remaining |
| Data | Valid date and time slot |
| Action | User confirms appointment booking |
| Expected result | One appointment is created; remaining spots decrease by exactly one; user receives confirmation |
| Evidence | Appointment record, remaining spot count, and confirmation message |

This structure makes test cases repeatable and helps others understand why an outcome is considered passing.

### 3.3. Selecting Appropriate Test Design Techniques

Several techniques are commonly useful when translating requirements into test cases:

**Equivalence partitioning:** divide data into groups expected to be handled identically, then choose representatives from each group. For an eligible registration age from 18 to 65, examine under 18, 18 to 65, and over 65. Test representatives in each partition and add boundary cases.

**Boundary value analysis:** focus on values at or near boundaries, where defects frequently occur. For a 18 to 65 limit, consider 17, 18, 19, 64, 65, and 66 depending on inclusive/exclusive rules.

**Decision table:** used when outcomes depend on combinations of conditions. For example, applying a promotion may depend on customer tier, coupon status, order value, and expiration. Tables help uncover missed condition combinations.

**State transition:** used when behavior depends on current state and events. For example, an order can only be cancelled in certain states; test both valid and prohibited transitions.

**Use case or user flow:** used when validating an end-to-end journey involving multiple actors and interaction steps.

**Risk-based testing:** prioritize rules with high impact, high likelihood, or low detectability.

Techniques can be combined. Not every technique needs to be applied to every requirement; choose techniques that cover rules and risks at reasonable cost.

### 3.4. Covering Scenario Categories

For each requirement, consider:

- Successful flow with valid data.
- Invalid, missing, or malformed data.
- Boundary values and limits.
- Unmet conditions or insufficient permissions.
- State before and after the operation.
- Error handling, timeouts, and retries.
- Duplicate requests or concurrent operations.
- Impacts on related data and systems.
- Required non-functional attributes.

Do not create a large number of cases merely to inflate coverage numbers. Ensure every case has a clear purpose and proves one or more important conditions.

## 4. Writing Verifiable Acceptance Criteria

Good acceptance criteria describe behaviors or outcomes that stakeholders can agree upon. They must be specific enough for developers to understand what to build and for testers to know what to observe.

### 4.1. The Given–When–Then Pattern

A common notation is Given–When–Then:

- **Given:** context or preconditions.
- **When:** action or event occurring.
- **Then:** observable expected outcome.

Example:

```gherkin
Feature: Book an appointment

  Scenario: Book an appointment when a slot has availability
    Given the user is logged in
      And the time slot has at least one spot remaining
    When the user confirms the appointment booking
    Then the system creates an appointment for the user
      And the remaining spots decrease by exactly one
      And the user receives a booking confirmation
```

This format helps separate context, action, and outcome. However, avoid turning every UI detail or technical step into acceptance criteria if they are unrelated to the outcome being verified. Criteria should focus on behavior meaningful to users and the business.

### 4.2. Criteria Must Be Observable

"Processed correctly" does not specify which data or states to check. It can be expressed as:

- Total amount equals each item's price multiplied by quantity, plus taxes and fees per agreed rules.
- No more than one payment capture transaction is created for the same business request.
- When a request is rejected, order data does not transition to the confirmed state.
- Unauthorized users receive a rejection response and cannot read sensitive data.

Outcomes can be observed in the UI, API, database, logs, events, or external systems. Choose the authoritative data source for each outcome. A displayed success message does not necessarily prove data was persisted or a transaction was reconciled.

### 4.3. Avoiding Overly Detailed or Overly Vague Criteria

Overly vague criteria invite differing interpretations. Overly detailed criteria can lock down internal design and make tests brittle when the UI changes even though business behavior remains valid.

Examples:

- Too vague: "Users can find orders."
- Behavior-focused: "Authorized users can search for orders by valid order ID and view permitted fields."
- Too implementation-coupled: "Click the blue button at the right coordinate, the system calls function X and updates DOM element Y."

Criteria should describe what the user or system must receive, along with business conditions to satisfy. Implementation details belong in design or appropriate test steps, unless it is an explicit UI requirement.

### 4.4. Criteria for Negative Cases and Exceptions

Acceptance criteria do not describe only success paths. They must specify how the system should behave when conditions are not met.

Appointment booking examples:

| Situation | Acceptance Criterion |
|---|---|
| Time slot is full | Do not create appointment; user receives an appropriate message and can choose another slot |
| User is not logged in | Require authentication before creating the appointment |
| User lacks permission to book for the selected target | Reject the operation and do not modify data |
| Two users book the last spot simultaneously | Only one request is confirmed; remaining spots never become negative |
| Scheduling storage service is temporarily unavailable | Do not report booking success without persistence confirmation; state can be reconciled per design |

These criteria clarify safe behavior when errors occur and help prevent half-completed states.

### 4.5. Non-Functional Criteria

Non-functional criteria require clear measurement conditions. For example:

- Under described load conditions, 95% of search requests complete within the agreed threshold.
- Unauthorized users cannot read another user's data via the UI or API.
- After a dependent service node fails, the system recovers within the defined timeframe and rules.
- The interface supports the browsers and screen sizes on the approved list.

When writing measurable criteria, define the environment, data, sample size, measurement duration, passing threshold, and tool or evidence source. Without measurement conditions, two test runs may produce incomparable results.

## 5. Building a Requirements and Test Traceability Matrix

Traceability shows where each requirement is tested and what evidence proves the result. A traceability matrix helps uncover untested requirements, ungrounded tests, or changes not yet fully assessed.

### 5.1. Linking Requirements, Criteria, and Test Cases

A simple traceability chain:

```
Requirement source
    -> Requirement (REQ)
        -> Acceptance Criteria (AC)
            -> Test Case (TC)
                -> Execution result and evidence
```

Example:

| Requirement ID | Acceptance Criteria ID | Test Case ID | Verification Objective |
|---|---|---|---|
| REQ-BOOK-01 | AC-01 | TC-001 | Successfully book an appointment when spots remain |
| REQ-BOOK-01 | AC-02 | TC-002 | Reject when the time slot is full |
| REQ-BOOK-01 | AC-03 | TC-003 | Only one request is confirmed on concurrent booking |
| REQ-BOOK-02 | AC-04 | TC-004 | Unauthorized users cannot view private appointments |

One requirement can link to multiple criteria; one criterion may require multiple test cases. One test case can also cover multiple criteria if objectives and outcomes are clearly documented.

### 5.2. Bidirectional Traceability

- **From requirements to tests:** helps identify requirements lacking test cases or evidence.
- **From tests to requirements:** helps identify test cases that no longer have a basis, are obsolete, or are testing outside the intended scope.

Bidirectional traceability is especially valuable when requirements change. The team can locate affected tests, assess impact, and update the plan.

### 5.3. Traceability Matrix Template

| Field | Meaning |
|---|---|
| Requirement ID | Unique requirement identifier |
| Requirement source | Document, user story, contract, or decision |
| Requirement description | Concise, scoped content |
| Acceptance Criteria ID | Acceptance criterion identifier |
| Test Case ID | Test case identifier |
| Priority | Importance based on business value and risk |
| Test type | Functional, integration, regression, performance, security, etc. |
| Status | Not designed, ready, executed, passed, failed, blocked |
| Evidence | Report, log, data, or result reference |
| Version | Version of the requirement or product verified |

Identifiers must be stable and never reused for another requirement. When content changes substantially, record the version or history so it is clear which content the test results apply to.

### 5.4. Measuring Requirement Coverage

Simple metrics can be used:

[
\text{Requirement Coverage} =
\frac{\text{Number of requirements with appropriate tests}}
{\text{Total number of requirements in scope}} \times 100\%
]

[
\text{Acceptance Criteria Coverage} =
\frac{\text{Number of criteria with at least one test}}
{\text{Total number of criteria in scope}} \times 100\%
]

These ratios only indicate linkage levels; they do not prove that tests are high quality or deep enough. A criterion may be linked to a test case that fails to check important branches. Therefore, combine coverage ratios with content reviews, risks, and real evidence.

## 6. Organizing Execution of Requirements-Based Testing

### 6.1. Before Execution

Testers should:

1. Confirm the active version and source of requirements.
2. Read requirements, acceptance criteria, and related rules.
3. Clarify ambiguous wording, conflicts, and missing information.
4. Determine scope, priorities, and risks.
5. Design test cases, data, and expected results.
6. Verify environmental conditions, access permissions, and data.
7. Review traceability to ensure critical requirements have tests.

### 6.2. During Execution

For each case:

- Verify preconditions and the version under test.
- Record data, actions, and relevant configurations.
- Observe actual outcomes at the appropriate authoritative source.
- Compare against agreed criteria and expected results.
- Save sufficient evidence for reproduction and evaluation.
- Document discrepancies, occurrence conditions, and impact severity.

A case is marked passed only when evidence shows the result meets criteria within the stated scope. If the environment is unavailable, data is missing, or a dependent service fails, mark it blocked or inconclusive rather than treating it as passed.

### 6.3. When Defects Are Found

Defect reports need to link to related requirements and criteria. Contents should include:

- Defect ID and priority.
- Requirement ID and Acceptance Criteria ID.
- Version, environment, and data.
- Steps to reproduce.
- Expected result and actual result.
- Evidence such as screenshots, logs, API responses, or database records.
- Business impact and potentially affected scope.

This linkage helps the team understand what rule the defect violates, whether the requirement needs adjustment, and which tests to rerun after fixing.

### 6.4. Closing and Reporting

Reports should show:

- Total requirements and criteria in scope.
- Number with tests designed and executed.
- Passed, failed, blocked, or not-run results.
- High-risk requirements not yet verified.
- Open defects and business impact.
- Tested scope, excluded scope, and reasons.
- Residual risks along with the authorized acceptor.

Do not report only a single overall pass rate. One unverified critical requirement can matter far more than many passing low-risk cases.

## 7. Managing Changes to Requirements and Acceptance Criteria

Requirements can change when users provide feedback, regulations update, or the team uncovers new information. Every change must be assessed to avoid testing against outdated requirement versions.

### 7.1. Analyzing Change Impact

When a requirement or criterion changes:

1. Record the content and reason for the change.
2. Identify related requirements, criteria, and rules.
3. Locate test cases currently traced to the old content.
4. Assess impacts on data, integrations, workflows, and regression.
5. Update expected results, data, and environments if needed.
6. Reconfirm with authorized stakeholders.
7. Record the version and effective date.

Do not quietly alter criteria after a test fails. If expectations change, document it as a requirement change or business decision, then re-evaluate existing results.

### 7.2. Avoiding Testing Against Outdated Documentation

Every test run needs to know which requirement version is in use. If requirements are modified during testing, determine which cases must be redesigned or rerun. Prior results may remain valid for the old version, but do not prove the new version meets requirements.

### 7.3. Managing Missed Acceptance Criteria

If a criterion is added after a feature has been developed:

- Determine whether the new criterion changes existing behavior.
- Evaluate whether data and design can support it.
- Add tests and update the traceability matrix.
- Determine whether related flows require regression testing.
- Document decisions on scope and completion milestones.

## 8. Roles and Collaboration Among Stakeholders

Requirements-based testing requires collaboration. Testers can spot ambiguities, but should not decide business rules on behalf of authorized owners.

| Role | Common Responsibilities |
|---|---|
| Product Owner | Clarifies needs, priorities, and accepts outcomes against product goals |
| Business Domain Expert | Explains workflows, rules, and exceptions |
| Business Analyst | Analyzes, documents, clarifies, and manages requirements |
| Developer | Analyzes feasibility, implements, and explains technical behavior |
| Tester / QA | Evaluates testability, designs cases, executes, and provides evidence |
| Architect / Integration Owner | Clarifies dependencies, contracts, and system impacts |
| Operations / Security / Compliance | Confirms environmental, operational, security, and applicable obligation requirements |

A requirement review session can take place before development. Testers bring up negative scenarios, boundary data, evidence questions, and risks. The team aligns on shared understanding and updates criteria before change costs escalate.

## 9. Integrated Example: Password Reset Requirement

Suppose the requirement is: "Users can reset their password when they forget it."

### 9.1. Decomposing the Requirement

Rules to clarify:

- Which identifier does the user initiate the request with?
- Through which channel does the system send the reset link or verification code?
- How long is the link or code valid?
- How many times can a link be used?
- Which policy must the new password satisfy?
- How are existing login sessions handled?
- How does the system respond if the email does not exist?
- Is there a rate limit on requests to reduce abuse?

### 9.2. Writing Acceptance Criteria

| ID | Criterion |
|---|---|
| AC-01 | Users can request a password reset from the forgot-password flow |
| AC-02 | The system sends reset details via the registered channel for valid requests |
| AC-03 | Expired links or codes cannot be used |
| AC-04 | Previously used links or codes cannot be used a second time |
| AC-05 | The new password must satisfy the published policy |
| AC-06 | After successful reset, the user can log in with the new password |
| AC-07 | Behavior regarding old login sessions complies with security policy |
| AC-08 | Public responses do not disclose account existence if policy requires preventing account enumeration |

### 9.3. Translating into Test Cases

| Test Case | Preconditions and Action | Expected Result |
|---|---|---|
| TC-01 | Valid user requests a password reset | Request is accepted and reset details are sent |
| TC-02 | Open non-expired link and set valid password | Password is updated; login with new password succeeds |
| TC-03 | Open expired link | System rejects and prompts to request a new link |
| TC-04 | Reuse an already-used link | System rejects; password is not changed again |
| TC-05 | Enter a password violating policy | Password is not updated; appropriate guidance is shown |
| TC-06 | Submit request with non-existent address | Public response follows policy and does not reveal account state |
| TC-07 | Submit repeated requests exceeding limit | System applies the agreed rate-limiting mechanism |
| TC-08 | Reset password while old login sessions exist | Old sessions are handled according to security policy |

Some outcomes in the example must be confirmed with the Product Owner or security owner before becoming official criteria. This example illustrates turning a brief requirement into traceable rules, criteria, and tests.

## 10. Common Mistakes

1. **Writing tests from overly vague descriptions:** creating expected results based on personal interpretation instead of clarifying requirements.
2. **Testing only the happy path:** omitting rejection conditions, boundary data, permissions, and recovery.
3. **Confusing acceptance criteria with step-by-step UI actions:** describing how to click buttons without stating the business outcome to achieve.
4. **Failing to identify the authoritative data source:** relying on a UI message even if state or data in another system is wrong.
5. **Lacking traceability:** not knowing which requirements are untested or which cases lack justification.
6. **Using coverage ratio as proof of quality:** high linkage ratio while test cases may lack depth or evidence.
7. **Inventing thresholds:** converting "fast" into a number without agreement from authorized stakeholders.
8. **Not versioning requirements:** running tests against outdated docs and reporting results for a new version.
9. **Quietly altering criteria after failures without logging:** erasing the trail between original requirements and new decisions.
10. **Not linking defects to requirements:** making impact assessment and retesting difficult.

## 11. Checklist Before Confirming Requirements and Acceptance Criteria

- [ ] Source, version, and owner of the requirement have been identified.
- [ ] The requirement has clear scope, actors, and objectives.
- [ ] Ambiguous wording, conflicts, and missing details have been clarified or documented.
- [ ] Requirements have been decomposed into testable rules and conditions.
- [ ] Acceptance criteria describe observable outcomes, including necessary negative branches and exceptions.
- [ ] Non-functional requirements specify thresholds, measurement conditions, and evidence sources.
- [ ] Test design techniques fitting the rules and data have been chosen.
- [ ] Each critical requirement and criterion links to test cases.
- [ ] Test cases specify preconditions, data, actions, and expected results.
- [ ] Authoritative data sources and evidence for conclusions have been identified.
- [ ] A process exists for updating requirements and assessing change impact.
- [ ] Reports clearly reflect results, untested scope, and residual risks.

Requirements-based testing confirms that the product meets what was agreed upon; acceptance-criteria-based testing turns expectations into observable, evaluable conditions. When requirements are clear, criteria are verifiable, and traceability is maintained, the team has a solid basis to design tests, report outcomes, and make informed quality decisions.
