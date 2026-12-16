# Early Detection and Feedback in the Development Lifecycle

A bug in assignment-deadline calculation might be caught when an analyst reads the requirements, when an engineer reviews the design, while running unit tests, during acceptance testing, or after thousands of students have their submissions rejected. **For the very same issue, different detection timing leads to different consequences and remediation effort.** Catching it early gives the team a chance to clarify the rule, adjust the design, or fix a small piece of code before flawed decisions spread across the UI, APIs, data schemas, and user documentation.

The principle of **early testing and early feedback** encourages bringing verification activities, risk discussions, and quality feedback into **every stage that has a work product to evaluate**, instead of waiting until a feature is finished to hand it off to testers. The core value is not "test as much and as early as possible," but rather **asking the right questions early enough for decision-makers to adjust effectively**, while continuing to test in later stages when runtime execution and real-world usage evidence become available.

This lesson belongs to the **Testing Principles** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Early detection and feedback thinking connects foundational concepts across **error – defect – failure, verification – validation, test levels and types, test case design, data and environments, manual/automated testing, defect logging, and risk-based coverage**. It is a principle spanning engineering and product activities, not just the job of a role titled "tester."

## Learning Objectives

After this lesson, you can:

1. Explain **why early detection** generally limits defect propagation, rework, and risk, while recognizing the limits of that claim.
2. Distinguish **prevention**, **detection**, **feedback**, and **remediation**; identify the work products, feedback recipients, and required evidence at each stage.
3. Choose **static review, requirements analysis, design analysis, dynamic testing, continuous automation, and validation** activities appropriate to the timing.
4. Design example test cases, boundary data, oracles, and contract checks while requirements are still under discussion.
5. Organize short feedback loops with reliable signals, reproducible details, clear ownership, and concrete disposition decisions.
6. Measure feedback quality with appropriate metrics, avoiding the mistake of equating PASS counts with product safety.
7. Apply the principle across a workflow from requirements to operations while prioritizing by **risk likelihood and impact**.

## 1. What Does Early Detection Detect?

Do not picture testing solely as clicking buttons in a running app. A software product is shaped across many **work products**: demand hypotheses, user stories, acceptance criteria, data models, state diagrams, source code, API contracts, deployment scripts, and configurations. **Defects** can exist in any of those work products.

For example, a document states "students can submit before the deadline," without specifying **which timezone the deadline uses**, **whether the valid timestamp is when the device sends or when the server receives**, or **whether the exact deadline second is accepted**. Even before a single line of code is written, this is already a **requirements gap** capable of causing inconsistent implementations and tests.

### 1.1. Distinguishing Error, Defect, and Failure Along the Timeline

| Concept | When Can It Be Recognized? | Example in Assignment Submission |
| --- | --- | --- |
| **Error – human mistake** | During analysis, design, coding, configuration, or operations | The designer assumes every device uses the same timezone as the server |
| **Defect – flaw in a work product** | Detectable from static review or dynamic testing | Design compares device time against a UTC-stored deadline without proper conversion |
| **Failure – incorrect runtime behavior** | Appears when trigger conditions occur in actual operation | A submission made on time by business rules is rejected on a device in another timezone |

Not every error becomes a defect; not every defect manifests as a failure on every run. **A FAILing test case also does not immediately confirm root cause**: test conditions, the test script, or the environment might be at fault. Early feedback is valuable when it clearly states **what was observed**, **the reference standard**, and **the hypothesis to verify**.

~~~mermaid
flowchart LR
    A["Decision / work product"] --> B["Review, examples, checks"]
    B --> C{"Any discrepancy?"}
    C -- "Yes" --> D["Evidence-based feedback"]
    D --> E["Clarify or fix"]
    E --> F["Re-verify"]
    F --> A
    C -- "None seen yet" --> G["Continue development and verify at next level"]
~~~

### 1.2. Prevention, Detection, Feedback, and Remediation Are Four Distinct Tasks

| Activity | Goal | Example |
| --- | --- | --- |
| **Prevention** | Reduce the chance of introducing defects into work products | Requirement templates mandating timezone and deadline rules; code review conventions |
| **Detection** | Find existing errors, omissions, or contradictions | Reviewer notices "on-time submission" is not yet defined |
| **Feedback** | Turn findings into actionable information for authorized decision-makers | QA presents two competing interpretations, consequences, and questions for Product to answer |
| **Remediation/improvement** | Fix what is wrong and prevent recurrence | Product finalizes the rule, dev updates design/code, team adds regression tests |

**Detection without useful feedback** easily produces an ignored backlog of issues. **Feedback without post-fix verification** can create a false sense of resolution. Hence, a complete feedback loop requires **recipient – decision – action – verification – shared knowledge update**.

### 1.3. Why Is Early Detection Usually Beneficial?

When a flawed assumption still resides in a user story, fixing it may take only one conversation and an edit to acceptance criteria. Once that assumption enters schemas, APIs, UIs, test scripts, and persisted data, fixing it may require multi-component changes, migrations, and compatibility checks. Once released, user support, rollbacks, and data recovery also come into play.

However, **there is no fixed cost multiplier** such as "fixing post-release always costs 100x more." Actual effort depends on the nature of the bug, architecture, automation, detectability, deployment model, and blast radius. Some bugs surface only under load or on real devices and cannot be reliably spotted in early reviews. The right principle is: **run the earliest verification that yields reliable, actionable evidence**.

## 2. Matching Detection Timing to Each Work Product

Development typically iterates through discovery, specification, design, implementation, integration, release, and operations. Whether in sequential or Agile models, stage names may vary; what matters is **not waiting until a "test phase" to talk about quality**.

