# Distinguishing Mandatory Requirements from Design Choices

When solving a computer science problem, two questions easily get mixed together:

1. **What must the system be able to do, and under what conditions?**
2. **How will we build the system to achieve those things?**

The first question belongs to **requirements and specification**; the second belongs to **design and implementation**. Treating an implementation option as a mandatory requirement can box a team out of better solutions. Conversely, treating a truly mandatory constraint as an optional preference risks functional bugs, data loss, or contract violations.

Separating these two layers is a fundamental skill of **computational thinking**: first establish what must be true, then choose algorithms, data structures, programming languages, databases, operating systems, and component wiring to realize it.

## 1. One Problem, Multiple Valid Solutions

Suppose a learning platform lets users enroll in a class with limited seats. The business stakeholder says:

> "Allow enrollment only when seats remain; each student can enroll only once; after successful enrollment, the user must be able to view their status."

These are expectations about **observable behavior** and **data consistency**. Several different implementations can satisfy them:

- Using a relational database with transactions and a unique constraint.
- Using a queued enrollment coordinator service with durable persistence.
- Using conditional updates on a data store supporting appropriate atomic operations.

You cannot immediately conclude which is best without knowing scale, allowed latency, deployment environment, technology constraints, and required fault tolerance. What they share is that **every valid design must uphold the confirmed requirements**.

Compare these statements:

| Statement | Initial classification | Reason |
| --- | --- | --- |
| "There must never be more enrollments than class capacity." | Mandatory correctness requirement | States a condition outputs must satisfy. |
| "Each student has at most one active enrollment for the same class." | Mandatory business requirement | Defines what is permitted to happen. |
| "Use PostgreSQL to store enrollments." | Design choice **if no external constraint exists** | Specifies a particular technology. |
| "Use a transaction to update seat count and the enrollment record." | Design solution aiming for atomicity | States a mechanism to meet the requirement; may become an approved technical constraint. |
| "After a valid request, respond within at most 500 ms at the 95th percentile under defined load." | Quality requirement **if agreed upon** | Has a testable target and affects user experience. |
| "Use Redis cache to be faster." | Design choice | Caching is only one of many ways to improve performance. |

**Not every sentence naming a technology is an arbitrary choice.** If an integration contract mandates a specific protocol, standard, or environment, that can be a **mandatory constraint** of the problem. Always inspect the **source of the requirement** instead of classifying by wording alone.

## 2. Distinguishing Requirements, Constraints, Assumptions, and Design Decisions

In a real project, at least five categories of information should be recorded separately:

| Category | Answers the question | Example | Handling |
| --- | --- | --- | --- |
| **Mandatory requirement** | What must hold for a solution to be accepted? | Do not accept more enrollments when full. | Verify via acceptance criteria. |
| **Constraint** | Which limits must options obey? | Must integrate with the school's existing API. | Reject designs violating the limit. |
| **Priority objective** | Given multiple valid designs, what do we want to optimize? | Reduce response time, operating cost, or maintenance effort. | Compare options against metrics. |
| **Assumption** | What are we treating as true but have not verified? | Each class sees only a few dozen enrollment requests per minute. | Record explicitly, validate, or assess risk if false. |
| **Design decision** | Which concrete approach is chosen to satisfy requirements? | Store data in relational tables with a unique key. | State rationale, trade-offs, and verification method. |

### 2.1. Functional Requirements and Quality Requirements

**Functional requirements** describe behavior the service must provide, such as:

- Authenticated users can submit a class enrollment request.
- The system returns a success status or a defined rejection reason.
- Users can view classes they are enrolled in.

**Non-functional requirements** or **quality requirements** describe operating attributes and conditions, such as:

- Response latency within a defined threshold under defined load conditions.
- Fault recovery capability at a defined level.
- Only appropriately authorized users can read or modify enrollment data.
- Data must be stored durably after returning success, within a defined failure scope.

Do not interpret "non-functional" as "unimportant" or "nice to have." A quality requirement **can be a mandatory condition**, just like a functional one. Quality is only meaningfully verifiable when measurement method and operating context are stated clearly.

### 2.2. Is Any Requirement "Inherently Mandatory" on Its Own?

Whether something is mandatory always ties to a **specific scope and agreement**. For example, "must work offline" may be mandatory for an offline study app, yet not every learning platform has that requirement.

Common sources making a constraint mandatory include:

- Agreed and accepted business objectives.
- Contracts, organizational processes, or external integration requirements.
- Legal, security, and access-control rules applicable in the real context.
- Physical, resource, or environmental limits that cannot be bypassed.
- An approved architectural decision applied to the project.

Designers need to know **who confirms it** and **what criterion proves** the requirement is met. Do not invent a rule in the specification and treat it as an official constraint without basis.

### 2.3. Why Can a "Solution" Become a Constraint?

Suppose initially the team may pick any database management system. At that time, "use PostgreSQL" is a **design option**. If the project later signs an integration contract allowing deployment only on infrastructure licensed for PostgreSQL, the earlier choice becomes a **project constraint**.

This does not change the logical rule: a new constraint source simply narrows the valid design space. Therefore, requirements records should retain **source, approval status, and change history**.

## 3. Mathematical Model: Requirements Define the Valid Solution Set

We can view each feasible design or implementation as an element \(d\) in candidate set \(D\). Mandatory requirements correspond to propositions \(R_1(d),R_2(d),\ldots,R_k(d)\).

The valid design set is:

\[
D_{\text{valid}}=\{d\in D\mid R_1(d)\land R_2(d)\land\cdots\land R_k(d)\}.
\]

Only after finding options in this set do we compare cost, speed, or maintainability using an objective function, for instance:

\[
\min_{d\in D_{\text{valid}}}\operatorname{Cost}(d).
\]

This model distinguishes:

- **Hard constraint**: violating it eliminates the option.
- **Soft objective**: can be balanced against other objectives once hard constraints are met.
- **Model assumption**: treated as true during reasoning; if false, conclusions may no longer hold.

For example, an algorithm might be faster yet fail on duplicate IDs. If the specification requires handling duplicates properly, that algorithm is invalid regardless of how good its benchmark score is.

### 3.1. Invariants Express Part of a Requirement

For a class with capacity \(C\), active enrollments \(B\), and remaining seats \(A\), the specification can require:

\[
C=A+B,\qquad 0\leq A\leq C,\qquad 0\leq B\leq C.
\]

These are **invariants**: properties that must hold in every state committed as valid.

On a successful enrollment, the desired state transition is:

\[
(A,B)\longrightarrow(A-1,B+1)\quad\text{when }A>0.
\]

If no seats remain, the transition must not execute and an appropriate rejection result must be returned. At this level, the specification does not mandate row locks in a database, queues, or a specific synchronization tool; those are design choices to uphold the invariant under concurrent requests.

### 3.2. Limits of Abstract Models

The notation above assumes seat counts and enrollment counts can be observed as one **consistent state**. In reality, data may live across multiple tables or services. If the system stores \(A\) and \(B\) separately, ensuring atomic state transitions is the design's responsibility.

The model helps state what must be true, while knowledge of **operating systems, database transactions, networks, and process failures** helps figure out how to guarantee it.

## 4. From a Vague Statement to a Verifiable Specification

Users often express needs at the intent level:

> "I want to find courses fast, enroll easily, and avoid duplicate enrollments."

This is a good starting point for exploring the problem, yet insufficient for writing test criteria. We must clarify behavior, conditions, and expected outputs.

### 4.1. Turning Statements into Requirements

| Vague statement | What needs clarifying | Example agreed specification |
| --- | --- | --- |
| "Find fast" | What load, how much data, measured where? | At 100 requests/second, 200,000 courses, and the designated test environment, 95th percentile search API response time does not exceed 400 ms. |
| "Enroll easily" | Which user steps and messages? | Logged-in users can submit an enrollment request from the class detail page and receive a clear status message. |
| "No duplicates" | Duplicate by which key and within what scope? | No two **active** enrollment records exist for the same (learner, class) pair. |
| "Secure" | Against which threats, who has what permissions? | Users can only read their own enrollments unless granted appropriate admin permissions. |
| "No data loss" | What durability level under which failure types? | After returning success, enrollment state must survive application process restarts via the designated storage mechanism. |

Figures like 100 requests/second, 200,000 courses, and 400 ms are **hypothetical illustrative examples for writing criteria**, not universal standards. Teams must measure and confirm targets based on real needs.

### 4.2. Requirement Writing Template

A requirement can be documented using a template:

~~~text
Requirement ID:
Source and approver:
Scope / target object:
Preconditions:
Actor and trigger event:
Mandatory behavior:
Outcome and post-state:
Exceptions / edge cases:
Acceptance criteria:
Priority and approval status:
~~~

