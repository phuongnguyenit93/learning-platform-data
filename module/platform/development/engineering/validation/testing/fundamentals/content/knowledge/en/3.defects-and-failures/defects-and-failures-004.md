# Why a Defect Might Not Manifest in Every Run

> **Chapter: Defects and Failures** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A **defect** can exist in requirements, design, source code, or configuration for a long time yet produce a **failure** only when the system encounters the right data, state, and execution conditions. Understanding this phenomenon helps testers design valuable test cases, choose appropriate environments and data, diagnose hard-to-reproduce bugs, and assess residual risk before handoff.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **error**, **defect**, and **failure** through a concrete scenario.
2. Explain the four conditions from executing defective code to recognizing a failure: **reaching the defect location, infecting state, propagating the discrepancy, and revealing the result**.
3. Point out why factors such as boundary data, state, configuration, operation order, system load, timing, and thread interleaving cause defects to appear unevenly.
4. Design tests and reproduction evidence for conditional or intermittent failures; distinguish **failure did not occur** from **failure occurred but the test missed it**.
5. Evaluate the practical meaning of test passes, code coverage, and untested risk.

## 2. Distinguishing Defect Existence from Failure Occurrence

In software testing, three concepts are related but not synonymous:

| Term | Nature | Example |
| --- | --- | --- |
| **Error** | Wrong human action or judgment during analysis, design, coding, or testing. | Developer misunderstands the rule “allow registration only while seats remain”. |
| **Defect / bug / fault** | Discrepancy residing in a software artifact such as a spec, code, config, or data. | Code condition uses operator `<=` instead of `<`. |
| **Failure (behavior failing expectations)** | During a specific execution or usage, a component/system yields a result differing from requirements or fails to perform a needed function. | System reports registration succeeded when the class is already full. |

For example, a buggy function is deployed on Monday and runs in Tuesday’s build. **The defect existed even before anyone hit the error-triggering scenario.** On Friday, the class fills to capacity and one more student is still accepted; at that point users observe a **failure**.

A common chain of relationships:

```mermaid
flowchart LR
    A["Human mistake (error)"] --> B["Flaw in artifact (defect)"]
    B --> C{"Suitable trigger conditions present?"}
    C -->|"Not yet"| D["Does not manifest as failure on this run"]
    C -->|"Yes"| E["Incorrect state or behavior"]
    E --> F{"Does discrepancy reach observed output?"}
    F -->|"No"| G["Discrepancy blocked, overwritten, or masked"]
    F -->|"Yes"| H["Failure at boundary under consideration"]
    H --> I{"Do tests/monitoring detect it?"}
    I -->|"Yes"| J["Record failure, investigate defect"]
    I -->|"No"| K["Failure goes undetected"]
```

**Key point:** “Ran once without error” tells you only that **that specific run** did not reveal a failure within the observed scope; it does not prove the program is defect-free. Conversely, an error displayed in the UI is a failure, yet its cause may lie in application code, configuration, data, external dependencies, or even unclear requirements.

## 3. Four Conditions for a Defect to Manifest and Be Detected

A useful analytical lens is the **RIPR (Reachability – Infection – Propagation – Revealability)** model. This model explains defect-detection conditions in testing, not four mandatory states that software automatically logs.

| Condition | Question to ask | Example |
| --- | --- | --- |
| **1. Reachability** | During that run, was the defective code or path actually executed? | User enters the class registration flow instead of merely viewing the class list. |
| **2. Infection** | When passing the defect location, did it cause an intermediate result or state to differ from a correct implementation? | Class is already full, yet the check function returns `True`. |
| **3. Propagation** | Does the corrupted state continue to affect the tested output or behavior, or is it blocked/overwritten at a later layer? | API uses the `True` result to create an extra over-capacity registration. |
| **4. Revealability** | Does the test know the **right result**, perform the comparison, and capture enough data to detect it? | Test checks both API response and saved registration count, instead of checking HTTP 200 alone. |

The first three conditions explain whether a defect **causes a failure at the examined boundary**. The last condition explains whether **the test suite detects that failure**. If a failure occurred without a suitable assertion, log, or observer, the failure is still real even if the test report reads “pass”.

