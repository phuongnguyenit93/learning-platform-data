# Handling Ambiguous Requirements, Missing Information, and Unconfirmed Assumptions

A requirement like **"Learners must enroll in classes quickly, without duplicates, and only when seats remain"** seems clear enough to start coding. Yet it leaves unstated what *fast* means, whether multiple attempts by one person count as *duplicates*, at what moment remaining seats are evaluated, or what happens when two people compete for the last seat.

Filling those gaps with guesswork lets a programmer build software that works under their personal interpretation yet is **wrong relative to actual needs**. This is a fundamental risk of software development: going wrong right at the problem statement, before a single line of algorithm is written.

This lesson belongs to the **Problems and Specifications** chapter in **COMPUTER_SCIENCE_FUNDAMENTALS**. We will use computational thinking, logic, information representation, algorithms, and data structures to spot ambiguities, gather evidence, manage assumptions, and turn requirements into verifiable specifications. Examples connect how programs genuinely operate alongside operating systems, networks, and databases.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **ambiguous**, **incomplete**, and **inconsistent** requirements from **unconfirmed assumptions**.
2. Decompose natural-language statements into concrete rules, data, scenarios, and limits.
3. Ask focused clarifying questions, identify authorized decision-makers, and record answer statuses.
4. Write functional and non-functional specifications with input conditions, outputs, error cases, and acceptance criteria.
5. Distinguish **unknown** data from **false** data, applying three-valued logic where needed.
6. Design test examples for normal cases, boundaries, missing data, and concurrent access.
7. Maintain consistency across requirements, algorithms, APIs, databases, and tests when requirements change.

## 2. Ways a Requirement Can Be Unclear

### 2.1. Ambiguity

**Ambiguity** means one sentence has two or more reasonable interpretations. Information isn't necessarily missing; the wording itself carries multiple meanings.

Example:

> "Users can view recent transaction history."

Does "recent" mean 7 days, 30 days, or the last 10 transactions? Does "view" mean inside the app or downloading a file? Does "user" mean the account owner or support staff as well?

We must **establish the accepted meaning** rather than picking one interpretation at random.

### 2.2. Incompleteness

**Incompleteness** occurs when parts of the problem are left unprovided, even if existing sentences are completely clear.

Example:

> "When seats remain, learners can enroll."

We still do not know how eligibility is determined, enrollment deadlines, what the system must do on network interruption, or how remaining seats are handled across two concurrent requests. These are not necessarily the meaning of "seats remain", but **omitted business and technical scenarios**.

### 2.3. Inconsistency

**Inconsistency** occurs when two rules cannot simultaneously be satisfied under the same conditions.

Example:

- Rule A: "Do not allow cancelling enrollment after the class starts."
- Rule B: "Learners can cancel enrollment at any time."

If "at any time" includes after the class starts with no exceptions, the two rules conflict. Scope, priority, or revised rules must be settled with an authorized person.

### 2.4. Unconfirmed Assumption

An **assumption** is something temporarily treated as true to continue analysis or design, yet lacking corresponding confirmation.

Example:

> "Presumably each account can hold only one seat per class."

That may sound sensible, yet might not fit business rules: booking on behalf of someone else, multi-section classes, or temporary seat holds could exist.

Assumptions can be necessary when decision-makers are unreachable. The danger lies in **hiding assumptions inside source code as though they were approved requirements**.

### 2.5. Quick Comparison

| Issue type | Symptom | Action needed |
| --- | --- | --- |
| **Ambiguity** | One sentence has multiple interpretations | List interpretations explicitly, ask for chosen meaning |
| **Incompleteness** | No rule exists for a case that must be handled | Ask questions and supply missing cases |
| **Inconsistency** | Two rules apply together yet demand opposing outcomes | Identify sources, priorities, and unify into one rule |
| **Unconfirmed assumption** | Team infers something not yet decided | Document assumption, risk, approver, and due date |
| **Untestable** | Uses subjective words like "fast", "easy", "stable" | Define metrics, environment, and pass thresholds |

One statement can suffer from **multiple issues at once**. For instance, "instant enrollment for everyone" is ambiguous about "instant", incomplete on eligibility conditions, and potentially inconsistent with class capacity.

## 3. Sources of Ambiguity

Ambiguity arises both in natural language and at boundaries between software and its operating environment.

