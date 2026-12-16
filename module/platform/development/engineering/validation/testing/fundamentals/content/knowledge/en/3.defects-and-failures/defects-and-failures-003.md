# Defects in Requirements, Design, Source Code, and Configuration

A user books two tickets but receives confirmation for three. An expired reservation continues to hold seats. An API returns another customer’s details. Symptoms like these often make us jump straight to “a bug in the code”. However, erroneous behavior can stem from **incomplete requirements**, **flawed state-handling design**, **source code implementing a rule wrongly**, or **environment configuration differing from expectations**. Worse yet, a single symptom can arise from multiple causes combined.

In the **Defects and Failures** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**, this lesson focuses on answering three questions: *which kind of work product does a defect reside in; how can it produce a failure; and how do testers detect, describe, and help prevent it?* Understanding the layers where defects appear helps learners apply error, defect, and failure; verification and validation; test case design, environment setup, choosing test levels, and risk-based defect reporting.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish human **error**, work-product **defect**, and runtime **failure**.
2. Identify common defect patterns in **requirements**, **design**, **source code**, and **configuration**, even before running the software.
3. Explain why **where a failure appears**, **where a defect resides**, and **where the defect was injected** can differ.
4. Select appropriate reviews, static analysis, test cases, and test levels for each layer.
5. Design tests with **preconditions – actions – expected result – actual observation**, while distinguishing a missing oracle from a verified failure.
6. Write reproducible bug reports, participate in root cause analysis, and verify fixes without unsubstantiated blame.

## 1. A Defect Is Not Just a Wrong Line of Code

In software testing, a **defect** (also commonly called a *fault* or *bug* depending on context) is an omission, discrepancy, or inconsistency in a **work product** that can prevent the product from meeting requirements or intended use. Work products include requirements documents, design models, source code, data, and configuration—not limited to programming files.

Three foundational concepts to keep separate:

| Term | Meaning | Example |
| --- | --- | --- |
| **Error – human mistake** | Wrong action, decision, or judgment during software work | Analyst misunderstands “at most four tickets” as “fewer than four tickets” |
| **Defect – flaw** | Something wrong or missing introduced into a document, design, code, config, etc. | Documentation or code condition rejects requests for exactly four tickets as well |
| **Failure – erroneous runtime behavior** | System executes and behaves differently from the defined right behavior | User books four valid tickets yet receives a rejection message |

A simple causal diagram:

~~~mermaid
flowchart LR
    A["Human mistake (error)"] --> B["Flaw in work product (defect)"]
    B --> C["Trigger condition at runtime"]
    C --> D["Observable failure"]
    D --> E["Consequence for users / operations"]
~~~

The diagram helps visualize a possible chain, **not that every error necessarily creates a defect or every defect always causes a failure**. A wrong boundary condition in code can exist for months before anyone supplies the data that triggers it. A test can also fail due to misconfigured setup data or a buggy test script; thus observing **test FAIL** is not enough to prove the defect lies in the product.

**Easy distinction example:** confirmed requirement states “at most four tickets per booking”, source code uses `quantity >= 4` to block. The programmer picks the wrong operator (error), the expression `>= 4` is the defect, and when a customer books exactly four tickets and gets blocked, that is a failure. Rejecting a five-ticket request is valid behavior; testing the wrong condition will not trigger this defect.

### 1.1. Where does a defect reside, when was it injected, and where does it manifest?

Distinguish three locations/moments often conflated:

- **Point of injection/origin** (*injection/origin*): which step first turned the wrong decision or description into a work product? For instance, misunderstanding the ticket limit happened during requirements analysis.
- **Location of existence** (*location*): where does the wrong item currently sit? It may be in documentation, design rules, code conditions, configuration, or multiple places.
- **Place of manifestation** (*manifestation*): where do users or tests see the erroneous behavior? For instance, the UI shows “cannot book”, the API returns a rejection, or the database holds the wrong seat count.

A defect in a document can **propagate** into diagrams, code, and test oracles. Fixing only the code condition without fixing acceptance criteria, docs, and dependent tests creates new inconsistencies. Conversely, a UI failure can originate from backend service configuration; the UI is merely where it manifests.

### 1.2. Not every difference is a defect

Before declaring a defect, check:

1. **Does expected behavior have a trustworthy source?** E.g., acceptance criteria, approved spec, API contract, business rules.
2. **Is the expected source still the right version?** Rules can intentionally change between releases.
3. **Is the difference within committed scope?** An unrequested feature may be an enhancement proposal, not automatically a bug.
4. **Are test conditions valid?** Wrong account, data, timing, and environment can render results inconclusive.

An unclear requirement is a **requirement quality issue to resolve**. If no rule specifies how to round monetary amounts, do not assume it should round up and file a defect against rounding down. Record a **clarification question/request** or an inconclusive test result, then update the oracle.

## 2. Four-Layer Overview of Where Defects Appear