### 3.1. Reaching buggy code does not guarantee an infected state

Suppose the snippet is always called during class registration, yet the defect alters the result only at the exact limit value. Thousands of calls with plenty of seats remaining still return the right answer. Every run **reaches** the code, yet most runs experience **no infection**.

### 3.2. Erroneous intermediate state can be masked or corrected before output

One service might compute that a full class can still be registered. However, a second business validation layer or database constraint might enforce the seat limit, reject the transaction, and return “class full”. At the first check function, the result was already wrong; at the **final registration endpoint output**, an “over-capacity registration” failure may not appear.

Do not therefore treat the defect as harmless: the blocking safeguard might be bypassed in another flow, or the system might still emit another failure such as showing a misleading message or logging incorrect diagnostics.

### 3.3. Lack of detection evidence differs from absence of failure

If the system creates two registrations when only one seat remained, yet the test only asserts that the API responded within 200 ms, then **the test can pass while business data is already corrupted**. Lacking meaningful checks is a problem with the **test oracle** — the rule/mechanism determining expected results.

A strong test suite typically inspects:

- **Return value:** accepted vs. rejected, error code, and message.
- **Postconditions:** record count, remaining seat status, post-transaction consistency.
- **Side effects:** emitted events, whether confirmation emails are sent accurately without duplicates.
- **Observation boundary:** are we drawing conclusions about a single function, an API, or an entire end-to-end flow?

## 4. Running Example: Class Registration with Limited Seats

Consider a course registration app with the rule:

> **REQ-REG-01:** Each class has `capacity`. A new registration may be accepted only when confirmed registrations `confirmed_seats` is **less than** `capacity`. Once full, requests must be rejected and no additional confirmed registration may be created.

The following Python snippet contains an intentional defect:

```python
# registration.py – illustrative version WITH DEFECT
def can_register(confirmed_seats: int, capacity: int) -> bool:
    return confirmed_seats <= capacity  # BUG: must be confirmed_seats < capacity
```

Assuming `capacity = 30`, we have:

| `confirmed_seats` | Right rule `< 30` | Buggy code `<= 30` | Produces wrong state? |
| ---: | :---: | :---: | --- |
| 0 | `True` | `True` | No; class has plenty of seats |
| 29 | `True` | `True` | No; one seat remains |
| **30** | **`False`** | **`True`** | **Yes; right at the limit** |
| 31 | `False` | `False` | No difference in this function, though state 31 already exceeds capacity |

This is a **conditionally triggered defect**: only when `confirmed_seats == capacity` do the return values of the two implementations differ. With inputs 0, 10, 20, or 29, the defect still sits in the code yet **does not manifest as an incorrect function result**.

### 4.1. Mapping the RIPR model for a registration attempt

Suppose a class already has 30/30 seats and the API calls `can_register(30, 30)`.

1. **Reachability:** the function is called; the expression with the defect is evaluated.
2. **Infection:** the function returns `True`, whereas per REQ-REG-01 it must return `False`.
3. **Propagation:** if the service layer trusts `True` and writes another registration, confirmed count can become 31; if a downstream constraint blocks it and responds accurately, the over-capacity failure does not appear in the final output.
4. **Revealability:** if the test checks “rejected + no new record created”, it catches the bug; if it checks only that the API did not crash, it can miss it.

Comparing four execution scenarios:

| Execution scenario | Reaches buggy code? | Erroneous state? | Observed consequence |
| --- | --- | --- | --- |
| User only views class info page | No | No | Defective feature not invoked |
| Registers when class has 29/30 seats | Yes | No, inside check function | May process rightly |
| Registers at 30/30 seats, service trusts `True` | Yes | Yes | Risk of over-capacity confirmation |
| Registers at 30/30 seats, lower layer rejects cleanly and saves nothing | Yes | Yes, in intermediate result | Defect blocked for the “no over-capacity” postcondition |

**Note on scope:** When **unit testing** `can_register`, returning `True` at 30/30 is already a failure of the function. When testing **correctness of saved registration counts**, observe downstream persistence to conclude.

### 4.2. Designing test cases aimed at trigger points

Do not pick only convenient inputs like an empty class. Analyze boundary values for “less than 30”:

| Test ID | `confirmed_seats` | `capacity` | Right result | Reason |
| --- | ---: | ---: | --- | --- |
| TC-REG-01 | 0 | 30 | Allow | Typical value |
| TC-REG-02 | 29 | 30 | Allow | Just below threshold |
| **TC-REG-03** | **30** | **30** | **Reject** | **Right at threshold, exposes `<=`** |
| TC-REG-04 | 31 | 30 | Reject | Over-limit state, checks defensiveness |
| TC-REG-05 | 0 | 0 | Reject | Zero-capacity class if system allows this state |

Writing automated tests with `pytest`:

```python
# test_registration.py
import pytest
from registration import can_register


@pytest.mark.parametrize(
    ("confirmed", "capacity", "expected"),
    [
        (0, 30, True),    # TC-REG-01
        (29, 30, True),   # TC-REG-02
        (30, 30, False),  # TC-REG-03: will FAIL with buggy code
        (31, 30, False),  # TC-REG-04
        (0, 0, False),    # TC-REG-05
    ],
)
def test_can_register_at_boundaries(confirmed, capacity, expected):
    assert can_register(confirmed, capacity) is expected
```

**Expected outcome when running against the defective version:** TC-REG-03 and TC-REG-05 will fail; remaining tests will pass. This is an analysis based on illustrative code, not a report of executed tests on a real system.

Fix the logic to:

```python
def can_register(confirmed_seats: int, capacity: int) -> bool:
    return confirmed_seats < capacity
```

This snippet illustrates only the **comparison rule**. A real product also needs input validation, registration authorization, data transactions, and handling concurrency across multiple requests.

### 4.3. Why can “both branches executed” still miss the bug?

Consider a test suite using only `confirmed_seats = 0` and `31` with `capacity = 30`:

- The first run exercises the case returning `True`.
- The second run exercises the case returning `False`.

If a coverage tool measures the branches of this decision, it may report that both outcomes of the condition were executed. Yet **the exact threshold value 30 never appeared**, leaving the `<=` defect unexposed. Therefore, **high branch coverage does not replace boundary testing** and checking expected outcomes.

## 5. Same Input, Different State and Context

A request with identical payload, e.g., `POST /registrations` with the same `class_id` and `student_id`, **does not necessarily yield the same result**. A system’s effective input also includes data state, configuration, time, and results of dependent components.

| Varying factor | Run not exposing defect | Run that may expose defect | Appropriate testing |
| --- | --- | --- | --- |
| **Business data** | Class has 29/30 seats | Class has exactly 30/30 seats | Boundary values and equivalence partitions |
| **Prior state** | No prior duplicate registration | Account already has an active, cancelling, or pending registration | State-sequence testing |
| **Action order** | Check then register once | Cancel, re-register, consecutive refreshes | State transition and regression testing |
| **Config / feature flag** | Faulty flow disabled | New registration flow enabled for a user cohort | Config matrix, deployment cohorts |
| **Version / infrastructure** | Request hits patched instance | Request hits unpatched instance during rolling deployment | Log version, instance, and trace |
| **Time / time zone** | Before registration close deadline | Exact second of day rollover, expiry, or time-zone shift | Freeze clock, test right around boundaries |
| **External dependencies** | Fresh cache | Cache holds stale seat count or async notification arrives late | Integration testing, controlled latency |
| **Load and contention** | One user registers at a time | Multiple users register simultaneously for the last seat | Concurrency testing with controlled schedule |

Distinguish among:

- **Deterministic but rare defect:** same data, state, and trigger environment produce the same failure. E.g., the `<=` bug right at the limit.
- **Schedule-dependent defect:** failure depends on async execution order, threads, or transactions; repeating the same external request may yield different results.
- **Unstable measurement evidence:** a test passes/fails erratically due to wait timing, leftover data, or faulty assertions, even when business logic behavior in the run did not change.

Do not call every “occasionally appearing” bug a **random bug**. Usually one or more conditions simply have not been recorded or controlled yet.

## 6. Second Example: Concurrency Bug Occurring Only Under Certain Interleavings

Suppose the operator is fixed to `<`, yet registration processing still executes in two separate steps:

```text
1. Read confirmed seat count.
2. If seats remain, create a new confirmed record.
```

With a 29/30 class, two requests A and B arrive together. A problematic execution schedule:

| Time | Request A | Request B | Confirmed seats |
| --- | --- | --- | ---: |
| t0 | — | — | 29 |
| t1 | Reads 29, determines seat available | — | 29 |
| t2 | — | Reads 29, determines seat available | 29 |
| t3 | Creates registration successfully | — | 30 |
| t4 | — | Creates registration successfully | **31** |

**The defect here is no longer the `<=` operator.** The defect is that **checking the condition and writing the registration are not protected as an atomic operation**, or the storage layer lacks a limit-enforcing mechanism. If A finishes before B reads the data, B sees 30 and gets rejected: **the same two registrants, yet different execution orders produce different results**.

```mermaid
sequenceDiagram
    participant A as Request A
    participant D as Class data
    participant B as Request B
    A->>D: Read seat count: 29
    D-->>A: 29/30
    B->>D: Read seat count: 29
    D-->>B: 29/30
    A->>D: Create registration A
    D-->>A: Success (30/30)
    B->>D: Create registration B
    D-->>B: Success (31/30)
```

Several nuances to note:

1. For “31 confirmed registrations” to manifest, the write operation and storage mechanism must permit both records to commit. Systems with locks, transactions/atomic conditional updates, or proper constraints may block the second write.
2. If two threads read 29 and both **overwrite** a counter to 30, the system might not display 31 yet still hold **two registration records**; that is another kind of consistency discrepancy. Tests checking only the counter will miss it.
3. Adding a fixed `sleep` to a test does not guarantee stable reproduction across machines. To diagnose, synchronize two threads right after reading data, capture traces/correlation IDs, and verify transaction postconditions.

**Prevention direction** generally involves checking and updating availability within a contention-controlled transaction, using conditional updates, locks, or a reservation mechanism with appropriate consistency constraints. The specific choice depends on the database, throughput needs, and how seat counts are represented; testing must verify the **postcondition “never confirm beyond capacity”** on the chosen architecture.

## 7. Ways a Defect Gets Masked

Even when the buggy path runs, the tester still might not see a failure at the observed layer. Common mechanisms:

| Mechanism | What happens | Testing pitfall |
| --- | --- | --- |
| **Execution never reaches bug** | Branch skipped due to condition, permissions, feature flag, or cache | Testing only the happy path and concluding the whole feature works |
| **Data does not expose difference** | Faulty code and right code return identical output on common inputs | Skipping boundary values, nulls, rare categories, or invalid inputs |
| **Discrepancy corrected/overwritten** | Downstream layer recomputes right value, rejects transaction, or rolls back | Relying solely on UI output; overlooking signs of error in internal layers |
| **Error happened but retry succeeded** | First request failed and retry mechanism recovered silently | Looking only at final response, missing logs and potentially duplicated side effects |
| **Observing the wrong attribute** | Test checks only HTTP status, latency, or “did not crash” | Failing to verify saved data, business rules, access control, events |
| **Wrong or missing oracle** | Test has wrong expectation, no assertion, or overly loose assertion | “Passes” despite results violating requirements |
| **Unrepresentative environment** | Single instance, tiny data, no clock skew or load | Fails to catch failures that happen in real deployment |
| **Insufficient sampling / logging** | Failure occurs without suitable traces or metrics | Hard to distinguish “didn’t happen” from “wasn’t recorded” |

**Masking does not mean safe.** A retry may give the user the right screen while sending two emails or charging twice if the operation is not idempotent; a fallback may hide an error banner while serving stale data. When evaluating, pinpoint *which exact postconditions* matter.

### 7.1. Case of a “green” test with wrong business behavior

Suppose an API accepts a 31st registrant and returns HTTP 200:

```python
# Too weak an assertion: misses capacity violation
assert response.status_code == 200

# Must check policy in the full-class test context;
# status code and schema must match the real API contract.
assert response.json()["accepted"] is False
assert count_confirmed_registrations(class_id) == 30
```

If the API contract specifies returning HTTP 409 when full, the test should check that code too. If the API uses another convention, assertions must follow the **agreed contract**, not arbitrarily picked 409/200 codes.

