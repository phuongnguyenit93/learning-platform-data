# Static Testing and Dynamic Testing: Differing in Object Execution

## 1. Two Ways to Find Problems in the Same Product

A team is developing a meeting room booking service. Before running the application, a tester reads the requirements and discovers that the phrase "double booking is not allowed" does not specify whether two adjacent schedules touching at the boundary are considered overlapping. A reviewer inspects the code and realizes that the time-range comparison operator could reject two consecutive schedules. After the application runs, a test sends two nearly concurrent requests and finds that both are confirmed for the same room.

All three activities help find problems, but they are not the same:

- **Static testing:** evaluating an artifact without executing the test object itself. Examples: requirements review, model inspection, code review, static source code analysis.
- **Dynamic testing:** executing the test object with specific data and conditions, then comparing actual behavior against expected results. Examples: running unit tests, calling APIs, UI testing, load testing.

The core difference is **whether the test object is executed**. Static testing does not mean only reading documents manually; dynamic testing also does not mean only automated testing. Both can use humans and tools, and they typically complement each other.

In the **Static and Dynamic Testing** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you select and combine both approaches to detect defects early, verify runtime behavior, and assess risk with evidence.

After this lesson, you will be able to:

1. Distinguish static testing, static analysis, and dynamic testing based on whether the object is executed.
2. Identify artifacts suitable for reviews and static analysis: requirements, designs, models, code, configurations, and documentation.
3. Describe review types, participating roles, and the steps for conducting a useful review.
4. Understand how static analysis tools find anomalous indicators and why results must be evaluated.
5. Design dynamic tests with appropriate data, environments, oracles, actions, and observation points.
6. Combine static and dynamic testing across the development lifecycle and by risk.
7. Report the right type of finding, evidence limitations, and next actions.

**Running scenario (learning assumption):** a meeting room booking service with a web UI, API, and database. The rules, code, and thresholds in this lesson are examples for learning, not specifications of a real system.

## 2. Foundational Concepts and Boundaries of the Two Approaches

### 2.1. Static Testing: Evaluating Artifacts Without Executing the Object

Static testing examines development artifacts to detect omissions, contradictions, or defect indicators. Artifacts can be:

- Business requirements, user stories, and acceptance criteria.
- API contracts, schemas, data models, and state models.
- Architectures, flow diagrams, UI designs, and integration documentation.
- Source code, deployment scripts, configurations, and infrastructure as code.
- Test cases, test procedures, test data, and operational documentation.

For example, reading the requirement "cancel a booking before the meeting time" and noticing there is no specific time threshold is a static testing activity. The reviewer does not need to run the application to realize the requirement is not clear enough to determine the expected result.

### 2.2. Dynamic Testing: Executing the Object and Observing Behavior

Dynamic testing requires running the software or component under test in a defined environment. The tester prepares:

- The build or version to test.
- Initial data and state.
- Accounts, permissions, and configurations.
- Execution steps or workload.
- An oracle to determine the expected result.
- Observation points such as responses, UI, logs, stored data, or metrics.

For example, sending two requests to book the same room at the same time and then querying the final booking state is dynamic testing. It checks how the system actually handles requests under contention.

### 2.3. Comparison Table

| Perspective | Static Testing | Dynamic Testing |
| --- | --- | --- |
| **Object being evaluated** | Development artifacts: requirements, models, code, configurations, tests | Running software or component |
| **Is the object executed?** | No | Yes |
| **Timing** | Can start very early, before code is runnable | When an executable component or suitable simulated environment exists |
| **How issues are found** | Reviews, rule analysis, structural and anomaly checks | Running with data/conditions, observing actual vs. expected |
| **Common issue types** | Ambiguity, missing requirements, contradictions, convention violations, dangerous paths | Incorrect results, wrong states, integration errors, timeouts, race conditions |
| **Evidence** | Review comments, analysis findings, tool reports, fix decisions | Requests/responses, logs, assertions, screenshots, traces, metrics |
| **Main limitations** | Does not directly observe runtime behavior | Only checks executed conditions; requires environment and data |
| **Example** | Reviewing overlap conditions in code | Running a test with two overlapping schedules |

### 2.4. Static Analysis Is a Technique Within Static Testing