| Layer | Key work products | Common defects | Typical detection methods |
| --- | --- | --- | --- |
| **Requirements** | User stories, business rules, acceptance criteria, quality contracts | Missing conditions, ambiguity, contradiction, wrong goal, untestable statements | Requirements review, counterexamples, decision tables, stakeholder confirmation |
| **Design** | Architecture, data models, state models, communication flows, security design | Race conditions, incomplete error handling, wrong trust/permission boundaries, data model fails invariants | Design review, state/sequence diagrams, threat modeling, failure-mode analysis |
| **Source code** | Functions, classes, endpoints, queries, event handlers | Wrong operator, off-by-one, conditional bugs, swallowed exceptions, miscalculation, missing auth checks | Code review, static analysis, unit/integration tests, boundary tests, invariant tests |
| **Configuration** | Env vars, feature flags, deployment manifests, service permissions, timeouts, time zones | Wrong value, wrong unit, wrong environment, missing required variable, inconsistent config changes | Config review, schema validation, environment comparison, post-deploy smoke tests |

These four groups are **analytical lenses**; boundaries are not always strictly separated. A faulty authorization policy may be designed at the architecture layer and then materialized into code and IAM configuration. What matters is tracing **which rule is wrong, why, and which artifacts must be fixed**.

## 3. Defects in Requirements: Wrong from the Definition of “Right”

Requirements define what the product must do, under what conditions, and what outcomes are acceptable. If requirements are incomplete or wrong, the implementation team can build **strictly according to the document** and still fail real user needs. Testing then risks yielding false PASS results if it uses the flawed document itself as the oracle without validation.

### 3.1. Common requirement defect types

| Type | Example problematic requirement | Potential consequence | What needs clarifying |
| --- | --- | --- | --- |
| **Ambiguity** | “Notify the customer right after booking” | Stakeholders interpret “right after” as 1 second, 1 minute, or when queue clears | Measurement point, latency threshold, notification channel, exception cases |
| **Omission** | “Hold seats for 10 minutes” without stating what happens on expiry | System might hold seats forever or release seats wrongly | Post-expiry state, seat release, payments currently in flight |
| **Inconsistency** | One doc says max 4 tickets, another says max 5 | Code and tests use different standards | Precedence rules, approved version |
| **Wrong business rule** | Requirement forbids cancellation even though sales policy allows it | Product matches docs yet violates business operations | Confirm with business owner |
| **Untestable** | “Page must be very fast and stable” | Cannot determine PASS/FAIL consistently | Thresholds, load, duration, environment, and measurement method |
| **Missing negative/boundary cases** | States happy path without expired-account condition | Users get unpredictable outputs on unexpected inputs | Error codes, safe behavior, permissions, and input limits |
| **Unspecified non-functional quality** | Specifies viewing tickets without stating access permissions | API might leak other users’ tickets or data | Permitted actors, protected data, and denial conditions |

An ambiguous sentence **does not necessarily** prove the product is wrong; it signals that the **oracle is uncertain**. Confirm with updated documentation, an authorized stakeholder, or official acceptance criteria before concluding.

### 3.2. Testing requirements with concrete questions

Try challenging a requirement with these questions:

- Who is allowed to perform the action? Who is not?
- What happens on minimum, maximum, missing, duplicate, or malformed inputs?
- If actions repeat, run concurrently, or arrive out of order, what must remain invariant?
- If a dependent service is slow, times out, or goes offline, how does the system handle it?
- Are time, time zone, units, and rounding rules specified?
- Are there **observable** acceptance criteria and valid/invalid examples?
- Does the rule fit real user needs and actual business constraints?

Example requirement improvement:

**Before:** “Hold tickets temporarily for a few minutes.”

**After, if business-approved:** “After creating a hold successfully, the system holds the requested tickets for **10 minutes from the server confirmation timestamp**. If payment does not succeed before the expiry timestamp, the hold transitions to `EXPIRED` and seats return to available inventory. Customers cannot confirm payment for an expired hold.”

The improved version allows designing **test cases at 9 minutes 59 seconds, exactly 10 minutes, and after 10 minutes**, while also requiring clear specification for in-flight payments if the feature allows that scenario.

### 3.3. Appropriate detection activities

**Requirements/acceptance criteria review** can uncover omissions before any software runs. Useful thinking tools include equivalence partitioning, boundary values, decision tables, state diagrams, and Given–When–Then examples. For requirements sensitive to money, permissions, or data, bring together product, QA, engineering, operations, and domain specialists.

Example acceptance criterion:

~~~gherkin
Scenario: Accept maximum tickets in a single request
  Given the event has at least 4 available seats
  And the account is authorized to book tickets
  When the customer requests to hold 4 tickets
  Then the system accepts the request if all other conditions are valid
  And available seat count decreases by exactly 4
~~~

This example is an **illustrative behavioral specification**. Permission rules, seat counts, and hold durations must be agreed upon within the product context; do not assume defaults for every ticketing system.

## 4. Defects in Design: Right Rules, Wrong System Structure

Requirements may be clear, yet the design fails to uphold the rules under real conditions. In particular, **state, concurrency, integration, security, and recovery** flaws are often hard to catch when walking through sequential happy paths only.

### 4.1. Example race condition on remaining seats