| Stage / Work Product | Early Verification Questions | Concrete Activities | Who Receives Feedback? |
| --- | --- | --- | --- |
| **Discovery** – problem, user journey | Are we solving the right problem for the right user group? | Interviews, workflow observation, prototypes, hypothesis evaluation | Product, design, business representatives |
| **Requirements** – user stories, acceptance criteria | Are rules clear, consistent, and testable? | Reviews, counterexamples, decision tables, boundary value analysis | Product, BA, QA, dev |
| **Design** – state models, APIs, data | Are concurrency, permissions, dependency failures, and consistency handled? | Diagram reviews, threat modeling, invariant checks, contract checks | Tech lead, architect, dev, QA |
| **Source code** – functions, classes, components | Does code implement rules properly without obvious flaws? | Code review, static analysis, lint/type checks, unit tests | Code author and reviewers |
| **Continuous integration** – builds, connected services | Do components share the same understanding of contracts and data? | Contract tests, integration tests, schema and permission checks | Related service teams |
| **Production-like environment** – complete application | Are end-to-end flows, config, performance, and usability appropriate? | E2E, security, performance, accessibility, UAT | Product team, operations, acceptance stakeholders |
| **Release and operations** – live running build | Are there failures outside simulated conditions? What are residual risks? | Canary, metric monitoring, alerts, support feedback, incident analysis | Dev, QA, SRE/ops, product |

These are **complementary verification checkpoints**. A strong requirements review does not replace measuring the real system; passing E2E tests does not replace validating user needs. Every piece of evidence holds only within **the examined scope, build, and conditions**.

### 2.1. Shifting Verification Earlier (*Shift-Left*)

**Shift-left** means moving quality analysis and defect detection activities earlier in the development stream where appropriate. Examples include writing acceptance criteria with boundary examples **before coding**, reviewing timeout handling design **before building APIs**, and running unit tests **on every code change**.

Shift-left does not mean all testing can happen upfront. Before code exists, we can catch ambiguous requirements, but cannot measure real runtime performance. Before services integrate, unit tests cannot prove API-level authorization or eventual consistency across services. Thus, we must **detect early and keep gathering deeper evidence**.

### 2.2. Operational Verification (*Shift-Right*) as a Complement

After release, teams encounter users, loads, timings, devices, and data absent from test environments. Monitoring real errors and behavior catches these scenarios. **Testing in production** must respect policies, permissions, and safeguards: phased rollouts, canaries/feature flags, monitoring, rollback mechanisms, and safe test data when needed. Never deliberately trigger real financial transactions, expose user data, or disrupt service just to "test thoroughly."

A mature organization combines both directions: **clarifying and verifying early** to limit defect propagation, while **monitoring and learning post-release** to uncover untested assumptions.

## 3. Early Feedback in Requirements: Clarifying Before Coding

Ambiguous requirements are an ideal starting point because verification may cost as little as **one concrete example and one sharp question**.

### 3.1. From Vague Story to Testable Criteria

Initial user story:

> "As a student, I want to submit my assignment before the deadline so the instructor can grade it."

This conveys intent, yet lacks enough detail to design test cases:

- Is "before the deadline" in the course's timezone or the user's? Is **the exact deadline timestamp** accepted?
- Which timestamp decides: clicking submit, server finishing file upload, or server persisting the submission?
- Which file types are allowed, and what is the maximum file size?
- If the network drops or the client sends twice, are two submissions created?
- Can a student submit on behalf of, edit, or view another account's submission?
- What persisted state corresponds to "submitted successfully"? Can the instructor see it?

Testers can raise these questions with Product, BA, and devs **during refinement**, without waiting for the UI to be built.

### 3.2. Example Finalized Rules for This Lesson

Suppose business representatives agree on an **illustrative rule set**:

1. The assignment deadline is **23:59:59 on 15/01/2027 in UTC+07:00**. A submission is valid only when **the server persistence timestamp** is no later than this mark. Exactly at the deadline mark is still accepted.
2. Authorized students may submit a **PDF file not exceeding 20 MiB**, i.e., **20 × 1,024 × 1,024 = 20,971,520 bytes**.
3. The server returns **SUBMITTED** status and a submission ID only after the data has been successfully persisted.
4. For the **same supported request key**, resending after a lost response does not create a duplicate submission. Handling of a different file with the same key must be specified in a separate contract.
5. Only the submission owner and authorized roles may view the content per the authorization policy.

These rules are **teaching assumptions**, not defaults for every platform. Finalizing them establishes an oracle to tell whether the software is right or wrong.

### 3.3. Counterexamples Catching Spec Bugs Early

| Question / Input | Expected to Confirm | Issue Caught Before Coding |
| --- | --- | --- |
| Student's device shows 23:58, but server is past deadline | Under the example rule, server persistence time decides | Must not rely on client clock for enforcement |
| Server records **exactly** 23:59:59 | Accepted | Distinguishes `<` from `<=` operator |
| Server records 00:00:00 on 16/01 | Rejected as late | Distinguishes date rollover and timezone boundaries |
| PDF is **20,971,520 bytes** | Valid size | Limit check must be inclusive of boundary |
| PDF is **20,971,521 bytes** | Invalid size | Avoids confusing decimal 20 MB with binary 20 MiB |
| Client times out after server saves, then resends | No duplicate submission for same key | Needs idempotency definition and status lookup capability |
| Student A guesses Student B's ID | Must not return B's content without permission | Mandatory authorization enforcement at the API |

This is **testing ideas and specifications by example**. It exposes divergent interpretations before separate teams build conflicting layers.

### 3.4. Three-Way Discussions and Given–When–Then Examples

One practical approach brings **business, implementation, and testing perspectives** into a brief conversation, often called *Three Amigos*. Each brings a viewpoint: business value, implementation feasibility, and failure-inducing edge cases.

Example acceptance criteria:

~~~gherkin
Feature: On-time assignment submission

