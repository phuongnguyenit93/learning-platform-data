# Distinguishing Test Conditions, Test Cases, and Test Procedures

A software requirement can be brief: "Disallow registration once the class is full." Yet to test it on a solid basis, the team must answer distinct questions: **Specifically which behavior or property must be verified?** **Which data, scenarios, and expected results suffice to draw a conclusion?** **During execution, how do we prepare the environment, which steps run first, and where do we collect evidence?** Those three questions correspond to three closely related yet non-synonymous concepts: **test condition**, **test case**, and **test procedure**.

In the **Test Subjects and Basis** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**, this lesson helps learners build a traceability chain from requirements and risks to verifiable tests that can be executed, repeated, and evaluated. This skill connects with other software testing fundamentals: distinguishing error–defect–failure, verification–validation, test levels and types, test data/environment selection, manual/automated testing, defect logging, and risk-based coverage evaluation.

## Learning Objectives

After this lesson, you can:

1. Define and **accurately distinguish the purpose** of test basis, test item, test condition, test case, test procedure, and test execution result.
2. Turn a requirement or risk into traceable **test conditions**, then select concrete **test cases** with preconditions, inputs, actions, and expected results.
3. Organize a **test procedure** covering execution sequence, setup, data management, synchronization, evidence capture, and teardown.
4. Distinguish **test condition** from a **test case precondition**, **test procedure** from **test script**, and **expected result** from **actual result**.
5. Design a traceability table across requirements → conditions → test cases → procedures → execution results and explain one-to-many and many-to-many relationships.
6. Apply the model to API, UI, manual, and automated testing while sizing depth by **risk likelihood and impact**.

## 1. Conceptual Framework: From Basis to Evidence

A trustworthy test begins with the **test basis**: information establishing how the system should behave and within what scope. The basis can be requirement specifications, user stories and acceptance criteria, approved business rules, API contracts, designs, applicable standards, or agreed usage goals.

From the basis, the team identifies the **test item**: the specific component or product to evaluate, such as the class-registration API, tuition-calculation module, or entire assignment-submission flow. Only then is it decomposed into test conditions and test cases.

| Concept | Core question | Required output | Short example |
| --- | --- | --- | --- |
| **Test basis** | Which standard defines what the system must satisfy? | Versioned rules/criteria from a trustworthy source | "Class holds at most 30 confirmed students" |
| **Test item** | Which part of the system is being evaluated? | Product/component scope and boundary | Class-registration API and registration records |
| **Test condition** | Which aspect/behavior/property **needs checking**? | Traceable verification objective | Confirmed count never exceeds 30 seats |
| **Test case** | Given concrete state and data, what action runs and what is expected? | Preconditions, inputs, actions, expected results, and postconditions to check | Already 30 confirmed; add one more → rejected |
| **Test procedure** | In **what sequence** do we prepare, run, and gather evidence? | Setup steps, case run order, observation methods, cleanup | Create class, seed 30 registrations, run TC-02, query state, delete fixtures |
| **Test execution result** | What actually happened on which build/environment? | Actual, evidence, PASS/FAIL/BLOCKED/INCONCLUSIVE | API rejects properly, count stays 30 → PASS |

Overview diagram:

~~~mermaid
flowchart TD
    A["Test basis / risk"] --> B["Test condition: what needs checking?"]
    B --> C["Test case: concrete data and expectations"]
    C --> D["Test procedure: setup, sequence, observation"]
    D --> E["Test run: actual and evidence"]
    E --> F["Conclusion, defects, residual risk"]
    A --> G["Test item: applicable scope"]
    G --> B
~~~

The diagram illustrates a way of thinking; **one condition does not have to generate exactly one case**, nor must one procedure run only one case. When requirements change, multiple related conditions, cases, and procedures may require updates.

### 1.1. Quick Mnemonic with Three Questions

**Test condition:** "What needs to be verified?"  
**Test case:** "With which concrete example and pass/fail criteria?"  
**Test procedure:** "How do we execute, repeat, and record those examples?"

Picture testing a bridge:

- **Condition:** load-bearing capacity within design limits.
- **Case:** specific load X under condition Y, deflection not exceeding threshold Z.
- **Procedure:** place sensors, calibrate, increase load in allowed sequence, record measurements, unload, and restore state.

The analogy only helps remember the structure: in software, running tests depends heavily on data, state, versions, and related services.

## 2. Test Condition: Identifying the Aspect to Evaluate

A **test condition** is an aspect of the test basis relevant to the test objective that needs to be checked. It may be a rule, property, flow, state, transaction, quality requirement, or hazard for which the team needs evidence.

For example, on a learning platform, high-level test conditions might be:

- **CT-REG-01:** Never create confirmed registrations exceeding class seat limit.
- **CT-REG-02:** Only eligible accounts may create registrations.
- **CT-REG-03:** Resending the same request per agreed idempotency mechanism creates no duplicate records.
- **CT-REG-04:** API rejects unauthorized access to registration data.
- **CT-REG-05:** Registration notification status matches persisted data.

A condition such as CT-REG-01 **is not yet a complete test case**: it does not state how many students are currently enrolled, which account acts, which input is sent, the exact response, observation point, or postcondition.

### 2.1. Abstraction Levels of Conditions

Conditions can be described from general to detailed depending on risk:

