# Distinguishing Test Execution from Merely Running a Program

> **Running a program** shows what the software did during an execution. **Executing a test** means proactively creating conditions to observe the software, comparing results against a well-founded expectation, and reaching a verifiable verdict. The two activities often happen at the same time, but they are not synonymous.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why software starting up, not crashing, or printing output is insufficient to claim it has been tested.
- Identify the minimum components of a testing activity: objective, conditions, expected result, actual result, comparison, and evidence.
- Turn an “open it and try” action into a check with a **PASS / FAIL / BLOCKED** verdict.
- Distinguish manual testing, automated testing, and exploratory testing without equating testing with writing test scripts.
- State the scope of a test conclusion accurately to avoid mistaking “it runs” or “all executed tests passed” for “the software has no bugs.”

## 1. Two Activities That Can Look Identical

Imagine a developer opens an e-commerce app, adds a product to the cart, and clicks **Checkout**. The checkout screen appears with no error message. They say: “I tested it, checkout works fine.”

That remark lacks foundation. We do not yet know what they intended to verify, what the right outcome should be, what test data was used, whether the order was saved, whether money was charged, or whether there was any signal to catch a hidden discrepancy behind the screen.

With that very same **Checkout** action, someone else might perform real testing: they state beforehand that “a successfully paid order must have exactly one transaction, a total matching the confirmed amount, and an order status updated to *Paid*.” They prepare the order, perform the action, inspect relevant data or responses, compare against expectations, and record the outcome. The mouse clicks may look the same; **purpose, observation, and basis for the verdict** make all the difference.

### What Is Program Execution?

**Execution** is making a program or part of it run: calling a function, starting a service, opening a page, sending an API request, running a command, executing a script, or interacting with a UI. Execution can serve to learn how the software works, demo a feature, install, debug, run business tasks, or test.

The output of an execution may be a return value, log line, state change, database record, network response, or thrown error. Simply seeing an output **does not automatically** tell you whether that output is right or wrong.

### What Is Test Execution?

**Software testing** comprises activities to evaluate and gather information about software quality according to defined objectives. When performing **dynamic testing**, testers run the software under selected conditions, observe behavior, and compare against expected results or attributes. Testing also encompasses preparation, design, recording, and communicating findings; furthermore, broader testing includes static activities like reviewing documents or source code without running the program.

A common situation is a **failure (misbehavior visible at runtime)**: the software exhibits behavior different from what is required. A failure can stem from a **defect (flaw)** in code or configuration, sometimes caused by an **error (human mistake)** during analysis, design, or implementation. Testing gathers evidence of discrepancies; finding root causes and fixing code generally belongs to *debugging*.

## 2. Comparison Table: “Trying a Run” vs. “Executing a Test”

| Aspect | Merely Running a Program | Executing a Test |
| --- | --- | --- |
| Core question | “How does it run?” | “Under these conditions, does it meet expectations?” |
| Purpose | Inspect, demonstrate, or use behavior | Evaluate a risk, requirement, hypothesis, or quality attribute |
| Inputs and conditions | Can be picked arbitrarily, unrecorded | Selected purposefully; clear enough to understand and reproduce |
| Expectation | May be undefined | Has a **test oracle**: basis for distinguishing pass/fail or acceptable/unacceptable |
| Observation | Seeing outputs, logs, or screens | Observing signals directly tied to the test objective |
| Evaluation | “Looks fine,” “no error shown” | Comparing actual vs. expected and stating a clearly scoped verdict |
| Handling discrepancies | May overlook or fail to recognize | Logging phenomenon, reproduction conditions, and impact for resolution |
| Evidence | May be absent | Sufficient information for others to verify or reproduce when needed |
| Reliability of conclusion | Hard to know what was actually verified | Knowing **precisely what was checked** and what remains unchecked |

**Important note:** Using `assert` is not what defines testing; manual testing can use visual inspection, UI steps, and data checks for comparison. Conversely, an automated script with `assert` comparing against wrong expectations yields unreliable verdicts. **The quality of expectations and comparisons** matters more than tool form.

A tiny check, such as “the `/health` API must return HTTP 200 in the test environment,” is still testing if its objective, conditions, and criteria are defined. Yet a PASS for that check only proves the queried health signal, not that all business features work.

## 3. Components That Make a Test Meaningful

You can use six questions below to verify whether an activity has enough basis to be called **test execution**.