Scenario: Accept submission at the exact deadline timestamp
  Given the student is authorized to submit and the assignment is open
  And the file is a valid PDF not exceeding 20 MiB
  When the server successfully persists the submission at 23:59:59 UTC+07:00 on 15/01/2027
  Then the submission has status SUBMITTED and a valid ID
  And the record is retrievable according to the authorization policy

Scenario: Do not confirm success when data is not persisted
  Given an eligible student and a valid file
  When the data persistence operation fails
  Then the system does not report SUBMITTED for an unrecorded submission
  And returns an error response or continuation state conforming to the agreed contract
~~~

Notice: this example is concrete enough for developers, testers, and business stakeholders to spot differences. Avoid using Given–When–Then merely to restate button clicks; **business outcomes and constraints** are what need alignment.

## 4. Feedback at Design Time: Catching Risks Before Wiring the System

Design determines how state, data, concurrency, and service boundaries are managed. A simple happy path does not prove a design handles error conditions and real-world interactions.

### 4.1. Checking States and Invariants

Suppose submission has these states:

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> UPLOADING: start upload
    UPLOADING --> SUBMITTED: server saves successfully
    UPLOADING --> FAILED: save failed or could not complete
    FAILED --> UPLOADING: valid retry
    SUBMITTED --> [*]
~~~

This simple diagram helps reviews check:

- **Invariant 1:** before a successfully persisted record exists, the UI must not claim SUBMITTED status.
- **Invariant 2:** resending the same valid idempotency key does not create multiple submission records for one submission intent.
- **Invariant 3:** unauthorized accounts cannot read the file, even if they know the ID.
- **Invariant 4:** deadline evaluation relies on the specified authoritative clock, not a user-modifiable device clock.

If the design lacks a status-query path after a timeout, users cannot tell whether their first attempt succeeded. This issue can be caught while **reviewing the sequence diagram**, before writing API code.

### 4.2. Asking What Happens When Dependencies Misbehave

| Scenario | Design Question | Evidence Needed Later |
| --- | --- | --- |
| Slow upload | What are timeouts, cancellation, resume behavior, and intermediate states? | Slow-network/timeout testing in simulated environments |
| Saved, but response lost | Does the client have a way to query result by ID/key? | Retry tests producing no duplicate records |
| Two concurrent requests | Are state and identifier keys handled atomically? | Concurrent integration tests, checking final records |
| Invalid file | Where are type/size checked; does it trust the client? | API negative tests, over-limit files |
| User permissions change mid-upload | At which boundary and moment is authorization checked? | Security tests matching authorization contract |
| Storage service fails | Could it falsely report success, lose the submission, or leave orphans? | Dependency failure tests and consistency checks |
| Instructor downloads submission | Do data and permissions match the persisted submission? | Dual-role API/E2E tests |

State diagrams, sequence diagrams, data models, API contracts, and threat models are **static test objects**. When review reveals a flaw, record the hypothesis and action rather than waiting for a runtime failure.

### 4.3. Using Contracts as Pre-Integration Checkpoints

UI and backend teams can build concurrently from an **agreed contract**: field names, timestamp formats, error codes, states, permissions, and retry semantics. Consumer-driven contract tests or schema checks detect breaking changes before full-system integration.

Do not assume contract tests alone prove fitness for use or all side effects. They confirm **interfaces and contract expectations within the modeled scope**. For assignment submission, persisted records, permissions, and task completion still require verification.

## 5. Feedback While Coding: Small, Fast, Reliable Checks

Once code appears, defects can be caught in narrow scope before needing the full system. The key is that **tests reflect an independent oracle and run immediately on relevant changes**.

### 5.1. Boundary Tests from Finalized Requirements

For the 20 MiB maximum size rule:

~~~python
# Illustrative Python pseudocode for logic, not existing project code.
MAX_PDF_BYTES = 20 * 1024 * 1024

def size_allowed(size_bytes: int) -> bool:
    return 0 < size_bytes <= MAX_PDF_BYTES

def test_size_boundary():
    assert size_allowed(1) is True
    assert size_allowed(20_971_519) is True
    assert size_allowed(20_971_520) is True
    assert size_allowed(20_971_521) is False
    assert size_allowed(0) is False
~~~

In this example, the **non-empty file** condition is added to illustrate the lower bound; if business allows theoretically empty PDFs or requires content-structure validation, establish an independent oracle. Size tests **do not replace file-type, PDF structure, or upload-security checks**.

A classic defect is using `<` instead of `<=`, rejecting an exact 20 MiB file. Boundary unit tests deliver discrepancy signals right near the point of coding, with short runtime and easier fault isolation than a long E2E test.

### 5.2. Standardizing Time and Test Clocks

For deadlines, avoid relying on the real OS clock or "waiting until midnight" in unit tests. **Inject the clock or timestamp** into functions or use a fake clock suited to the architecture, comparing timestamps with explicit timezones.

~~~python
# Pure function example: receives UTC-normalized timestamp, does not read system clock directly.
from datetime import datetime, timezone

deadline_utc = datetime(2027, 1, 15, 16, 59, 59, tzinfo=timezone.utc)

def submitted_on_time(recorded_at_utc: datetime) -> bool:
    return recorded_at_utc <= deadline_utc

assert submitted_on_time(datetime(2027, 1, 15, 16, 59, 59, tzinfo=timezone.utc))
assert not submitted_on_time(datetime(2027, 1, 15, 17, 0, 0, tzinfo=timezone.utc))
~~~

The deadline **23:59:59 UTC+07:00 on 15/01/2027** corresponds to **16:59:59 UTC the same day**. In a real system, precision to seconds vs. milliseconds/microseconds, acceptance rules, and clock synchronization must be decided. The sample code uses second-level precision per the illustrative rule and makes no assumptions about sub-second fractions.