| Source | Unclear example | Clarifying question |
| --- | --- | --- |
| **Actors and roles** | "Users can view grades" | Learners, instructors, admins, or parents? |
| **Quantifiers** | "Most requests process fast" | What percentage of requests; how many milliseconds is fast? |
| **Scope** | "No one may edit data" | Literally no one, including admins and repair jobs? |
| **Time** | "Close enrollment at 17:00" | Which date, which time zone, is enrollment still allowed at exactly 17:00? |
| **Units and data types** | "Size under 20" | 20 bytes, MB, MiB, or 20 records? |
| **Default rules** | "If age is omitted, treat as eligible" | Should missing data count as passing or require verification? |
| **Exceptions** | "Send notification on completion" | If sending fails, does the transaction still succeed or roll back? |
| **Duplicates** | "Store each record only once" | Duplicate by ID, content, or source event? |
| **Concurrency** | "If one seat remains, accept" | How are two simultaneous requests handled? |
| **Performance** | "System serves many users" | How many concurrent users, what workload, on what hardware? |
| **Security and privacy** | "Only authorized people can read" | Who grants permissions, where checked, which fields masked? |
| **Integration** | "Fetch grades from another system" | What on slow responses, bad data, network drops, or API changes? |

Furthermore, a single term can mean different things across teams: "course" to a learner means learning content, whereas in the database it might mean a curriculum record, a term offering, or a scheduled session. Build a **glossary** whenever terminology diverges.

## 4. How Computational Thinking Clarifies Requirements

Computational thinking does not start with programming syntax. It starts by finding structure inside an unclear problem.

### 4.1. Decomposition

Break a broad requirement into independently decidable questions.

Example: "Allow students to enroll in a class."

- **Actors:** Who may enroll? Can unverified accounts be used?
- **Input data:** Student ID, class ID, eligibility, timestamp.
- **Conditions:** Class is open, student is eligible, seats remain.
- **Outputs:** Create enrollment record and update remaining seats.
- **Exceptions:** Class not found, full, re-enrollment, lost connection.
- **System requirements:** Consistency, response time limits, traceability.

This decomposes by **rules and responsibilities**, not merely by UI screens.

### 4.2. Pattern Recognition

Notice questions that recur across many problems:

- Who is authorized to perform the action?
- What is a valid input?
- Which state transitions are permitted?
- Can the operation be called twice?
- On partial failure, what state does data retain?
- Are boundary conditions inclusive or exclusive?
- How does the system prove the outcome occurred?

These patterns give us reusable **checklists of questions**, without implying every system shares the same answers.

### 4.3. Abstraction

Select information relevant to the rule under consideration.

For instance, to decide whether enrollment is possible, we can initially abstract a class as:

\[
L=(\text{open status},\ \text{capacity},\ \text{enrolled count},\ \text{deadline}).
\]

A learner is represented by identifier and eligibility status. Button color, avatars, or course slogans do not belong in the seat-allocation algorithm.

However, **abstraction does not mean omitting vital information**. If eligibility depends on study track or account tier, those fields must be included.

### 4.4. Algorithm Design and Verification

Only once rules are clear do we define processing steps: read inputs, check conditions, update state, return outputs, and verify correctness.

The complexity of one simple comparison may be **O(1)**, yet the actual database operation involves queries, locks, disk writes, and network transport. Therefore, "fast response" must still be **measured in the concrete environment**.

## 5. Process from Raw Requirements to Verifiable Specification

~~~mermaid
flowchart TD
    A["Receive initial statement"] --> B["Split into atomic requirements"]
    B --> C["Flag ambiguities, gaps, conflicts, and assumptions"]
    C --> D["Assess impact and formulate questions"]
    D --> E{"Authorized decision obtained?"}
    E -->|Yes| F["Record decision, source, and version"]
    E -->|No| G["Track open issues and limit implementation"]
    G --> D
    F --> H["Write specification and acceptance criteria"]
    H --> I["Review with stakeholders"]
    I --> J["Link to design and tests"]
    J --> K["Track changes during implementation"]
~~~

Steps can iterate; not every question gets resolved in a rigid linear order.

**Step 1 — Record verbatim.** Keep the original wording, source, date, and context. Avoid rewriting it immediately in the team's assumed meaning and losing the original nuance.

**Step 2 — Split.** One requirement should describe one verifiable behavior or constraint rather than bundling clauses with "and", "fast", "appropriate."

**Step 3 — Flag gaps.** Label "ambiguous", "incomplete", "inconsistent", "assumption" and note the impact if guessed wrong.

**Step 4 — Ask purposeful questions.** Prioritize decisions affecting correctness, security, money, data integrity, and API contracts.

**Step 5 — Confirm via proper source.** This may require the business owner, operations lead, security team, or official policy documents. Technical expertise alone does not authorize deciding business policy.

**Step 6 — Rewrite as testable behavior.** Specify conditions, data, outputs, errors, metrics, and invariants to preserve.

**Step 7 — Review and link.** Every critical requirement should point to acceptance criteria, test cases, decisions, and responsible design components.

**Step 8 — Manage changes.** When decision-makers revise interpretations, update related specifications and tests, and assess impact on stored data, APIs, and active users.

