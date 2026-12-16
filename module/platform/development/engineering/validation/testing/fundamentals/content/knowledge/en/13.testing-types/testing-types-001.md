# Test Types and How They Differ from Test Levels

When planning testing, teams often hear terms such as "unit test", "system test", "functional test", "performance test", "regression test", or "security test". These terms all describe testing activities, but they do not answer the same question. Some indicate **the scope of software being tested**, some describe **the objective or attribute to be evaluated**, and some describe **how test cases are designed**.

Without distinguishing these concepts, a team may plan with missing coverage. For example, saying "system tests were run" does not tell you whether the team verified functionality, performance, security, or usability. Conversely, saying "performance testing was done" does not specify whether measurements were taken at the component, integration, or full-system level.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds the foundation of software testing from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing between manual and automated testing, logging defects, and evaluating coverage based on risk. This lesson focuses on distinguishing test types from test levels while connecting them with design techniques and how to choose appropriate scope.

After this lesson, learners can:

- Explain what question a test level answers and what question a test type answers.
- Identify the component, component integration, system, system integration, and acceptance levels.
- Distinguish functional, non-functional, structural, and change-related test types.
- Distinguish test types from static/dynamic testing, black-box/white-box approaches, and test design techniques.
- Combine multiple classification dimensions to accurately describe a testing activity.
- Select test levels, types, and techniques based on requirements, change impact, and risk.
- Design test examples, identify evidence, and avoid common misconceptions.

## 1. Two Different Questions: Where to Test and What to Test?

When describing a testing activity, separate at least two questions:

1. **Test level:** at what scope is the software being tested, ranging from a small component to a complete system or a system integrated with other systems?
2. **Test type:** which aspect of the product is being tested, such as functionality, performance, security, structure, or the impact of a change?

For example, a team can perform performance testing at the component level by measuring the execution time of a function or query; at the integration level by measuring latency when multiple services collaborate; and at the system level by measuring the end-to-end experience under representative load. The test type is performance testing in all cases, but the level and scope differ.

Conversely, at the system test level, a team can perform functional testing to confirm business flows, security testing to evaluate access permissions, usability testing to observe users, and performance testing to measure latency. At the same level, there can be multiple test types.

### 1.1. Quick Distinction Table

| Concept | Question Answered | Examples |
| --- | --- | --- |
| **Test level** | At what scope is the test conducted? | Component, component integration, system, system integration, acceptance. |
| **Test type** | Which attribute or objective needs to be evaluated? | Functional, non-functional, structural, change-related. |
| **Test approach** | On what basis are scenarios designed and selected? | Black-box, white-box, experience-based. |
| **Test technique** | How are test conditions and test cases derived? | Equivalence partitioning, boundary value analysis, decision tables, state transition, branch coverage. |
| **Execution method** | Through what activity is checking performed? | Manual, automated, review, static analysis, or dynamic execution. |

These dimensions can be combined in a single activity. For instance: "functional testing at the system level, using the decision table technique, executed automatically via the API interface". This description is much clearer than merely saying "tested the API".

## 2. Test Levels

Test levels are organized by the scope and degree of integration of the software. Naming may vary slightly across processes, but five common levels are component, component integration, system, system integration, and acceptance.

### 2.1. Component Testing

Component testing focuses on an individual component, such as a function, class, module, or service treated as a unit within the architecture. The objective is to verify the component's logic and behavior according to its responsibilities. Dependencies can be isolated using stubs, mocks, or fakes.

Examples for a course enrollment platform:

- Verifying the function that determines whether a student has completed all prerequisite courses.
- Verifying the calculation of remaining seats.
- Verifying the function that maps internal error codes to business results.

Component testing is usually fast and makes defect localization easier. However, it does not prove that components collaborate properly together or that the entire user flow works correctly.

### 2.2. Component Integration Testing

This level tests interactions between components within a subsystem or system. The focus is on interfaces, contracts, invocations, exchanged data, processing order, state, and error handling.

Examples:

- `EnrollmentService` calls `EligibilityPolicy` and uses the returned result correctly.
- `CapacityManager` reserves a seat and `EnrollmentRepository` saves the enrollment transactionally.
- `EventPublisher` emits an event at the right time after the enrollment is confirmed.

A component can pass component tests yet still have faulty interactions—for example, a service passing the wrong course code or emitting a success event before the transaction commits.

### 2.3. System Testing

System testing evaluates the behavior of the complete system within a defined scope. The team tests business flows and quality characteristics in a representative environment.

Examples:

- A student logs in, searches for a course, views prerequisites, and enrolls.
- Training staff view the enrollment list and handle rejected cases.
- The system protects enrollment data according to user permissions.
- The system meets response time thresholds under an agreed load profile.

System testing is typically based on requirements and observable behavior without needing full knowledge of internal structure. However, the team can still use logs, metrics, and traces to investigate failures.

### 2.4. System Integration Testing

System integration testing focuses on communication between the system under test and other independent systems. Common issues include API contracts, cross-system authentication, data schemas, timeouts, retries, synchronization, and dependency failure handling.

Examples:

- The course platform exchanges payment information with a payment gateway.
- The student management service synchronizes profiles with the university identity system.
- The platform sends notifications through an external email provider.

If a notification module resides within the same application, testing the interaction between that module and the enrollment service may fall under component integration. If data is sent to an independent email provider, the exchange across the system boundary belongs to system integration. Scope depends on the architecture and how the product is organized.

### 2.5. Acceptance Testing

Acceptance testing evaluates whether the product satisfies stakeholder needs, business objectives, and acceptance criteria. Users, product owners, customers, or operations representatives may participate depending on the objective.

Examples:

- Training staff confirm that the enrollment workflow supports opening classes and managing rosters.
- Business representatives confirm the rules for prerequisites, capacity, and deadlines.
- The operations team confirms deployment, backup, monitoring, and recovery capabilities against operational criteria.

Acceptance testing can encompass multiple perspectives. Some common forms include:

- **User acceptance testing (UAT):** users or business representatives confirm that the product meets work needs.
- **Operational acceptance testing (OAT):** evaluates operability, monitoring, backup, recovery, and supportability.
- **Contractual or regulatory acceptance:** confirms that contractual terms or regulations are satisfied.
- **Alpha testing:** controlled testing at the developing organization or in an organization-managed environment.
- **Beta testing:** testing with external user groups or in near-real usage contexts before broad release.

These forms describe the acceptance context and objective; the exact organization depends on the product and contracts.

### 2.6. Comparing the Levels

| Level | Scope | Typical Participants | Example Questions |
| --- | --- | --- | --- |
| Component | A single isolated component | Developers, testers | Does the seat calculation function return the right result? |
| Component integration | Interactions between internal components | Developers, testers | Does the service reserve a seat and persist data in the right order? |
| System | Complete system | Testers, QA, product team | Does the enrollment flow work properly end-to-end? |
| System integration | Communication between independent systems | Testers, integration team, relevant providers | Does the payment gateway receive and respond to transactions properly? |
| Acceptance | Extent to which needs and acceptance conditions are met | Users, customers, product owners, operations | Does the workflow properly solve the job and meet handover conditions? |

Levels should not be viewed as rigid phases forced to run sequentially in every project. In iterative development, a team may perform multiple levels within each increment, depending on what software and dependencies are ready.

## 3. Common Test Types

Test type describes the objective or attribute being evaluated. A common classification includes functional testing, non-functional testing, structural testing, and change-related testing.

### 3.1. Functional Testing

Functional testing evaluates whether the system performs the required functions and business rules. It focuses on the behavior, inputs, outputs, states, and interactions that the product must deliver.

Common questions:

- Can users perform permitted actions?
- For specific input data, is the result accurate?
- Does the system apply business rules correctly?
- Do states transition properly?
- Are invalid cases rejected as required?

Examples for the enrollment feature:

- An eligible student can enroll when seats are available.
- A student missing prerequisites is rejected with an appropriate reason.
- Duplicate enrollments are not created for the same student and course.
- Confirmed enrollments do not exceed capacity.

Functional testing is not limited to checking the UI. It can be tested at the unit, API, integration, or system level depending on scope and objective.