| Granularity | Example condition | Assessment |
| --- | --- | --- |
| Too broad | "Test course registration" | Does not identify which behavior must be proven |
| Meaningful | "Prevent confirmed registrations from exceeding class capacity" | Traceable to business rules |
| Risk-focused | "Preserve capacity invariant when two requests race for the last seat" | Targets concurrency bugs with clear impact |
| Bleeding into concrete case | "30 students enrolled, A clicks register, receives HTTP 409" | Already embeds test-case input data and oracle |

Conditions should be concrete enough for the team to **plan and decide what evidence is needed**. Do not force every project into the same granularity. Low-risk flows can group behaviors; money, permissions, data integrity, or concurrent states warrant splitting conditions to manage risk clearly.

### 2.2. Sources of Test Conditions

Test conditions do not come solely from features with UI buttons:

| Source | Elicitation question | Example test condition |
| --- | --- | --- |
| **Functional requirements** | Which rule must hold? | Registrations never exceed 30 students |
| **API contract** | Which input/output/state/error contract must hold? | When full, respond with specified status code |
| **Data model & design** | Which invariants and interactions could fail? | Two parallel requests never push data past capacity |
| **Non-functional requirements** | What speed, availability, security, accessibility must be met? | Response time below threshold under agreed load |
| **Fitness for use** | What task must users accomplish? | Students accurately tell confirmed vs. waitlisted status |
| **Product risks** | Which failure carries high impact and likelihood? | Prevent leaking another account's registration |
| **Defect/incident history** | Which scenario broke before? | Retries do not spawn duplicate registrations after timeout |

If the basis leaves disabled accounts or pending registrations unspecified, the test condition can record **"rule needs definition"** before generating cases with concrete expected results. Never invent an oracle and label differing behavior a defect.

### 2.3. Distinguishing Test Condition and Precondition

Both terms contain "condition" yet serve different roles:

| | **Test condition** | **Precondition** |
| --- | --- | --- |
| Role | **Aspect requiring verification** | **State that must hold before a case executes** |
| Example | "Do not exceed class capacity" | "Class L has exactly 30 confirmed registrations" |
| Typical location | Condition lists, test plans, traceability matrices | Setup or precondition section of each test case |
| Purpose | Decides **what to test and how much to cover** | Ensures **execution outcomes can be interpreted cleanly** |

"User is logged in" can appear in either role depending on intent: if testing login itself, it is an aspect to verify; if testing class capacity, being logged in is merely a **precondition**. Read the **objective** rather than labeling by wording alone.

## 3. Test Case: Turning Conditions into Concrete Verdicts

A **test case** describes a set of preconditions, inputs, actions (where applicable), expected results, and postconditions derived from one or more test conditions. It specifies **a verification concrete enough** for a person or program to compare expected against actual results.

A good test case answers:

1. **Objective:** which rule or risk is verified? Which condition/requirement IDs relate?
2. **Preconditions:** what state must exist prior to running? Which environment/build/permissions/fixtures apply?
3. **Input data:** which exact values, data partitions, and boundaries are chosen?
4. **Actions/stimuli:** what must the user/API/event do?
5. **Expected/oracle:** what must the system return, change, and **not** do?
6. **Expected postconditions:** what final state must be verified?
7. **Observation points:** where is actual observed — response, UI, stored data, logs, or authorized sources?

Never write simply "verify registration succeeds." That fails to state when success occurs, whether success is an HTTP response or a saved record, or what happens on repeat submission.

### 3.1. Components of a Test Case Specification

| Field | Useful content | Example |
| --- | --- | --- |
| **ID, title** | Stable identifier and objective | TC-REG-02 – reject when class is full |
| **Traceability** | Condition and requirement IDs | CT-REG-01 / REQ-CAP-01 |
| **Level/type** | Unit, API, integration, E2E, security, performance... | Functional API/integration |
| **Priority/risk** | Why early or deep checking is needed | Prevents overbooking |
| **Preconditions** | State, permissions, fixtures, version, dependencies | Class has 0 spots left; account A authorized |
| **Data** | Explicit input values, test identities | courseId=L30, user=A |
| **Action** | Stimulus applied to system | A requests registration for L30 |
| **Expected** | Specified response and post-state | Rejected; no new record; total stays 30 |
| **Observation points** | Where objective evidence is retrieved | Response and CONFIRMED record count |
| **Postconditions/cleanup** | State after test ensuring independence | Class unchanged; remove test data if created |

Not all tools store test cases in the same template. Some teams write **high-level test cases** and parameterize data at runtime; others encode detailed cases directly in test code. Regardless of format, **the oracle and conditions needed to interpret outcomes** must be explicit.

### 3.2. Where Do Expected and Actual Live?

**Expected** is established before running, grounded in the test basis. **Actual** appears only during **a specific execution** on a concrete build, dataset, and environment. Even when stored together in a test management tool, keep the test case design distinct from the execution record (test run).

Example:

> TC-REG-02 expected: API rejects A's request and the class still has 30 CONFIRMED registrations. Run on date X on build B: API returns 201 and saves a 31st record. Verdict **FAIL**, after confirming fixtures and basis are accurate.

That the API returned 201 during a run is an **actual observation**, never a reason to alter expected to 201 just to turn a case "green."

## 4. Test Procedure: Organizing Execution and Evidence Collection

A **test procedure** describes the **sequence** for executing one or more test cases, plus activities required to establish initial state, manage data, perform actions, observe outcomes, and clean up afterward. Depending on tool/team, this artifact may be called a *test procedure specification*, *test execution procedure*, or *runbook*.

A test case focuses on **a single judgment**; a procedure focuses on **executing judgments repeatably and safely**. A procedure can invoke multiple cases sequentially, or just one complex case; multiple procedures can also reuse the same case across different environments.