## 6. How to Ask Effective Clarifying Questions

A good question enables an authorized person to make a **concrete decision**, rather than giving more vague prose.

Instead of asking "How fast does the system need to be?", ask:

> "For enrollment confirmation, what is the target latency in milliseconds at the 95th percentile (p95), measured from server receipt of the request to sending the response, under how many requests per second?"

Instead of asking "Can people re-enroll?", ask:

> "If a student already accepted into a class submits a second request, should the system return the previous enrollment result, reject it, or create a new enrollment? Does clicking twice differ from an independent request?"

### 6.1. Suggested Question Structure

1. **Context:** State the situation and existing rules.
2. **Unclear point:** Pinpoint where multiple interpretations exist.
3. **Options:** Present alternatives with concrete consequences, without assuming one is pre-approved.
4. **Impact:** Explain effects on users, data, security, or cost.
5. **Decision-maker and deadline:** Identify who decides and when the answer is needed.

Example:

> "When only one seat remains and two enrollment requests arrive concurrently, should the system confirm exactly one and reject the other, or place one on a waitlist? The two choices lead to different data models and user experiences. Please confirm with the business owner before finalizing the API."

### 6.2. Distinguishing Three Ways to Find Answers

| Method | Suitable when | Limitation |
| --- | --- | --- |
| **Ask authorized decision-makers** | Business rules, policies, acceptable risk | Verbal answers must be recorded for reference |
| **Observe real workflows** | Operational rules undocumented | Current workflow may be a habit rather than the target goal |
| **Measure data or prototype** | Performance, UX, scale, technical feasibility | Data informs choices yet does not decide policy by itself |

In particular, never treat **existing legacy software behavior** as final proof of new requirements: the old system may contain bugs or outdated decisions.

## 7. Running Example: Class Enrollment Service

### 7.1. Initial Requirement

> "Learners enroll in classes anytime if seats remain; enrollment must be fast, have no duplicates, and send a confirmation notice."

Questions arising:

| Phrase | Possible interpretations | What must be confirmed |
| --- | --- | --- |
| "Learners" | Any account, verified accounts only, eligible users only | Access rights and study eligibility |
| "Anytime" | 24/7 or within an open enrollment window | Start, end timestamps, and time zone |
| "Seats remain" | Unheld seats, confirmed seats, paid seats | Capacity calculation and hold statuses |
| "Fast" | No noticeable lag, under 200 ms, under 2 s | Metric, threshold, load, and test hardware |
| "No duplicates" | One per person/class; one per request/transaction ID | Unique key and retry handling |
| "Confirmation notice" | On-screen response, email, push notification | Channel, timing, handling send failures |

Treat each row as **a decision to resolve**, not an invitation for developers to pick their favorite behavior.

### 7.2. Proposed Illustrative Specification After Decisions

To practice specification writing, **assume** business owners agreed on the rules below. This is a **hypothetical lesson scenario**, not an existing policy of a real platform.

- **R-01 — Permissions:** Only authenticated accounts evaluated as eligible can have enrollment confirmed.
- **R-02 — Time window:** Requests can be confirmed from **09:00 on opening day** (inclusive) to **17:00 on closing day** (exclusive), in **Asia/Ho_Chi_Minh** time zone.
- **R-03 — Capacity:** Confirmed enrollments never exceed class capacity.
- **R-04 — Uniqueness:** Each **(student_id, class_id)** pair has at most one active enrollment.
- **R-05 — Resubmission:** If the same request ID is resent with identical payload, return the stored result; if same ID with different payload, return a conflict error.
- **R-06 — Missing info:** If eligibility status cannot be determined yet, do not create a confirmed enrollment; return a verification-needed status.
- **R-07 — Response:** API confirmation output is the source of truth for operation success; email notification is handled separately and may be retried.
- **R-08 — Performance:** In the designated measurement environment, at **100 enrollment requests/second** and the agreed test data distribution, **API p95 latency does not exceed 500 ms**.

In a real product, R-08 also needs machine specs, deployed version, network placement, load sustain duration, warm-up period, and which responses are included. Numbers in the example only illustrate **how to make thresholds concrete**, not universal standards.

### 7.3. Explaining Terms Inside the Specification

A specification does not merely swap vague words for numbers. Meanings must be consistent:

- **Authenticated:** Which mechanism proves identity, and how long is an auth session valid?
- **Eligible:** Output of the eligibility service can be **true, false, or unknown**. Who updates that status?
- **Active enrollment:** Does it include held, confirmed, or pending-payment statuses? Capacity calculation depends on this.
- **Enrollment timestamp:** Use server receipt time, transaction start, or commit time? Choose consistently near the closing boundary.
- **Stored result:** Includes final errors or only successes? For transient errors, what is the retry policy?
- **Notification:** Email may arrive twice or late; is email delivery required for enrollment confirmation?