**Static analysis** uses tools or systematic methods to inspect artifacts without running the program along the execution flow being evaluated. Tools can read source code, bytecode, configurations, or models to find:

- Unused variables or unreachable branches.
- Incompatible data types or potentially null values.
- Injection risks, insecure secret handling, or weak configurations.
- Loops, complexity, or error-prone structures.
- Coding standard or architectural rule violations.
- Infrastructure configurations with broader access permissions than intended.

A static analysis tool still needs to be run as a program, but **the object under inspection is not executed**. Do not confuse "the machine running the tool" with "the target software being run."

### 2.5. Manual Reviews Are Also Static Testing

Humans can detect issues that tools struggle to understand, such as:

- Two requirements describing the same rule using different wording.
- Acceptance criteria omitting a user role.
- A state model lacking a recovery path after a timeout.
- Notification wording that could cause users to misunderstand transaction status.
- A test case that checks the code accurately, but whose oracle comes from the same flawed assumption.

A good review needs clear objectives, appropriate participants, and a way to record findings. "Skimming through and saying it looks fine" is not a reliable review process.

## 3. Static Testing Starts with Requirements and Design

### 3.1. Reviewing Requirements Before Implementation

Suppose a requirement states:

> The system must not allow double booking a room, and users can cancel a booking before the meeting.

A review can raise questions:

- Does "double booking" mean identical start/end times or any overlapping time range?
- Are two schedules A 09:00–10:00 and B 10:00–11:00 valid?
- Does the rule apply to the same room, the same location, or all rooms?
- Who is allowed to cancel: owner, admin, or coordinator?
- How far in advance can it be canceled? Is canceling right at the boundary allowed?
- If two users send requests simultaneously, which rule takes precedence?
- If the API times out but the server has already persisted the booking, how should a retry be handled?

Questions help turn vague requirements into concrete issues before they become confusing code and tests.

### 3.2. Reviewing Acceptance Criteria

Acceptance criteria should describe observable behavior. For example:

- **AC-01:** For a room with only one slot at a time, there must be no two overlapping Confirmed bookings.
- **AC-02:** Two time ranges in the form [start, end) touching at the end/start point are not considered overlapping.
- **AC-03:** Only the owner or an authorized role can cancel a booking.
- **AC-04:** When a booking request is rejected, the UI must not display the Confirmed status.

A review might find that AC-02 lacks a timezone convention or AC-03 does not define the authorized role. These omissions should be clarified with the owner rather than having the tester invent the expected result.

### 3.3. Reviewing Models and Designs

A simple state model:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: Valid booking
    Draft --> Draft: No availability / invalid data
    Confirmed --> Cancelled: Owner cancels within rules
    Confirmed --> Confirmed: Unauthorized or overdue cancellation
    Cancelled --> Cancelled: View details request
~~~

Reviewers can ask:

- Does the Draft state exist in the database or only in the UI?
- Is the transition condition to Confirmed checked atomically?
- Can a retry request create an additional booking?
- When the queue fails, which state is persisted?
- Is there any transition path with no designated handler?
- Is the UI behavior consistent with server state?

A model is an artifact under review. If a model has not been approved or contradicts requirements, it must be recorded and clarified.

## 4. Common Review Types

### 4.1. Informal Review

This is a quick exchange between the author and one or more people with relevant knowledge. For example, a developer asks a colleague to look at a piece of code, or a tester asks a product owner to check acceptance criteria.

**Strengths:** low ceremony, fast feedback, easy to apply regularly.

**Limitations:** quality depends on the reviewer, records may be missing, and issues are easily missed without clear objectives.

Even when informal, the artifact, review questions, and significant findings should still be clearly stated and recorded.

### 4.2. Walkthrough

In a walkthrough, **the author leads participants through the artifact** following a scenario or sequence, explaining ideas and gathering feedback.

For example, the author presents the booking retry flow:

1. The client sends a request with an idempotency key.
2. The API authenticates and validates the request.
3. The service records the request.
4. A worker processes and updates the state.
5. The client queries the result.

Participants can ask what happens if the client loses network connection after step 3 or if the worker processes twice.