### 4.1. Typical Elements of a Procedure

| Element | What to specify | Risk if missing |
| --- | --- | --- |
| **Scope and case list** | Which test cases, which version, does order matter? | Skipping or mis-ordering scenarios |
| **Environment/build** | Base URL, app version, feature flags, real/simulated dependencies | Non-representative or irreproducible results |
| **Data & permission setup** | Create test accounts, classes, enrollment counts, pre-test state | False FAILs from stale data or wrong accounts |
| **Run/control steps** | Who sends which request, when, and in what order? | Two runners get different outcomes |
| **Sync / wait points** | Which response/state to wait for; how long to wait? | Reading state too early and misjudging |
| **Evidence collection** | Responses, IDs, timestamps, states, sanitized logs | Unable to determine actuals and root cause |
| **Blocked handling** | If setup or dependencies fail, what status to log and whether to continue? | Marking PASS when untested |
| **Teardown/restore** | Delete fixtures, release resources, avoid polluting other tests | Subsequent tests flaky; leftover junk data |

A procedure needs enough detail for a person or program to execute accurately. You do not have to copy every case's expected results into every procedure step: **reference the test case ID** and describe how outcomes are measured. Keeping them separate eases maintenance when one rule changes.

### 4.2. Test Procedure Differs from Test Script and Test Suite

| Concept | Role | Example |
| --- | --- | --- |
| **Test case** | Specific verification with oracle | Full class of 30 creates no extra registration |
| **Test procedure** | How setup, execution of one/many cases, checks, and teardown are orchestrated | Seed class with 30, run TC-REG-02, check DB, delete data |
| **Test script** | Executable instructions in code or detailed action sequence; usually implements part/all of a procedure | API script creating fixtures, sending requests, asserting, and cleaning up |
| **Test suite** | Collection of test cases or procedures sharing an execution goal | Course-registration regression suite |
| **Test run / execution record** | One actual execution of cases/procedures in a specific environment | Build B, staging, 9 PASS, 1 FAIL, with evidence |

In everyday conversation, teams might call an automation file a "test case" or a checklist a "procedure." Naming can flex, yet **keep separate the design of the verification, how it executes, and the observed outcome**.

### 4.3. Repeatability Does Not Mean Hard Coupling to Previous Tests

A procedure may run multiple cases back-to-back to save setup effort, yet avoid designs like "TC-02 only works because TC-01 secretly created a registration." If a dependency is unavoidable, **declare and control it explicitly**; better yet, provide fixtures allowing key cases to run independently when investigating issues.

Independent test cases are easier to rerun, split, parallelize in CI, and isolate failures. For scenarios genuinely requiring order (such as register → confirm → cancel journeys), the procedure must state the **expected state transitions**, rather than relying on incidental suite ordering.

## 5. Running Example: Course Registration with a 30-Seat Cap

Suppose a team builds an **illustrative course registration system**. To practice distinguishing the three concepts, first lock a clear **test basis**:

**REQ-CAP-01:** Each class has a maximum capacity of **30 CONFIRMED registrations**. A class with 0 to 29 CONFIRMED registrations can accept an eligible student not yet enrolled. At 30, new requests must be rejected. Waitlists are outside this example's scope.

**REQ-AUTH-02:** Only **ACTIVE** student accounts authorized to enroll may create registrations. INACTIVE accounts must be rejected.

**REQ-API-03:** API **POST /courses/{courseId}/registrations** returns **201** with **registrationId** upon creating and persisting a CONFIRMED registration; returns **409** when full and **403** when unauthorized. These codes are **illustrative contract assumptions for the example**, not mandatory codes for all systems.

**REQ-IDEM-04:** For the same user, class, request payload, and valid **Idempotency-Key**, repeating the request after the first has saved returns the same registrationId without creating another record. Assume the contract uses **200** for already-processed duplicate requests.

**REQ-CONC-05:** Two valid requests competing for **the last remaining seat** must never both create CONFIRMED registrations. Capacity checking and persistence must preserve the capacity invariant.

**Invariant to verify against:**

~~~text
0 <= count(registrations where course_id = L30 and status = CONFIRMED) <= 30
~~~

The example assumes **PENDING** registrations do not exist in the flow under test. If a real product uses PENDING holds, clarify whether they consume capacity before designing cases.

### 5.1. Identifying Test Item and Test Conditions from the Basis

**Test item:** Class-registration API and data store maintaining CONFIRMED state for class L30. Scope covers registration decisions, responses, and record consistency; excludes payment, email, or approval workflows.

| Test condition ID | What needs verification | Basis | Key risk |
| --- | --- | --- | --- |
| **CT-REG-01** | Respect capacity across open and full states | REQ-CAP-01, REQ-API-03 | Overbooking or rejecting eligible students |
| **CT-REG-02** | ACTIVE/INACTIVE authorization enforced server-side | REQ-AUTH-02, REQ-API-03 | Unauthorized access |
| **CT-REG-03** | Repeating valid requests creates no duplicates | REQ-IDEM-04 | Duplicate registrations, messy reconciliation |
| **CT-REG-04** | Concurrent registrations preserve capacity invariant | REQ-CONC-05, REQ-CAP-01 | Exceeding 30 seats under race condition |
| **CT-REG-05** | Never report creation success unless persisted | REQ-API-03 | False success responses, lost registrations |

CT-REG-01 spans multiple data states; CT-REG-04 targets concurrency risk and needs dedicated testing because sequential runs may never trigger the failure.