Suppose an event has **20 seats** and **19 seats are already held or confirmed**. Two customers A and B simultaneously request the last seat.

A fragile design:

~~~text
Request A: reads used seats = 19
Request B: reads used seats = 19
Request A: sees 1 seat left, creates hold successfully
Request B: sees 1 seat left, creates hold successfully
Result: 21 seats held/confirmed, exceeding the 20-seat limit
~~~

This is a **non-atomic check-then-act race**. It can happen even when every individual line of code looks reasonable in a single-user scenario. The design needs a mechanism preserving the invariant “total active holds plus confirmed tickets never exceeds 20”, such as concurrency-controlled transactions, atomic conditional updates, or an architecture-appropriate reservation mechanism. Choosing the exact mechanism depends on the database, distributed system setup, and consistency requirements.

~~~mermaid
sequenceDiagram
    participant A as Customer A
    participant S as Booking service
    participant B as Customer B
    A->>S: Hold 1 last seat
    B->>S: Hold 1 last seat
    Note over S: Both requests read state showing 1 seat left
    S-->>A: Accepted
    S-->>B: Accepted
    Note over S: Violates maximum seat count invariant
~~~

**Testing signal:** a sequential test run 100 times may still miss a race condition. Controlled concurrency conditions, repeated runs with ID logging, observing final state, and checking invariants are needed; testing cannot exhaustively reproduce every interleaving schedule, so design reviews and evidence of protective mechanisms remain necessary.

### 4.2. Other design defect categories

| Category | Example | Analysis and verification direction |
| --- | --- | --- |
| **Incomplete state model** | `PENDING` hold has no transition path to `EXPIRED` on timeout | Draw state diagram, define transitions, events, and invariants |
| **Flawed retry handling** | Flaky network causes two valid payment requests to create two transactions | Design contract-based idempotency and test retries/concurrency |
| **Wrong trust boundary** | Backend relies only on the UI hiding a button to restrict viewing tickets | Review API authorization and send requests using another account |
| **Inconsistent recovery** | Hold saved successfully, but notification failure causes entire flow to look incomplete | Review transactions, retries, final states, and compensation strategies |
| **Insufficient scalability** | Design synchronously calls a slow service on every checkout step | Assess dependencies, timeouts, queues, and load thresholds |
| **Data model fails to enforce rules** | No way to uniquely identify tickets/orders or enforce ownership | Review schema, constraints, and concurrent update cases |

A flawed design can be implemented faithfully according to the design document and still cause failures. Hence, the verification question **“does code match the design?”** is not enough; ask **“does the design satisfy requirements and real-world risks?”**.

### 4.3. Early detection

Conduct reviews of state diagrams, interaction/sequence diagrams, data invariant analyses, error-handling checklists, and access-control assessments. For significant risks, hold “what if...” discussions for disconnects, retries, parallel operations, expirations, permission changes, and incident recovery.

You do not need to wait for a running API to discover that a design lacks an `EXPIRED` state. An accurate state diagram and counterexample questions can expose the gap while it is still on paper.

## 5. Defects in Source Code: Implementation Deviations

At the code layer, rules may already be right in requirements and design yet implemented wrongly. Mistakes commonly appear in conditions, calculations, data operations, authorization checks, exception handling, or library interactions.

### 5.1. Wrong boundary condition

Suppose the confirmed rule is: each booking takes **from 1 to 4 tickets**, inclusive of 1 and 4.

Pseudocode with defect:

~~~python
def is_valid_quantity(quantity: int) -> bool:
    return 1 <= quantity < 4  # Wrong: excludes quantity == 4
~~~

Correct behavior per the rule above:

~~~python
def is_valid_quantity(quantity: int) -> bool:
    return 1 <= quantity <= 4
~~~

Effective test cases focus on the boundary:

| Input | Expected per requirement | What is being verified |
| ---: | --- | --- |
| `0` | Reject | Below minimum |
| `1` | Accept | Right at lower boundary |
| `3` | Accept | Interior representative |
| `4` | Accept | Right at upper boundary, can trigger defect |
| `5` | Reject | Above upper boundary |

These tests rely on preconditions: **enough seats available, account authorized, and all other factors valid**. If an event has only two seats left, rejecting a four-ticket request may be right and does not prove a `< 4` bug. When isolating a defect, control conditions that could produce the same symptom.

### 5.2. Notable code defect categories

| Category | Example | How to test or analyze |
| --- | --- | --- |
| **Off-by-one** | Wrong loop range, using `<` instead of `<=` | Min/max boundaries, parameterized tests |
| **Wrong conditional logic** | Using `OR` instead of `AND`, omitting an authorization check | Decision tables, true/false branches, and key combinations |
| **Type and precision errors** | Using binary floating point for decimal-accurate monetary math | Verify amounts, rounding per spec, large/small values |
| **Missing input validation** | Accepting `null`, negative numbers, malformed strings | Valid/invalid data partitioning |
| **Incomplete error handling** | Swallowing exceptions, reporting success despite failed save | Simulate dependency failures, check both response and final stored data |
| **Wrong async flow** | Not awaiting save result, updating state prematurely | Synchronization tests, eventual consistency, and completion checks |
| **Auth check at wrong layer** | API trusts client-supplied `userId` without verifying ownership | Negative permission tests, server-boundary review |
| **Platform/library assumptions** | Misreading time units or default time zone | Tests against library contract, version, and time zone |

