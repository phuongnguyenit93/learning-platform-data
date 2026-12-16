# Black-Box, White-Box, and Experience-Based Design

Test design is the process of transforming requirements, business rules, and risks into executable and evaluable tests. A good test case clearly defines initial conditions, input data, actions, expected results, and the requirement or risk it verifies. Design quality is not measured by test case count alone, but by the ability to detect critical defects with well-justified coverage scope.

The three common approaches are **black-box design**, **white-box design**, and **experience-based design**. Each views the system from a different information source. Black-box focuses on specified behavior; white-box focuses on internal structure; experience-based leverages tester knowledge, defect history, and easily overlooked situations. All three can be combined within the same project or even within the same group of test cases.

After this lesson, learners can:

- Distinguish the three approaches and choose the right one for testing objectives.
- Use equivalence partitioning, boundary value analysis, decision tables, and state transitions for black-box test design.
- Read control structures and data flows for white-box test design.
- Purposefully apply error guessing, checklists, and exploratory testing.
- Combine techniques, prioritize by risk, and trace test cases back to requirements.

## 1. Where Do the Three Approaches View the System From?

| Approach | Design Basis | Core Question | Most Useful When |
|---|---|---|---|
| Black-box | Requirements, specifications, business rules, API contracts, and observable behavior | Given these inputs and states, what must the system do? | Functional, API, integration, acceptance testing, and verifying business rules |
| White-box | Source code, detailed design, control flow, and data flow | Which statements, branches, conditions, or paths need to be executed? | Unit testing, component testing, complex logic, and high-risk branches |
| Experience-based | Domain knowledge, testing experience, past defects, heuristics, and observations during trial runs | What could go wrong even if specifications or current suites do not mention it? | Incomplete requirements, complex products, hard-to-predict bugs, and exploratory testing |

### 1.1. Black-Box Design

Testers view the system as a box taking inputs and producing outputs. They do not need to know how source code is written to derive behaviors to verify. Information sources can be requirement documents, user stories, acceptance criteria, business rules, API contracts, or UI descriptions.

For example, the requirement "after five consecutive wrong password attempts, the account is locked for 15 minutes" enables designing test cases from failed attempt count, account status, and login attempt timestamp. Testers can verify behavior through the UI or API without knowing whether the system stores the counter in memory, a database, or a separate service.

The advantage of black-box is staying close to the user perspective and requirements. This approach uncovers gaps in functionality, data, business rules, and inter-system contracts. Its limitation is that a test suite with right output results might still never traverse a critical code branch. Hence, black-box testing alone does not prove internal structure is adequately covered.

### 1.2. White-Box Design

Testers use knowledge of internal structure to construct suitable data and execution paths. They may inspect source code, design diagrams, branching conditions, loops, function calls, and how data is created, modified, or used.

For example, login code has branches handling non-existent accounts, currently locked accounts, expired locks, wrong passwords, and correct passwords. White-box design aims to execute those branches and check their effect on the failure counter as well as the unlock timestamp.

White-box helps uncover unexecuted branches, wrongly handled conditions, improperly updated variables, or defects appearing only along a specific execution path. However, achieving high code coverage does not mean the feature meets requirements properly. A test can run through every statement while still failing to verify the right business result, message, or user experience.

### 1.3. Experience-Based Design

Testers use knowledge and judgment to identify situations likely to trigger defects. Experience sources can include past production incidents, user understanding, technology quirks, requirement ambiguities, or unusual behavior observed while exploring the product.

For example, beyond valid and invalid login cases stated in requirements, a tester might try sending two wrong-password requests nearly simultaneously, changing client timezone, resubmitting a request after hitting browser back, or entering a username with leading and trailing spaces. Such situations often expose concurrency, time-handling, data-normalization, or session-management bugs.

The strength is uncovering issues that specifications failed to anticipate. The limitation is dependence on the tester's skill and perspective; without recording hypotheses, data, and results, repeating or handing over tests becomes hard. Therefore, experience must be turned into checklists, exploration notes, and regression tests when defects are found.

The three approaches are neither three quality tiers nor three separate toolsets. An automated test can be black-box if it checks only an API contract; a manual test can be white-box if the tester intentionally chooses data to exercise a specific branch. Classification depends on the **basis used to design the test**, not on whether it runs manually or automatically.

## 2. Using a Common Requirement to Design Tests

Consider an illustrative login feature. The rules for this example are explicitly assumed as follows:

1. A user with a valid account entering the correct password logs in successfully.
2. Each wrong password attempt increments the consecutive failure counter.
3. When the fifth failed attempt occurs, the account is locked for 15 minutes.
4. During the lock period, all login attempts are rejected, even with the correct password.
5. When current time is greater than or equal to `lockedUntil`, the lock has expired and the user can log in again.
6. Successful login resets the failure counter to 0.
7. Non-existent usernames and wrong passwords for existing accounts return the same public error message to avoid disclosing whether an account exists.

In this example, `failedAttempts` is the consecutive wrong attempts prior to the current attempt; `lockedUntil` is the lock expiration timestamp, or null if the account is not locked. Expiration timestamps are evaluated against the server clock. This rule gives test cases clear outcomes, especially exactly at `lockedUntil`.

## 3. Black-Box Design from Required Behavior

Black-box design usually starts by analyzing inputs, states, and observable outputs. Not every technique needs to be applied to every feature. Choose techniques matching the shape of the rules: data with equivalent groups uses partitioning; thresholds use boundary checks; combined conditions use decision tables; states and state-changing events use state transition testing.

### 3.1. Equivalence Partitioning

Equivalence partitioning divides an input domain into groups where values in the same group are expected to be handled identically. Rather than trying every value, testers pick one or a few meaningful representatives in each group. Distinguish valid and invalid partitions; for rules with multiple data dimensions, each dimension can have its own partitions.

For the login feature, partitions can be defined as follows:

| Data Dimension or State | Typical Equivalence Partitions | Verification Direction |
|---|---|---|
| Username | Existing account; non-existent account; empty; invalid format | Verify account handling and appropriate message |
| Password | Correct; wrong; empty; containing Unicode or whitespace | Verify authentication and specified normalization rules |
| Lock state | Not locked; currently locked; lock expired | Verify decision to allow or reject login |
| Failure counter prior to attempt | 0 to 3; equal to 4; already in locked state | Verify counter increment and when lock triggers |

Do not assume every value in a partition behaves identically if another rule alters the outcome. For instance, the correct password on a currently locked account must still be rejected per rule 4. Therefore, the "correct password" partition must be combined with account state partitions when designing test cases.

Equivalence partitioning reduces the volume of data to test, yet does not replace boundary value analysis. Off-by-one defects frequently reside right on the border between two partitions.

### 3.2. Boundary Value Analysis

Boundary value analysis focuses on values at, immediately below, and immediately above boundaries. This technique is especially useful when rules have count limits, lengths, sizes, durations, or attempt caps.

For the requirement locking after five failed attempts, the counter has a boundary at 5. Important cases include:

- Prior to the current attempt there are 3 failures; another wrong entry makes it the 4th: account is not yet locked.
- Prior to the current attempt there are 4 failures; another wrong entry makes it the 5th: account must be locked.
- When locked, attempting login at `lockedUntil - 1` smallest supported time unit: still rejected.
- Attempting exactly at `lockedUntil`: lock has expired under rule `now >= lockedUntil`.
- Attempting after `lockedUntil`: login can succeed if credentials are valid.

Time units must match system precision. If the application stores timestamps down to milliseconds, you can test `T - 1 ms`, `T`, and `T + 1 ms`. If the system only supports second-level precision, use seconds as the unit. Avoid writing a vague boundary like "nearly 15 minutes".

For two-sided bounds, such as an input field accepting lengths from 8 to 64 characters, typical values are 7, 8, 9, 63, 64, and 65 characters. For one-sided thresholds, test immediately below, at, and immediately above the threshold. Boundary values must come from the specification, including whether limits are inclusive.

### 3.3. Decision Tables

Decision tables represent combinations of conditions and corresponding actions. This technique fits when outcomes depend on multiple business conditions, especially when precedence order among conditions matters.

The table below uses these conditions: account exists, account is currently in lock period, password is correct, and failure counter before the current attempt equals 4. A dash "—" means that condition does not affect the rule in that column.

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| Account exists? | No | Yes | Yes | Yes | Yes |
| Currently in lock period? | — | Yes | No | No | No |
| Password correct? | — | — | No | No | Yes |
| Counter prior to attempt equals 4? | — | — | No | Yes | — |
| **Expected action** | Reject, generic message | Reject | Increment counter, not locked | Increment counter and lock 15 min | Log in, reset counter to 0 |