### 3.1. What Are You Trying to Verify?

Define a specific objective, for example:

- “Orders **at the exact threshold** receive free shipping.”
- “Logging in with an incorrect password **creates no authenticated session**.”
- “When the API receives a non-existent product ID, it returns **404** per the API contract.”

“Let's see if anything breaks” can be a starting point for **exploratory testing**. Still, the tester must form questions, experiment purposefully, and evaluate observations throughout exploration.

### 3.2. Have Inputs and Execution Conditions Been Chosen?

Behavior can vary by data, version, configuration, user permissions, device, and system state. Therefore, specify conditions **sufficient to interpret results**, such as:

| Component | Example Information Needed |
| --- | --- |
| Version | Build or commit under test |
| Environment | Local, staging, test; relevant feature config |
| Initial state | User not logged in; cart has no promo code |
| Data | Goods subtotal 500,000 VND; standard delivery zone address |
| Action | Send fee calculation request or go to order confirmation step |

Not every test case must record every detail, but it must hold enough for others to understand the check. If data or environment is unstable, results across runs are hard to compare.

### 3.3. Do You Know the Basis for Judging Right or Wrong?

A **test oracle** is a source or principle used to determine whether behavior is acceptable. An oracle can come from business requirements, calculation formulas, API specifications, acceptance criteria, agreed standards, or invariants that must always hold.

For example, the rule “orders from 500,000 VND qualify for free shipping” gives the expectation: `shipping_fee(500_000) == 0`. We must **not** treat whatever value the current implementation returns as expected simply because “that's how the program runs right now”; if the implementation is buggy, the check would accidentally legitimize the bug.

When requirements are unclear, state assumptions and verify with a business authority. Some user experiences can only be partially assessed via expertise, reference products, or user feedback; in such cases, note the oracle's confidence level clearly.

### 3.4. Did You Execute and Observe the Right Checkpoints?

Execution is the most visible part: calling a function, sending a request, clicking a button, or running a suite. However, you must gather **the right signals** to evaluate the objective. If the objective is “the order is persisted accurately,” merely seeing a success banner may not suffice: you need to inspect order status or authoritative system responses.

### 3.5. Did You Compare and Produce a Concrete Verdict?

A case can be recorded using common statuses:

| Status | Meaning | Example |
| --- | --- | --- |
| **PASS** | Executed and evidence matches defined criteria | Expected 0 VND, actual 0 VND |
| **FAIL** | Executed and observed deviation from expectations | Expected 0 VND, actual 30,000 VND |
| **BLOCKED** | Could not evaluate because data, environment, or dependencies prevented it | Fee service unreachable before logic could be checked |
| **NOT RUN** | Not yet executed | Case planned but not run |

An organization may use different status names. What is essential is distinguishing **checked and right**, **checked and wrong**, **unable to check**, and **not yet checked**. Never mark PASS simply because a script exited without a meaningful check; nor automatically blame every environment outage on a bug in the feature under test.

### 3.6. Can Findings Be Explained or Reproduced?

When a check fails, record data, execution steps, expected result, actual result, and appropriate evidence (logs, screenshots, request/response, error codes, test transaction IDs). A good report allows others to understand the symptom and investigate the root cause without guessing “what was clicked.”

Not every exploratory testing activity has pre-written test cases. Testers can formulate hypotheses while executing, yet must still compare against a reasonable oracle and document important findings.

## 4. Running Example: Program Runs Normally Yet Fails at the Boundary

Suppose a store has the following shipping fee rule, applying to valid orders with non-negative amounts, no promotions, and standard delivery zones:

> Order value **500,000 VND or more**: shipping fee **0 VND**. Value **below 500,000 VND**: shipping fee **30,000 VND**.

A developer writes a Python function:

```python
def shipping_fee(order_total_vnd: int) -> int:
    if order_total_vnd > 500_000:
        return 0
    return 30_000
```

The code is syntactically valid, runs, and throws no exception for the considered values. However, the `>` operator excludes the exact value 500,000, whereas the business rule says **500,000 or more**, meaning `>=` must be used.

### 4.1. Running Just to Observe

```python
print(shipping_fee(100_000))   # 30000
print(shipping_fee(500_000))   # 30000
print(shipping_fee(700_000))   # 0
print("Chạy xong")
```