Illustrative example:

~~~text
ID: ENR-01
Source: Class Enrollment Business Owner
Inputs: user_id, class_id of a valid request
Preconditions: User is authenticated and permitted to enroll
Rules: Accept only if class has seats remaining and user does not
       already have an active enrollment for that class
Success postconditions:
  - Exactly one active enrollment exists for (user_id, class_id)
  - Active enrollment count does not exceed class capacity
Rejection postconditions:
  - Does not increase active enrollment count
Acceptance criteria:
  - First-time enrollment when seats remain succeeds
  - Rejected when full
  - Resending the same request does not create a second active record
  - Two requests competing for the last seat do not exceed capacity
~~~

This template describes **external properties and consistency**. It does not yet decide which database engine, API framework, or queue vs. lock to use.

### 4.3. Preconditions, Postconditions, and Invariants

Three concepts play distinct roles:

- **Precondition**: what must hold before an operation covered by the contract.
- **Postcondition**: what is guaranteed after the operation finishes with a defined outcome type.
- **Invariant**: a property that must hold across all valid system states or within an algorithm scope.

For example, "user is authenticated" can be a precondition of enrollment; "on success, one active enrollment exists" is a postcondition; "never exceed capacity" is a system invariant.

Specify **how precondition violations are handled** if events can arrive externally. For instance, an unauthenticated user sending a request must receive an appropriate rejection response instead of letting the program crash uncontrollably.

## 5. Same Specification, Different Algorithm Choices

Consider the requirement to find a course by **exact code**:

> Given a set of courses and code \(x\), the system must return the matching course if it exists, or a not-found status. Course codes are unique within the defined scope.

Several options:

| Option | Suitable when | Modeled lookup cost | Trade-off |
| --- | --- | --- | --- |
| Sequential list scan | Small data or very few queries | \(O(n)\) worst case | Simple, needs no extra structure. |
| Binary search on sorted array | Data ordered by code with efficient indexed access | \(O(\log n)\) | Must maintain order; array updates can be costly. |
| Hash table by code | Frequent exact lookups | Typically \(O(1)\) average/expected | Uses extra memory, handles collisions; worst case can be slower. |
| Database query with suitable index | Data stored in DBMS | Depends on index type, query plan, and I/O | Includes network, transaction, and query-optimization costs. |

These complexities depend on cost-model and data-structure assumptions. **Requiring exact lookup** does not equate to **requiring binary search**. If the system must support fuzzy search, accent-insensitive matching, or relevance ranking, the specification has changed and chosen methods may differ too.

### 5.1. Example: Two Functions Satisfying the Same Contract

Suppose input is a **non-decreasingly sorted** integer list, requiring the first occurrence index of \(x\), returning \(-1\) if absent.