This example shows a **failure can exist even when tests report green**. Before blaming application code, inspect both requirements and the test oracle.

## 8. Designing Tests to Proactively Expose Defects

That a defect surfaces in only some runs does not mean we must “run many times and hope”. Analyze conditions and data to steer the system into states with higher trigger probability.

### 8.1. From requirements to trigger condition sets

For REQ-REG-01, ask across dimensions:

| Test dimension | Typical values/scenarios | Suitable technique |
| --- | --- | --- |
| Registered seats | 0, `capacity - 1`, `capacity`, `capacity + 1` | Equivalence partitioning, boundary values |
| Capacity | 0 if valid, 1, 30, maximum supported value | Boundary values, limit checks |
| Registration state | Pending, confirmed, cancelled, refunded | State transition, decision table |
| Permissions & feature flags | Eligible/ineligible learner, flag on/off | Decision table, condition combinations |
| Action sequence | Register → cancel → re-register; duplicate registration | Action-sequence testing |
| Concurrency | Single user, two users on last seat, multiple duplicate requests | Contention testing, controlled stress |
| Dependencies | DB healthy/slow, cache fresh/stale, delayed message queue | Integration testing, fault & retry simulation |

Example compact decision table for registration permission:

| Seats left? | Previously registered? | Eligible to join? | Expected result |
| :---: | :---: | :---: | --- |
| Yes | No | Yes | Accept |
| No | No | Yes | Reject as full |
| Yes | Yes | Yes | Do not create duplicate confirmed registration |
| Yes | No | No | Reject as ineligible |

A test case should map to **specific rules and risks**, not merely a single line of code. When many combinations exist, pairwise design can reduce case count, while still **mandatorily covering high-risk conditions** such as exact boundaries and concurrent updates.

### 8.2. Matching test levels to where defects may hide

| Level / activity | What can it detect? | Limitations to remember |
| --- | --- | --- |
| **Requirements / code review (static)** | “Less than” written as `<=`; missing concurrency protection | Does not prove runtime behavior of the whole system |
| **Unit test** | Wrong threshold condition in `can_register` | Misses constraints across API, transaction, and DB |
| **Integration test** | Duplicate record creation, wrong data writes, abnormal rollback/retry | May not represent all UI and user flows |
| **System / end-to-end test** | User receives confirmation while stored data or seat count is wrong | Slower to run, harder to isolate cause; does not cover all combinations |
| **Non-functional testing** | Contention under load, timeouts, retries, distributed instances | Requires proper load conditions and measurements |
| **Acceptance / validation** | Do capacity policy and rejection experience truly fit user needs? | Does not replace detailed technical checks |

A feature can pass unit tests and still fail when multiple requests arrive together. Conversely, an end-to-end test may show registration failed without indicating whether the flaw is in the comparison operator or transaction synchronization. Combining levels provides both **detection** and **fault isolation**.

### 8.3. Manual and automated testing

- **Automate** deterministic boundaries, stable decision tables, regressions of fixed defects, and measurable postconditions.
- **Manual/exploratory testing** to uncover unexpected action sequences: rapid refreshes, registering then cancelling, opening two tabs, or modifying permissions/classes mid-flow.
- **Controlled concurrency testing** for race conditions: align two requests past the read checkpoint using barriers or suitable tooling to raise reproducibility and capture traces.

Running an automated test 1,000 times adds no value if all 1,000 runs use the 0/30 state or fail to verify business outcomes.

## 9. Reproducing Unstable Failures: Gather Conditions, Don’t Guess

When receiving a report of “occasional over-capacity registrations”, the immediate goal is to **turn the failure-producing run into an analyzable experiment**.

### 9.1. Information set to record with a defect

| Info category | Content to record |
| --- | --- |
| **Identification** | Defect ID, related requirement, reporter, timestamp (with time zone) |
| **Version** | Commit/build, app version, service/instance, feature flags, limit configuration |
| **Pre-run data & state** | Test class ID, capacity, confirmed seats, permissions, related registration state |
| **Action steps** | Requests or actions in order, timing gaps between steps, thread count and concurrent request count |
| **Expected result** | Reject at 30/30, create no new record |
| **Actual result** | Extra registration created; response status; post-transaction DB data |
| **Evidence** | Sanitized request/response, correlation ID, trace, logs, screenshots, video if helpful |
| **Observed frequency** | Failure count out of attempt count and corresponding test conditions |
| **Impact** | Scope of affected classes/users, business consequences, and temporary workaround if needed |