**Code review** and **static analysis** can catch bugs before runtime; **unit tests** verify isolated logic; **integration tests** check interactions and constraints; **system/end-to-end tests** verify user flows. No single level alone proves the whole system is defect-free.

### 5.3. Watch out for bug-coupled oracles

If both product code and test code copy the same wrong expression `quantity < 4`, the test can PASS even though the “maximum four tickets” business rule is violated. Derive expectations from approved acceptance criteria, independent value tables, or explicit invariants.

For example, with the seat rule, an independent invariant is:

~~~text
0 <= confirmed_tickets + active_holds <= event_capacity
~~~

When applying invariants, define **active holds** as currently valid holds and specify how they are counted at a consistent point in time. Do not treat “remaining seats shown in UI” as the sole source of truth if the UI caches or updates asynchronously.

## 6. Defects in Configuration: Code Unchanged, Behavior Still Wrong

An application can run cleanly on a developer’s machine yet misbehave in testing or production due to **config values**, **permissions**, **feature flags**, **dependency parameters**, or **environment variables**. Configuration is part of the system that must be versioned, reviewed, and verified.

### 6.1. Example wrong hold duration

Approved rule: hold seats for **10 minutes from when the hold is successfully created**. The application reads config `HOLD_TTL_SECONDS` in **seconds**.

~~~yaml
# Illustrative right value if application reads seconds:
HOLD_TTL_SECONDS: 600
~~~

Suppose on deployment, the config is set to:

~~~yaml
# Wrong relative to the 10-minute requirement:
HOLD_TTL_SECONDS: 60
~~~

In an environment with value 60, holds expire after one minute even though code computing time from this variable is completely right. A unit test hardcoding TTL = 600 will PASS, whereas a **smoke/integration test against the deployed configuration** will catch the discrepancy.

Another possibility is that configuration docs say “minutes” while code interprets “seconds”. In that case the issue may lie in **the configuration contract and implementation**, so do not blame one side before checking the source of truth.

### 6.2. Common configuration errors

| Category | Illustration | Risk |
| --- | --- | --- |
| **Wrong environment/endpoint** | Staging accidentally calls live payment service | Unintended transactions, corrupted data |
| **Wrong unit/value** | Timeout configured in milliseconds but given a value in seconds | Premature timeouts or overly long waits |
| **Inconsistent feature flags** | Backend enables new flow, client still uses old protocol | State and contract mismatch across layers |
| **Time zone/locale** | Using server local time instead of the agreed rule | Wrong deadlines, displayed schedules, or activation times |
| **Permissions and resources** | Service account has overly broad permissions or lacks required access | Security risk, blocked operations |
| **Missing required config var** | Application silently falls back to an unsafe default | Behavior differs across environments |
| **Version drift** | One node uses old parameters after a rollout | Inconsistent results, failure hits only some requests |

Never place secrets such as tokens, access keys, or passwords in test docs, public logs, or bug reports. When proving a misconfiguration, record **key name, environment, version, and shareable value**, redacting sensitive data.

### 6.3. Treating configuration as a work product

Practices that reduce configuration defects:

1. **Schema-validated config:** types, ranges, units, required values, and startup checks.
2. **Versioning and review:** track config/infrastructure-as-code changes with releases; restrict write access.
3. **Environment isolation:** separate endpoints, accounts, test data, and secrets per environment.
4. **Consistency checks:** compare deployed values against approved baseline configuration; detect drift.
5. **Post-deploy smoke tests:** verify critical paths on the **actual running artifact and configuration**.
6. **Observability and rollback:** record config versions, set alerts, and maintain safe rollback plans for bad deployments.

A local PASS only supports conclusions about **local**, not staging or production-like evidence. Likewise, do not push synthetic data or state-mutating commands into production just to test configuration.

## 7. Running Scenario: Conference Seat Hold System

To compare all four layers in one context, assume business approved these illustrative rules:

- The conference has **20 seats**. Total **confirmed** tickets plus **active valid holds** must not exceed 20.
- Each request can hold **from 1 to 4 tickets**, if enough seats remain and the account is authorized to book.
- Unpaid holds expire **10 minutes after the server confirms hold creation**; expired holds stop occupying seats.
- A successful booking request has a hold ID; the system must maintain consistent seat counts and never confirm beyond capacity.

These rules serve solely as a lesson example. Handling payments already in flight at expiry time, cancellation policy, and error code formats require further specification if tested in detail.

### 7.1. Matrix mapping defects to work-product types