### 5.2. Creating Test Cases for CT-REG-01

| Test case ID | Data precondition | Action | Expected and observation points |
| --- | --- | --- | --- |
| **TC-REG-01** – one seat left | Class L30 has **29** CONFIRMED registrations; A is ACTIVE, eligible, not enrolled | A sends POST to register for L30 | 201 + registrationId; exactly **30** CONFIRMED; A's record exists |
| **TC-REG-02** – class full | Class L30 has **30** CONFIRMED registrations; B is ACTIVE, eligible, not enrolled | B sends POST to register for L30 | 409; no record for B; total remains **30** |
| **TC-REG-03** – empty class | Class L30 has **0** CONFIRMED registrations; C is ACTIVE, eligible, not enrolled | C sends POST to register for L30 | 201 + registrationId; total becomes **1**; C's record exists |

These cases differ in **preconditions and expected results** even though the API call looks nearly identical. Running only TC-REG-01 **leaves unverified** whether the system rejects properly when full; one condition may need several cases.

### 5.3. Creating Cases for Authorization, Retries, and Concurrency

| Test case ID | Related condition | Prepared state | Action and oracle |
| --- | --- | --- | --- |
| **TC-REG-04** – unauthorized account | CT-REG-02 | Class has seats; D is INACTIVE | D sends registration → **403**, no record for D, total unchanged |
| **TC-REG-05** – retry same key | CT-REG-03 | Class has ≥1 seat; E is ACTIVE, not enrolled | First call gets 201 + ID; repeat with same key/payload gets 200 and **same ID**; total rises by one |
| **TC-REG-06** – two racing for last seat | CT-REG-04, CT-REG-01 | Class has 29 CONFIRMED; F and G both ACTIVE, not enrolled | Send two concurrent requests; **only one 201**, other gets 409 per example contract; final total **30**, invariant intact |
| **TC-REG-07** – storage failure | CT-REG-05 | Class has seats; H is ACTIVE; storage failure simulated via test env | Induce persistence error; must not return 201 + ID for unpersisted record; no phantom CONFIRMED record |

In TC-REG-07, the rule **do not report success unless persisted** is clear, yet **the exact error code for storage failures is unagreed**. We can assert that safety invariant while leaving the exact response code open for contract clarification if exact-code testing is desired. This illustrates **not fabricating missing oracles**.

### 5.4. Full Specification of One Case to Show Boundary with Procedure

**TC-REG-02 – reject registration when class is full**

| Attribute | Value |
| --- | --- |
| **ID / title** | TC-REG-02 – reject registration when CONFIRMED count equals capacity |
| **Basis and condition** | REQ-CAP-01, REQ-API-03 / CT-REG-01 |
| **Test item** | Registration POST API and CONFIRMED data store |
| **Level** | Functional API/integration |
| **Priority** | High if overbooking forces cancellations and complaints |
| **Precondition** | Class L30 has exactly 30 CONFIRMED, B is ACTIVE and eligible, B not yet enrolled; API and DB ready |
| **Input** | courseId=L30, B's token, registration payload |
| **Action** | Send class registration request |
| **Expected response** | Status **409** per example contract, no new registration ID |
| **Expected post-state** | No CONFIRMED record created for B; total CONFIRMED remains **30** |
| **Measurement points** | HTTP response; query data from authoritative store after request completes |
| **Verdict criteria** | PASS if response and post-state both match; FAIL if accepted over cap or credible mismatch occurs |

This table specifies **one reusable test case**. It does not state which tool seeds data, how many steps setup takes, where logs are pulled, how setup failures are handled, or how cleanup runs. Those details belong in the **test procedure**.

## 6. Writing a Test Procedure for the Registration Suite

**Procedure ID:** TP-REG-CAPACITY-01  
**Objective:** execute part of the API regression suite proving the capacity condition across open and full states.  
**Cases:** TC-REG-01, TC-REG-02, TC-REG-03.  
**Environment:** staging or integration environment permitted to use synthetic data, API and DB on the same build; data setup method agreed by team.

### 6.1. Illustrative Procedure Steps

| Step | Activity | Expected output / evidence to keep |
| ---: | --- | --- |
| **P1** | Record build, relevant config, API contract version under test | Build ID, environment, timestamp |
| **P2** | Create isolated test class with capacity 30; create separate ACTIVE accounts for A/B/C | Test class and account IDs, no secrets stored |
| **P3** | Seed class with exactly 29 CONFIRMED and ensure A is not enrolled | Pre-test count check and A's eligibility |
| **P4** | Execute **TC-REG-01**; wait for completion, read response and final state | Actual: response, registrationId, CONFIRMED count |
| **P5** | Reset/set class to exactly 30 CONFIRMED; verify B is not enrolled | Precondition evidence for TC-REG-02 |
| **P6** | Execute **TC-REG-02**; check both response and post-request data | Actual: 409, no record for B, count 30 |
| **P7** | Create another test class / reset state to 0; verify C is not enrolled | Precondition evidence for TC-REG-03 |
| **P8** | Execute **TC-REG-03** and verify persisted data | Actual: 201, ID, count 1 |
| **P9** | Log each case's verdict individually, link evidence and issues on FAIL | PASS/FAIL/BLOCKED/INCONCLUSIVE and reason |
| **P10** | Delete/restore test data, release permissions/resources, verify cleanup | No fixtures leak into subsequent runs |