A walkthrough is suitable for sharing understanding, finding gaps, and gathering opinions. It does not necessarily have the independence or rigor of an inspection.

### 4.3. Technical Review

A technical review focuses on evaluating an artifact against technical criteria and typically involves reviewers with relevant expertise. Objectives can be:

- Evaluating whether the solution meets requirements and architecture.
- Finding design flaws, integration risks, and maintainability bottlenecks.
- Examining trade-offs and assumptions.
- Making technical recommendations or decisions within authority.

For example, an architect and developer review the transaction/locking strategy for concurrent room bookings.

### 4.4. Inspection

An inspection is a **structured review with a well-defined process**, typically with assigned roles, entry/exit criteria, and formal finding logging. The goal is systematic defect detection, not just opinion discussion.

An inspection may include:

- A moderator/leader facilitating the session.
- An author explaining the artifact without imposing conclusions.
- Reviewers checking by role or checklist.
- A recorder logging findings.
- Rules for preparation, review meetings, rework, and follow-up.

Inspections usually require more effort, so they suit critical artifacts or high-risk areas where the cost of missed defects is high.

### 4.5. Comparing Review Types

| Type | Primary Objective | Structure Level | Suitable Situations |
| --- | --- | --- | --- |
| Informal review | Fast feedback, knowledge sharing | Low | Reviewing small changes, asking for opinions |
| Walkthrough | Author walks through and gathers feedback | Medium | Business flows, designs, new documentation |
| Technical review | Technical evaluation and trade-offs | Medium to high | Architecture, APIs, critical designs |
| Inspection | Systematic defect detection following a process | High | Critical requirements, sensitive code, compliance standards |

Names and processes may vary across organizations. What matters is that everyone understands the **objectives, roles, and finding-handling workflow** of the type being used.

## 5. Structured Review Process

### 5.1. Main Activities

A typical review process may include:

1. **Planning:** define objectives, scope, artifacts, participants, schedule, and criteria.
2. **Kick-off:** explain context, version, review approach, and logging rules.
3. **Individual preparation:** each reviewer reads the artifact, checks against checklists, and logs findings independently.
4. **Review meeting:** classify, clarify, and agree on findings; avoid turning the meeting into personal arguments.
5. **Rework:** the author fixes accepted issues or responds to decisions.
6. **Follow-up:** the moderator/owner verifies fixes, confirms exit conditions, and stores results.

Not every review requires a meeting. For small pull requests, reviews can happen asynchronously; for critical inspections, the process is typically more tightly controlled.

### 5.2. Roles in a Review

| Role | Responsibilities |
| --- | --- |
| **Author** | Creates the artifact, explains context, addresses findings |
| **Moderator / review leader** | Prepares and facilitates, keeps the review on target |
| **Reviewer** | Inspects independently based on expertise and criteria |
| **Recorder / scribe** | Logs findings, questions, decisions, and statuses |
| **Manager / owner** | Ensures resources, scope, and resolution of issues exceeding authority |

One person may wear multiple hats in small teams, but conflicts that compromise objectivity must be avoided. For high-risk artifacts, having independent reviewers helps uncover assumptions the author has grown too accustomed to notice.

### 5.3. Example Review Checklist for Room Booking Requirements

- Are terms such as "overlapping," "booked," "cancelled," and "available" defined?
- Are there rules for time boundaries, timezones, and daylight saving if applicable?
- Are roles, permissions, and owners described?
- Are retries, timeouts, concurrent requests, and dependent service failures handled?
- Are expected results observable via API, UI, or stored data?
- Do performance criteria specify load, percentile, duration, and environment?
- Do requirements conflict with or duplicate each other?
- Are requirement IDs, owners, and effective versions specified?

Checklists should support thinking, not replace domain understanding. If a question does not apply, record the reason rather than mechanically marking it as passed.

## 6. Tool-Based Static Analysis

### 6.1. What Can Static Analysis Tools Detect?

Depending on language and configuration, tools can check:

- **Syntax and types:** syntax errors, incompatible data types.
- **Nullability:** variables or references that could be null.
- **Control flow:** unreachable branches, redundant conditions.
- **Data flow:** untrusted data reaching sensitive sinks.
- **Security patterns:** certain injection patterns, hard-coded secrets, weak configurations.
- **Code quality:** complexity, duplicate code, convention violations.
- **Dependencies/configurations:** library versions with advisories or risky configurations.