| ID | Layer | Hypothetical defect | Exposure scenario | Possible observation/failure |
| --- | --- | --- | --- | --- |
| **REQ-01** | Requirements | Old requirements doc omitted whether active holds count toward the 20-seat limit | Multiple customers hold and pay at different times | Design/tests interpret differently, risking overselling or over-locking seats |
| **DES-01** | Design | Reading seat count and creating a hold happen in two unprotected operations | Two customers compete for the last seat | Both get confirmed; total tickets exceed 20 |
| **COD-01** | Source code | Validation condition uses `1 <= quantity < 4` | Customer requests exactly 4 tickets when ≥ 4 seats remain | Rejects a valid request |
| **CFG-01** | Configuration | `HOLD_TTL_SECONDS=60` instead of 600 | Hold checked after > 1 minute and < 10 minutes | Hold expires early contrary to rule |

**Important note on REQ-01:** if the old requirement did not specify seat counting, log a **missing requirement** issue and clarify the oracle. Once an updated rule is approved, tests can prove current behavior wrong. You cannot retroactively invent a rule and declare an old version definitely defective without checking the applicable baseline.

### 7.2. Concrete test cases for each category

| Test ID | Objective | Conditions and actions | Oracle/observations to check |
| --- | --- | --- | --- |
| **TC-REQ-01** | Confirm specification is clear enough on seat limits | Review states `HOLD`, `CONFIRMED`, `EXPIRED`; ask questions on concurrency | Standard rules exist for counting seats, states, and expiry; if missing, log a requirement issue |
| **TC-DES-01** | Ensure no more than 20 seats are held | 19 seats used; trigger two simultaneous requests for 1 last seat | At most **one** request accepted; active holds + confirmed ≤ 20 |
| **TC-COD-01** | Verify max ticket boundary | At least 4 seats available; test quantities 0, 1, 3, 4, 5 | Only quantities 1–4 are valid per request limit |
| **TC-CFG-01** | Verify hold duration in deployed environment | Create hold; use reliable test clock/time observation; check before/after 10-minute mark | Hold stays valid before deadline; transitions state/releases seat per rule past deadline; inspect actual config value |

**TC-REQ-01 is primarily a static review activity**, so its output is identifying requirement issues and clarification decisions, not forcing a runtime PASS/FAIL before software exists. Remaining runtime tests must record build, environment, account, data, measurement points, and evidence.

### 7.3. When symptoms look alike, how do you find the right layer?

Suppose a customer’s hold expires after only one minute. At least three hypotheses exist:

1. **Requirements:** the active spec actually states one minute, while the tester is reading an outdated 10-minute doc.
2. **Source code:** code uses the wrong time unit or measures from an earlier timestamp than hold creation.
3. **Configuration:** code correctly uses seconds, but the deployed environment has `HOLD_TTL_SECONDS=60`.

To distinguish them, check the **requirements baseline**, build version, deployed configuration, request timestamps, and states; then design an isolating test. Before evidence is gathered, a bug report should state “hold expired after ~1 minute, contrary to 10-minute criterion” rather than blaming “backend calculates time wrongly”.

Similarly, if seats oversell, the cause could be a design lacking atomicity, an implementation deviating from a sound design, or one node carrying a wrong seat-limit config. **Testing detects and describes the failure; investigation locates the defect and confirms the cause.**

## 8. Detecting Defects at the Right Layer

### 8.1. Static and dynamic testing complement each other

**Static testing** examines work products **without executing the program**: requirements reviews, design walkthroughs, code reviews, static analysis, and manifest checks. It catches errors when they are cheap to fix and prevents propagation. **Dynamic testing** executes the product under defined conditions to observe behavior, compare against an oracle, and find failures.

| Layer | Early detection (static) | Runtime verification (dynamic) |
| --- | --- | --- |
| Requirements | Ambiguity/consistency reviews, decision tables, acceptance criteria | Acceptance tests, user-goal-driven exploratory testing |
| Design | State/sequence diagram reviews, invariants, dependency failure analysis | Integration, concurrency, resilience, security tests |
| Code | Logic reviews, static analysis, lint/type rules, diff inspection | Unit, component, API, regression, boundary/negative tests |
| Configuration | Schema/default reviews, deployment diffs, policy checks | Post-deploy smoke tests, config-driven integration tests, flag toggles, runtime observation |

Do not wait for a failure before caring about an obvious flaw in permission design. Conversely, passing a document review does not prove the implementation and deployed environment are right.

### 8.2. Verification and validation help ask the right questions

- **Verification:** do the work products meet the specified requirements/criteria? E.g., code enforces the 1–4 ticket limit per contract; config file sets 600s TTL per environment standard.
- **Validation:** do the product and defined rules actually meet user needs and business goals? E.g., does a 10-minute hold fit real checkout journeys, especially for users needing extra time?

A flawed initial requirement can let every verification check PASS if it only tests “matches requirement”, yet validation reveals the product fails user needs. Both perspectives complement each other; validation findings must be converted into formal requirement decisions before serving as runtime oracles.

### 8.3. Choosing test levels for the defects you seek