**Core principle:** before running TC-REG-02, verify the class truly holds 30 registrations. Never assume state from TC-REG-01 "is probably full"; setup step P5 must **re-verify the precondition**. Create independent fixtures whenever running in parallel or rerunning a single case.

### 6.2. What Extra Mechanisms Does a Concurrency Procedure Need?

TC-REG-06 requires two actors **genuinely racing for the last seat**. A procedure that simply "clicks register for A then clicks register for B" will not trigger a real race condition:

1. Initialize class with **29 CONFIRMED**; create independent, valid accounts F and G.
2. Prepare two registration requests with distinct request keys; use only authorized test tooling.
3. Synchronize a start barrier or fire both requests with sufficient overlap; record request IDs and timestamps.
4. Wait for both to finish or hit a justified timeout; collect each response.
5. Verify **final state** from the authoritative store: at most 30 CONFIRMED, only one valid new registration.
6. If over 30 occurs, record the failure with IDs/state for reproduction and investigation. If not reproduced across trials, report only "no failure observed within tested runs"—**never claim absolute proof that no race condition exists**.
7. Tear down test data and accounts without altering real classes.

Review **concurrency invariants and locking designs** alongside dynamic testing; no fixed run count can exhaust every possible interleaving.

### 6.3. When Must a Procedure Stop?

A procedure should define setup-failure handling:

- If a fixture of exactly 30 CONFIRMED cannot be created, **TC-REG-02 has not executed validly**; typically log BLOCKED, fix the fixture or environment, and rerun.
- If the API responds yet final state cannot be read from the authoritative store, **evidence is insufficient** to mark the whole case PASS; log INCONCLUSIVE or equivalent team status.
- If expected and actual differ under valid conditions, log FAIL—**never alter expected to match**. Reinitialize clean state and repeat if confirmation is needed.
- If a severe failure leaves subsequent cases unsafe to execute, halt the affected portion, record unexecuted cases, notify owners, and follow project policy.

A suite that "ran through all steps" does not mean all cases PASSED. Execution status and quality verdicts must be tracked separately.

## 7. From Manual Procedure to Automation

One test case can run **manually** or **automatically** while keeping the same objective and oracle. Differences lie mainly in control, data setup, measurement, and reporting.

### 7.1. Illustrative Manual Procedure

The tester signs into an API tool, seeds fixtures via an authorized test admin UI or endpoint, sends requests, inspects body/status, and queries registration records. They record build, preconditions, record IDs, and evidence. This suits new flows, evolving specs, or interactive exploration.

### 7.2. Illustrative Automated Pseudocode for TC-REG-02

~~~text
test("TC-REG-02: class at 30 rejects additional registration"):
    env = createIsolatedTestEnvironment()
    course = env.createCourse(capacity=30)
    env.createConfirmedRegistrations(course, count=30)
    user = env.createActiveEligibleStudent()

    assert env.countConfirmed(course) == 30
    assert env.registrationExists(course, user) == false

    response = env.api.register(course, user)
    env.waitUntilRegistrationDecisionIsFinal(response)

    assert response.status == 409
    assert env.countConfirmed(course) == 30
    assert env.registrationExists(course, user) == false

    env.cleanup()
~~~

This is **conceptual pseudocode**, not runnable code for a specific repository. In real test code, cleanup should execute even when assertions fail (e.g., via framework teardown/`finally` blocks) to avoid dirty fixtures. Likewise, waiting must poll **reliable business states and observation points**, not just sleep for fixed seconds.

### 7.3. What Remains Constant Under Automation?

| Element | Manual | Automated |
| --- | --- | --- |
| Test condition | CT-REG-01 | **Same objective** |
| Test case | TC-REG-02 with clear preconditions and expected | **Same oracle**, expressed as assertions |
| Test procedure | Human performs setup/send/measure/cleanup | Framework performs setup/send/measure/cleanup |
| Evidence | Screenshots or responses/records/logs | Artifacts, logs, responses, traces, CI outputs |
| Risks | Inconsistent human steps, tedious repetition | Flakiness, script bugs, unrepresentative mocks |

Well-designed automation makes repeated runs faster and more consistent; **it does not turn a flawed oracle into a valid test**, nor add coverage beyond the conditions encoded.

## 8. Relationships Among Conditions, Cases, and Procedures Are Not Necessarily One-to-One

Visualize the relationships:

~~~mermaid
flowchart LR
    R1["REQ-CAP-01"] --> C1["CT-REG-01: capacity"]
    R2["REQ-CONC-05"] --> C2["CT-REG-04: concurrency"]
    C1 --> T1["TC-REG-01: 29 seats"]
    C1 --> T2["TC-REG-02: 30 seats"]
    C1 --> T3["TC-REG-06: race for last seat"]
    C2 --> T3
    T1 --> P1["TP-REG-CAPACITY-01"]
    T2 --> P1
    T3 --> P2["TP-REG-CONCURRENT-01"]
~~~

One **test condition** can spawn multiple cases (CT-REG-01 → TC-01/02/06). One **test case** can check multiple related conditions (TC-REG-06 → CT-REG-01 and CT-REG-04). One **procedure** can orchestrate multiple cases (TP-REG-CAPACITY-01), and one case can run under different procedures (e.g., via staging API or post-deploy regression).

### 8.1. Sample Traceability Table