### 5.3. How Early Checks Reinforce One Another

- **Code review:** spots rule bugs, missing permission checks, exception handling flaws, and unfounded assumptions.
- **Static checks:** lint, type checking, structural analysis, or certain bug/security patterns without executing the program.
- **Unit/component tests:** check narrow-scope logic with valid, invalid, and boundary inputs.
- **Property/invariant tests:** verify properties across many inputs, e.g., never confirming an unpersisted submission.
- **Selective mutation testing:** evaluates whether the test suite detects simple injected bugs in critical logic, when cost-effective.
- **Pair review or TDD when appropriate:** clarifies expectations before coding or in short code–test cycles.

Not every project needs every technique. Choose based on risk, maintainability, requirement stability, and measurement reliability. **Having many assertions does not mean a good oracle** if every expected value was copied from the same defective product logic.

## 6. Automated Feedback via CI: Signals Fast Enough to Act On

**Continuous Integration (CI)** typically runs a suite of checks when code is pushed to a branch/PR. A useful pipeline orders checks so **cheap, easy-to-isolate errors are caught early**, while slow, environment-dependent checks run at appropriate stages.

Example verification flow:

~~~mermaid
flowchart LR
    A["Code change / PR"] --> B["Lint, type check, static checks"]
    B --> C["Unit/component tests"]
    C --> D["Build and contract tests"]
    D --> E["Integration/API tests"]
    E --> F["E2E, security, performance by risk level"]
    F --> G["Evaluation and release decision"]
~~~

This diagram shows an **illustrative logical order**; in real systems, independent steps can run in parallel, some E2E/performance suites run on a schedule or pre-release, and critical checks can block PR merges. The goal is **signals fast enough, reliable enough, and tied to the decision at hand**.

### 6.1. Choosing Checks by Speed, Reliability, and Detection Value

| Check Layer | Primary Signal | Feedback Value | Limitation |
| --- | --- | --- | --- |
| Lint, type check | Anti-patterns, types, structure | Very fast and pinpoints location | Does not prove business behavior is correct |
| Unit/component | Logic, conditions, boundary values | Fast, easy to isolate bugs | Does not observe integrated system |
| Contract/API | Input/output agreements, permissions, states | Catches cross-team drift early | A wrong contract can still pass |
| Integration | Real communication or controlled simulation, persisted data, timeouts | Finds service-boundary bugs | Harder setup, involves dependencies |
| End-to-end | User workflows and final state | Catches cross-layer bugs | Slow, noisy from environment, hard to isolate |
| Specialized security/performance | Permissions, load, latency, recovery | Targets high-impact risks | Needs specialized tools, rules, and representative environments |

A "green" pipeline only means **the checks executed under the current configuration did not report failures**. It does not mean zero defects remain, all user needs are met, or the build is ready to release regardless of risk.

### 6.2. Avoiding False Signals That Slow Feedback Down

**Flaky** automated tests yield varying outcomes despite unchanged code and meaningful conditions; causes may include timing, data contention, async synchronization, or unstable dependencies.

Teams should:

1. Log **seeds/data, environment, build, and dependency versions** for reproduction.
2. Use **meaningful wait conditions** (e.g., wait until persistence completes), avoiding arbitrary fixed-second sleeps.
3. Isolate test accounts, records, and keys to prevent cross-interference in parallel runs.
4. Investigate repeated failures; mark a test unstable only with evidence, never slapping a "flaky" label to ignore serious failures.
5. When temporarily quarantining a test, assign **an owner, a resolution deadline, and risk tracking**, and never claim that area is verified.

A system that cries wolf degrades team trust and slows feedback down. **Useful feedback speed = accurate detection + localizability + actionability**, not just pipeline runtime in minutes.

### 6.3. Pre-Merge vs. Post-Merge Feedback

Checks directly tied to the change with few dependencies should run **pre-merge** so authors get signals while context is fresh. Multi-service, large-data, or heavy-load checks can run in integration environments or on schedules, provided **results trace back to the build/commit** and release gates block unassessed critical risks.

Slower feedback from post-merge checks remains valuable when the team knows exactly which revision is affected, assigns an owner to investigate, and withholds unapproved builds from wide rollout.

## 7. Testing in Production-Like Environments to Check Remaining Assumptions

Early tests frequently use stubs/mocks and artificial setups for speed. At integration, staging, or controlled trial stages, we must verify **assumptions that isolated functions cannot prove**.

### 7.1. Checking Configuration and Real Data Paths

For instance, a timezone conversion function PASSes in unit tests, yet the deployed server uses the wrong timezone, the DB stores timestamps without offsets, or the client uses the device clock. To catch this, observe:

- Actual HTTP requests, timestamp formats, and payload fields.
- The **server persistence timestamp**, not just when the client shows a loading spinner.
- Persisted data and submission ID read back from the authoritative store.
- Config values and feature flags on **the running build**.
- Consistency of responses and data after retries.

A post-deploy smoke test can catch wrong endpoints, missing config, or unreachable storage. However, passing smoke tests does not replace boundary, authorization, concurrency, and usability testing.

### 7.2. Validation: Early Feedback on Whether It Solves the Real Need

Before coding, prototypes can verify whether the submission flow makes sense; once usable, UAT or usability tests verify whether students complete the task. If the team only verifies that the API saves PDFs while students cannot tell whether their submission succeeded, **verification can PASS while validation still exposes a product gap**.

Ask:

- Do target users correctly recognize submission status?
- Can they complete the task on typical devices and connections?
- When errors occur, do they know how to retry without creating unintended submissions?
- Can instructors retrieve the right submission according to permissions?
- If technical requirements PASS yet user task outcomes fail, what requirements or experience need changing?