If you only see all three statements finish and conclude “code looks good,” you have confused **successful execution** with **meeting requirements**. The line “Chạy xong” only proves the final print statement ran.

Nevertheless, if the runner **knows beforehand** that the expectation at 500,000 must be 0, purposefully picks input 500,000, reads 30,000, spots the discrepancy, and logs FAIL, that action **is already meaningful manual testing**. The difference lies not in using `print` vs. a test framework, but in **selecting conditions and checking against requirements**.

### 4.2. Designing the Check

We select three cases around the boundary. Expected results come from the **business rule**, independent of the code:

| Case ID | Input (VND) | Selection Rationale | Expected (VND) | Actual from Code Above (VND) | Verdict |
| --- | ---: | --- | ---: | ---: | --- |
| TC-01 | 499,999 | Just below threshold | 30,000 | 30,000 | PASS |
| TC-02 | 500,000 | Exact threshold, risk of comparison operator mismatch | 0 | 30,000 | **FAIL** |
| TC-03 | 500,001 | Just above threshold | 0 | 0 | PASS |

Testing only 100,000 and 700,000 makes all results look right while missing the defect right at the threshold. This is why **purposeful risk-based input design** matters more than running many arbitrary values.

### 4.3. Executing Tests in Code with Clear Verdicts

A short script can automate comparing results. The example below uses standard Python with no external testing library:

```python
cases = [
    ("TC-01: ngay dưới ngưỡng", 499_999, 30_000),
    ("TC-02: đúng ngưỡng", 500_000, 0),
    ("TC-03: ngay trên ngưỡng", 500_001, 0),
]

failures = []

for case_name, amount, expected in cases:
    actual = shipping_fee(amount)
    passed = actual == expected
    print(f"{case_name}: {'PASS' if passed else 'FAIL'} "
          f"(expected={expected}, actual={actual})")

    if not passed:
        failures.append((case_name, expected, actual))

# Khi tích hợp vào pipeline, một phép kiểm tra thất bại phải khiến bước test thất bại.
assert not failures, f"Các ca thất bại: {failures}"
```

With the original function, TC-02 yields **FAIL** and the final `assert` fails, providing a clear signal to the runner or pipeline. Here `assert` checks **actual result against a well-grounded expected value**; it does not create test quality by itself if the expected value is wrong.

Fixing the root cause updates the condition to:

```python
def shipping_fee(order_total_vnd: int) -> int:
    return 0 if order_total_vnd >= 500_000 else 30_000
```

Re-running the three cases confirms the boundary bug is fixed **within the scope of those cases**. You still cannot conclude the function handles every situation outside initial assumptions—such as orders with promos, negative totals, other currencies, or multiple shipping zones. Those cases need separate requirements and tests if in scope.

### 4.4. Why Automated Checks Can Also Deceive

Consider the following comparison:

```python
actual = shipping_fee(500_000)
assert actual == actual  # Luôn đúng với giá trị số nguyên này, nhưng vô ích.
```

This code passes without **checking the free-shipping requirement**. Similarly, a test asserting only that “an object was created” does not prove the business rules inside that object are right. Function names like `test_*`, `PASS` strings, large test counts, or green dashboards cannot substitute for a proper oracle.

## 5. Manual Testing Example on a Login UI

Not every feature can be understood through a pure function. Suppose two confirmed requirements exist:

1. A registered account entering an **incorrect password** must see the message “Invalid login credentials.”
2. After that incorrect attempt, the system **must not create an authenticated login session** for the account.

### Just Interacting to View the App

A user opens the login page, types some characters, clicks **Log in**, sees a message, and says “the feature responds.” We only know the UI reacted; we do not yet know if the message text is right or whether the account was improperly authenticated on the backend.

### Executing a Manual Test Case

| Field | Illustrative Content |
| --- | --- |
| ID / objective | LOGIN-NEG-01 — reject invalid password |
| Initial conditions | Active test account exists; prior session cleared; stable test environment |
| Data | Valid username and intentionally wrong password; do not put real passwords in reports |
| Actions | Open login page, enter data, click **Log in** |
| Expected 1 | Displays exact message per requirement |
| Expected 2 | No valid auth session created; login-protected endpoints still deny access |
| Observations | Record actual message and access status via authorized methods in the test environment |
| Verdict | PASS only when both expectations are met; otherwise record exact discrepancy |