The table shows the active-lock condition is evaluated before the password. When an account is locked, even the right password does not succeed. Rules R3 and R4 split at the counter threshold: R3 has not reached the threshold, while R4 creates the fifth wrong attempt.

When building decision tables for real requirements, check for missed combinations, impossible combinations, and conditions that can be collapsed. Do not create one column for every binary combination if many combinations are invalid or lead to the exact same action. However, collapsing must be justified by rules and must never drop risky cases.

### 3.4. State Transition Testing

State transition testing views the system as a set of states and events that change state. A test case checks the initial state, event, next state, and observable outcome. This technique is useful for login, carts, orders, payments, subscriptions, sessions, and approval workflows.

For the login example, two main states can be modeled:

- `ACTIVE`: account is not inside a lock period.
- `LOCKED`: current time is less than `lockedUntil`.

| Current State | Event / Condition | Next State | Expected Result |
|---|---|---|---|
| ACTIVE | Correct password | ACTIVE | Login succeeds, counter reset to 0 |
| ACTIVE | Wrong password, updated failure count < 5 | ACTIVE | Rejected, counter incremented |
| ACTIVE | Wrong password, updated failure count == 5 | LOCKED | Rejected, `lockedUntil` set to now + 15 minutes |
| LOCKED | Login attempt before `lockedUntil` | LOCKED | Rejected, authentication fails |
| LOCKED | Current time >= `lockedUntil` | ACTIVE | Lock expired; continue processing credentials |

Condensed state diagram:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ACTIVE: Correct login / reset counter = 0
    ACTIVE --> ACTIVE: Wrong password, failures < 5
    ACTIVE --> LOCKED: 5th wrong password
    LOCKED --> LOCKED: Attempt before lockedUntil
    LOCKED --> ACTIVE: now >= lockedUntil
```

To test more thoroughly, examine coverage of each state, each transition, and transition sequences. Testing each state once is not enough: bugs can lie in a specific transition or in event ordering. For example, the system might handle `LOCKED` properly right after locking yet fail once the lock duration expires.

### 3.5. From Techniques to Executable Test Cases

Black-box techniques produce situations to check. When turning them into test cases, explicitly record data and pre-run state so others can reproduce results.

| ID | Requirement | Primary Technique | Preconditions and Data | Expected Result |
|---|---|---|---|---|
| TC-LOGIN-001 | R1, R6 | Equivalence partitioning | Valid account; counter is 2; enter correct password | Login succeeds; counter resets to 0 |
| TC-LOGIN-002 | R2 | Equivalence partitioning | Valid account; counter is 3; enter wrong password | Rejected; counter becomes 4; not locked |
| TC-LOGIN-003 | R2, R3 | Boundary values, decision table | Valid account; counter is 4; enter wrong password | Rejected; counter becomes 5; `lockedUntil` equals current time + 15 minutes |
| TC-LOGIN-004 | R4 | Decision table, state transition | Account locked; enter correct password before `lockedUntil` | Rejected; state remains `LOCKED` |
| TC-LOGIN-005 | R5 | Boundary values, state transition | Account locked; current time equals `lockedUntil`; enter correct password | Lock expired; login succeeds; counter resets to 0 |
| TC-LOGIN-006 | R5 | Boundary values, state transition | Account locked; current time after `lockedUntil`; enter wrong password | Lock expired; new failure counts as first attempt, counter becomes 1 |
| TC-LOGIN-007 | R7 | Equivalence partitioning | Attempt with non-existent username | Public message matches existing-account wrong-password case |
| TC-LOGIN-008 | R4, R5 | Boundary values | With each locked-account setup run independently, enter correct password at `lockedUntil - 1 ms`, `lockedUntil`, or `lockedUntil + 1 ms` if millisecond precision is supported | Rejected before milestone; login succeeds at and after milestone |

The test cases above are design examples, not the complete test suite needed for a real authentication system. During implementation, add real requirement IDs, environment, test accounts, time-control setup, and execution results. If a test case verifies multiple rules, record all related IDs for bidirectional traceability.

## 4. White-Box Design from Internal Structure

White-box design begins after understanding control flow and how data changes. The objective is not merely making code run, but picking data that executes important branches and verifies state after each path.

Example pseudocode for login logic:

```text
function login(user, password, now):
    if user is null:
        return genericFailure

    if user.lockedUntil is not null and now < user.lockedUntil:
        return genericFailure

    if user.lockedUntil is not null and now >= user.lockedUntil:
        user.failedAttempts = 0
        user.lockedUntil = null

    if password does not match user.passwordHash:
        user.failedAttempts = user.failedAttempts + 1

        if user.failedAttempts >= 5:
            user.lockedUntil = now + 15 minutes
            return genericFailure

        return genericFailure

    user.failedAttempts = 0
    return success