Do not include access tokens, personal data, or sensitive production data in public reports. Use test IDs, anonymized data, or isolated environments.

### 9.2. Systematic investigation steps

1. **Verify requirements and oracle:** does seat count actually include pending registrations? Which states does the rule apply to?
2. **Narrow scope:** is the flaw in unit logic, API, persistence, cache, or UI? Can the user see an error while the DB is right, or vice versa?
3. **Preserve evidence:** save build, flags, before/after data, traces, and timestamps rather than just a screenshot of the final screen.
4. **Vary one factor at a time:** 29/30 vs. 30/30 seats; one request vs. two requests; single instance vs. multiple instances.
5. **Control hard-to-repeat factors:** freeze test clock, reset data, coordinate interleaving schedules, use fixed random seeds if randomness exists.
6. **Confirm cause:** find minimal conditions producing the failure; add a test that fails on the buggy version.
7. **Fix and verify:** rerun reproduction test, related regression tests, and verify on the release-candidate config/build.

If not immediately reproducible, **do not assume the defect does not exist**. Document tried conditions, evidence limits, and residual risk. Also avoid claiming a cause is proven solely because it coincided with high load or a specific config.

### 9.3. Flaky tests, intermittent failures, and test infrastructure

A test may sometimes pass and sometimes fail because:

- **The application has a real intermittent defect**, e.g., contention between two transactions.
- **The test lacks state isolation**, reading leftover data from prior runs or waiting with fragile `sleep` calls.
- **The environment has issues**, e.g., unstable test network, temporarily unavailable service, or resource starvation.
- **The oracle/observation point is unsuitable**, e.g., reading async data too early even though the spec allows an update delay.

Investigation must identify which case applies using logs, requirements, and controlled experiments. “Rerunning until pass” changes only report status; it does not prove risk has been addressed.

## 10. How Rare Defects Affect Coverage and Handoff Decisions

Suppose a test suite has 100 cases and all 100 pass, yet **none tested a full class**. There is no basis to conclude boundary logic is right. Likewise, passing once under light load does not prove safety under concurrent requests.

Read metrics in proper context:

| Metric | What it tells you | What it does NOT prove |
| --- | --- | --- |
| **Test pass rate** | Proportion of passing tests in that specific set and run | Does not prove untested scenarios work |
| **Statement/branch coverage** | Which code or branches executed | Does not ensure boundary values, oracles, or postconditions were checked |
| **Requirement coverage** | Requirements linked to testing activities | Does not prove every condition of a requirement was tested deeply enough |
| **Risk coverage** | Extent to which critical scenarios are verified with solid evidence | Does not eliminate possibility of unknown defects |
| **Observed reproduction frequency** | Failures observed across tests under defined conditions | Not automatically the failure probability across all production users |

### 10.1. Using risk to select tests effectively

Risk analysis combines **likelihood of hitting trigger conditions** with **impact if a failure occurs**; this is a qualitative or quantitative assessment grounded in project data, not a number extrapolated from just a few runs.

Example:

| Risk | Likelihood in context | Potential impact | Priority testing |
| --- | --- | --- | --- |
| Wrong operator at capacity | Easy to trigger as class fills | Over-capacity confirmations requiring manual cleanup | Boundary tests at unit and API |
| Contention of two requests on last seat | Can occur when registration opens | Exceeds capacity, data and messaging mismatch | Integration/concurrency tests with postconditions |
| Cache shows stale seat availability | Depends on async updates | Users misled into thinking seats remain | E2E and consistency-contract checks |
| Registration close-time skew | Concentrated around day/expiry rollover | Registrations accepted outside allowed window | Time/time-zone and configuration tests |

If a failure is rare yet can cause financial loss or broken access control, **testing priority can still be high**. Conversely, common cosmetic issues with low impact may rank behind critical business conditions.