Any undecided point must remain in an **open issues list**. You cannot cite R-01 through R-08 as complete proof if terms inside them still carry two meanings.

## 8. Writing Preconditions, Postconditions, and Invariants

A specification should answer three questions: **What must hold before running? What must hold on success? What must always be preserved?**

### 8.1. Preconditions

To *confirm* enrollment in the illustrative model:

- Request carries valid student ID and class ID.
- Sender is authenticated and authorized to enroll for that student.
- Class exists and is open at the defined timestamp.
- Student is eligible per approved rules.
- Seats remain per safely updated count inside a transaction.

If a precondition **fails**, the system must return an appropriate outcome; if **unknown** because another service disconnected, specify wait/verification or transient-error policies. Those two situations are not identical.

### 8.2. Postconditions

After successful confirmation:

1. One valid enrollment record exists for the student and class.
2. Accepted seat count increases by exactly one if this is a new enrollment.
3. No duplicate active enrollment exists for the same student/class pair.
4. Confirmed enrollment ID can be returned or queried.
5. If the request replays under the idempotency policy, **no second side effect occurs**.

On failure before confirmation, data must never end up in "seat deducted without enrollment" or vice versa.

### 8.3. Invariants

Invariants are conditions that must hold in every valid state recognized by the system. For example:

\[
\forall c:\quad 0\le \text{confirmed}(c)\le\text{capacity}(c).
\]

For each class **c** and student **u**:

\[
\text{activeRegistrations}(u,c)\le 1.
\]

An invariant must be reflected in the **data-update design**, not merely in UI messages. For example, checking remaining seats in a browser cannot stop two browsers from concurrently confirming the last seat.

### 8.4. Boundary Logic and Quantifiers

Words like **"all"**, **"only"**, **"at least"**, **"at most"**, **"before"**, and **"after"** carry strict logical meanings.

- "**Only** eligible students may enroll" is a necessary condition: successful enrollment **implies** eligibility.
- "**All** eligible students enroll successfully" is a much stronger promise and can contradict finite capacity.
- "Between 09:00–17:00" should explicitly state **09:00 ≤ t < 17:00** if 17:00 is closing time.

Writing things explicitly exposes contradictions before code runs.

## 9. Handling Missing Data: Unknown Is Not False

In real systems, many values have three states: **true**, **false**, and **unknown**. If an eligibility service does not reply, we have **no** proof the learner is eligible, nor any proof they are ineligible.

### 9.1. Three-Valued Logic Truth Table for AND

Suppose the action is allowed if **A AND B**:

| A | B | Result |
| --- | --- | --- |
| True | True | True |
| True | False | False |
| True | Unknown | Unknown |
| False | Unknown | False |
| Unknown | Unknown | Unknown |

One **definitely false** condition suffices to reject the AND, even if the other is unknown. Yet if no condition is false while an unknown value remains, we **cannot confirm success yet**.

This is illustrative logic for condition evaluation, not a claim that every type of missing data must be handled identically.

### 9.2. Python Algorithm Example

The function below performs **preliminary eligibility evaluation** without writing to a database. `None` represents unknown information. Type checks catch malformed representations.

~~~python
def danh_gia_so_bo(du_dieu_kien, dang_mo, so_cho_con):
    for gia_tri in (du_dieu_kien, dang_mo):
        if gia_tri is not None and type(gia_tri) is not bool:
            raise ValueError("Status must be True, False, or None")

    if so_cho_con is not None:
        if type(so_cho_con) is not int or so_cho_con < 0:
            raise ValueError("Remaining seats must be a non-negative integer")

    # One failing condition is enough to reject.
    if du_dieu_kien is False or dang_mo is False or so_cho_con == 0:
        return "TU_CHOI"

    # No failing condition, yet information is still incomplete.
    if (du_dieu_kien is None
            or dang_mo is None
            or so_cho_con is None):
        return "CAN_XAC_MINH"

    return "DAT_DIEU_KIEN_SO_BO"


print(danh_gia_so_bo(True, True, 2))
# DAT_DIEU_KIEN_SO_BO

print(danh_gia_so_bo(None, True, 2))
# CAN_XAC_MINH

print(danh_gia_so_bo(None, True, 0))
# TU_CHOI
~~~

The function has a fixed number of branches, hence **O(1)** time and memory per call. However, `DAT_DIEU_KIEN_SO_BO` **does not mean a seat is reserved**: the read seat count can change before writing. Confirmation requires an **atomic** update aligned with transaction mechanisms and data constraints.

### 9.3. Distinguishing "Missing", "null", "Empty", and "Invalid"

In JSON or databases, four states can differ:

- **Missing field:** Sender provided no value; may reflect API version differences.
- **Null value:** Sender intentionally represented an absent or inapplicable value, per data contract.
- **Empty string:** A string value exists with zero characters; not necessarily valid.
- **Invalid value:** E.g., remaining seats `-5` or malformed timestamp.

Never silently convert all of these into **0** or **False**. Data contracts must state required fields, allowed values, validation rules, and responses on mismatch.

## 10. Concurrency Constraints: Easily Overlooked Assumptions

Suppose a class has **one** seat left, and two requests A and B arrive nearly simultaneously:

~~~text
Time            Request A               Request B
------------------------------------------------------
t1              Read: 1 seat left
t2                                      Read: 1 seat left
t3              Write enrollment A
t4                                      Write enrollment B
Result          2 enrollments for 1 seat if update is unsafe
~~~

The "read seats → if positive then write" logic works single-threaded yet **fails multi-threaded**. The OS can preempt processes; multiple servers can receive concurrent requests; networks can resend requests after dropped responses.

### 10.1. What Must the Specification State?

For **never exceed capacity**, a criterion can state:

> "When a class has exactly one seat left and two valid enrollment requests arrive concurrently, at most one new enrollment is confirmed; final count does not exceed capacity."

"At most" permits **zero** successes if a system error occurs. If business rules require **exactly one** to succeed when all components operate normally, add that condition and design matching availability.

### 10.2. Implementation Mechanisms to Consider

- **Database transactions:** Update seat count and insert enrollment in one transaction, rolling back if either step fails.
- **Atomic conditional update:** Increment enrolled count ONLY IF enrolled count is still below capacity.
- **Unique constraints:** Prevent one learner from holding two active enrollments in the same class; constraint design must match the state model.
- **Idempotency key:** Distinguish resending **the same request** from a new operation; store and return outcomes per confirmed policy.
- **Queues or locks:** Can serialize operations on a resource when suited to load and failure tolerance.

Pseudocode describing the **transaction goal**, not a standalone SQL script solving every race:

~~~text
begin transaction

  verify permissions and conditions from trusted sources

  check whether idempotency key was already processed
  if same key + same payload already has result:
      return recorded result per API contract
  if same key + different payload:
      report conflict

  increment enrolled count ONLY IF enrolled count < capacity
  if not updated:
      rollback; return result per full-class policy

  create new enrollment, enforcing suitable unique key
  save result tied to idempotency key

commit transaction
~~~

In real implementations, checking and inserting the **idempotency key** must prevent two transactions both seeing "key absent." Unique keys, isolation levels, lock/conflict waits, and rollback handling must match the specific database. If sending external notifications post-commit, use a reliable mechanism so notifications are neither **lost** nor **sent erroneously multiple times**—for instance, persisting an outbox event in the same transaction for later delivery.

Distinguish **business requirement** ("never exceed capacity") from **technical approach** ("use transactions and locks"). Multiple designs can satisfy the same requirement.

## 11. Turning Descriptions into Acceptance Criteria

Acceptance criteria define **observable conditions** to judge whether a requirement is met.

A common structure is **Given – When – Then**: initial condition, action, outcome. It is useful because it forces explicit context and expectations.

### 11.1. Normal Case

~~~gherkin
Scenario: Enroll when seats remain
  Given an authenticated and eligible learner
  And the class is open with two seats remaining
  And the learner has no active enrollment for the class
  When the learner submits a valid enrollment request
  Then the system confirms one new enrollment
  And total confirmed enrollments increases by exactly one
  And returns a queryable enrollment ID
~~~

### 11.2. Boundary and Failure Cases

~~~gherkin
Scenario: Enroll right at closing time
  Given class enrollment closes at 17:00 Asia/Ho_Chi_Minh
  When the request is evaluated at exactly 17:00
  Then the system does not confirm a new enrollment

Scenario: Missing eligibility evaluation
  Given the system has not yet determined learner eligibility
  When the learner requests enrollment
  Then the system returns verification-needed status
  And does not create a confirmed enrollment

Scenario: Two requests compete for the last seat
  Given the class has exactly one seat left
  When two eligible learners send requests concurrently
  Then at most one new enrollment is confirmed
  And confirmed enrollments do not exceed capacity
~~~

These cases follow the **hypothetical specification chosen in Section 7**. If actual closing-time or waitlist rules differ, criteria must change accordingly.

### 11.3. Requirement-Derived Test Matrix