### 3.2. Non-Functional Testing

Non-functional testing evaluates quality characteristics and operational conditions of the system—that is, how well the system performs in a specific context.

Common categories:

| Characteristic | Test Question | Examples |
| --- | --- | --- |
| **Performance efficiency** | How does the system respond and use resources under load? | Measure p95 response time, throughput, CPU, memory, and error rate. |
| **Load** | How does the system perform at expected load? | Ramp concurrent sessions according to a normal usage profile. |
| **Stress** | When exceeding load or lacking resources, how does the system degrade and recover? | Increase load beyond expected levels to observe limits and recovery behavior. |
| **Reliability** | How does the system maintain operation and recover from faults? | Simulate dependency disconnection, restart, and check data consistency. |
| **Security** | Are data and functions protected according to permissions? | Attempt to access another user's record; check authentication and authorization. |
| **Usability** | Do users understand and complete tasks? | Observe users enrolling in a course; record user errors and completion time. |
| **Accessibility** | Can users interact using required assistive methods? | Check keyboard navigation, focus, labels, and screen readers. |
| **Compatibility** | How does the product work with related platforms and systems? | Test browser, device, OS, and API matrices. |
| **Maintainability** | Is the product easy to analyze, modify, and test? | Review structure, complexity, logs, and component isolation. |
| **Portability** | Can the product be deployed or moved across environments? | Test installation, upgrades, and migrating configuration to supported environments. |

A non-functional requirement needs clear conditions and measurement criteria. "The page must be fast" is not enough to draw a conclusion. For example: "With 300 concurrent sessions in the agreed environment, p95 of the course listing API must not exceed 1.5 seconds and server error rate must be below 1% during steady-state measurement." Thresholds must be confirmed against product needs and capacity; illustrative figures are not universal standards.

Non-functional testing can take place at multiple levels. You can measure the performance of a component, check reliability when integrating services, or evaluate usability on the complete system.

### 3.3. Structural Testing

Structural testing uses knowledge of the software's internal structure to design tests and evaluate execution thoroughness. It is often called structure-based or white-box testing.

Common coverage criteria:

- **Statement coverage:** the proportion of executable statements that have been executed.
- **Branch coverage:** the proportion of decision branches (e.g., true/false) that have been traversed.
- **Condition coverage:** the proportion of sub-conditions in Boolean expressions that have taken the values to be tested.
- **Path coverage:** the degree to which control-flow paths are executed; full path coverage may be infeasible when combinations grow very large or loops exist.

Example:

```text
if (eligible && seatsAvailable) {
    confirmEnrollment();
} else {
    rejectEnrollment();
}
```

To achieve branch coverage for the decision above, there must be at least one execution taking the confirm branch and one taking the reject branch. However, running only two branches may not adequately test every sub-condition. The team may need separate tests for `eligible = false`, `seatsAvailable = false`, and relevant combinations.

Structural coverage helps find unexecuted code and supports assessing test suite quality. However, 100% statement or branch coverage does not prove the software is correct: tests may execute statements without verifying results, or the oracle may be wrong. This metric must be combined with requirement coverage, risk, and expected results.

### 3.4. Change-Related Testing

When software is fixed or modified, the team needs to check two objectives:

- **Confirmation testing (retesting):** verify that a specific defect has been fixed and the previous faulty behavior no longer occurs under the reproduction conditions.
- **Regression testing:** find unintended side effects introduced by the change in areas that already worked.

For example, a defect allowing duplicate student enrollments was fixed. Confirmation testing resends the same request and confirms only one record remains. Regression testing continues checking normal enrollment flows, cancellations, capacity updates, and notifications because those areas could be affected.

Confirmation and regression are not two test levels. They can be executed at the component, integration, system, or acceptance level depending on where the bug originated and the impact scope.

## 4. Concepts Often Confused with Test Types

Beyond test levels and test types, teams also use other classification dimensions. Distinguishing them makes test reporting and design accurate.

### 4.1. Static Testing and Dynamic Testing