| Level / type | Good for detecting | Limitations to remember |
| --- | --- | --- |
| **Unit** | Operators, calculations, boundaries, branches | Does not prove deployment config or service interactions work |
| **Integration/API** | Component contracts, server-side auth, timeout errors, data updates | May use mocks and miss full end-to-end conditions |
| **System/end-to-end** | Realistic flows, final state, UI–API–DB consistency | Usually slower and harder to isolate root cause; cannot cover all combinations |
| **Acceptance** | Whether product meets business needs and criteria | Requires authorized sign-off and agreed oracle |
| **Security/performance/reliability** | Security, load, concurrency, recovery, availability | Requires appropriate environment, tools, thresholds, and skills |
| **Post-deploy smoke** | Wrong endpoints, feature flags, missing resources, key config | Proves only the short checked flow, not a substitute for deep regression |

A configuration defect confined to one environment may need a **small check in the right environment** more than hundreds of unit tests. A requirements defect can be caught in a **15-minute review** without any automation script. Testing depth is driven by **risk and observability**, not merely by the file type holding the defect.

## 9. Designing a Test That Helps Pinpoint Causes

To avoid confusing “seeing a bug” with “knowing where the bug is”, testers can follow this process:

1. **Lock the oracle:** standard rule and applicable version; if missing or conflicting, raise a clarification question.
2. **Select the target:** function, API, business flow, or deployed config to verify.
3. **Prepare conditions:** data, permissions, state, clock, build, feature flags, and controlled dependencies.
4. **Execute reproducible actions:** record inputs and order; for concurrency/timeouts, document how triggers are induced.
5. **Observe across layers:** API/UI output, record counts, final state, timestamps, relevant logs/traces.
6. **Judge:** PASS if all mandatory checkpoints match; FAIL if deviating from a reliable oracle; BLOCKED when unable to execute; INCONCLUSIVE when evidence/oracle is insufficient.
7. **Isolate hypotheses:** distinguish requirements, design, code, and config sources by comparing baselines, environments, units, and isolating tests.

### 9.1. Example execution record for TC-CFG-01

| Attribute | Illustrative value |
| --- | --- |
| Build/environment | Test release `v2.4.0-rc1`, staging |
| Approved rule | Hold expires 600 seconds after server confirmation of creation |
| Data | Event with 10 seats left, authorized test account, request to hold one seat |
| Actions | Create hold at server timestamp T0; observe at T0 + 70 seconds |
| Expected | Hold remains active at T0 + 70 seconds |
| Hypothetical actual | API returns `EXPIRED` status at T0 + 70 seconds |
| Conclusion | **FAIL**, provided clock and state measurements are reliable |
| Evidence | Hold ID, server timestamps, API response, shareable build/config version |

The discrepancy proves **premature expiration** behavior. To confirm CFG-01 as the true cause, inspect active configuration values and the code’s unit contract. Virtual-clock tests are meaningful only if the application and related components actually use that controlled clock; otherwise, use server timestamps and suitable observation mechanisms.

### 9.2. Separating product bugs from test bugs

An automated test is itself software and can carry defects:

- Fixture data already has old holds, skewing available seat counts.
- Assertions read stale cached data before async processing completes.
- Scripts use a different time zone or unit from the server.
- Mocks return data violating the real contract.
- Test oracle mistakenly copies the expression from the implementation under test.

If results look odd, verify test conditions and measurement tools **before locating the defect**. However, do not dismiss high-risk failures as “probably flaky test” without investigative evidence.

## 10. Evidence-Based Defect Reporting and Management

A good bug report helps others reproduce, assess impact, and fix the right problem. It **does not need** to guess the exact file or line of code.

### 10.1. Fields to include in a bug report

| Field | Useful practice |
| --- | --- |
| **Title** | Erroneous behavior + trigger condition, e.g., “Hold expires prematurely after ~60s when required TTL is 600s” |
| **Environment/build** | Version, environment, OS or browser if relevant, shareable relevant config |
| **Preconditions/data** | Test account, system state, seat count, event ID, start timestamp |
| **Reproduction steps** | Sequence, inputs, API or UI, and timestamps to check |
| **Expected result** | Approved rule or link to acceptance criteria; concrete values |
| **Actual result** | Actual observations, responses, states, and timestamps, unmixed with hypotheses |
| **Evidence** | Request IDs, redacted logs, traces, records; screenshots/clips when helpful |
| **Impact/priority** | Affected users, business flows, data, or security; assessed per process |
| **Reproducibility/constraints** | Run count, conditions where it occurs or does not; note clearly if seen once |
| **Cause hypothesis** | Note separately as *to be verified* with supporting basis if any |

### 10.2. Short bug report example

~~~text
ID: BUG-TICKET-014
Title: Hold expires after ~60 seconds instead of 600 seconds on staging
Build: v2.4.0-rc1
Preconditions: test account A, event E has sufficient seats, no prior holds

Reproduction steps:
1. Send request to hold 1 seat and record holdId, server timestamp T0.
2. After 70 seconds from T0, query status of holdId.

Expected: hold remains valid per 600-second hold criterion.
Actual: API reports EXPIRED after ~70 seconds.
Evidence: partially masked holdId, request/response, server timestamps.
Impact: customers may lose seats before completing payment.
Cause hypothesis (unverified): TTL on staging or TTL unit parsing.
~~~

Do not include real personal data, card numbers, tokens, or config secrets in reports. If a bug involves permissions or sensitive data, use only authorized test accounts and data, and use the organization’s appropriate reporting channels.