Merely looking at the on-screen message does not fully verify the second objective. You can verify it by attempting to access an authenticated feature or using a session inspection tool appropriate for the environment. The tester does not need direct database access if another reliable signal exists.

### Is Exploratory Testing Still Testing?

**Yes**, provided the tester actively learns about the software, forms questions/hypotheses, chooses actions to investigate, and evaluates observed signals. For example: “What happens if I click Log in repeatedly on an intermittent connection?” The tester tries it in a suitable environment, observes session creation and login requests, and logs the conditions leading to unusual behavior. They may lack pre-written steps yet are still testing.

By contrast, clicking randomly and reporting “saw no bugs” lacks objectives and evaluative information. **Not having pre-written test cases** does not mean **not testing**; **having no way to evaluate behavior** is the real problem.

## 6. What Should Be Observed Beyond “Doesn't Crash”?

An application can stay up without crashing and still be wrong about data, rules, access control, or responsiveness. Depending on objectives, testing should observe appropriate attributes:

| Scope | What Merely Running Observes | What Testing Must Add |
| --- | --- | --- |
| Calculation function | Function returns a number | Compare against formula/rules, pick boundary cases |
| API | Returns an HTTP response | Compare status, schema, data, and side effects against API contract |
| UI | Clicking button navigates pages | Compare messages, persisted data, permissions, and actual state |
| Integration flow | Both services start up | Check whether data flowing across the system is accurate and consistent |
| Performance | Page “seems to load” | Measurable load, clear measurement conditions, and agreed acceptance thresholds |
| Security | Route serves a page | Verify unauthorized access is rejected under authorized test conditions |

For instance, saying “the API is fast” lacks testing meaning without specifying measurement method, load level, environment, and acceptance criteria. A 1.3-second measurement is only an **observation**; concluding PASS or FAIL requires knowing the corresponding threshold. Never invent a threshold and treat it as a product requirement.

Similarly, a service startup command returning no errors shows **the service started under those conditions**. It does not verify order creation, permissions, transaction recovery, or other requirements. This can be a useful signal in a quick *smoke check*, yet the scope of the conclusion must match what was actually verified.

## 7. Relationship Among Testing, Execution, Debugging, and Operational Monitoring

The activities below support one another yet serve different purposes:

| Activity | Typical Question | Information Output |
| --- | --- | --- |
| **Program execution** | “What does the program do on this input?” | Output, state, logs, runtime phenomena |
| **Test execution** | “Does that behavior satisfy the requirement or attribute being evaluated?” | Comparison results, findings, evidence, and conclusion scope |
| **Debugging** | “What caused the wrong behavior, and where to fix it?” | Root cause, code/config change, post-fix verification |
| **Operational monitoring (monitoring/observability)** | “How is the system behaving over time?” | Metrics, logs, traces, alerts; can feed data back to testing |

A typical workflow looks like:

```text
Requirement / risk to verify
             ↓
Design conditions and expected results
             ↓
Execute software and collect observations
             ↓
Compare against oracle → PASS / FAIL / BLOCKED
                              │
                           If FAIL
                              ↓
                    Record discrepancy
                              ↓
                  Investigate and fix bug
                              ↓
                     Re-run verification
```

**Debugging does not replace testing.** A debugger lets you inspect variables and control flow to find root causes, yet verifying a fix still requires setting expectations and checking outcomes. Conversely, discovering a failure does not require the tester to know the exact offending line of code before reporting it.

**Testing also does not require execution alone:** reviewing requirements or source code can uncover defects before running the program. This lesson focuses on the most commonly confused area—**dynamic testing involving execution**—where the distinction lies in purposefully evaluating behavior.

## 8. Writing Results So Others Understand What Was Checked

A useful record specifies **object, context, expected, actual, and verdict**. Example for the shipping fee boundary bug:

```text
Test ID: TC-02
Title: Orders of exactly 500,000 VND must receive free shipping
Version: <actual build/commit ID>
Environment: <environment executed in>
Conditions: Valid order, no discount, standard delivery zone
Input: order_total_vnd = 500000
Steps: Call shipping_fee(500000)
Expected: 0 VND (rule: free from 500,000 VND)
Actual: 30000 VND
Verdict: FAIL
Evidence: <verifiable log/output or run results>
```

Fields inside `<...>` are placeholders to fill with **real** data after running; never guess build IDs or claim screenshots exist when none were captured. For a simple check, the record can be shorter as long as readers understand what was verified.