### 10.2. When is there enough basis to say “ready for release”?

The team should retain evidence for **the exact release build**, including:

1. High-risk boundary and state conditions have been tested at appropriate levels.
2. Critical defects are fixed or have risk-acceptance sign-off from authorized owners.
3. Regression tests confirm defect fixes did not break related functionality.
4. Test data, environment, configuration, version, and testing limits are clearly documented.
5. Post-release monitoring can detect conditional failures should they still occur.

**Verification** checks that the implementation obeys acceptance criteria, including boundaries. **Validation** confirms those criteria truly serve user needs. An all-green test suite does not replace clarifying policies and assessing business impact.

## 11. Applied Exercises

### Exercise 1 — Explain why the same defect sometimes causes no failure

Function `can_register` contains `<=` instead of `<`. A tester runs two inputs with capacity 30:

- Run A: confirmed seats is 29.
- Run B: confirmed seats is 30.

**Question:** Why is Run A right while Run B fails, even though both run the exact same code version? Identify which RIPR condition creates the difference.

**Reference answer:** Both reach the expression. At 29, `29 <= 30` and `29 < 30` are both true, so there is no infection. At 30, the faulty expression returns `True` while the rule requires `False`, so infection occurs. If the layer below accepts and persists another registration, the discrepancy propagates into a failure; a proper assertion reveals it.

### Exercise 2 — Test passes yet data is wrong

An API returns HTTP 200 after accepting two users into the single remaining seat; the test checks only that latency is under one second and the HTTP status is 2xx.

**Question:** Does the passing test mean there was no failure? State at least two checks to add.

**Reference answer:** No. A business failure occurred if two registrations were confirmed exceeding capacity. The test must check that actual confirmed registrations **do not exceed capacity**, and only **one** of the two competing requests succeeded (or per the system’s booking contract). It should also verify response messages and post-transaction data consistency.

### Exercise 3 — Analyze a hard-to-reproduce bug

A product reports “infrequent duplicate registrations”. Ten manual attempts fail to reproduce; the initial report happened when many users interacted simultaneously at class opening.

**Question:** Propose at least four pieces of information to record and one test setup likely to expose the cause.

**Reference answer:** Record build/instance, before/after seat count, class/registration IDs, request order and timestamps, concurrent request count, logs/correlation IDs, configuration, and responses. Build an isolated test environment, set the class to one seat left, and synchronize two requests so both read state before writing; then verify record count and responses. Failing to reproduce in 10 manual tries merely describes the limitation of that test.

### Exercise 4 — Interpreting quality metrics

A team reports “100% branch coverage and 100% test pass”, yet has no test with `confirmed_seats == capacity`.

**Question:** What risks remain and what should be added?

**Reference answer:** The test suite may have traversed both `True/False` outcomes without ever checking the exact threshold where `<=` differs from `<`. Add boundary tests right at the limit and postcondition checks that no extra registration is created; if concurrent processing exists, add contention tests at the last seat.

## 12. Short Checklist for “Intermittent” Bugs

- [ ] Identify the **expected behavior** from requirements and **at which boundary** the actual failure occurs.
- [ ] Find data/paths that **reach** the suspected defect location.
- [ ] Compare intermediate states to see whether **infection** occurs.
- [ ] Trace discrepancies across layers to find where **propagation** is blocked or spreads.
- [ ] Inspect the oracle, assertions, and logs to ensure tests can **reveal** the failure.
- [ ] Record pre-run state, build, configuration, timestamps, ordering, and thread count.
- [ ] Add boundary, state, integration, or concurrency tests according to risk.
- [ ] Rerun the exact reproduction and regression tests after fixing; save evidence tied to the version.
- [ ] Assess residual risk when making release/handoff decisions.

---

## Remember

A **defect existing in an artifact** does not mean **every run produces a failure**: a run may not reach the faulty code, may not encounter data causing an infected state, may have the discrepancy blocked before output, or may experience a failure that tests fail to detect. To improve detection, start from **requirements and risks**, actively construct **trigger conditions**, verify **postconditions and side effects**, and preserve complete **environment and execution evidence**. Test counts or pass rates are meaningful only when you know **what was actually tested and what could still be missed**.