Do not generalize from product-familiar staff to all students. Record participant counts, relevant traits, devices, networks, timing, and conclusion limits.

### 7.3. When Must Deep Checks Be Added?

For the submission flow, if **lost assignments or missed deadlines** carry high impact, prioritize state, timing, and recovery tests. If **exposing another student's work** is severe, conduct API authorization testing and design review rather than just verifying the UI hid a button. For high load near deadlines, run load tests on a sufficiently representative configuration.

Choosing test depth does not follow a rigid formula like "every change needs exactly N E2E tests." Teams must explain **which risk needs catching, what evidence suffices, and what gaps remain**.

## 8. End-to-End Practical Example: Early Detection in an Assignment Submission Feature

Suppose the team receives a request to add final-term PDF submission. Initially there is only one sentence: "Students submit before the deadline; the system notifies success." Waiting until the end of the sprint to check the UI risks discovering late disagreements over reception time, file size, and post-timeout state.

Let us walk through an incremental verification chain:

### 8.1. Step 1 – Requirements Review Before Implementation

**Detected:** "before the deadline" is vague; "20 MB" max size lacks binary/decimal units; "success" is unlinked from persistence state.

**Feedback:** tester raises exact-deadline, slow-client, and save-then-lost-response cases; Product finalizes the illustrative rules in Section 3.2. Result: **documentation and acceptance criteria are updated** before any code is written.

**Evidence:** acceptance criteria revision, boundary examples, approver, and resolved questions. If an open question remains about submitting a different file under a reused idempotency key, keep it on the clarification list rather than inventing a rule.

### 8.2. Step 2 – Design Review Before Wiring Services

**Detected:** sequence diagram shows UI transitioning to SUBMITTED upon receiving an initial HTTP 200, while the API may return an async-processing status; no query path exists after a timeout.

**Feedback:** team agrees which state proves persistence, which ID the API returns, retry/query mechanisms, and authorization boundaries. Design is revised and corresponding integration tests are drafted.

**Evidence:** reviewed state diagram and API contract, invariants, failure/concurrency checklist.

### 8.3. Step 3 – Code Checks Near Writing Time

**Detected:** unit test with an exact 20 MiB file FAILs due to `<` instead of `<=`. Exact-deadline time test also FAILs due to strict comparison.

**Feedback:** author fixes the functions, re-runs below/at/above boundary cases, and explains why the oracle is "not exceeding" and "no later than." Reviewer inspects logic and timezone conversion.

**Evidence:** fix commit, requirement-linked test cases, CI results on the right build.

### 8.4. Step 4 – Interaction and Environment Checks

**Detected:** on staging, the API returns 200 before persistence completes; when the storage service times out, the UI still shows SUBMITTED yet the ID cannot be queried. Unit tests of individual functions still PASS.

**Feedback:** defect logged with request ID, expected/actual, and logs; team fixes the contract and persistence sequence. Storage fault-injection integration tests and post-confirmation record-verification E2E tests are added.

**Evidence:** responses, timestamps, actual state in data store, build, config, re-run results.

### 8.5. Step 5 – User Evaluation and Release Monitoring

**Hypothetical finding:** mobile students do not realize they should check submission history after a network drop; several resubmit repeatedly. Although the API safely deduplicates repeats, the user flow remains confusing.

**Feedback:** Product refines messages/guidance and re-validates with representative users; team sets up monitoring for retry counts, storage failures, and task-completion rates in a pilot. If needed, limit rollout and retain rollback capability.

**Evidence:** user notes, task outcomes, submission IDs, defined operational metrics, and sample limits.

### 8.6. Traceability Table: "Detection – Feedback – Verification"

| ID | Risk or Issue | Early Detection Method | Who Needs Feedback? | Later Confirmation Check |
| --- | --- | --- | --- | --- |
| **R-01** | Deadline error from timezone, timestamp point, or boundary operator | Requirements review, time-example table | Product/BA, dev, QA | Time unit tests + API on properly timezoned env |
| **R-02** | Exact-limit file rejected | Pre-code boundary analysis, unit tests | Dev, reviewer | API test with exact 20 MiB file |
| **R-03** | Reports success when server did not persist | State and invariant review | Backend/frontend dev, architect | Storage-fault integration, E2E ID check |
| **R-04** | Retry creates duplicate submission | Retry/idempotency contract review | API dev, QA, product | Duplicate/concurrent integration and DB check |
| **R-05** | Unauthorized user views submission | Threat modeling and permission review | Dev, security, product | Dual-account negative API tests |
| **R-06** | Student unsure if submission succeeded | Early prototype/usability test | Product, UX, QA | Validation on target devices/contexts |

The table shows **early feedback is not a single test**: every risk has sensible detection signals at multiple points to build confidence progressively across the lifecycle.

## 9. Designing Test Cases Early and Preparing Reproducible Evidence

As soon as testable requirements exist, testers can draft **test case designs** without waiting for runnable scripts. Later, each test is implemented at the appropriate level.

### 9.1. Sample Test Case

**ID:** TC-SUB-BOUNDARY-01  
**Objective:** accept a submission whose server persistence timestamp is **exactly at the deadline**.  
**Oracle source:** approved rule: persistence timestamp no later than 23:59:59 on 15/01/2027, UTC+07:00.

| Field | Content |
| --- | --- |
| **Target** | On-time evaluation rule of the submission service |
| **Preconditions** | Authorized test student account, assignment open, valid PDF file, no interfering concurrent requests |
| **Data** | Server persistence timestamp equal to exact deadline; valid file fixture within size limit |
| **Steps** | Set test clock or pass timestamp via supported test mechanism; send request and inspect result |
| **Oracle** | Exact deadline is accepted; ID is generated only after successful persistence |
| **Observations** | Status, ID, server timestamp, and persisted record |
| **Verdict** | PASS if all criteria match; FAIL on verifiable deviation; BLOCKED if preconditions cannot be met; INCONCLUSIVE if oracle/observation is insufficient |