| Basis | Test condition | Test case | Procedure | Evidence to collect |
| --- | --- | --- | --- | --- |
| REQ-CAP-01 | CT-REG-01 | TC-REG-01, 02, 03 | TP-REG-CAPACITY-01 | HTTP and final CONFIRMED count |
| REQ-AUTH-02 | CT-REG-02 | TC-REG-04 | TP-REG-AUTH-01 | 403, no data created |
| REQ-IDEM-04 | CT-REG-03 | TC-REG-05 | TP-REG-RETRY-01 | Same ID, no duplicate record |
| REQ-CONC-05 | CT-REG-04 and CT-REG-01 | TC-REG-06 | TP-REG-CONCURRENT-01 | Both responses and final invariant |
| REQ-API-03 | CT-REG-05 | TC-REG-07 | TP-REG-FAILURE-01 | No false confirm when persistence fails |

This table aids **impact analysis when requirements change**—for instance, changing capacity from 30 to 40 prompts reviewing boundary cases, fixtures, and procedures referencing 30. Never merely swap a constant in test code without verifying conditions and oracles against the new requirement.

### 8.2. Bidirectional Traceability

- **Top-down from requirements:** do critical rules have test conditions, enough cases, and execution procedures?
- **Bottom-up from results:** which rule did a FAIL violate? Which business risk is exposed? Who decides next steps?

For example, if TC-REG-06 FAILs by creating 31 CONFIRMED: the result links to CT-REG-04, CT-REG-01, REQ-CONC-05, REQ-CAP-01, and overbooking risk. Reporting only "concurrency test failed" obscures the business meaning.

## 9. Designing Test Conditions and Cases with Data Selection Techniques

Exhaustively testing every value and state combination is impossible. After identifying test conditions, pick representative cases using **risk, data partitions, boundaries, and key interactions**.

### 9.1. Equivalence Partitioning and Boundary Value Analysis

For CT-REG-01, input is not merely the number 30, but **the count of existing CONFIRMED registrations** before a new user registers:

| State partition | Sample value | Case intent |
| --- | ---: | --- |
| Empty class | 0 | Accept and increment cleanly 0 → 1 |
| Mid valid range | 15 | Accept when plenty of seats remain |
| Just below upper bound | 29 | Accept the exact final available seat |
| At upper bound | 30 | Reject all new registrations |
| Invalid state | 31 | Should never occur if invariant holds; verify protection/recovery per contract |

**Note:** never artificially create state 31 in production just to test it. If test environments can seed abnormal legacy data, clarify how the system must handle invalid legacy records; lacking an oracle, record a condition needing clarification rather than arbitrarily marking FAIL.

### 9.2. Decision Table for Authorization and Capacity

| Account | Prior CONFIRMED count | Expected per example rules | Representative case |
| --- | ---: | --- | --- |
| ACTIVE, eligible | 29 | Accept, total becomes 30 | TC-REG-01 |
| ACTIVE, eligible | 30 | Reject as full | TC-REG-02 |
| INACTIVE | 29 | Reject as unauthorized | TC-REG-04 |
| INACTIVE | 30 | Reject, though **error precedence** needs explicit contract when multiple rules fail | Add case once oracle is locked |

The last row shows two conditions failing together. Whether the system returns 403 before 409 or vice versa depends on an explicit **error-precedence rule**. Never assume one ordering applies to all APIs.

### 9.3. State Transition Testing

If a registration has states DRAFT, CONFIRMED, CANCELLED, establish valid transitions before writing cases. For example, does transitioning CONFIRMED → CANCELLED free a seat? Only after requirements answer that question should you design tests checking post-cancel seat counts.

Where rules are absent, **never fill gaps with hidden assumptions**. Log a condition needing clarification and prioritize by consequence, especially when wrong states affect seats, fees, or notifications.

## 10. Selecting Test Levels and Types from Conditions

One business condition can be verified via **different cases across levels**:

| Test condition | Suitable level/type | Representative case | Key measurement point |
| --- | --- | --- | --- |
| Never exceed 30 seats | Unit | Decision function with count=29 and 30 | True/false decision |
| Never exceed 30 seats | Integration/API | TC-REG-01 and 02 with real test DB | Response and final records |
| Never exceed 30 seats concurrently | Integration/concurrency | TC-REG-06 | Data invariant after two requests |
| Registration authorization | API/security | TC-REG-04 and unauthorized cases | Backend rejects and creates no record |
| Consistent response data | System/E2E | Student registers via UI then queries back | UI, API, and persisted states |
| Users understand confirmed status | Validation/usability | New users complete task and explain status | Task outcome and status comprehension |
| Response time under load | Performance | N concurrent registrations per agreed load | Latency distribution, error rate, final state |

**Unit PASS** does not prove the database preserves capacity under concurrency; **single-user E2E PASS** does not prove all boundaries work; **API contract compliance** does not ensure users understand the status. Depth and observation points must follow the condition's risk.

### 10.1. Non-Functional Quality Conditions

For example, "registration must be fast" is not yet a clear oracle. Lock **metric, load, environment, thresholds, duration, and measurement**:

> CT-PERF-01: In the target-configured environment, under the defined load model, 95% of registration requests must respond within threshold T with error rate not exceeding E.

Test cases then choose a **specific load profile**, virtual user count, duration, data, and measurement criteria. Performance procedures specify warm-up, ramp-up, metric collection, stop conditions, and cleanup. Without approved T/E, only exploratory measurements can be collected—**never declare pass or fail**.

## 11. Risk-Based Testing: How Much Depth?

Not every condition warrants the same number of cases. Assess **failure likelihood** and **impact if it occurs**, alongside existing evidence about the system.