| ID | Input / state | Expected result | Related requirement |
| --- | --- | --- | --- |
| T-01 | Eligible, class open, 2 seats left | Confirm exactly one enrollment | R-01, R-03 |
| T-02 | Ineligible | Do not confirm | R-01 |
| T-03 | Eligibility unknown | Needs verification, do not commit success | R-06 |
| T-04 | Time 16:59:59 Vietnam time | Within window if other conditions hold | R-02 |
| T-05 | Time exactly 17:00 | Reject per closing rule | R-02 |
| T-06 | One seat, two concurrent requests | Do not exceed capacity | R-03 |
| T-07 | Resend same request ID, same payload | Do not create second enrollment | R-05 |
| T-08 | Same request ID, different payload | Detect conflict | R-05 |
| T-09 | Email fails after enrollment commits | Enrollment remains queryable per R-07 | R-07 |
| T-10 | Load test under agreed config | Measure p95 and compare to threshold | R-08 |

One case can cover multiple requirements, and one requirement can need multiple cases. This matrix reveals **untested requirements** or ungrounded tests.

## 12. Specifying Non-Functional Requirements

Saying "the system runs well" cannot guide architecture or testing. Non-functional requirements describe **system qualities and constraints**, such as performance, security, reliability, observability, or scalability.

| Vague statement | Example measurable criterion | Conditions to state explicitly |
| --- | --- | --- |
| "Responds fast" | API response p95 ≤ 500 ms | Load, request distribution, environment, measurement scope |
| "Handles high load" | Sustain 100 requests/second for 30 minutes | Machine count, data size, allowed error rate |
| "Always available" | 99.9% availability target over chosen period | Included components, maintenance windows, calculation method |
| "Data secure" | Users read only their own enrollments unless granted extra rights | Permission model, sensitive fields, unauthorized access tests |
| "No lost enrollments" | Confirmed enrollments survive process crash per test scenario | Storage durability, backups, recovery point, success reporting |
| "Easy to debug" | Every request has trace ID and status logs without secrets | Logging policy, access permissions, retention period |

Values in the table are **phrasing examples**, not automatic standards or approved targets. For 99.9% availability, clearly define the **time denominator and what counts as available**; otherwise teams report different numbers while each claiming compliance.

### 12.1. Measuring Percentiles in Context

**p95** is the value not exceeded by roughly 95% of observations in a sample (depending on percentile convention). It does not guarantee **every** request falls below the threshold. Specifications should also consider p99, safe maximum latency, timeouts, and error rates.

Measurements themselves are affected by OS, network, database, caches, drivers, warm-up time, and query length. If user experience is the goal, measuring server-only processing omits network and browser delays; pick matching start/end timestamps.

### 12.2. System Requirements Need Failure Contracts

A lost network response has at least two distinct possibilities:

1. The server **has not executed** the enrollment yet.
2. The server **already persisted success**, yet the response failed to reach the user.

If the UI always displays "failed" and retries as a brand-new enrollment, duplicate side effects risk occurring. Specifications should define request IDs, status-query endpoints, retry mechanisms, and how to display **"outcome uncertain."**

This is why clarifying business requirements goes hand in hand with understanding **networks, transactions, and program state**.

## 13. Managing Unconfirmed Assumptions

When answers are missing, reversible steps like analysis, preliminary design, or prototyping can proceed. However, log every impactful assumption in a tracking table.

### 13.1. Sample Assumption Table

| ID | Temporary assumption | Impact if wrong | Needed approver | Status |
| --- | --- | --- | --- | --- |
| A-01 | Each learner has at most one active enrollment per class | High: data model, unique constraints | Business owner | Pending |
| A-02 | Closing time uses Asia/Ho_Chi_Minh | High: wrong acceptance or rejection at cutoff | Business owner | Pending |
| A-03 | No waitlist when full | Medium: API and UI behavior | Product owner | Pending |
| A-04 | Email failure does not cancel confirmed enrollment | High: consistency and UX | Business, Operations | Pending |
| A-05 | Load target for p95 is 100 requests/second | Medium: acceptance criterion | Performance owner | Pending |

These rows are **decision-management examples**, not approved policies. Real projects also track source, logged date, confirmation deadline, follow-up owner, and affected requirement links.

### 13.2. Confirmation Priority

Evaluate along two dimensions:

- **Impact if wrong:** effects on money, data, privacy, safety, architecture, rework cost.
- **Uncertainty:** supporting evidence, source reliability, and who has confirmed so far.

Assumptions touching **access control, personal data, payments, or transaction correctness** usually must be resolved before implementing the behavior. UI-label assumptions can be prototyped and adjusted faster.

No numeric risk formula replaces contextual judgment. Record the **reason** for priority, not just high/medium/low tags.

### 13.3. Assumption Lifecycle States

A helpful lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> PROPOSED: Option proposed
    PROPOSED --> CONFIRMED: Confirmed
    PROPOSED --> REJECTED: Rejected
    PROPOSED --> OPEN: Needs more evidence
    CONFIRMED --> REOPENED: Context changed
    REJECTED --> REOPENED: New requirement
    REOPENED --> PROPOSED