**Important:** never tamper with production clocks or create deadline-bypassing behavior. In unit/integration tests, use injected clocks or permitted test environments. If persistence timestamp ties to an async storage transaction, define the authoritative timestamp source clearly.

### 9.2. Building Risk-Based Datasets

| Risk | Data Conditions to Select | Reason |
| --- | --- | --- |
| Time boundary error | Just before deadline, exact deadline, just after deadline | Catch wrong comparison operators and timezone conversion |
| Size error | 20 MiB − 1 byte, exact 20 MiB, 20 MiB + 1 byte | Catch unit confusion and off-by-one bugs |
| Authorization error | Owner and another unauthorized account | Verify server does not leak data |
| Retry handling error | Response lost after save; resend with same key | Catch duplicate submission creation |
| Post-failure state error | Simulated persistence failure or timeout | Catch false success confirmations |
| Device mismatch | Supported smartphone, weak connection | Validate fitness for use and recoverability |

Data selection must follow **active requirements**, avoiding inventing unapproved oracles. For example, if millisecond precision is unspecified, clarify it before grading PASS/FAIL at millisecond boundaries.

### 9.3. Making Test Data and Environments Repeatable

Feedback is fast only when tests are reproducible:

- Test data can be recreated via fixtures/seeds, avoiding randomly mutating records.
- Test users and permissions are explicit; never use unauthorized real accounts.
- Timestamps, timezones, build versions, APIs, and required configs are recorded.
- Mocks/stubs are explicitly disclosed in results: PASS on a mock does not prove real dependencies work.
- Observation timing relies on **completed business state**, avoiding arbitrary sleeps.
- Personal files/info, tokens, or secrets never appear in logs or public bug reports.

## 10. Good Feedback Must Be Accurate, Fast, Specific, and Actionable

A "test failed" notice lacking scenario, expected/actual, or build forces the whole team to waste time reproducing the issue. Describe findings so recipients immediately see **what decision is needed**.

### 10.1. Short Feedback Examples Across Stages

| Stage | Weak Feedback | Actionable Feedback |
| --- | --- | --- |
| Requirements | "Requirements are unclear" | "Does the 23:59 deadline include 23:59:59, and is timestamp taken from client or server? Need confirmation to build boundary oracle." |
| Design | "Retry has issues" | "If the server saved but the response was lost and client resends the same key: what mechanism prevents duplicate submissions and retrieves the prior result?" |
| Code | "Unit test is red" | "TC-SUB-BOUNDARY-01 FAILs at exact deadline; function uses `<`; requirement accepts exact deadline." |
| Integration | "Upload failed" | "Staging build B, after storage timeout, API returned SUBMITTED yet no record exists for request ID X; violates post-save confirmation oracle." |
| Validation | "UI is confusing" | "In trial with N smartphone users, M misunderstood status after network drop; need to re-evaluate progress and confirmation messaging." |

### 10.2. Bug Report from a Verified Failure

~~~text
ID: BUG-SUB-022
Title: Shows SUBMITTED even when submission persistence fails after storage timeout
Environment: staging, build B, sandbox storage service config
Conditions: authorized test student; valid PDF; assignment within deadline
Steps:
  1. Initiate file submission with a recorded trace ID.
  2. Use simulation mechanism to make storage service time out.
  3. Inspect response and query record by ID.
Expected: Do not return SUBMITTED status when persistence has not succeeded.
Actual: API/UI reports SUBMITTED, yet no submission record is found.
Evidence: request ID, response, timestamp, storage state, and build ID.
Impact: student may believe work is submitted and miss the deadline.
Root-cause hypothesis: need to verify timeout handling and state transition flow.
~~~

Do not jump to "file X is broken" solely because a failure appeared there. Analyze whether the problem stems from requirements, design, code, config, data, or the test itself. Effective feedback **separates observations from speculation**, uses the same oracle source, and records reproducible conditions.

### 10.3. Is the Feedback Loop Closed?

A loop can be considered closed when:

1. The finding is logged with evidence and scope.
2. The owner confirms, refutes with justification, or requests more info.
3. A decision is made: clarify requirement, fix, accept risk under authority, or adjust scope.
4. The change is verified by appropriate tests, with regression across related areas.
5. Requirements, test cases, docs, configs, or preventive measures are updated to avoid repeated misunderstandings.

An issue marked "resolved" without verifying the fix under the original failure conditions is **insufficient evidence** that behavior is fixed. Conversely, an ambiguous requirement clarified and communicated across teams can be resolved without ever filing a runtime bug.

## 11. Measuring Feedback Speed and Effectiveness Without Chasing Vanity Metrics

Metrics are useful only when **definitions are consistent, hiding problems is discouraged, and numbers are analyzed in context**.

| Metric / Signal | Practical Definition | Proper Interpretation | Misconception to Avoid |
| --- | --- | --- | --- |
| **Time to useful feedback** | From when a change/requirement is ready for review until actionable signals arrive | Assesses speed of the learning loop | A fast pipeline does not mean every signal is useful |
| **Finding turnaround time** | From logging to disposition/fix and verification per workflow | Reveals bottlenecks in triage, review, or environments | Do not force early bug closure by skipping verification |
| **Defect escape/leakage** | Defects caught at a later stage than targeted; calculation must be agreed | Identifies verification gaps | Zero escaped defects does not mean zero defects exist |
| **Flaky test rate** | Tests with inconsistent results under equivalent conditions | Measures signal reliability | Do not automatically delete hard-to-run tests |
| **Requirement/risk coverage** | Extent to which key requirements/risks have oracles, tests, and evidence | Focuses effort on major consequences | Do not treat 100% linkage as a quality guarantee |
| **Operational incident outcomes** | Incidents, failures by user segment, recovery, security breaches | Validates pre-release process assumptions | Do not rely solely on incident counts; assess impact and detection opportunity |