Compare three ways of reporting:

| Report | Issue / Value |
| --- | --- |
| “Ran it, no errors” | Unclear what ran, under which criteria, or if results were verified |
| “Checkout test PASS” | Has a verdict, yet scope remains too vague |
| “For a 500,000 VND cart with no discount, expected shipping fee 0 VND; build X returned 30,000 VND ⇒ FAIL” | Includes conditions, oracle, and exact discrepancy; actionable for investigation |

A PASS verdict applies only to **the checked conditions and attributes**. If three shipping-fee cases PASS, we have evidence for those three cases; it does not imply the system is right for all numbers, configurations, and paths. Testing reduces uncertainty and uncovers issues rather than proving absolutely that a product has no remaining defects.

### Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Program ran successfully so the test passes” | It only passes if criteria exist to evaluate and evidence matches those criteria |
| “No exceptions means no defects” | Logic bugs can return wrong values without throwing any exception |
| “Having many `assert` statements means good testing” | Assertions must check real requirements on data and conditions capable of exposing bugs |
| “Only automation is real testing” | Manual and exploratory testing are valid when guided by objectives, an oracle, and evaluation |
| “Every FAIL is a bug in the feature” | Verify test conditions, data, oracle, and infra; sometimes the case was BLOCKED or the test itself had flaws |
| “All tests green means quality is guaranteed” | Test suites are finite; conclusions depend on scope, reliability, and remaining risks |

## 9. Checklist to Turn “Trying a Run” into “Testing”

Before saying “tested,” ask yourself:

1. **Objective:** Which specific requirement, risk, or hypothesis am I checking?
2. **Conditions:** Are inputs, initial state, version, and environment clear enough?
3. **Oracle:** Which trustworthy document or rule defines right vs. wrong?
4. **Observation:** Am I looking at the right output, state, or side effect?
5. **Comparison:** Does actual match expected? If unable to evaluate, did I distinguish BLOCKED from PASS/FAIL?
6. **Evidence:** If needed, can someone else understand or reproduce the result?
7. **Scope:** Did I state clearly what was checked without overgeneralizing?

You do not always need a long test case or specialized tooling. A few minutes of manual checking still holds value if it answers the core questions. Conversely, a hours-long automated run can create false confidence if nobody knows which attributes it is actually assessing.

## 10. Self-Check: Practice Telling Them Apart

Read the scenarios below and decide: **execution only**, **test executed**, or **more information needed**.

**Scenario A.** A developer calls `shipping_fee(500_000)`, sees `30000` printed, and closes the terminal without stating any expectation or evaluation.

**Scenario B.** A tester reads the free-shipping rule from 500,000 VND, calls the function with 500,000 VND, compares against expected 0, logs actual 30,000 VND, and creates a FAIL report.

**Scenario C.** A script calls `/health`, checks response status with `assert status_code == 200`, and marks PASS when it succeeds. The team says “the entire ordering flow is verified.”

**Scenario D.** A tester has no pre-written test case. While exploring the login screen, they hypothesize that clicking submit twice might create two sessions, test it in the test environment, compare against agreed session-management rules, and save the findings.

**Scenario E.** The API is unreachable because the test environment hasn't started; the runner cannot send business requests and marks PASS because “the feature showed no error.”

<details>
<summary>Suggested answers and reasoning</summary>

- **A — Execution only / insufficient evidence of testing.** There is an observation, yet no objective, oracle, or verdict. If the runner had intentionally checked against the rule and spotted the discrepancy, the assessment would differ.
- **B — Test executed.** Has boundary-targeted input, independent expectation, actual result, and FAIL verdict.
- **C — Narrow test executed, overgeneralized conclusion.** The assertion checks the `/health` signal; it does not prove the ordering flow works.
- **D — Exploratory testing executed.** Without pre-written test cases, there are still a hypothesis, conditions, comparison, and evidence.
- **E — BLOCKED, not PASS.** Feature evaluation could not happen; must fix or log the blocker and retry.

</details>

## Key Takeaway

The crux is that **testing requires a well-grounded evaluation**. You can run a program without testing; you can also test manually while running a program. For a verdict to be trustworthy, state clearly **what is checked, under what conditions, what is expected, what is observed, and how far the conclusion applies**. Only then does execution become useful evidence for software quality decisions.