For instance, a tool might warn that request data is concatenated directly into an SQL query, or that an error-handling branch is never invoked.

### 6.2. Static Analysis Does Not Prove a Program Correct

Tool results must be evaluated:

- **False positive:** a warning where no defect exists in the actual context.
- **False negative:** a defect exists, but the tool does not detect it.
- **Context-dependent finding:** the tool sees a risky pattern, but impact depends on data and execution paths.
- **Rule/configuration gap:** the tool does not have necessary rules enabled or does not understand custom frameworks.
- **Unjustified suppression:** warnings disabled without a reason or owner.

A finding should include location, rule, severity, data-flow path if applicable, re-verification method, and disposition decision. Do not treat warning counts as exact defect counts.

### 6.3. Code Example and Static Review

Suppose an API accepts start and end times:

~~~python
def is_valid_booking(start_at, end_at):
    if end_at >= start_at:
        return True
    return False
~~~

A static review can ask:

- Is start_at equal to end_at allowed?
- Do the datetime objects share the same timezone/offset?
- Where are minimum and maximum durations enforced?
- Can inputs be null or unparseable?
- Are operating hours checked?
- Are overlapping time ranges with existing bookings handled?

The code snippet above is not necessarily wrong under every specification, but it **does not express enough rules** if the requirements include other conditions. Reviewers must check against the basis rather than guessing.

### 6.4. Static Analysis Example Detecting Security Issues

~~~python
def find_booking(cursor, booking_id):
    query = "SELECT * FROM bookings WHERE id = '" + booking_id + "'"
    cursor.execute(query)
    return cursor.fetchone()
~~~

Direct string concatenation of input data into SQL is an injection risk indicator. Reviews or static analysis can warn about this without executing a malicious request.

A safer implementation uses parameterized queries:

~~~python
def find_booking(cursor, booking_id):
    cursor.execute(
        "SELECT * FROM bookings WHERE id = ?",
        (booking_id,),
    )
    return cursor.fetchone()
~~~

Placeholder syntax depends on the database driver. This is an illustrative example; projects must follow the official API of the library in use and still perform dynamic testing on authorization, data, and actual behavior.

## 7. Dynamic Testing: Executing to Verify Behavior

### 7.1. Components of a Dynamic Test

A dynamic test case needs to specify:

- **Test object:** the application, component, API, or flow being run.
- **Test basis/oracle:** requirements and rules used to determine expected results.
- **Preconditions:** initial state, permissions, and data.
- **Test data:** input values, related data, and variants.
- **Environment:** build, configuration, browser, DB, and dependent services.
- **Steps/workload:** actions or execution load.
- **Expected result:** acceptable results and side effects.
- **Actual/evidence:** responses, UI, logs, final data, metrics.

Without an oracle or preconditions, a test can run without producing reliable conclusions.

### 7.2. Dynamic Test Case Example: Overlapping Room Booking

**TC-BOOK-OVERLAP-01 — Do not confirm overlapping schedules for the same room**

- **Test basis:** assumed requirement: no two Confirmed bookings overlap for the same room.
- **Precondition:** ROOM-A has a Confirmed booking from 09:00 to 10:00; account B has booking permission.
- **Input:** request to book ROOM-A from 09:30 to 10:30 on the same day, finalized timezone.
- **Steps:** log in as B → send booking request → record response → query final state.
- **Expected:** request is rejected per contract; no new overlapping Confirmed booking exists.
- **Actual:** recorded after execution.
- **Evidence:** request ID, response, timestamp, booking records, and build.
- **Cleanup:** test data is deleted/marked according to permitted procedures.

This test requires executing the system to verify behavior. Reviewing requirements or code cannot fully replace verifying results in a running environment.

### 7.3. Dynamic Testing Is Not Just End-to-End

Dynamic testing can occur at multiple levels:

| Level | Object Executed | Example |
| --- | --- | --- |
| **Unit/component** | Function or small component | Testing the function that determines whether two time ranges overlap |
| **Integration** | Two or more combined components | Booking service writing to DB and emitting an event |
| **System** | Complete system | User searching, booking, and viewing a booking |
| **Acceptance** | Product in business/user scenarios | Employee completing the room booking workflow |
| **Performance** | System under workload | Measuring p95 of room search API at reference load |
| **Security dynamic tests** | Running application within authorized scope | Testing API access permissions by role |
| **Recovery/resilience** | System when a component fails | Stopping an instance in the test environment and measuring recovery |

These levels describe integration scope or testing objectives; all can be dynamic testing because the object is executed.

## 8. How Do Static and Dynamic Complement Each Other?

### 8.1. Same Risk, Two Types of Evidence

Risk: two users book the same room at the same time.

**Static testing can:**

- Review requirements to define "overlapping" and time-range rules.
- Review transaction design, locking, or unique/exclusion constraints.
- Review code to spot gaps between availability check and booking write steps.
- Analyze retry handling paths and error states.

**Dynamic testing can:**

- Send two nearly concurrent requests.
- Test retries after timeout.
- Inspect the response of each request.
- Read the final booking state and confirm there are no two Confirmed bookings.
- Repeat across representative configurations and loads.

Static testing helps find **latent weaknesses in artifacts**; dynamic testing shows **actual behavior under created conditions**.

### 8.2. Selection Matrix

| Question/Risk | Static Testing | Dynamic Testing |
| --- | --- | --- |
| Are requirements ambiguous? | Review wording, boundaries, and exceptions | Run tests to uncover unspecified behavior, once an oracle exists |
| Could logic be wrong? | Review code, control/data flow, static analysis | Unit tests with boundary data |
| Does the API follow the contract? | Review schema and contract | Send valid/invalid requests, verify responses |
| Are permissions correct? | Review role model, routes, and policies | Call API using different roles, verify side effects |
| Are there concurrency bugs? | Review transaction and concurrency design | Send concurrent requests and verify final data |
| Does performance meet targets? | Review architecture and potential bottlenecks | Load/soak/stress tests and measure metrics |
| Is the UI easy to understand? | Review copy, flows, and prototypes | Observe users performing tasks |

### 8.3. Lifecycle Coordination Diagram

~~~mermaid
flowchart TD
    A["Needs / requirements"] --> B["Review requirements and acceptance criteria"]
    B --> C["Design / models / API contract"]
    C --> D["Review design and static analysis"]
    D --> E["Write code and configuration"]
    E --> F["Code review and static analysis"]
    F --> G["Unit / integration / system tests"]
    G --> H["Acceptance, performance, security testing by risk"]
    H --> I["Synthesize evidence and residual risks"]
    I --> J["Decisions / feedback / improvements"]
~~~

Static and dynamic do not necessarily occur as two isolated phases. Requirements review can resume when dynamic tests uncover unspecified behavior; static analysis can run in CI on every code change; dynamic tests can also run in parallel across the pipeline.

## 9. Which Findings Should Be Logged and How Should They Be Handled?

### 9.1. Findings from Static Testing

A finding from a review or static analysis can be:

- **Confirmed defect:** e.g., a requirement contradicting an approved policy.
- **Potential defect:** code has a dangerous pattern, requiring context inspection.
- **Question/clarification:** insufficient basis to conclude, requiring owner clarification.
- **Improvement suggestion:** proposal to improve quality, not necessarily a bug.
- **False positive:** warning that does not apply in the verified context.

Findings should be logged with artifact, location/ID, basis, description, impact, evidence, and assignee. Do not turn every tool warning into a high-severity bug.

### 9.2. Findings from Dynamic Testing

A dynamic failure should record:

- Build and environment.
- Test ID, test basis, and oracle version.
- Preconditions, data, and steps.
- Expected/actual results.
- Request ID, timestamp, logs, screenshots, or final state.
- Reproducibility frequency and control conditions.
- Proposed severity/priority and impact.

If actual differs from expected because the test used wrong data or environment, fix the test conditions first and log an appropriate issue; do not immediately blame the product.

### 9.3. An Issue Can Start Static and Be Confirmed Dynamically

For example, a reviewer spots code comparing time ranges with a condition that mishandles boundary-touching cases. The team can:

1. Log a review finding and link the requirement/model.
2. Create test cases for two consecutive schedules and two overlapping schedules.
3. Run the tests against the current implementation.
4. If actual diverges from expected, open a defect with runtime evidence.
5. After fixing, run retests and regression tests.
6. Update the review finding and test results.

Not every static finding requires a dynamic failure before being addressed. If a requirement or code clearly violates a mandatory rule, the team can fix it before a runtime failure occurs.

## 10. Choosing Timing and Depth of Testing by Risk

### 10.1. The Earlier the Check, the Lower the Fix Cost Usually Is

A flaw in requirements can propagate through design, code, test cases, documentation, and training. If detected during requirements review, the team usually only needs to clarify and update artifacts. If detected after release, it may require fixing code, data, user support, and handling operational impact.

This does not mean every static bug is always cheaper than a dynamic bug; cost also depends on scope and timing. Nevertheless, **finding gaps early helps avoid building on wrong assumptions**.

### 10.2. Prioritize Static or Dynamic?

| Risk/Condition | Activity to Prioritize |
| --- | --- |
| Ambiguous, contradictory requirements | Requirements review, workshops with owner |
| Complex algorithms or sensitive code | Design/code review and static analysis, then unit tests |
| Multi-service integration | Contract/architecture review and integration tests |
| Race conditions or timeouts | Concurrency design review and coordinated dynamic tests |
| Security and authorization | Threat model/policy review, static analysis, and dynamic authorization tests |
| Performance under load | Architecture review, capacity assumptions, and load tests |
| Usability | Prototype/content review and usability tests with representative users |
| Deployment environment | IaC/configuration review and dynamic deployment/health checks |

Do not choose a method just because a tool is already available. Ask **what type of evidence answers the claim and mitigates the specific risk**.

### 10.3. Risk-Based Combination

For high risks, use multiple independent layers of evidence where appropriate:

- Review requirements and design to uncover missing assumptions.
- Static analysis to find potentially error-prone patterns.
- Unit tests to verify small logic and boundaries.
- Integration/system tests to verify behavior in an environment.
- Monitoring or recovery drills to observe the system in operation.

More layers alone do not guarantee perfection. Layers might share the same flawed oracle or overlook the same condition. **Independence and quality of evidence** must be evaluated.

## 11. Organizing Work and Recording Results

### 11.1. Test Plans Should Record Both Static and Dynamic Activities

| Field | Example |
| --- | --- |
| Requirement / Risk ID | BR-03: no overlapping bookings |
| Static activity | Review overlap definition and transaction design |
| Static owner | Developer, architect, QA reviewer |
| Static exit/evidence | Findings logged, questions resolved, design updated |
| Dynamic activity | Unit overlap, integration concurrency, system booking flow |
| Dynamic owner | QA/test engineer and supporting developer |
| Environment/data | Staging test, two accounts, room with one slot |
| Expected evidence | Review record, test report, requests/responses, DB state |
| Residual risk | Production load or failover not yet tested if out of scope |

### 11.2. Review Finding Record

~~~text
Finding ID:
Artifact / version / location:
Review type:
Reviewer / date:
Basis / requirement:
Description:
Evidence or example:
Potential impact:
Classification (defect / question / improvement / false positive):
Owner:
Action / due date:
Resolution / follow-up:
~~~

### 11.3. Dynamic Test Record

~~~text
Test ID:
Requirement / risk / oracle:
Test object:
Build / environment / configuration:
Preconditions:
Test data:
Steps / workload:
Expected result:
Actual result:
Status (Pass / Fail / Blocked / Not Run):
Evidence (logs, request ID, screenshot, metrics):
Limitations:
Defect / follow-up:
~~~

### 11.4. Metrics to Track

For static activities, track:

- Number of findings by type and impact level.
- Percentage of findings resolved or still open.
- Time from review to resolution.
- Rate of reopened findings or confirmed false positives.
- Types of artifacts and requirements reviewed.

For dynamic activities, track:

- Test Pass/Fail/Blocked/Not Run per build.
- Coverage by requirement, risk, state, and environment.
- Defect leakage, retests, and regressions.
- Flaky test rate and execution duration.
- Performance, security, and reliability metrics.