```

This pseudocode illustrates verification points, not a complete secure implementation. In a real system, password verification, counter persistence, and lock timestamp updates must be implemented safely, atomically, and consistently with the architecture.

### 4.1. Statement Coverage

Statement coverage measures the percentage of executable statements run at least once. If a statement updating the counter has never run, the test suite has not covered that statement.

This metric helps spot unexecuted code segments, though it does not prove all condition outcomes were tested. A test can execute statements inside an `if` branch without ever exercising the `else` branch.

### 4.2. Branch or Decision Coverage

Branch coverage checks whether each outcome of control decisions has executed. For an `if` statement, typically at least one true evaluation and one false evaluation are needed. In the login example, data is needed to go through both outcomes of decisions such as `user is null`, active lock condition, and password match/mismatch.

Branch coverage generally gives better signal than statement coverage because it forces testing both directions of a decision. Still, it does not guarantee every combination of sub-conditions was tested.

### 4.3. Condition Coverage and MC/DC

Condition coverage requires every atomic condition inside a logical expression to take both true and false values at least once. Consider the expression:

```text
user.lockedUntil is not null AND now < user.lockedUntil
```

The expression has two sub-conditions. The test suite needs cases making the first sub-condition true and false, as well as the second sub-condition true and false in appropriate evaluations. Because programming languages can use short-circuit evaluation, design data carefully so the trailing condition actually gets evaluated.

MC/DC (Modified Condition/Decision Coverage) requires proving each sub-condition can independently alter the whole decision's outcome while remaining conditions are held appropriately. This technique is used in domains with strict assurance requirements. It takes more effort than standard branch coverage and should be applied per project domain standards.

Branch coverage and condition coverage are not interchangeable. A decision with multiple sub-conditions can have traversed both true and false branches while one sub-condition has never taken a particular value.

### 4.4. Path Coverage and Data-Flow Coverage

Path coverage examines branch sequences from entry point to exit point. For programs with many conditions, loops, or recursion, path counts can explode or even become infinite. Therefore, scope must usually be bounded by critical paths, basis paths, or specific risks rather than claiming every path was tested.

Data-flow testing focuses on where variables are assigned values and where they are used. In the login example, track `failedAttempts` being initialized, incremented after a wrong password, reset to 0 after successful login or lock expiration, and then used to decide account locking. A defect can occur when one path forgets to reset the counter or reads a stale value.

If real code contains loops, pick data to run the loop zero times, once, multiple times, and near appropriate limits. Do not try testing every iteration count if the input domain is huge; pick cases likely to expose loop termination bugs, iterator updates, or limit handling.

### 4.5. Writing Tests from Code Branches

A white-box test suite for the logic above can include:

| Structural Target | Suggested Data | What to Verify |
|---|---|---|
| Non-existent account branch | `user = null` | Function returns generic failure without accessing properties on null object |
| Currently locked branch | `lockedUntil` non-null; `now < lockedUntil` | Function rejects before checking password |
| Lock expired branch | `lockedUntil` non-null; `now >= lockedUntil` | Counter resets, `lockedUntil` clears, then credentials are processed |
| Wrong password below threshold branch | Wrong password; post-increment counter is 1 to 4 | Counter increments exactly once; lock not set |
| Wrong password at threshold branch | Wrong password; prior counter is 4 | Counter becomes 5; lock timestamp set accurately |
| Correct password branch | Correct password; account no longer locked | Returns success and resets counter to 0 |

For stable time testing, allow tests to control the clock via a fake clock or a `now` parameter in an appropriate logic layer. Avoid relying on live wall-clock time because results become flaky and hard to reproduce. Counter and lock updates must also be tested under concurrency if multiple requests can arrive at once.

Coverage metrics are evidence of which structural parts executed, not independent proof of correctness. A test can achieve high branch coverage while only asserting no exception was thrown, even as business results stay wrong. Always verify both state and expected output.

## 5. Experience-Based Design

Experience helps extend tests beyond cases derived directly from requirements or source code. This approach is particularly valuable when documentation is incomplete, products integrate many components, or defects depend on environment and real-world usage.

### 5.1. Error Guessing

Error guessing uses system knowledge and past bug experience to craft defect-exposing scenarios. For login, hypotheses may include:

- Two concurrent wrong-password requests might cause the counter to increment only once or skip locking on the fifth try.
- Two application servers with clock skew might unlock accounts early or late.
- A user retrying due to slow network might inadvertently increment the counter multiple times.
- Usernames with spaces, mixed case, or Unicode characters might be normalized inconsistently between registration and login.
- A user with an existing valid session might keep operating after account lock if session policy is undefined.
- The counter might fail to reset after a successful login, or wrongly reset when another request fails.
- Error messages, status codes, or response timings might disclose whether an account exists.
- Counters might be lost upon app restart or when requests route to another server.

Each hypothesis should be turned into a test with conditions, actions, and expected results. If no requirement defines the outcome, log it as a question to clarify or a risk to evaluate; do not treat tester assumptions as product rules.

### 5.2. Checklist-Based Testing

Checklists gather commonly overlooked items so testers review consistently. A login checklist might cover:

- Empty, malformed, oversized data, whitespace, and non-ASCII characters.
- Correct/wrong passwords, case sensitivity, and data normalization per specification.
- Counter thresholds before, at, and after lock.
- Timestamps immediately before, exactly at, and after lock expiration.
- Repeated submission, concurrent requests, dropped connections, and retries after network errors.
- States after successful login, after locking, and after lock expiration.
- Account enumeration risks via response content, error codes, or processing timing.
- Logging, event tracking, and sensitive data protection.

Checklists should be tailored to the product and updated when new defects emerge. An overly generic list lets testers tick items off without checking specific conditions. Add concrete data or observable questions for each critical item.

### 5.3. Exploratory Testing

Exploratory testing combines product learning, test design, and test execution in a single activity. The tester does not merely step through a fixed test list; the outcome of each action informs the next exploratory step.

An exploratory session should have a specific goal or charter, e.g., "Explore account-lock consistency under repeated and concurrent login attempts". During that session, the tester:

1. Defines scope, duration, and environment.
2. Prepares accounts, data, and ways to observe the counter or lock events.
3. Tries varying action sequences, logging data, timestamps, and outcomes.
4. Adjusts exploration direction based on abnormal signals.
5. Records bugs, evidence, open questions, and cases needing retest.
6. Turns confirmed bugs into repeatable regression tests.

Exploration notes should be concrete enough for others to reproduce: build version, environment, test accounts, data, action sequence, actual results, and evidence. This preserves exploratory value while supporting traceability and knowledge sharing.

## 6. Combining the Three Approaches by Risk

No single technique guarantees finding all defects. Start from requirements and risks, then add structural and experience-based perspectives.

A practical workflow may include:

1. **Clarify requirements:** identify inputs, outputs, states, thresholds, exceptions, and undecided points. Record assumptions needing confirmation.
2. **Black-box design:** use equivalence partitioning for data groups, boundary values for thresholds, decision tables for condition combinations, and state transitions for stateful workflows.
3. **Inspect structure:** collaborate with developers or read code within appropriate scope to spot critical branches, compound conditions, and state variables needing checks.
4. **Supplement with experience:** review past bugs, checklists, integrations, concurrency, timing, resilience, and unusual usage patterns.
5. **Prioritize by risk:** focus first on defects with high likelihood and heavy impact, such as bypassing account lock, wrongly locking out users, or leaking credentials.
6. **Trace and update:** link requirements, risks, techniques, test cases, runs, and defects. When requirements or code change, identify test cases needing review.

A simple matrix can guide testing direction:

| Risk | Black-Box | White-Box | Experience-Based |
|---|---|---|---|
| Locking at wrong threshold | Test 4th and 5th wrong attempts | Check `failedAttempts >= 5` branch | Look for duplicate or concurrent counter increments |
| Unlocking at wrong time | Test before, at, and after `lockedUntil` | Check both time-comparison branches | Check clock skew, timezones, and time across servers |
| Counter fails to reset | Log in successfully after some wrong attempts | Track assignments and uses of `failedAttempts` | Try multiple sessions or concurrent incoming requests |
| Account enumeration | Compare responses of existing vs. non-existent accounts | Inspect error-return paths and response payloads | Observe timing, log, and UI behavior differences |

Priority can be evaluated by likelihood and impact. A rare bug that still allows bypassing account protection can warrant high priority. Clearly document evaluation rationale instead of using a risk score without explaining its meaning.

## 7. Traceability and Test Case Quality Management

Test design is useful only when the team knows what each test verifies and the impact of requirement changes. A traceability chain typically looks like:

```text
Requirements / Business Rules
          |
          v