- **Static testing:** evaluating work products without executing the software, such as requirements reviews, design reviews, code reviews, or static analysis.
- **Dynamic testing:** executing the software with specific data and conditions to observe behavior.

Static testing can start as soon as requirements or designs exist, before source code can run. It helps find ambiguities, omissions, contradictions, and issues in code. Dynamic testing requires an executable version and a suitable environment.

Static/dynamic describes how a work product is evaluated, not a level like component or system. A review can evaluate system requirements; a dynamic test can run at the component level or across the whole system.

### 4.2. Black-Box, White-Box, and Gray-Box

These are test design approaches based on how much internal structural information is used:

- **Black-box (specification-based):** designing tests based on requirements, inputs, outputs, and observable behavior without needing to know internal structure.
- **White-box (structure-based):** using code structure, branches, conditions, paths, or data flow to design tests.
- **Gray-box:** combining partial knowledge of internal structure with external behavioral observation.

For example, testing whether an API returns an error when lacking permissions can be black-box if based solely on the contract. If the tester uses knowledge of authorization middleware and code branches to select cases, the approach has white-box elements. A single activity can combine both.

Do not equate "white-box" with "unit testing". White-box is a design approach; it can be used at the component level or at other scopes when appropriate structural information is available.

### 4.3. Test Design Techniques

Techniques are ways to derive test conditions, test data, and test cases. Some common techniques:

| Technique | Purpose | Example |
| --- | --- | --- |
| Equivalence partitioning | Divide inputs into groups expected to be processed similarly. | Remaining seats: negative/invalid, zero, positive. |
| Boundary value analysis | Test around boundaries. | 1 seat left, 0 seats left, and just over capacity. |
| Decision table | Cover combinations of conditions and actions. | Meets prerequisites? Seats available? Account active? |
| State transition | Test states and transition events. | `PENDING` to `CONFIRMED`, `REJECTED`, or `CANCELLED`. |
| Statement/branch coverage | Assess structural execution thoroughness. | Exercise both enrollment allowed and rejected branches. |
| Exploratory testing | Explore behavior and uncover undocumented scenarios. | Try resubmitting, switching roles, or rapid consecutive actions in enrollment flow. |
| Experience-based testing | Use experience and defect history to choose scenarios. | Focus on input fields, access rights, or areas with past defects. |

A single technique can support multiple test types and levels. For example, boundary value analysis can test seat counts at the component, integration, or system level.

### 4.4. Manual and Automated

Manual and automated describe how tests are executed, not test levels or test types.

- Manual testing suits exploration, experience evaluation, or context-dependent judgment.
- Automated testing suits repeatable checks, clear oracles, and controllable environments.

For example, a functional test at the system level can be executed manually by a user or automatically via API/UI tests. Performance testing usually uses automated load-generation tools, yet still requires humans to analyze results and confirm whether the load model is representative.

## 5. Combining Test Levels, Types, and Techniques

To fully describe an activity, combine classification dimensions. The table below gives examples for the course enrollment platform.

| Test Level | Test Type | Applicable Techniques / Approaches | Example Objective |
| --- | --- | --- | --- |
| Component | Functional | Black-box, equivalence partitioning, boundary values | Prerequisite checking function returns the right result. |
| Component | Structural | White-box, branch coverage | Allow and reject branches are executed. |
| Component integration | Functional | Black-box or gray-box, decision table | Service coordinates policy and capacity according to rules. |
| Component integration | Non-functional / reliability | Fault injection, state observation | When repository fails, reservation is rolled back or compensated. |
| System | Functional | Black-box, state transition | Student completes enrollment and cancellation flows. |
| System | Non-functional / performance | Load test, p95 and throughput measurement | Enrollment flow meets thresholds under representative load. |
| System | Non-functional / security | Permission testing, exploratory testing | Student cannot read another student's profile. |
| System integration | Functional / integration | Contract test, communication fault testing | Payment system returns transaction results per contract. |
| Acceptance | Functional and usability | Business scenarios, user observation | Training staff complete class setup and enrollment management workflows. |
| Acceptance | Non-functional / operational | Operational checklist, recovery testing | Operations team confirms monitoring and recovery meet criteria. |