Example sprint report:

> "Deadline changes were reviewed with boundary examples before coding. Unit/API tests cover exact deadline and immediately after. One timeout scenario remains BLOCKED because the environment cannot simulate it yet, and concurrent retry remains unverified; both risks stay open. CI gave fast enough feedback to pinpoint boundary bugs in the same change set, but cannot justify concluding the submission flow works under all network conditions."

This informs decisions far better than "we have 125 tests and 98% PASS."

### 11.1. Avoid Optimizing Speed by Sacrificing Quality

Setting a rule like "every PR must be green in 3 minutes" without considering risk tempts teams to disable slow but critical checks. Setting "as few bugs as possible" discourages reporting defects. Therefore, **balance signals**: feedback time, reliability, reproducibility, protected risk areas, cost, and real-world consequences.

A longer integration test can be worth keeping if it detects data-loss risks unit tests cannot see. Teams can optimize environment setup, run selectively, or schedule runs—but **never implicitly assume a risk is verified** when a test was skipped.

## 12. Roles Across the Early Feedback Loop

Early feedback is a shared responsibility, even if one group coordinates quality practices.

| Role | Early Contribution | What Feedback Do They Need? |
| --- | --- | --- |
| **Product/Business Analyst** | Clarify needs, rules, criteria, and risk priorities | Ambiguities, counterexamples, acceptance gaps |
| **UX/User Research** | Clarify journeys, context, usability | Confusing flows, user errors, unmet needs |
| **Developer** | Review solutions, self-test logic and integration | Reproducible deviations, contracts, boundary conditions, CI signals |
| **Tester/QA** | Ask counterexample questions, design oracles, select risk-based tests | Requirement decisions, design changes, valid builds and data |
| **Tech lead/Architect** | Verify invariants, service boundaries, resilience | Concurrency, data, authorization, and performance risks |
| **Security/Operations** | Assess permissions, configs, operational signals, deployment | Vulnerabilities, dependencies, misconfigurations, incidents, controls |
| **Acceptance/User Rep** | Confirm fitness for intended purpose | Real-world evidence, limitations, and remaining risks |

Practices like **Three Amigos** are not mandatory ceremonies or long meetings; they help business, implementation, and testing views resolve disagreements early. In small teams, one person may wear multiple hats, yet the **right questions and approval authority** remain essential.

## 13. Prioritizing Early Detection by Risk

Not all omissions carry equal consequences. Teams should combine **likelihood and impact**, factoring in uncertainty, to choose where early feedback matters most.

| Risk | Consequence | Useful Early Detection | Necessary Follow-Up Verification |
| --- | --- | --- | --- |
| Confirming "submitted" when data not saved | Student may lose work / miss deadline | Review state invariants and API contract | Timeout integration + record observation |
| Leaking another student's submission | Privacy breach | Authorization review, threat modeling | Unauthorized API tests and suitable security testing |
| Wrong deadline timestamp | Wrongfully rejects valid work or accepts late work | Review timezone, server clock, boundary examples | Time-controlled unit/API/E2E tests |
| Exact-limit file rejected | Inconvenience, blocks near-deadline submissions | Pre-code boundary table | Byte-exact unit/API tests |
| Confusing status message | User resubmits or gives up | Early prototype/usability testing | Validation with target group/context |
| Slightly misaligned decorative icon | Mostly visual unless blocking function | UI review against criteria | Priority-based check on relevant devices |

For **critical-impact** failures (safety, privacy, unrecoverable data), never ignore them simply because estimated likelihood is low. When evidence for an important risk is missing, report **insufficiently verified** with owner and required actions.

### 13.1. Just Enough Early Checking to Reduce Uncertainty

When a requirement is unclear, one business example yields more value than 100 automated tests. When an algorithm just changed, a few boundary unit tests and a review beat a slow E2E run. When a failure occurs only under load or on real devices, select representative follow-up tests instead of forcing every verification into the coding phase.

Each cycle aims to **reduce the next biggest uncertainty**:

1. Unsure **what to build**? → validate needs and clarify requirements.
2. Unsure **whether the design preserves invariants**? → review design.
3. Unsure **whether code implements rules properly**? → unit/component tests.
4. Unsure **whether layers coordinate properly**? → contract/integration tests.
5. Unsure **whether users achieve goals in real environments**? → validation and system evaluation.
6. Unsure **whether operations introduce new scenarios**? → monitor, respond to incidents, and improve.

## 14. Common Misconceptions

| Misconception | Why It Is Incorrect | Right Practice |
| --- | --- | --- |
| "Only QA is responsible for finding bugs" | Errors/defects can enter at product/design decisions | Invite multiple verification perspectives at every decision point |
| "Adding more early tests is always better" | Tests with poor oracles or unrelated to risk add cost and noise | Pick tests for the right behavior, right level, and maintainability |
| "Early detection always saves a fixed multiplier" | Costs depend on many factors; no universal ratio exists | Estimate by blast radius and rework effort |
| "Good requirements review means E2E isn't needed" | Reviews do not test real interactions, data, or deployed configs | Combine static and dynamic testing by risk |
| "Green CI proves the feature is safe" | CI only evaluates what was defined and executed | Disclose existing checks, missing checks, and residual risk |
| "UI bug means frontend bug" | Failure may stem from API, design, data, or config | Investigate from expected/actual and cross-layer evidence |
| "Flaky tests just need retrying until green" | Retries can mask real failures and erode signal trust | Find root cause, isolate data/sync, log issues |
| "Early testing eliminates post-release monitoring" | Real environments and needs may differ from assumptions | Monitor safely, learn from incidents, and strengthen early tests |
| "One PASS means zero risk" | Cannot test every input, state, and condition | State scope, confidence level, and remaining risks |