Do not use a low finding count to conclude a review was good; the team may not have reviewed thoroughly or reviewers may lack expertise. Nor should a high failure count be used to judge testers poorly; the test suite may be catching critical issues before release.

## 12. Limitations to Understand Clearly

### 12.1. Static Testing Does Not Directly Observe Runtime

Reviews and static analysis can find many issues before execution, yet typically cannot prove:

- Real behavior when many requests arrive concurrently.
- Timing, latency, throughput, and resource usage.
- Actual interactions across services, DB, and network.
- UI behavior on real devices and browsers.
- How the system recovers from runtime incidents.

A transaction design that looks sound on paper can still fail during implementation or configuration.

### 12.2. Dynamic Testing Does Not Replace Reviews

Dynamic tests only check executed conditions. They can miss:

- Missing or contradictory requirements not yet turned into tests.
- Rare untriggered branches.
- Dangerous code that has not produced a failure in the test dataset.
- Documentation or contract errors causing teams to misunderstand each other.
- Maintainability issues that make future changes difficult.

Many passing tests do not prove there are no defects. Static reviews help find gaps not yet covered by dynamic test suites.

### 12.3. Not All Findings Have the Same Certainty

- A review finding may be an indicator needing further verification.
- Static analysis can produce false positives or miss issues.
- A dynamic failure requires checking the oracle and run conditions.
- A passing test only supports conclusions within the test's scope.
- A defect can exist without yet causing a failure.

Reports must accurately reflect status: **confirmed**, **suspected**, **needs clarification**, or **not yet tested**.

## 13. Integrated Example: Combining Static and Dynamic for Double Booking Bugs

### 13.1. Assumed Test Basis

- **BR-01:** No two Confirmed bookings overlap for the same room.
- **BR-02:** Time ranges are represented as [start, end); two boundary-touching ranges do not overlap.
- **BR-03:** Only the owner or an authorized role may cancel a booking.
- **API-01:** Successful booking creation returns a bookingId and Confirmed status.
- **API-02:** If the slot is already occupied, a competing request is rejected per contract.

### 13.2. Static Activities

1. Review BR-01 to define "overlapping" and room scope.
2. Review BR-02 to confirm the half-open interval rule and timezone.
3. Review availability check and transaction commit design.
4. Review role model to ensure the cancel API checks owner/authorization.
5. Run static analysis on related code and configuration; classify findings.

**Outputs:** clarified requirements/models, logged code/design findings, open questions with owners.

### 13.3. Dynamic Activities

**TC-STATIC-DYNAMIC-01 — Two nearly concurrent requests to book the same room**

- **Precondition:** ROOM-A is available; two Employee accounts with booking permission.
- **Input:** same 09:00–10:00 range, two independent requests with different idempotency keys.
- **Steps:** record initial state → send two nearly concurrent requests → wait for processing to finish → inspect responses and final state.
- **Expected:** at most one Confirmed booking for ROOM-A/09:00–10:00; the other request is rejected per contract.
- **Evidence:** request IDs, timestamps, responses, booking records, and build.
- **Actual:** recorded after execution.

Dynamic results provide evidence of runtime behavior. If the test finds two Confirmed bookings, the team has a concrete failure to investigate; design and code reviews help isolate the root cause.

### 13.4. Result Analysis

| Result | Interpretation | Action |
| --- | --- | --- |
| Review detects missing concurrency handling in design; dynamic test not yet run | Design risk exists, no runtime failure observed yet | Clarify/fix design, then create and run tests |
| Review finds no issue; dynamic test detects two bookings | Actual failure exists despite review missing it | Report defect, investigate code/config/DB |
| Static analysis warns, but reviewer confirms inapplicable | False positive in understood context | Record suppression rationale per process |
| Dynamic test Passes on a single run | Run passed under specific conditions | Consider repetition count, load, and additional contention conditions |
| Requirements do not define boundary-touching schedules | Incomplete oracle | Request owner sign-off before concluding Pass/Fail |

## 14. Practice Exercise: Choosing Methods for a New Change

### 14.1. Scenario

The team adds a feature to **change the room of an already Confirmed booking**. Assumed rules:

- The booker or an authorized Admin can change the room.
- The new room must be available for the entire time range.
- If changing fails, the old booking retains its original room and status.
- After a successful change, listings and notifications reflect the new room.
- The system must not create two Confirmed bookings for the same room and overlapping range.

**Tasks:**

1. List at least four artifacts needing static review before implementation.
2. Write three review questions that can uncover ambiguities or gaps in the requirements.
3. Choose an appropriate review type for the API contract and explain why.
4. Propose three static analysis or code review checks.
5. Design two dynamic test cases: one successful room change and one failed change because the new room is occupied.
6. Specify one concurrency or retry case to test.
7. Identify what evidence should be collected from API, UI, and final data.
8. Explain why a passing review does not eliminate the need for dynamic tests, and passing dynamic tests do not prove the entire design is defect-free.
9. Write a short conclusion if the static review passes but the room change test fails.

### 14.2. Suggested Answers

| Item | Suggestion |
| --- | --- |
| Review artifacts | Acceptance criteria, API contract, state model, data model, authorization policy, transaction design |
| Review questions | What if the new room gets occupied between the check and commit? Is the old booking preserved? How is Admin delegate defined? |
| Contract review | Technical review or walkthrough involving the API owner and consumers |
| Static checks | Null/validation paths, access permissions, transaction boundaries, exception handling, and sensitive data |
| Dynamic success | Change from ROOM-A to available ROOM-B; response and final state reflect ROOM-B |
| Dynamic failure | ROOM-B is already occupied; response rejects and old booking remains Confirmed in ROOM-A |
| Concurrency/retry | Two requests simultaneously moving to ROOM-B or retrying the same key after a timeout |
| Evidence | Request/response, booking ID, before/after room ID, status, logs/traces, build, and timestamp |
| Conclusion | "Artifact reviews passed the checklist within scope; however, the dynamic room change test failed when the new room was occupied, so we cannot yet conclude the feature meets requirements. Need to resolve the failure, retest, and run regression." |

### 14.3. Self-Assessment Criteria

A good response will:

- Classify activities correctly based on whether the object is executed.
- Tie reviews to a basis and concrete questions.
- Give dynamic tests preconditions, data, expected, actual, and evidence.
- Choose methods based on risk rather than habit.
- Separate findings, failures, hypotheses, and limitations in conclusions.

## 15. Short Project Templates

### 15.1. Review Plan

~~~text
Review ID:
Artifact / version:
Review objective:
Basis / requirement:
Review type:
Participants and roles:
Checklist / focus areas:
Preparation deadline:
Review findings location:
Acceptance / exit criteria:
Owner for rework:
Follow-up date:
~~~

### 15.2. Static Analysis Finding

~~~text
Finding ID:
Tool / rule / version:
Artifact / file / location:
Description:
Evidence / data-flow path:
Potential impact:
False-positive assessment:
Decision (fix / accept / suppress / investigate):
Owner:
Resolution / follow-up:
~~~

### 15.3. Dynamic Test Record

~~~text
Test ID:
Requirement / risk:
Test object:
Build / environment:
Preconditions:
Test data:
Steps / workload:
Expected:
Actual:
Status:
Evidence:
Limitations:
Defect / follow-up:
~~~

## 16. Summary: Two Approaches, One Quality Goal

**Static testing** evaluates artifacts without executing the object; it helps detect ambiguous requirements, design flaws, and code or configuration issues early. **Dynamic testing** executes software or components with defined data and conditions to observe actual behavior.

The two approaches do not replace each other:

- A good review does not prove all runtime paths are correct.
- Static analysis does not detect all defects and can produce false positives.
- Dynamic tests only cover executed conditions and depend on the oracle.
- Combining reviews, static analysis, unit/integration/system tests, and risk-based evaluation yields more diverse evidence.

When choosing a testing activity, ask:

1. **Which object is being evaluated?**
2. **Does the object need to be executed to observe the claim?**
3. **Can issues be detected early through reviews or static analysis?**
4. **What data, environment, and oracle are needed for dynamic testing?**
5. **What evidence is still missing and which risks remain unverified?**

The goal is not to treat static and dynamic as opposing choices. The goal is to apply the right approach at the right time to find issues early, verify behavior, and communicate evidence limitations accurately.