~~~

- **OPEN:** Question logged, no decision yet.
- **PROPOSED:** Proposal and rationale exist, unconfirmed.
- **CONFIRMED:** Authorized person picked an option; record date and version.
- **REJECTED:** Proposal rejected; update corresponding specification.
- **REOPENED:** Evidence or changing needs force re-evaluation.

Merely "discussed in a meeting" does not equal "confirmed." Record decisions clearly enough that someone absent from the meeting understands them.

## 14. Tracing from Requirements to Code and Tests

When requirements change, impacts ripple across APIs, schemas, algorithms, UI, and tests. **Traceability** preserves links across layers.

| Requirement | Decision / source | Responsible component | Tests |
| --- | --- | --- | --- |
| R-02: enrollment window | Business decision on timezone and cutoff | Server-side timestamp check | T-04, T-05 |
| R-03: within capacity | Business decision on hold statuses | Transactions and data constraints | T-06 |
| R-05: resubmission | API contract, result-retention policy | API layer and idempotency store | T-07, T-08 |
| R-06: missing eligibility | Decision on handling unknown state | Verification service and response contract | T-03 |
| R-08: latency | Approved measurement target | End-to-end path, load tools | T-10 |

If the requirement changes to "add a waitlist when full", revisit R-03, hold data, API messages, uniqueness, UI, tests, and ordering algorithms. A tiny wording change can trigger **major data-structure changes**.

### 14.1. Versioning and Decision Logs

A concise decision record should cover:

- **ID and problem description:** What was unclear?
- **Options:** What ways exist to handle it?
- **Chosen option and rationale:** Based on which requirements, data, or trade-offs?
- **Approver, timestamp, status:** Who holds authority and when does it take effect?
- **Impact scope:** Which requirements, APIs, tables, and tests must change?

Versioning prevents development from building last week's meeting notes, QA testing this week's doc, and users expecting the newest choice.

## 15. Distinguishing Requirements, Design, and Hypotheses

These three statements serve different roles:

1. **Requirement:** "No two active enrollments exist for the same learner and class."
2. **Design:** "Use a unique index and transaction to enforce the constraint in the chosen database."
3. **Technical hypothesis:** "This design achieves p95 under 500 ms at the specified load."

Requirements answer **what must be achieved**; design proposes **how to do it**; hypotheses state something **to measure or verify**. You may have to change the design if performance benchmarks fail, without necessarily changing business requirements.

### 15.1. Why Does This Distinction Matter?

A team might rush to write "must use Redis" in a requirements doc just out of speed worries. If the real goal is p95 latency, define load and metrics first; Redis is an architectural choice to evaluate alongside consistency, operational, and security costs.

Conversely, "never let two people take the same seat" is a critical correctness requirement. Treating it as an arbitrary implementation detail risks violating invariants under heavy load.

## 16. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| **Assuming "fast" is self-explanatory** | Tests and users judge by different standards | Agree on metrics, thresholds, load, measurement |
| **Filling gaps with hidden defaults** | Code embeds unapproved policies | Record assumptions and approvers |
| **Treating missing fields as False** | Wrongful rejections or wrongful approvals | Model unknown state, validate inputs |
| **Testing only the happy path** | Misses boundary, retry, network, concurrency bugs | Build normal, boundary, and failure matrices |
| **Validating only in the UI** | API or concurrent requests bypass constraints | Enforce invariants at the state-controlling layer |
| **Bundling multiple requirements into one sentence** | Unclear which part passed or failed | Split into individually ID'd requirements |
| **Treating "discussed in meeting" as "finalized"** | Teams build against different interpretations | Record approver, status, date, and version |
| **Writing tests to validate existing code** | Tests merely confirm what the author guessed | Derive tests from confirmed specifications |
| **Confusing requirements with specific tech** | Locks out better solutions and hides real goals | Separate quality requirements from design choices |
| **Ignoring data-source changes** | UI/API look right while stored data corrupts | Check data contracts, schemas, permissions, transactions |

## 17. Applied Exercises

### Exercise 1 — Identifying Issue Types

Classify each statement as **ambiguous**, **incomplete**, **inconsistent**, or **unconfirmed assumption**. Multiple labels may apply.

1. "The system must search documents really fast."
2. "Unauthenticated users can browse the course catalog", while another rule states "every screen requires login."
3. "When payment succeeds, send an email", with no guidance if the email service is down.
4. A developer unilaterally caps file uploads at 20 MB without anyone's approval.

### Exercise 2 — Rewriting Non-Functional Requirements

Convert "The API must be stable with many users" into **two measurable criteria**. State added measurement conditions and decisions requiring confirmation.

### Exercise 3 — Logical Conditions