## 15. Practice Exercise: Building a Feedback Loop for Course Enrollment

A platform has a course enrollment feature with **assumed finalized business rules**:

- Each class is capped at **30 valid enrolled students**.
- While seats remain, eligible students can enroll; if two compete for the last seat, **at most one** may be confirmed.
- Upon successful persistence, the system returns an enrollment ID; resending the same request with a supported key creates no duplicate record.
- Students may view only their own enrollment data unless granted another role.

The development team makes these observations:

**A.** The initial user story only states "must not exceed capacity" without clarifying whether pending enrollments count.

**B.** The design lets two concurrent requests both read "1 seat left" and write enrollments in separate transactions without conflict control.

**C.** Unit tests for the capacity-check function still PASS because they send requests sequentially.

**D.** In integration, the server returns success just before the enrollment record is durably persisted; storage occasionally stops responding.

**E.** In a trial with new users, many cannot tell "pending" from "enrolled," even though status values match the API contract.

### Tasks

1. For A–E, identify **the earliest possible detection point** and **who needs feedback**.
2. Write **one invariant** and **one concurrent test case** to verify the 30-seat limit.
3. Explain why C does not prove safety against B.
4. Distinguish how D can be a **contract failure** while E can be a **validation gap**, and what basis is needed to conclude each.
5. Propose a check sequence across PR, integration, and pre-release; name at least two limitations that this sequence alone cannot guarantee.

### Solution Guide

**1. Detection points and recipients:**

| Item | Appropriate Timing | Primary Feedback |
| --- | --- | --- |
| **A** | Refinement / requirements review, pre-design | Product/BA finalizes definitions of "enrolled," "pending," and capacity impact |
| **B** | Design review, sequence diagrams, and concurrency invariants | Tech lead/dev proposes atomic update / contention control |
| **C** | Unit test design and code review | QA/dev spots missing concurrency case, selects follow-up integration check |
| **D** | Pre-code state contract review; fault-injection integration tests | API/storage dev fixes confirmation timing and timeout handling |
| **E** | Early prototype/usability test; continued validation pre-rollout | Product/UX clarifies status presentation, retests with representative users |

**2. Invariant** when capacity-counting enrollments are defined:

~~~text
0 <= valid_seat_occupying_enrollments <= 30
~~~

If business counts pending statuses toward capacity, explicitly define which statuses "occupy a seat" before applying the invariant.

**Concurrent test case:** prepare a class with 29 valid occupied seats, two eligible test accounts, and no leftover interfering enrollments. Send **two enrollment requests for the last seat nearly simultaneously** via the real API in a test environment; observe responses, IDs, statuses, and final record count. Expect **at most one request confirmed**, never exceeding 30 seats; if both confirm and total becomes 31, mark FAIL. If the environment cannot create concurrency or observe final state, mark BLOCKED/INCONCLUSIVE accordingly.

**3. Regarding C:** sequential unit tests evaluate logic under a single execution order. Race conditions depend on interleaved reads and writes; they require invariant review and concurrent execution tests over shared state. Repeating concurrent runs raises detection chances without **absolutely proving** every interleaving is safe.

**4. D and E:** for D, if the contract specifies reporting success only after durable persistence, returning success when no record exists is a verifiable failure via responses and the data store. For E, if technical statuses are right yet real users cannot tell whether they got a seat, communication and **UX requirements may need revision**; this requires observational evidence, usage goals, and success criteria. Avoid calling it a code defect without a deviation from active requirements.

**5. Proposed sequence:** PR runs lint/type checks, boundary unit tests, and enrollment mechanism reviews; integration runs concurrency, retry, and persistence-failure tests; pre-release runs E2E, authorization checks, and usability/UAT with target users. Limitations remain such as **load-environment representativeness**, **real devices/networks**, **untriggered concurrency schedules**, **unfinalized oracles**, and **post-rollout config risks**. Thus, document residual risks and monitor operations.

## 16. Checklist for Applying Early Detection and Feedback

- [ ] **Needs/value** reviewed with stakeholders before locking solutions?
- [ ] **Requirements** clear on data, boundaries, permissions, time, negative cases, and acceptance criteria?
- [ ] **Counterexamples** and boundary values discussed before implementation?
- [ ] **Design** covers state diagrams, invariants, error handling, retries, concurrency, and authorization boundaries?
- [ ] **Oracles** finalized from trusted sources, not simply copied from the software under test?
- [ ] **Code** covered by reviews, static checks, and risk-focused unit/component tests?
- [ ] **CI** delivers actionable, reliable feedback to owners tied to specific builds?
- [ ] **Integration** checks real contracts, final state, permissions, and dependencies in meaningful environments?
- [ ] **E2E/validation** executed for user tasks and risks unprovable at the unit level?
- [ ] **Data/environments** reproducible without exposing sensitive information?
- [ ] **Findings** clearly state expected/actual, preconditions, evidence, impact, and recipient?
- [ ] **Feedback** led to a decision, fix/clarification, and re-verification with suitable regression?
- [ ] **Unverified risks** disclosed before release decisions?
- [ ] **Operations** has monitoring signals and a learning loop to improve early checks for future iterations?

**Key Takeaway:** early detection and feedback is the principle of building **short, reliable, risk-oriented learning loops**. Verify needs while they are still hypotheses, verify rules while they are still requirements, verify invariants while they are still designs, verify logic while it is still code, verify interactions during integration, and verify fitness for use when the product reaches users. Every finding creates value only when **turned into action and re-verified**; every PASS holds meaning only within **the scope of gathered evidence**.