A single activity may carry multiple labels. For instance, system integration testing with a payment gateway can simultaneously verify transaction functionality, reliability under timeouts, and authentication security. Record the primary objective and secondary objectives so scope does not become ambiguous.

## 6. Example: Classifying One Requirement Across Multiple Dimensions

Suppose the requirement is: "Eligible students can enroll in courses with available seats; the system does not exceed capacity and responds within the agreed time threshold." From this requirement, the team can split out multiple test objectives.

### 6.1. Checking Eligibility Logic

- **Level:** component.
- **Type:** functional.
- **Technique:** equivalence partitioning and decision table.
- **Execution:** automated.
- **Objective:** confirm policy returns the right result for account status, prerequisites, and course status.

### 6.2. Checking Coordination Between Seat Reservation and Enrollment Persistence

- **Level:** component integration.
- **Type:** functional and reliability.
- **Technique:** contract checking, mid-flow failure, and transaction state checking.
- **Execution:** automated with appropriate repository and capacity manager.
- **Objective:** when saving fails, no orphaned reservation or false confirmation event is left behind.

### 6.3. Checking the Complete Enrollment Flow

- **Level:** system.
- **Type:** functional.
- **Technique:** black-box, state transition, and boundary values.
- **Execution:** automated for regression, manual for exploration.
- **Objective:** users can enroll, receive status, and view accurate results.

### 6.4. Checking Last-Seat Contention

- **Level:** component integration or system, depending on the deployed component scope.
- **Type:** functional and reliability.
- **Technique:** concurrency testing and data invariant verification.
- **Execution:** automated with controlled thread synchronization.
- **Objective:** two concurrent requests competing for one seat create at most one confirmed enrollment.

### 6.5. Checking Response Time

- **Level:** system.
- **Type:** non-functional / performance.
- **Technique:** load testing and latency percentile measurement.
- **Execution:** load-generation tool with human report analysis.
- **Objective:** p95 and error rate meet approved thresholds in a representative environment.

### 6.6. Checking Business Needs

- **Level:** acceptance.
- **Type:** functional and usability.
- **Technique:** task scenarios and user observation.
- **Execution:** manual with user representatives.
- **Objective:** workflow supports real work and messages are understandable enough.

These examples show that a requirement is not verified by a single test. The team must select appropriate levels and types to gather evidence from internal logic to user behavior.

## 7. Selecting Test Types and Levels by Risk

Not every project needs every test type at every level. Selection should be based on requirements, architecture, failure consequences, likelihood, and the cost of gathering evidence.

A simple prioritization model:

\[
\text{Risk Level} = \text{Likelihood} \times \text{Impact}
\]

This is a tool to support discussion, not an exact measurement. The team must agree on the scoring scale and evaluation method.

### 7.1. Factors to Consider

- **Business impact:** could a failure lose transactions, corrupt data, disrupt work, or harm user rights?
- **Security and privacy:** could sensitive data or critical functions be accessed without authorization?
- **Integration complexity:** are there many dependencies, protocols, schemas, or asynchronous mechanisms?
- **Change extent:** which code, data, or configuration changed, and which components depend on them?
- **Defect history:** has this area had recurring defects or post-release failures?
- **Detectability:** is a failure easy to observe before causing impact?
- **Usage conditions:** are load, platforms, roles, and real-world environments diverse?

### 7.2. Reference Decision Matrix

| Risk or Characteristic | Levels to Consider | Test Types to Consider |
| --- | --- | --- |
| Critical calculation logic, many branches | Component | Functional, structural |
| Multiple modules updating shared data | Component integration | Functional, reliability, structural when needed |
| Critical user flows | System | Functional, usability, security |
| Integration with external providers | System integration | Functional, reliability, security, compatibility |
| Product requiring business workflow acceptance | Acceptance | Functional, usability, operational |
| High-load or SLA-bound systems | Component, integration, and system depending on bottlenecks | Performance, load, stress |
| Fix affecting previously working areas | Level where the bug appeared and dependent areas | Confirmation and regression |

These are guidelines, not rigid rules. One risk may require multiple levels: checking logic at component level for fast feedback, checking coordination at integration level, and confirming real behavior at system level.