### 10.3. Severity, priority, and defect layer

- **Severity:** seriousness of the consequence when the bug manifests (e.g., financial loss, data exposure, UI glitch).
- **Priority:** urgency of fixing in context of the release, affected user count, workarounds, and risk.
- **Defect layer/origin:** classification of where the error sits or originated (requirements, design, code, configuration).

These three pieces of information **differ**. A TTL config error may carry high severity if customers lose transactions, yet that does not mean “every config bug is high severity”. Defect location does not automatically dictate priority; evaluate impact and likelihood in real context.

### 10.4. Detection and fix lifecycle

A common workflow:

~~~mermaid
flowchart LR
    A["Detect / report"] --> B["Triage: confirm and assess"]
    B --> C["Analyze root cause"]
    C --> D["Fix work product"]
    D --> E["Verify fix"]
    E --> F{"Passes oracle?"}
    F -- "No" --> C
    F -- "Yes" --> G["Regression and close per process"]
~~~

At triage, an issue may be evaluated as **not a defect**, **duplicate**, **ambiguous requirement**, or needing more info. Exact labels and statuses vary by tool. What matters is having **reasons and evidence**; do not delete detection history merely because the cause isn’t verified yet.

When fixing a defect:

1. **Fix the right source:** update requirements, design, code, config, or multiple related artifacts.
2. **Verify original failure:** rerun the exact condition that produced the failure to confirm the symptom is resolved.
3. **Targeted regression:** test related areas, especially boundaries, integrations, states, and previously affected environments.
4. **Post-deploy observation:** if the bug appears only under load or production-like config, verify safely in the appropriate environment.

For instance, when changing `< 4` to `<= 4`, retest 0, 1, 3, 4, and 5; checking only that 4 PASSES without checking 5 could miss an overly broad fix that allows five tickets.

## 11. Root Cause Analysis: Learn from Defects, Without Blaming Individuals

Detecting a failure is the starting point. **Root cause analysis (RCA)** digs deeper to answer *why the defect was injected*, *why it wasn’t caught early*, and *what controls should change*.

Example analysis chain for BUG-TICKET-014:

| Question | Hypothesis to verify |
| --- | --- |
| Why did holds expire after one minute? | Environment is using TTL = 60 seconds |
| Why was TTL set to 60? | Deployment file entered wrong value or unit conversion script was wrong |
| Why did that change reach staging? | Config lacked constraints/validation against approved baseline |
| Why didn’t testing catch it? | Regression ran only locally with hardcoded TTL 600; no smoke test for hold duration |
| What needs improving? | Schema with explicit units, config review, smoke check for deployed TTL, and requirement–test traceability |

The entries above are **illustrative hypotheses**, not conclusions without logs, deployment history, and verification data. Avoid stopping at “developer was careless”; useful causes point to **work products, decisions, and control mechanisms** that can be improved.

### 11.1. Corresponding preventive measures

| Layer | Defect prevention | Early detection | Post-fix verification |
| --- | --- | --- | --- |
| Requirements | Acceptance criteria templates, boundary rules, business sign-off, versioning | Review, decision tables, counterexamples | Update oracle and acceptance tests |
| Design | Invariants, concurrency assessment, trust boundaries, recovery design | Architecture review, state diagrams, threat model | Integration/concurrency/resilience tests |
| Code | Coding standards, type safety, diff reviews, automated checks | Static analysis, unit tests, boundary tests | Unit + regression, check related branches |
| Configuration | Schemas, config as code, access control, drift detection, progressive rollout | Config review, startup validation | Smoke tests on deployed config, monitoring |

If defects recur across multiple work products, check the **communication chain**. Updating a requirements document without notifying configuration owners can result in “code on new version, config still on old version”.

## 12. Coverage and Prioritizing Testing by Defect Risk

“Zero bugs” cannot be proven by test case count alone. Instead, link **requirements – design – code – configuration – risk – test evidence**.

| Key risk | Layers typically needing review | Core verification | Required evidence |
| --- | --- | --- | --- |
| Seat count exceeded causing overselling | Requirements + design + code | Seat-count invariant, concurrency and rollback tests | Final data does not exceed capacity |
| Valid customer rejected at boundary | Requirements + code | Boundary table 0, 1, 3, 4, 5 | Expected/actual for each input |
| Hold expires too early or too late | Requirements + code + config | Verify TTL value, timestamps, and states | Version, timestamp, active config |
| Others read booking data | Requirements + auth design + code/config | Two-account API tests, boundary checks | Response does not leak unauthorized data |
| Payment processed twice | Design + code + dependencies | Contract-based retry/idempotency tests | Transaction count, IDs, order status |

Prioritize by **likelihood and impact**; risks like overselling, double charging, or data exposure warrant deeper testing than minor layout flaws that do not block tasks. Predicted defect layer only **hints where to look for evidence**, not a conclusion about the cause.

A useful status report might read:

> “Reviewed hold rules and concurrency design; ticket-count boundary cases PASSED at unit level. No evidence yet that staging maintains the 600-second TTL, and last-seat concurrency tests are incomplete. These two risks remain open before deciding release readiness.”