A class permits enrollment when:

\[
\text{eligible} \land \text{open} \land (\text{seats\_left}>0).
\]

Determine the preliminary evaluation status:

- A: eligible **true**, open **true**, **3** seats left.
- B: eligible **unknown**, open **true**, **3** seats left.
- C: eligible **unknown**, open **false**, **3** seats left.
- D: eligible **true**, open **true**, seats left **unknown**.

Explain why "preliminarily eligible" does not guarantee enrollment success.

### Exercise 4 — Finding Boundary and Error Cases

An account-deletion feature states: "Users can delete their account and all data disappears immediately." List at least **six clarifying questions**, covering timing, data, permissions, connection failures, and related systems.

### Exercise 5 — Concurrency Conflict

A ticketing system has **one** final seat. Two requests both see it free and try to confirm. State:

- The invariant to preserve.
- One acceptance criterion for concurrent access.
- Why UI-only checking is insufficient.
- Two technical mechanisms that can help protect the invariant.

### Exercise 6 — Tracking Assumptions

A team proposes retaining access logs for 365 days by default, yet the data-policy owner hasn't replied. Write one assumption-table row with: **ID, content, impact, approver, status, and next action**. Should they silently ship that retention policy right away? Why?

## 18. Guided Solutions

**Exercise 1:** (1) ambiguous on "really fast" and missing measurement criteria. (2) inconsistent if applied to the same screen and role; clarify exception scope. (3) incomplete on error handling and transaction outcomes. (4) unconfirmed assumption; also clarify units and oversized-file handling.

**Exercise 2:** Example: under **100 requests/second for 30 minutes**, p95 latency at most **500 ms**; server error rate below **0.5%** under the same conditions. Specify environment, network zone, request mix, data, load-generation method, error counting, and warm-up exclusion. Numbers are proposals requiring approval.

**Exercise 3:** A is preliminarily eligible; B needs verification; C is rejected since class is closed; D needs verification. A standalone check does not reserve a seat; another request can update seat count before the transaction commits.

**Exercise 4:** Must confirm who may delete, whether re-authentication is required, how fast "immediately" is, which data is in scope, how backups and logs are handled, legal retention duties, shared third-party data, recoverability, safe retry on network drop mid-deletion, and how deletion proof is given. You cannot promise deleting "everything" without knowing scope and legal obligations.

**Exercise 5:** Invariant is at most one confirmed ticket per seat. Under two concurrent requests for the seat, at most one confirms and the system never issues two tickets for one seat. UI sees only read-time state and cannot protect writes. Use unique constraints and conditional-update transactions or suitable locking.

**Exercise 6:** Example "A-06 | Retain access logs 365 days | High: privacy, storage, retention duties | Data policy owner | Pending | Request scope and retention decision." Do not silently deploy as policy before confirmation, since retention affects privacy, cost, and governance obligations.

## 19. Self-Check List Before Treating Requirements as Clear Enough

Before moving to design or coding the related behavior, ask yourself:

- [ ] Is it clear **who** performs the action and on **which object**?
- [ ] Are **inputs, outputs, types, units, and required fields** defined?
- [ ] Are **rules, conditions, scope, exceptions, and boundary points** described?
- [ ] Do words like "fast", "appropriate", "complete", "always" have **measurable criteria or test definitions**?
- [ ] Have **missing data, bad data, resends, timeouts, and concurrent requests** been examined?
- [ ] Have conflicting requirements been resolved by **an authorized person**?
- [ ] Do unconfirmed assumptions have **status, impact, owner, and next action**?
- [ ] Are **invariants** the system must never violate identified?
- [ ] Can each critical requirement link to **at least one verification test**?
- [ ] Have limits on **security, privacy, performance, and consistency** been weighed?
- [ ] Are **source, decisions, version, and scope** of the specification recorded?

This checklist is an analytical aid, **not a substitute** for business sign-off or expert review on high-risk systems.

## 20. Summary

**Ambiguous requirements** have multiple meanings; **incomplete requirements** omit necessary decisions; **inconsistent requirements** cannot hold simultaneously; **unconfirmed assumptions** are guesses lacking basis to become official policy. The remedy is decomposing the problem, asking concrete questions, identifying decision sources, logging assumptions, and rewriting into verifiable conditions.

In computer science, specification clarity connects directly to **information representation** (missing data differs from wrong data), **logic** (conditions and quantifiers), **algorithms** (check and update order), **data structures** (unique keys and state), **complexity** (scalability), **operating systems and networks** (concurrency, timeouts, retries), and **databases** (transactions, invariants, consistency).

A program can execute every line properly yet still solve the **wrong problem**. Good specifications align builders and users upfront on what the system must do, how to recognize it is right, and what should happen when information is insufficient to decide.