| Condition | Consequence if wrong | Suggested test depth | Rationale |
| --- | --- | --- | --- |
| Capacity never exceeded | Forced cancellations, seat disputes, lost trust | Boundaries + integration + concurrency | Direct business impact |
| Server-side access control on registration data | Data exposure, unauthorized access | Role-based negative tests + auth review | Significant security consequence |
| Retries create no duplicate records | Reconciliation errors, wrong notifications | Retries, timeouts, concurrent sends per contract | Network and state hazards |
| Users understand registration status | Drop-off or assuming enrolled without a seat | Task-based validation with target users | UX can fail even when API is right |
| Decorative icon renders cleanly | Mostly aesthetic unless misleading | UI check on target devices | Typically lower than money/data risks |

**Test case count is not the sole quality metric.** Ten UI-only checks may carry less value than two checks targeting data loss or authorization. Choose **test conditions first**, then evaluate data partitions and behaviors required for each condition.

### 11.1. Example of Meaningful Coverage Reporting

Weak: "Ran 36 cases; 35 PASS, 1 FAIL."

Better:

> "CT-REG-01 has evidence at counts 0, 29, 30 and integration; TC-REG-06 on last-seat racing is incomplete. CT-REG-02 checked INACTIVE accounts yet lacks multi-error cases. CT-REG-03 lacks lost-response simulation. Concurrent overbooking and post-retry duplicate risks remain open."

This shows decision-makers **which critical conditions lack evidence**, instead of a pass rate that creates false confidence.

## 12. Practical Workflow from Requirements to Procedures

### Step 1 – Lock Basis and Scope

Read relevant requirements, criteria, designs, and risks; record IDs/versions. Clarify applicable behaviors, actors, environments, and meaningful limits.

**Output:** Locked REQs and clear test item. If a requirement is vague (e.g., whether PENDING consumes capacity), raise a question rather than inventing expected results.

### Step 2 – List Test Conditions

From each rule, extract features, states, exceptions, boundary data, permissions, integrations, performance, and user goals. Phrase conditions as **aspects to verify**, avoiding stuffing concrete values prematurely if unnecessary.

**Output:** CT list with IDs, basis references, and risks.

### Step 3 – Assess Risk and Select Cases

Prioritize conditions with high impact, frequent states, recent code changes, historical defects, or complex oracles. Apply equivalence partitioning, boundary values, decision tables, state transitions, or concurrency scenarios.

**Output:** Representative TCs, without assuming 1 TC per CT.

### Step 4 – Write Cases with Independent Oracles

Specify preconditions, data, actions, and expected results from approved sources. Explicitly specify **post-state** and reliable measurement points for state-mutating operations. Never use the product's current output as expected if that very output is under test.

**Output:** TCs ready to yield valid PASS/FAIL verdicts on execution.

### Step 5 – Design Execution Procedures

Determine ordering, setup/teardown, data, permissions, environment, synchronization, wait limits, evidence, and blocked handling. When cases must run independently or concurrently, design isolated fixtures.

**Output:** TPs or implementing scripts linked to case and condition IDs.

### Step 6 – Execute, Record Actuals, Handle Discrepancies

Run on the proper build/environment; capture responses, data state, timestamps, and actuals. Apply PASS, FAIL, BLOCKED, INCONCLUSIVE per team definitions. On FAIL, double-check conditions and oracle, file a defect with repro steps, severity/priority, and evidence; never guess root causes before investigating.

**Output:** Test run results and linked issues where applicable.

### Step 7 – Review Traceability and Residual Risk

Update the CT–TC–TP table and flag conditions lacking evidence. After defect fixes, rerun original cases and relevant regression. When requirements change, re-analyze impact across cases, fixtures, scripts, and procedures.

**Output:** Coverage report stating scope, limits, and next decisions.

## 13. Common Conceptual Mistakes When Writing Test Artifacts

| Flawed statement/practice | Problem | Fix |
| --- | --- | --- |
| "Test condition: user logged in, class has 30 students" | This is a **precondition** of one case, not the behavior to verify | CT: never exceed capacity; precondition: class has 30 |
| "Test case: check Register button" | Lacks data, conditions, and oracle | Specify class, account, input, response, and post-state |
| "Procedure: expect 409" | Only part of an oracle; lacks sequence/setup/evidence collection | Document steps to seed 30, POST, verify response and DB |
| "Test finished running means PASS" | Execution and verdict are separate steps | Only PASS when expected and actual match |
| "201 response proves data persisted" | May respond early before transaction persists | Verify final state per contract |
| "One test case per requirement" | One rule spans boundaries, permissions, states, exceptions | Select multiple cases per condition based on risk |
| "One procedure cannot run multiple cases" | Procedures define execution sequence for one or many cases | Organize regression suites with clean setup/teardown |
| "The test script is the oracle" | Scripts can carry defects or mirror product code | Separate expected sources from implementation whenever possible |
| "Passing on staging proves production" | Configurations and conditions differ | Record environment/build; pair with appropriate smoke/monitoring |
| "Condition has a test case so risk is handled" | Case may be unrun, BLOCKED, or have a weak oracle | Check actual results, evidence, and residual risk |

### 13.1. Trouble Caused by Merging All Three Layers into One Step List

A checklist saying "Open page → click Register → verify success" mixes actions with implicit expected assumptions. When seat limits change, the team cannot tell **which condition** covers it, **which case** tests the boundary, or **which procedure** needs updating. Separating at least these three conceptual layers clarifies collaboration across product, QA, dev, and ops—even when stored in the same tool.

## 14. Self-Practice Exercise: From Upload Rules to Cases and Procedures

Suppose a school submission system has these illustrative requirements:

**REQ-UP-01:** ACTIVE students may submit PDF files **not exceeding 10 MiB**, i.e., **10,485,760 bytes**. Files exceeding the limit must be rejected and create no submission.

**REQ-UP-02:** When the file is saved successfully, the API returns **201** with submissionId; when exceeding size, the API returns **413** per exercise contract. Never confirm success if the server has not stored the file.

**REQ-UP-03:** Only students authorized for the assignment may submit; INACTIVE accounts are rejected with **403** and create no new submission.

These parameters are **assumed rules for practice**, not a universal contract for all upload APIs.

**Tasks:**

1. Identify **test basis** and **test item**.
2. Write at least **three test conditions** without mixing in specific preconditions.
3. Write **three test cases** for just under, exactly at, and just over the size limit; include precondition, input, action, and expected.
4. Write **one test procedure** covering setup, run order, persisted-state observation, and teardown.
5. Explain the verdict if the API returns 413 yet still saves a submission, and if staging cannot create an ACTIVE fixture.
6. Explain how to ensure the cases measure both size limits and inconsistent-persistence risk.

### 14.1. Guided Solution

**Basis and item:**

- **Test basis:** REQ-UP-01/02/03, rules and response codes stated in the scenario.
- **Test item:** Assignment PDF upload API and submission data created by the API. This example does not include web accessibility testing.

**Test conditions:**

| Condition ID | Aspect to check | Basis |
| --- | --- | --- |
| CT-UP-01 | Accept/reject at the 10 MiB size boundary | REQ-UP-01 |
| CT-UP-02 | Success response only when submission is persisted | REQ-UP-02 |
| CT-UP-03 | Unauthorized accounts cannot create submissions | REQ-UP-03 |
| CT-UP-04 | When oversized files are rejected, no data is created | REQ-UP-01/02 |

**Three boundary cases:**

| Case ID | Shared precondition | Input | Action | Expected |
| --- | --- | ---: | --- | --- |
| **TC-UP-01** | ACTIVE eligible student, no submission yet, test storage healthy | Valid PDF **10,485,759 bytes** | Upload file | 201 + submissionId; one submission with file stored |
| **TC-UP-02** | Same, isolated data | Valid PDF **10,485,760 bytes** | Upload file | 201 + submissionId; one submission stored |
| **TC-UP-03** | Same, no submission yet | Valid PDF **10,485,761 bytes** | Upload file | 413; no new submission created |

In practice, creating a **valid PDF** at an exact byte count must be verified with metadata/file-size tools. Never take an empty file and rename it to `.pdf`: that tests a different **file-type** condition and could trigger rejection unrelated to file size.

**Procedure TP-UP-BOUNDARY-01** can include:

1. Record build, environment, API contract; prepare ACTIVE account and active assignment using synthetic data.
2. Generate three test PDF files at exact byte sizes from table, verified via reliable size check.
3. For each case, use isolated fixtures or ensure prior submissions do not interfere; verify preconditions.
4. Upload file; capture request ID, response, submissionId if any, and query submission store after completion.
5. Compare expected of **each test case** with actual; record PASS/FAIL/BLOCKED/INCONCLUSIVE per defined rules.
6. Clean up test data/accounts, link sanitized logs, log results in test run.

**Verdict:** if TC-UP-03 returns 413 yet data is still persisted, the case **FAILs** by violating the postcondition "no submission created," despite the right HTTP code. If an ACTIVE account cannot be created, **the case is BLOCKED** because preconditions were unmet; never count it as PASS or infer a size bug.

**Additional coverage:** size limits and record consistency are related yet distinct. Add TC-UP-04 for storage failure on a valid file: API must not return 201 when the submission was not saved. Lock the exact storage error code if missing from the contract. Combining cases catches "right status code, wrong data state" bugs.

## 15. Checklist Before Approving a Test Suite

- [ ] Does the **test basis** have trustworthy sources, versions, and criteria? Are ambiguities logged as questions?
- [ ] Does the **test item** have a clear boundary: which function, API, integration, system, experience, or attribute?
- [ ] Are **test conditions** phrased as what to verify, distinct from a single case's setup data?
- [ ] Does every key condition have **representative cases** covering normal inputs, boundaries, negative cases, and risks?
- [ ] Do **test cases** specify ID, basis link, preconditions, inputs, actions, expected, postconditions, and observation points?
- [ ] Are **expected results** grounded in independent oracles and defined before execution?
- [ ] Do **test procedures** state setup, environment, build, run order, sync, evidence collection, and teardown?
- [ ] Can cases run independently when debugging; if ordered execution is required, are dependencies explicitly stated?
- [ ] Are permissions, test data, and environments safe, exposing no real accounts or sensitive information?
- [ ] Are **actual results** logged in test runs, distinguishing PASS/FAIL/BLOCKED/INCONCLUSIVE with evidence?
- [ ] Does the **requirement → condition → case → procedure → result** traceability table reflect changes and residual risk?
- [ ] Are high-impact conditions such as data loss, cap breaches, or unauthorized access verified at appropriate levels?
- [ ] Are PASS rates interpreted within exact scope, with unexecuted cases and unverified risks disclosed?

**Remember:** **test conditions** identify *what needs verification* based on basis and risk; **test cases** define *a concrete scenario with an oracle and expected result*; **test procedures** govern *how to prepare, execute, observe, and restore for trustworthy outcomes*. Only by linking all three layers to **test runs, evidence, and managed risks** does testing produce repeatable, communicable, actionable conclusions.