### 7.3. Defining Minimum Scope and Extensions

The team can define:

1. **Minimum evidence:** mandatory tests per acceptance criteria, policies, and high risks.
2. **Additional evidence:** deeper testing for complex areas, major changes, or defect history.
3. **Untested scope:** document rationale, impact, and who decides to accept the risk.

Do not choose scope solely based on remaining time. If there is not enough time to test everything, prioritize by consequence and explicitly disclose limitations.

## 8. Designing Test Cases and Recording Results

Once test levels and types are chosen, turn objectives into executable test conditions and test cases.

A test case should include:

- ID and objective.
- Referenced requirement, risk, or defect.
- Test level and test type.
- Design approach or technique.
- Preconditions and data.
- Execution steps.
- Expected result and test oracle.
- Actual result, status, and evidence.
- Software version and execution environment.

Abbreviated sample template:

| Attribute | Illustrative Value |
| --- | --- |
| ID | SYS-FUNC-ENR-01 |
| Objective | Confirm an eligible student enrolls in a course with available seats. |
| Level | System |
| Type | Functional |
| Technique | Black-box, decision table, and boundary values |
| Preconditions | Active account, prerequisites met, course open with one seat remaining. |
| Action | Submit enrollment request from the user flow. |
| Expected result | One enrollment confirmed; seat count decreases by exactly one; status displays accurately. |
| Evidence | Response, enrollment status, post-transaction seat count, and screenshot if needed. |

### 8.1. Choosing an Appropriate Oracle

A test oracle is the source used to determine the expected result. An oracle can be an approved business rule, API contract, independent calculation, reference data, state invariant, or quality measurement threshold.

Do not use the output of the program under test itself as the sole reference to conclude the program is correct. For non-functional testing, the oracle is typically agreed-upon metrics and thresholds under specific measurement conditions.

### 8.2. Recording Failures and Defects

When actual results differ from expected results, verify the test basis, data, and environment before concluding. A defect report needs:

- Reproduction steps and preconditions.
- Expected and actual results.
- Version, test level, and test type.
- Environment, data, and configuration.
- Relevant logs, screenshots, traces, or measurements.
- Reproduction frequency and impact scope.
- Link to the test case and requirement.

Explicitly recording level and type helps the team identify which boundary a defect occurred at and which quality aspect is affected. For example, a security flaw found at the system level is still a security defect, not a "system test bug" as if that were a separate test type.

## 9. Multi-Dimensional Coverage Reporting

A good test report should reflect test levels, types, and risks. Simply saying "500 test cases executed" does not tell readers which requirements those tests checked or which areas lack evidence.

You can track the following matrices:

### 9.1. Requirements by Level and Type Matrix

| Requirement | Component | Component Integration | System | System Integration | Acceptance |
| --- | --- | --- | --- | --- | --- |
| Prerequisite eligibility rules | Functional | Functional | Functional | When dependent on academic system | Business confirmation |
| Do not exceed capacity | Functional/structural | Functional/reliability | Functional | If capacity syncs cross-system | Workflow confirmation |
| Personal data protection | Permission logic checks | Authn/authz interaction | End-to-end security | Cross-system communication security | Policy and operational confirmation |
| Response time | Component measurement | Integration latency measurement | End-to-end performance | External dependency performance | Service-target evaluation |

Not every cell requires a test. The matrix shows where evidence exists and where something is not applicable or untested. The team must document the rationale when skipping a cell with significant risk.

### 9.2. Distinguishing Requirement Coverage from Code Coverage

- **Requirement coverage:** shows which requirements or criteria have appropriate test cases and evidence.
- **Structural/code coverage:** shows which statements, branches, or conditions have been executed.
- **Risk coverage:** shows which critical risks have proportional testing activities and evidence.

The three metrics answer different questions. 100% branch coverage does not prove every requirement was tested. Having test cases for 100% of requirements does not prove the tests ran. 100% risk coverage under a scoring model does not prove no defects remain.

### 9.3. Presenting Limitations

Explicitly state:

- Which levels were executed and in which environments.
- Which test types were in scope.
- Test cases not run, blocked, or not applicable.
- Components replaced with stubs or mocks.
- Untested platforms, loads, or combinations.
- Residual risks and the authorized decision maker.

Limitation details help readers understand the scope of evidence and avoid over-interpreting results.

## 10. Common Confusions

- **Calling everything "system test":** does not indicate whether functionality or which quality characteristic is being tested.
- **Treating functional as a test level:** functional is a test type; component, integration, and system are levels.
- **Treating performance as a test level:** performance can be measured at multiple levels.
- **Treating regression as a test level:** regression is a change-related objective and can run at multiple levels.
- **Equating white-box with unit test:** white-box is a design approach, not a mandatory scope.
- **Equating static testing with code review:** code review is one form of static testing; requirements and design reviews are also static testing.
- **Treating automated testing as a test type:** automation is an execution method; you can automate functional, performance, regression, or many other test types.
- **Using code coverage as the sole quality proof:** executed code does not mean results were verified.
- **Testing at only one level:** misses internal logic bugs, interaction defects, or user-need issues.
- **Not linking tests to risk:** high test counts leave high-consequence areas lacking evidence.

## 11. Practice Exercise

A team modifies the login feature to support multi-factor authentication. Classify the activities below by level, type, approach, or technique:

1. Verify the function that checks whether a one-time code is still valid.
2. Verify the login service coordinates properly with the code-sending service and session store.
3. Verify a user logs in end-to-end on supported browsers.
4. Measure response time when many users log in concurrently.
5. Verify a user cannot use another account's code.
6. Review requirements to discover that expired-code handling is undefined.
7. After fixing a bug that allowed code reuse, verify the defect is gone and other login flows are unaffected.
8. Support staff confirm the account recovery workflow meets operational policy.

Classification suggestions:

| Scenario | Suitable Level(s) | Type or Classification | Notes |
| --- | --- | --- | --- |
| 1 | Component | Functional; can use equivalence partitioning / boundary values | Check valid, expired, and invalid codes. |
| 2 | Component integration | Functional and reliability | Check interfaces between service, provider, and session store. |
| 3 | System | Functional and compatibility | Check user flow on supported platforms. |
| 4 | System, or component/integration depending on measurement target | Non-functional / performance | Specify load and measurement points. |
| 5 | Component, integration, or system depending on permission boundary | Non-functional / security | Test both API and UI where relevant. |
| 6 | Not necessarily dynamic testing at a level | Static testing / requirements review | Catch ambiguity before execution. |
| 7 | Level where defect occurred and dependent areas | Confirmation and regression | Two distinct objectives; may span multiple levels. |
| 8 | Acceptance | Operational acceptance | Confirm workflow and supportability. |

One scenario may have multiple reasonable classifications depending on architecture and objectives. When reporting, state the scope and rationale so readers accurately understand the activity performed.

## 12. Checklist for Choosing and Describing Testing Activities

Before planning or reporting, ask yourself:

- [ ] Have I clearly identified which components or systems are in scope?
- [ ] Does the test level reflect the exact boundary to be verified?
- [ ] Is the objective functional, non-functional, structural, or change-related?
- [ ] Am I confusing a test type with an approach or technique?
- [ ] Have test basis, test oracle, and expected results been identified?
- [ ] Are design techniques suitable for conditions, data, and states?
- [ ] Is testing at multiple levels needed to reduce risk?
- [ ] Are boundary, exception, integration, and regression cases included as appropriate?
- [ ] Are data, environment, version, and evidence reproducible?
- [ ] Are untested scope and residual risks clearly documented?

## Conclusion

Test levels tell you the scope of software under test, whereas test types tell you the quality attribute or objective to evaluate. Functional, non-functional, structural, and change-related are common test type groups; component, component integration, system, system integration, and acceptance are common levels. Static/dynamic, black-box/white-box, design techniques, and manual/automation are separate dimensions and should not be merged into a single list. When teams clearly combine these dimensions and select them based on requirements, change impact, and risk, they design more thorough test cases, report more accurately, and identify areas lacking evidence.