That report is far more informative than “95% tests PASS” when high-impact risks remain unverified. Fixing a defect also does not eliminate risk completely; state the **scope of evidence**, environment limits, and residual risk.

## 13. Practice Exercise: Classify and Design Tests

A team builds a seat reservation service for a **30-seat** classroom. Approved rules state:

- Each account may reserve **from 1 to 3 seats in one request**.
- Total **confirmed** seats plus **valid active holds** must not exceed 30.
- Unconfirmed holds expire **5 minutes after successful creation**.
- Users can view details only for their own reservations.

Observations/findings during development:

**A.** An old analysis doc wrote “hold seats temporarily for a short time” and did not specify whether seats are released after expiry.

**B.** In the design diagram, two parallel requests both read “1 seat left” and then both are accepted without update protection.

**C.** Validation code accepts `1 <= seats < 3`; a customer booking exactly 3 seats when enough seats remain is rejected.

**D.** Staging environment uses `HOLD_TTL_SECONDS=30` while the approved requirement is 5 minutes.

**E.** The UI hides the “View others’ details” button, yet the API does not check ownership when reading a record.

### Exercise tasks

1. Classify each item A–E into requirements, design, code, or configuration; note any item that may span multiple layers.
2. Write the **oracle and at least three boundary cases** for the seats-per-request rule.
3. Design a **last-seat contention** test with preconditions, actions, observations, expected result, and verdict criteria.
4. For D, explain why a unit test passing with TTL 300 seconds is not enough.
5. For E, specify evidence to confirm a failure and explain why hiding a UI button is not a proper authorization control.

### Guided solution

**1. Classification:** A is a **requirements** defect/omission in the old doc; check whether a newer baseline replaced it. B is a **design** lacking concurrency protection, which can lead to a code defect if the faulty design is implemented faithfully. C is a **code** defect if `< 3` blocks the 3-seat case. D is a **configuration** defect if the app actually reads TTL in seconds and the environment requires 300. E is an **authorization design** or **implementation code** defect depending on where the omission arose; the direct API is the boundary that must enforce ownership checks.

**2. Seat-count oracle:** valid values are integers 1, 2, 3 when the account is authorized and enough seats remain. Values 0 or 4 must be rejected per request limit; if string or decimal inputs are possible, a data-type contract is needed for detailed judgment. Key boundaries: 0, 1, 3, 4 (four values test both boundaries). If 3 is rejected when at least 3 seats remain, the test FAILS.

**3. Last-seat test:**

| Element | Description |
| --- | --- |
| Subject | Seat-count consistency under concurrent booking |
| Preconditions | Class has 30 seats; 29 seats already confirmed/validly held; two authorized test accounts; environment permits concurrent requests |
| Actions | Two accounts simultaneously request to hold 1 last seat; observe after both requests finish |
| Expected | At most one request accepted; total valid holds + confirmed ≤ 30 |
| Observations | Status of both requests, hold IDs, final state and seat count in authoritative data source |
| Verdict | PASS if all expected conditions hold; FAIL if both succeed yielding 31 seats; BLOCKED if test setup cannot be established |

**4. For D:** a unit test passing TTL = 300 directly verifies the formula works, yet does not verify the **value 30 on staging**. Check the deployed config, invoke the hold flow in the test environment, and check state before/after the 5-minute mark using a reliable clock and IDs. If the config contract differs from assumptions, clarify before assigning cause.

**5. For E:** prepare two accounts A and B and a record owned by B; use A to send a read request for B’s ID to the API in an authorized test environment; record the response and verify no unauthorized data is returned per approved rules. If the API actually returns B’s details to A, that is an authorization failure. Hiding a button affects only the UI and does not stop other clients from sending requests; the server must enforce authorization at the designed boundary.

## 14. Practical Checklist Before Closing a Defect

- [ ] **Right baseline:** confirmed active requirement and version, intentional changes, or missing rules?
- [ ] **Clear evidence:** expected, actual, preconditions, reproduction steps, build, environment, and relevant IDs/timestamps?
- [ ] **Failure not confused with cause:** separated symptom from hypotheses about docs, design, code, or configuration?
- [ ] **Right test boundaries:** reviewed work products and executed at appropriate levels?
- [ ] **Boundaries and state:** examined boundary values, permissions, concurrency, timeouts, and error paths?
- [ ] **Deployed configuration:** checked units, active values, feature flags, endpoints, and environment differences?
- [ ] **Defect fixed everywhere needed:** updated all affected artifacts consistently?
- [ ] **Targeted regression:** rerun original test and adjacent scenarios, including negative cases?
- [ ] **Residual risk:** documented what was not tested, evidence limits, and who owns the decision?

**Remember:** a **failure** reveals under what conditions the system behaved wrongly; a **defect** is what is wrong or missing in one or more work products; an **error** is the human mistake that may have created that defect. Finding the right **requirements – design – code – configuration** layer enables earlier testing, clearer reporting, and more durable fixes. Conclusions should only be as strong as your **oracle, conditions, and actual evidence**.