Risks and Conditions to Verify
          |
          v
Selected Design Techniques
          |
          v
Test Case (preconditions, data, steps, results)
          |
          v
Execution Runs, Evidence, and Related Defects
```

Each test case should include at minimum:

- **ID and objective:** unique ID and what to verify.
- **Requirement/risk link:** requirement ID, acceptance criteria, or related risk.
- **Design technique:** partitioning, boundary values, decision table, state transitions, branch coverage, error guessing, or a combination.
- **Preconditions:** system state, account data, and permissions needed prior to running.
- **Input data:** specific values, including timestamp or initial state if applicable.
- **Execution steps:** ordered actions to enable reproduction.
- **Expected result:** outputs, data state, and side effects to verify.
- **Priority and evidence:** importance level, run result, logs, or appropriate screenshots.

Bidirectional traceability is essential. From a requirement, the team must be able to find the test cases verifying it. From a test case, the team must know why it exists. When a requirement is modified or removed, these links locate tests to update; when a defect is found, links identify design gaps.

Do not equate test case count with coverage. A single test case might cover multiple requirements while still missing a vital boundary. Conversely, many nearly identical test cases inflate maintenance cost without improving defect detection. Evaluate data independence, differentiation in expected results, and the risk each test covers.

## 8. Common Misconceptions

**"Black-box is manual testing, white-box is automated testing."** This classification is wrong. The distinction lies in the information source used to design the test, not the execution method.

**"Achieving 100% statement coverage means zero bugs remain."** Statement coverage only shows statements executed. It does not prove all branches, condition combinations, boundary data, or business outcomes are correct.

**"We can test every input combination."** With multiple data dimensions, combinations grow rapidly. Partitioning, boundary values, decision tables, combinatorial techniques, and risk prioritization select purposeful representative sets.

**"Error guessing is random guessing."** Error guessing must rest on grounded hypotheses. Each trial should have an objective, data, and outcomes to observe; valuable findings must be documented and re-verified.

**"One technique suits every requirement."** Numeric thresholds fit boundary values; combined business conditions fit decision tables; stateful workflows fit state transitions. Match techniques to problem structure.

**"A passing run means a valid test."** A test truly passes only when actual results match expected results and related states are verified. Without a clear oracle, reliable conclusions cannot be drawn.

## 9. Knowledge Self-Check

1. A requirement sets shipping fee to 0 when an order reaches a value threshold. Which technique helps select values immediately below, at, and immediately above the threshold? Why?
2. An order workflow has states `NEW`, `PAID`, `SHIPPED`, and `CANCELLED`. Why is checking each state once insufficient to test the workflow?
3. Source code has an expression with three sub-conditions. Does branch coverage automatically prove each sub-condition took both true and false values?
4. Name two error-guessing hypotheses for the login feature that requirements did not explicitly describe.
5. If a test case is designed from acceptance criteria, runs via automated code, and checks only API responses, which approach does it belong to?

**Suggested answers:**

1. Use boundary value analysis, because defects often occur at borders due to wrong comparison operators or off-by-one errors.
2. Transitions and transition sequences must be tested; the system might behave correctly inside each state yet permit an invalid transition.
3. No. Branch coverage checks decision outcomes; condition coverage requires each atomic condition to evaluate both true and false, while MC/DC verifies each condition's independent effect on the decision.
4. Examples: two concurrent failed requests update the counter inconsistently; server clock skew causes early account unlocking.
5. Black-box, because the test was designed from observable behavior and contracts; automation does not change the classification.

## 10. Key Takeaways for Design

- Start from verifiable requirements and rules; clarify ambiguities before turning them into expected results.
- Use black-box to verify behavior, white-box to verify structure and data flow, and experience to uncover undescribed risks.
- Pick techniques matching rule characteristics: data groups, thresholds, condition combinations, or states.
- Specify concrete data, preconditions, and oracles so tests are reproducible.
- Prioritize by risk and maintain links across requirements, test cases, runs, and defects.
- Use coverage metrics to spot gaps while evaluating business results and the practical value of each test.