~~~python
def first_linear(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1


def first_binary(sorted_values, target):
    lo, hi = 0, len(sorted_values)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if sorted_values[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    if lo < len(sorted_values) and sorted_values[lo] == target:
        return lo
    return -1


cases = [
    ([], 7, -1),
    ([2], 2, 0),
    ([2, 4, 4, 9], 4, 1),
    ([2, 4, 4, 9], 5, -1),
    ([2, 4, 4, 9], 9, 3),
]
for data, target, expected in cases:
    assert first_linear(data, target) == expected
    assert first_binary(data, target) == expected
~~~

The **specification** requires the right output for valid input lists. The **designs** differ in how they search: linear scan vs. interval narrowing. If the problem permits unsorted lists, `first_binary` no longer satisfies the specification without adding a sort step or changing handling.

### 5.2. Notes on Performance Targets

You cannot pick an algorithm solely by looking at \(O\) notation and conclude all speed requirements are satisfied. A search API also incurs network transfer, authentication, data queries, response serialization, and rendering. If quality requirements specify end-to-end latency, measure **end-to-end** under the specified load conditions.

A design with a good algorithm that makes many round-trip database calls over a network can be slower than a design using batched queries. Implementations must therefore be evaluated in a **realistic system model**.

## 6. Technical Constraints: When the "How" Truly Is Mandatory

Not every requirement describes purely outputs. Some **input or environment** limits directly narrow how the problem can be solved:

| Constraint with identified source | Design consequence |
| --- | --- |
| Must run on devices with published RAM limits | Must account for peak memory and allocation patterns. |
| Must stay compatible with existing system APIs and data formats | Must adhere to agreed interface contracts. |
| Must operate when temporarily offline | Must define offline available data, sync, and conflict resolution. |
| Data must be encrypted in transit per applicable policy | Protocols and key management are mandatory parts of the solution. |
| Certain operations must finish within hard device deadlines | Needs real-time analysis, scheduling, and worst-case bounds. |

For instance, if an app only requires "look up lesson code accurately", a hash table or binary search is a choice. If the device lacks enough memory for a large hash table, the RAM limit becomes a constraint that can eliminate that option.

When stated requirements conflict, never silently drop one condition. Recognize that **the solution set may be empty**, clarify priorities, and request scope, service-level, or resource adjustments from decision-makers.

### 6.1. Avoiding "Premature Design" in Requirement Language

Compare two phrasings:

- "The system must send email through a RabbitMQ queue to respond quickly."
- "The enrollment operation must return a result to the user within the confirmed threshold; sending confirmation email may complete asynchronously within the defined deadline."

The first sentence hardcodes a specific product without proving it is an external constraint. The second describes behavior and time boundaries, leaving room for another queue, an event-driven email service, or another suitable mechanism. If the project truly **must** use RabbitMQ due to an approved environment standard, record it as a separate constraint with its confirmation source.

## 7. Real-World Scenario: Protecting the Last Seat Under Concurrent Enrollment

This is the clearest illustration of the gap between a **correct specification** and an **algorithm that looks right when run alone**.

### 7.1. Requirements and Invariants

Suppose a class has \(C=30\) seats. The system must guarantee active enrollments \(B\) always satisfy:

\[
0\le B\le C.
\]

The system also must never create two active enrollments for the same (learner, class) pair.

These are mandatory rules of the scenario. Handling simultaneous contention is the design problem.

### 7.2. Why Can Check-Then-Update Fail?

A naive implementation:

~~~text
request_register(user, class):
    seats = read_remaining_seats(class)
    if seats <= 0:
        return "full"
    save_remaining_seats(class, seats - 1)
    insert_enrollment(user, class)
    return "success"
~~~

If only 1 seat remains, two requests A and B can both read \(seats=1\). Both pass the check, and both record successful enrollment. Although each request looks like it followed "check before decrement", the final state can hold **two enrollments for one seat**.

That is a **race condition**: outcome depends on operation interleaving order. The bug appears when the specification assumes one consistent update step, while the implementation splits it into unprotected steps.

### 7.3. One Design Option: Transactions and Conditional Updates

When using a relational database with suitable transactions and locking/concurrency support, a pattern is:

~~~sql
BEGIN;

UPDATE class_sessions
SET remaining_seats = remaining_seats - 1
WHERE id = :class_id
  AND remaining_seats > 0;

-- If affected rows = 1:
--   INSERT active enrollment record for (user_id, class_id)
--   COMMIT when INSERT succeeds and all conditions are satisfied.
-- If not updated, INSERT fails, or a constraint is violated:
--   ROLLBACK and return the corresponding result.
~~~

This is an **illustrative pattern**, not copy-paste SQL valid across every DBMS. Parameter syntax, affected-row checks, locking, isolation levels, and error handling must match the actual DBMS. An appropriate unique constraint is needed to prevent duplicate enrollments; if only active enrollments count as duplicates, the uniqueness rule must reflect that active status accurately.

In systems supporting needed atomicity, conditional updates guard seat reservation; placing seat decrement and enrollment creation in the **same transaction** avoids one succeeding while the other fails.

### 7.4. Another Option: Serializing Requests

Another design routes enrollment requests for the same class into a sequential processing stream managed by a coordinator. The processing unit maintains consistent state and decides each enrollment one at a time.

This option must also address:

- What happens if the worker process crashes mid-way?
- Does a request retried after timeout produce side effects twice?
- Which state is persisted durably and when is success acknowledged?
- If multiple workers exist, what prevents conflicting processing for the same class?

Thus, **a queue alone does not automatically guarantee correctness**. Processing contracts, durability, deduplication, and proper coordination are required.

These two designs look very different, yet both must prove the exact same invariant \(B\le C\) and no-duplicate-enrollment rule.

### 7.5. Requirements Must Be Separated from Business Policy

"No duplicate enrollments" also needs clarification:

- Can a student cancel and re-enroll?
- When enrollment fails, is a history record saved?
- Should a repeated request return the prior success or an "already enrolled" error?
- If a course has multiple class offerings, is the duplicate key per course or per class offering?

These questions belong to **business specification**. A design can be rock-solid transactionally yet still wrong if the team misunderstood the scope of "once."

## 8. Quality Requirements Must Not Become Slogans

Saying "the system must be fast, secure, and stable" gives no concrete way to verify. To count as mandatory requirements, specify **metrics** and **conditions**.

### 8.1. Latency and Throughput

A testable example:

> In the designated test environment, with a database of 200,000 courses and a load of 100 requests/second following the described user model, at least 95% of valid search requests must have API response time at most 400 ms; server error rate does not exceed the agreed threshold.

Agree on sampling method, measurement duration, probe placement, ramp-up vs. steady load, warm vs. cold caches, and whether failed requests count in the latency distribution. Without these details, two teams can both report "passed" while measuring different things.

The 400 ms threshold is an illustrative assumption, not a universal standard. Confirm it with owners responsible for user experience, cost, and load conditions.

### 8.2. Availability and Durability

Two easily conflated concepts:

- **Availability**: the service can accept and serve requests during the observation period under a clear definition.
- **Data durability**: committed data survives specified classes of failures.

A system can stay up while returning wrong data; or suffer brief downtime without losing saved records. Therefore, specify each attribute separately.

### 8.3. Security, Privacy, and Access Control

"Secure" should be turned into testable rules: who may read or modify which data, what authentication is required, what happens when permissions are missing, and how sensitive data is transmitted and stored within applicable policy.

For example, "learners can view only their own enrollments" is a requirement; "put permission checks in a specific middleware" is a design choice, unless that mechanism is mandated by the environment or official architecture.

## 9. Testing to Verify Requirements, Independent of One Implementation

A good test suite tests the **behavioral contract** instead of coupling tightly to volatile internal details.

### 9.1. Acceptance Test Examples

For the capacity constraint:

| ID | Context | Action | Acceptance outcome |
| --- | --- | --- | --- |
| AC-01 | Class has 1 seat left; user not enrolled | Send valid request | Enrollment succeeds; 0 seats left. |
| AC-02 | Class has 0 seats left | Send valid request | Rejected; active enrollment count unchanged. |
| AC-03 | User already has active enrollment | Resend request | No second active enrollment created. |
| AC-04 | Class has 1 seat left; two different users | Send nearly concurrently | At most 1 request succeeds; total enrollments do not exceed capacity. |
| AC-05 | Error during data persistence step | Inject controlled fault in test env | Never leave seats decremented without active enrollment, or vice versa. |
| AC-06 | Request succeeds but response lost | Retry per defined retry rule | Enrollment state stays consistent and no duplicate active record appears. |

These tests apply whether the system uses SQL transactions, an enrollment coordinator, or another architecture.

### 9.2. Distinguishing Verification from Validation

In software engineering, two related activities have distinct goals:

- **Verification:** do the design and program satisfy the **written specification**?
- **Validation:** do the specification and results truly meet **real user needs and usage context**?

For instance, software can pass every test for "a student enrolls in a course only once." Yet if real business rules let learners join multiple **class cohorts** of the same course, the initial specification misstated the need. Passing tests does not fix a misunderstood problem.

### 9.3. Unit Tests and System Tests Have Different Scopes

A pure function computing remaining seats can be unit-tested on individual inputs. However, correctness under concurrent requests needs **integration or system tests** with real transaction mechanisms; mocked unit tests rarely catch full race conditions.

Latency requirements must also be measured in a sufficiently representative environment, not deduced merely from an algorithm having \(O(\log n)\) complexity.

## 10. Tracing from Needs to Tests and Design Decisions

A feature-rich system easily loses track of "why this code exists." The fix is maintaining **traceability** across requirements, implementation choices, and verification evidence.

Example:

| Req ID | Proposition that must hold | Referenced design decision | Verification evidence |
| --- | --- | --- | --- |
| ENR-01 | Never exceed capacity | Conditional update and transaction | AC-01, AC-02, AC-04, AC-05 |
| ENR-02 | No duplicate active enrollments | Unique constraint on business key | AC-03, AC-06 |
| SEARCH-01 | Accurate lookup by course code | Index on code, parameterized query | Unit tests for existing/missing codes |
| PERF-01 | Respond within threshold at defined load | Indexes, batched queries, service config | Load-test report per approved scenario |

**Each design decision may serve multiple requirements**, and one requirement may require multiple coordinating mechanisms. Traceability tables aid change impact analysis: if switching databases, you do not rewrite all business statements; you must prove the new design still meets the related requirements.

### 10.1. What Should a Design Decision Record Capture?

A brief decision note can include:

~~~text
Problem:
  Need to prevent over-capacity enrollments during concurrent requests.

Related requirements:
  ENR-01, ENR-02; response time per PERF-...

Options considered:
  A. Conditional update inside a DB transaction
  B. Per-class sequential processor

Decision:
  Choose A within current scope.

Assumptions:
  DB supports suitable transactions / concurrency control.

Rationale:
  System already stores all enrollments in the same DB;
  reduces number of components to operate.

Trade-offs and risks:
  Possible lock contention on very popular classes;
  must handle retries and unique constraints.

How to prove:
  Concurrency tests, transaction fault tests, latency, and durability tests.
~~~

Recording decisions this way lets future maintainers swap implementations while knowing **what must not change**.

## 11. A Practical Workflow from Specification to Design

When given a requirement, follow these steps sequentially.

### Step 1 — Gather Initial Statements

Record the need in stakeholders' language. Do not rush to name libraries, algorithms, or databases. If they already named a technology, ask **why it must be used**: is it an external constraint or a suggestion from experience?

### Step 2 — Define Problem Boundaries

Clarify scope, inputs, outputs, actors, edge cases, and other dependencies. On a learning platform, is "one enrollment" for a course, a specific class, or a cohort? Does "enrollment succeeded" include payment confirmation?

### Step 3 — Categorize and Confirm

Place each item into functional requirements, quality requirements, constraints, priority objectives, assumptions, or design proposals. Every mandatory item needs a **confirmation source** and **verification criterion**. Flag unclear items instead of filling gaps with guesses.

### Step 4 — Write a Verifiable Specification

Use preconditions, postconditions, invariants, and acceptance scenarios. If performance numbers exist, record load, scale, environment, and measurement method. If concurrent data exists, describe behavior when two requests contend and when requests are retried.

### Step 5 — Develop Multiple Valid Design Options

Consider algorithms, data structures, APIs, storage, and system mechanisms. Eliminate options violating hard requirements. Only then compare speed, memory, development cost, operations, and scalability.

### Step 6 — Record Decisions and Evidence

Document chosen option, rationale, assumptions, trade-offs, and accompanying tests. Revisit when needs, load, environment, or integration requirements change.

### Step 7 — Escalate When Conflicts or Infeasibility Arise

If two mandatory requirements conflict—for instance, "work completely offline" and "every action must be confirmed immediately by the central database before succeeding"—do not silently drop one condition. Clarify the meaning of "success", consistency level, and offline behavior, then re-agree on the specification.

## 12. Common Mental Traps

### Trap 1. Mistaking a Familiar Tool for a Requirement

"Our team always uses Redis" reflects habit or internal standards needing source verification. It does not prove the enrollment feature **must** use Redis.

**Fix:** ask "if we change the tool, are users or contracts violated?" If not, it is very likely a design choice.

### Trap 2. Considering Only the Happy Path

A spec saying "clicking enroll saves successfully" misses full classes, duplicate registrants, network drops, timeouts, and simultaneous requests.

**Fix:** document failure states, edge conditions, invariants, and retry handling policy.

### Trap 3. Treating Every Optimization Goal as Mandatory

"Respond as fast as possible" is an unthresholded goal that trades off against cost. "95th percentile at most 400 ms under load condition X" is a quality constraint **if approved**.

**Fix:** clarify required thresholds vs. goals simply optimized within resource limits.

### Trap 4. Assuming Everything in the Document Is Permanently Fixed

Requirements evolve; once-reasonable design choices can stop fitting when user volume grows or infrastructure shifts.

**Fix:** maintain requirement IDs, approvers, versions, assumptions, and traceability to tests.

### Trap 5. Testing Implementation Instead of Testing the Contract

If tests assume the system "must call `lock_class()`" while the requirement is only not exceeding capacity, tests block other valid designs.

**Fix:** acceptance tests should inspect observable state and behavior; internal-mechanism tests belong at the right layer tied to chosen technical decisions.

### Trap 6. Forgetting the Cost of Preserving Constraints Across Machines

A condition holding in a single Python function does not automatically hold when multiple processes update data together. Networks have latency and fail; the OS can kill processes unexpectedly; databases offer varying isolation levels.

**Fix:** specify system-level invariants and check limits of synchronization mechanisms, transactions, and retry behavior.

## 13. Practice Exercises with Analytical Answers

### Exercise 1 — Classifying Statements

A team developing a lesson management system records:

1. Each lesson must have a unique identifier.
2. Lesson IDs are looked up using a hash table.
3. The UI must respond within the confirmed threshold under test load.
4. The app may use React or Vue.
5. Data must be compatible with the API specified by a partner system.
6. Expected concurrent users are around 200, unmeasured so far.

**Suggested answer:** (1) data requirement; (2) data structure choice; (3) quality requirement if given concrete metrics and confirmed; (4) allowed design option set; (5) integration constraint; (6) unverified assumption. If React or Vue are the only permitted technologies under an approved standard, that limit also becomes a constraint.

### Exercise 2 — Rewriting a Vague Requirement

Prompt: "The system needs to find courses very fast." Point out at least four missing pieces of information before testing is possible.

**Suggested answer:** whether search is by code or keyword; record count; concurrent requests/second; latency threshold; percentile or metric; hardware environment; measurement point (API vs. UI); handling for zero-result queries. Without these details, it is hard to conclude a solution meets the goal.

### Exercise 3 — Requirement or Solution?

Prompt: "The system must not lose enrollments reported successful when the app process restarts, so it must use Kafka."

**Suggested answer:** the first clause is a **data durability requirement within the stated failure scope**. The second clause is an **under-justified design proposal**: persisting transactions in a durable database or another mechanism could also meet it. If existing architecture mandates Kafka, cite the source and record that constraint separately.

### Exercise 4 — Spotting Missing Specification

Prompt: "Once a student is enrolled, the next button click must report already enrolled." Examine this requirement when a student cancels and re-enrolls, or when the first request succeeded yet the response was lost.

**Suggested answer:** must define *active* enrollment, cancelled status, retry rules, and postconditions. "Report already enrolled" is specific UI behavior; the deeper invariant is **not creating two duplicate active enrollments** and handling committed results consistently.

### Exercise 5 — Choosing an Approach by Constraints

Prompt: look up an ID in a small list of 30 items that rarely changes, queried once per session. Is using a hash table to get \(O(1)\) average lookup mandatory?

**Suggested answer:** no. If the requirement is simply returning accurate results with acceptable latency, linear scan can be simpler and sufficient. Building a hash table incurs construction cost and memory; if lookup frequency grows sharply, the evaluation can change. Complexity notation does not turn an option into a mandatory requirement.

### Exercise 6 — Finding Contradictions

Prompt: two departments jointly require "Enrollment must be confirmed immediately when the user clicks the button, even offline" and "Never confirm success unless the central server has recorded the transaction." Can both be satisfied literally at once?

**Suggested answer:** when completely offline and unrecorded on the server, the two statements contradict each other. Agree on how results are represented—for example, "request saved on device, pending sync" vs. "successfully enrolled on central system." Separating business states is part of specifying before picking sync mechanisms.

## 14. Pre-Coding Review Checklist

A short checklist applicable to most problems:

~~~text
[ ] I understand who the users are and what outcome they need.
[ ] I have separated mandatory behavior from implementation ideas.
[ ] Constraints have clear sources and scopes of applicability.
[ ] Unverified assumptions are recorded separately.
[ ] I have defined inputs, outputs, and edge cases.
[ ] Key preconditions, postconditions, and invariants are clear.
[ ] Quality requirements have measurement conditions and pass criteria.
[ ] I know the behavior on errors, timeouts, retries, and concurrent access.
[ ] I have at least one way to test each critical requirement.
[ ] I have considered more than one design where multiple options exist.
[ ] Design decisions state rationale, trade-offs, and links to requirements.
~~~

**The overarching question** of this lesson is: *"If we swap the algorithm, programming language, database, or system wiring while keeping confirmed behavior and constraints intact, what actually changed?"*

Usually, what changed is a **design choice**; what must stay stable is the **agreed specification**. In computer science, cleanly separating these two layers helps us choose well-grounded solutions, prove correctness via logic and invariants, evaluate algorithm complexity, and verify program behavior across real-world operating systems, networks, and databases.
