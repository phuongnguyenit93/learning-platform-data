# Turning Natural Language Requirements into Clear Problem Statements

"Students can enroll in a class when seats are available, cannot register twice, and must be notified of the result immediately." This seems like an easy-to-understand requirement. However, when starting to write the program, a series of questions arise: At what point in time is "seats are available" calculated? If a student has already enrolled previously but the class has just become full, which notification takes priority? If two people try to register for the last seat simultaneously, who gets it? What does "immediately" mean in terms of seconds? When the input is missing a student ID, does the system reject it or automatically generate an ID?

**Turning natural language requirements into clear problem statements** is the process of transforming a desire that can have multiple interpretations into a **behavioral contract specific enough to be implemented, verified, and agreed upon among stakeholders**. The required output is not merely a list of features, but also includes data, rules, correctness conditions, edge cases, error handling, and verification criteria.

This lesson belongs to the **Problems and Specifications** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Specification skills are the foundation for studying logic, algorithms, data structures, and complexity; they also serve as the bridge between real-world requirements and software running on operating systems, networks, and databases.

## 1. Learning Outcomes

After studying this lesson, you can:

1. Distinguish between **goal**, **requirement**, **assumption**, **constraint**, **specification**, and **technical solution**.
2. Detect ambiguities, missing information, or conflicts in a requirement written in plain language.
3. Write a problem statement with clear **inputs, outputs, preconditions, postconditions, invariants, edge cases, and error rules**.
4. Convert descriptive statements into **logical conditions**, decision tables, examples with expected results, and testable acceptance criteria.
5. Separate **behavioral specification** from implementation details, then evaluate the impact of algorithmic complexity, data, and concurrency.

## 2. Why Is a "Reasonable-Sounding" Sentence Still Not Enough to Program?

Natural language allows people to communicate flexibly, but flexibility also creates multiple possible interpretations. An algorithm needs to distinguish precisely when each conditional branch is executed.

| Phrasing in requirement | Potential hidden issue | Needs to be defined |
| --- | --- | --- |
| "When seats are available" | Does it count temporarily held seats? At what point is seat count read? | Exact definition of "available", source data, and check timing. |
| "Cannot register twice" | Duplicate by email, account, student ID, or submitted request? | Identifying key used to detect duplicates. |
| "Notify immediately" | Does "immediately" mean the UI does not freeze or a specific time limit? | Measurable condition, e.g., latency threshold and test context. |
| "First-come, first-served" | Device time or server time? What if timestamps match? | Ordering mechanism and tie-breaking rule. |
| "Valid student" | Valid based on which policies? | List of mandatory conditions and where they are checked. |
| "Recent data" | Is recent seven days, 30 days, or the current semester? | Time boundary, time zone, and boundary calculation. |
| "High enough score" | Strictly greater than 70 or 70 and above? Which score? | Numeric threshold, comparison operator, and rounding rule. |

A few words that frequently cause bugs: **"all"**, **"at least"**, **"at most"**, **"latest"**, **"duplicate"**, **"automatically"**, **"success"**. You cannot write a correct comparison without first defining what they mean in the problem.

### Six Easily Confused Concepts

- **Goal**: the outcome humans want, such as reducing duplicate registrations and not exceeding seat capacity.
- **Requirement**: a behavior or property the system must have, such as a student occupying at most one seat in a class.
- **Specification**: expressing a requirement with conditions precise enough to verify against actual behavior.
- **Assumption**: something temporarily treated as true, which must be confirmed by an authorized person when needed, such as not yet supporting a waitlist.
- **Constraint**: a limit that must be obeyed, such as seat count not being negative or data having to be stored on a chosen database management system.
- **Implementation/solution**: how it is realized, such as using Python, an SQL table, or a message queue.

A good specification allows different implementations while still **agreeing on the results**. Choosing a data structure before understanding business rules can lead us to optimize very well for a misunderstood problem.

## 3. Process for Turning a Requirement into a Verifiable Problem

An iterative seven-step process can be applied:

```mermaid
flowchart TD
    A["1. Record goal and scope"] --> B["2. Identify ambiguous words and missing cases"]
    B --> C["3. Confirm rules and decisions"]
    C --> D["4. Describe inputs, outputs, and state"]
    D --> E["5. Write logical conditions and invariants"]
    E --> F["6. Create examples, edge cases, and acceptance criteria"]
    F --> G["7. Review and trace requirements"]
    G -->|Discover differing interpretations| B
```

**Step 1 — Identify the real problem to be solved.** Write one or two sentences about the user, the action, and the outcome. Distinguish "granting class enrollment" from "building an entire training management system"; these are two very different scopes.

**Step 2 — Mark places with multiple interpretations.** Ask about limits, identifiers, timing, processing order, invalid data, exceptions, and results when there is nothing to do.

**Step 3 — Record decisions.** Each ambiguity must be resolved with an objectively expressible rule. If there is no answer yet from the product owner, clearly mark it as an **open question**, rather than silently treating one interpretation as truth.

**Step 4 — Define the data model.** List accepted quantities, states to be stored, and result formats. Record units, data types, value ranges, and the meaning of identifying keys.

**Step 5 — Translate into logical rules.** State **preconditions**, **postconditions**, and **invariants**. A requirement often has multiple branches; specify priority order when multiple branches could simultaneously be true.

**Step 6 — Create verifiable examples.** Each rule should have at least one input and expected output; add equal-to-boundary, below-boundary, above-boundary, empty input, and conflicting data cases. These can be expressed using decision tables or Given–When–Then scenarios.

**Step 7 — Have stakeholders confirm.** Cross-check the rules against the original goal; review whether any condition is untestable, whether any rules conflict, or whether any situation remains undefined.

This process does not demand a lengthy document for every feature. A small function may suffice with a few lines of contract and an example table; a system with multiple actors and states needs a more detailed specification.

## 4. Running Scenario: Enrolling for a Seat in a Class

### 4.1. Initial Requirement

> "Students can enroll in a class if seats are available. One person cannot enroll twice. The system must notify whether enrollment succeeded or the class is full."

We still cannot know exactly what the program must return in every case. For example, if a student is already enrolled and the class is currently full, is "already enrolled" or "full" the right answer?

### 4.2. Questions to Resolve

| Question | Some options | Decision **used in this lesson** |
| --- | --- | --- |
| How is each student identified? | Email, account, student ID | `student_id` code, unique within the scope of one class. |
| How is "seats available" calculated? | By total seats, enrolled count, or holds | `enrolled_count < capacity`. No temporary holds. |
| Already enrolled when class is full? | Report full or already enrolled | Prioritize returning `ALREADY_REGISTERED`. |
| New student when class is full? | Waitlist, reject, record request | Return `FULL`; no waitlist. |
| Invalid input? | Auto-fix, ignore, throw error | Reject with data error; do not change state. |
| Unenroll or multiple classes at once? | Yes/no, multiple conditions | Out of scope of the **single operation** being specified. |
| Two people taking the last seat at once? | First-come, lottery, locking | At the algorithm level, describe a sequential operation; concurrency guarantees belong to the storage layer and are analyzed separately. |

The decisions in the last column **are illustrative choices to make the problem complete**, not default rules for every learning platform. In real projects, decisions affecting business logic must be confirmed by an authorized person.

### 4.3. Restating as a Behavioral Specification

An operation to **enroll a student into a class** takes a capacity, a set of already-enrolled student IDs, and the requesting student ID.

- If the student ID is already in the set, return `ALREADY_REGISTERED` and leave the set unchanged.
- If not yet enrolled and the number of enrolled students equals the capacity, return `FULL` and leave the set unchanged.
- If not yet enrolled and seats remain, add the student ID to the set and return `REGISTERED`.
- If input data is invalid or the input state already violates capacity, the operation reports an error. There is no "partial enrollment success."

Just the few sentences above provide a testable specification. We can use it to write code, discuss an API, or build a test table without having chosen a programming language yet.

## 5. Naming, Typing, and Defining Inputs and Outputs

Inputs/outputs should be described as a **data contract**, not merely a list of variables.

| Symbol / name | Type | Meaning and value domain |
| --- | --- | --- |
| `C` / `capacity` | Integer | Total number of seats; `C ≥ 0`. Floats or booleans are not accepted. |
| `E` / `enrolled_ids` | Set of strings | Each element is an already-enrolled student ID, non-empty and normalized. |
| `s` / `student_id` | String | ID of the requesting student; trim leading and trailing whitespace before matching. |
| `status` | One of three values | `REGISTERED`, `ALREADY_REGISTERED`, `FULL` when input is valid. |
| `E'` / `updated_enrolled` | Set of strings | Post-operation state: unchanged or with exactly student `s` added. |

In this example, IDs are case-sensitive; `sv-01` and `SV-01` are two different IDs. If in practice they must be treated as the same person, the normalization rule must be confirmed and updated; it should not be silently changed in code.

**Preconditions — valid input data:**

1. `C` is a non-negative integer.
2. `E` is a set of valid student IDs, non-empty and without leading or trailing whitespace.
3. Current state does not exceed capacity: `0 ≤ |E| ≤ C`.
4. `s` is a string with at least one non-whitespace character, normalized by trimming leading and trailing whitespace.

**Postconditions — results must satisfy:** given valid input data:

| Pre-operation condition | `status` | Post-operation state `E'` |
| --- | --- | --- |
| `s ∈ E` | `ALREADY_REGISTERED` | `E` |
| `s ∉ E` and `len(E) = C` | `FULL` | `E` |
| `s ∉ E` and `len(E) < C` | `REGISTERED` | `E ∪ {s}` |

**Invariant**: `0 ≤ |E'| ≤ C`; each student ID appears at most once; re-registering an ID does not occupy an extra seat. Both input and output states must satisfy the invariant. If the input is invalid, the program reports an error instead of silently trying to normalize it into validity.

A **set** is chosen because the requirement "an ID appears at most once" is a natural property of this data type. However, choosing a set **does not replace** the requirement to enforce uniqueness in a real data system: multiple processes may simultaneously read a stale copy of the state.

### 5.1. A Small Example: Distinguishing "Available" and "Not Available"

Suppose `C = 3`, `E = {A, B}`. Remaining seats are `3 - 2 = 1`. New student `C` can enroll, and the state becomes `{A, B, C}`. Next, student `D` must receive `FULL`. If student `A` submits a request again, the result is `ALREADY_REGISTERED` even though the class is full.

Without this priority rule, two programming teams could produce different results for the same data while both believing they followed the original requirement sentence.

## 6. Representing with Logic and Decision Tables

From natural language, we move to expressions so that **every branch has explicit conditions**. Let:

- `A`: "student is already enrolled", equivalent to `s ∈ E`.
- `F`: "class is full", equivalent to `|E| = C`.

When inputs satisfy the preconditions, the decision table is:

| `A`: Already enrolled? | `F`: Full? | Result | Change in occupied seats |
| --- | --- | --- | --- |
| Yes | Yes | `ALREADY_REGISTERED` | 0 |
| Yes | No | `ALREADY_REGISTERED` | 0 |
| No | Yes | `FULL` | 0 |
| No | No | `REGISTERED` | +1 |

Listing **all four combinations** is important because it clarifies the "already enrolled when class is full" case, which is easily overlooked when looking only at the initial description.

The three rules can be written in predicate form:

```text
If s in E:
    result = ALREADY_REGISTERED; E' = E
If s not in E and |E| = C:
    result = FULL; E' = E
If s not in E and |E| < C:
    result = REGISTERED; E' = E union {s}
```

**Be careful with quantifiers and comparison operators:**

| Phrase | Mathematical condition | Example |
| --- | --- | --- |
| "At least 70 points" | `score ≥ 70` | 70 is accepted. |
| "Higher than 70 points" | `score > 70` | 70 is not accepted. |
| "At most three attempts" | `attempts ≤ 3` | Three attempts is still valid. |
| "At least one lesson completed" | `∃ lesson: completed(lesson)` | Only one lesson needs to satisfy. |
| "All lessons completed" | `∀ lesson: completed(lesson)` | Every lesson in scope must satisfy. |

If the set of lessons is empty, the proposition "all lessons completed" can be true in formal logic (vacuously true). However, a certification policy might require **at least one lesson**. This is an example showing that a business specification must combine domain meaning with logic, rather than mechanically copying formulas.

### 6.1. How Do Preconditions, Postconditions, and Invariants Differ?

- **Preconditions** state what data and state the operation may assume before processing; outside the preconditions, the system needs separate rejection or handling rules.
- **Postconditions** state what must hold after the operation returns a result; for each branch, the state and return code have a deterministic relationship.
- **Invariants** state properties that must be maintained across all valid states, such as not exceeding capacity.

In Hoare notation, a processing step can be broadly described as:

```text
{ precondition }  ENROLL  { postcondition }
```

This notation does not prove a program correct by itself; it simply provides a framework so authors and testers know what needs to be proven or checked.

## 7. Turning Specifications into Test Cases and Acceptance Criteria

The goal is for every interpretation to be arbitrated by **a concrete input and expected output**.

| ID | Pre-operation data | Request | Expected result |
| --- | --- | --- | --- |
| T01 | `C=3, E={A,B}` | Student `C` enrolls | `REGISTERED`, `E'={A,B,C}` |
| T02 | `C=2, E={A,B}` | Student `D` enrolls | `FULL`, `E'={A,B}` |
| T03 | `C=2, E={A,B}` | Student `A` enrolls again | `ALREADY_REGISTERED`, `E'={A,B}` |
| T04 | `C=1, E={}` | Student `A` enrolls | `REGISTERED`, `E'={A}` |
| T05 | `C=0, E={}` | Student `A` enrolls | `FULL`, state unchanged |
| T06 | `C=3, E={A}` | ID `" A "` enrolls | `ALREADY_REGISTERED` after normalization |
| T07 | `C=2, E={A,B,C}` | Student `D` enrolls | Error: input state exceeds capacity |
| T08 | `C=-1, E={}` | Student `A` enrolls | Error: invalid capacity |
| T09 | `C=2, E={}` | Whitespace-only ID | Error: invalid ID |

Tests T02 and T03 both have a full class yet must return **two different statuses**. This is why both decision tables and examples are needed.

### 7.1. Writing Given–When–Then Criteria

```gherkin
Feature: Enroll for a seat in a class

  Scenario: New student enrolls when seats are available
    Given class capacity is 2
    And enrolled list includes A
    When student B requests enrollment
    Then status is REGISTERED
    And enrolled list includes A and B

  Scenario: Existing student re-enrolls when class is full
    Given class capacity is 2
    And enrolled list includes A and B
    When student A requests enrollment
    Then status is ALREADY_REGISTERED
    And enrolled list still includes A and B
```

A Given–When–Then snippet is only **one way to express acceptance criteria**; it does not automatically become an executable test without tooling and corresponding step implementations.

### 7.2. Testing Properties Instead of Only Listing Examples

In addition to cases T01–T09, we can define properties that hold for **all** valid inputs:

- No successful result causes the enrollment count to exceed `C`.
- If `s ∈ E`, the operation does not modify `E`.
- If `s ∉ E` and `|E| < C`, the output set has exactly one new element, `s`.
- Applying the same request twice to the state returned by the first call does not add two seats.
- For invalid inputs, no new enrollment state is accepted.

These properties are well suited for **property-based testing** or small-scale model checking. They focus on core rules instead of relying on a few fixed datasets.

## 8. Reference Python Implementation to Cross-Check Against the Specification

This is a **pure, sequential model** for a single enrollment operation. The function makes no network calls and writes to no database. Its purpose is to clarify how a program is checked against a specification, not to provide a complete enrollment service.

```python
def register_student(
    capacity: int,
    enrolled_ids: frozenset[str],
    student_id: str,
) -> tuple[str, frozenset[str]]:
    """Return (status, post-operation student set)."""
    # Check preconditions.
    if isinstance(capacity, bool) or not isinstance(capacity, int):
        raise ValueError("capacity must be an integer")
    if capacity < 0:
        raise ValueError("capacity must not be negative")
    if not isinstance(enrolled_ids, frozenset):
        raise ValueError("enrolled_ids must be a frozenset")
    if any(
        not isinstance(value, str)
        or not value
        or value != value.strip()
        for value in enrolled_ids
    ):
        raise ValueError("Enrolled list contains an invalid ID")
    if len(enrolled_ids) > capacity:
        raise ValueError("Input state exceeds capacity")
    if not isinstance(student_id, str) or not student_id.strip():
        raise ValueError("student_id must be a non-empty string")

    normalized_id = student_id.strip()

    # Priority branch: an already-enrolled student is not reported as full.
    if normalized_id in enrolled_ids:
        return "ALREADY_REGISTERED", enrolled_ids

    # Only non-enrolled students need seat count checked.
    if len(enrolled_ids) == capacity:
        return "FULL", enrolled_ids

    return "REGISTERED", enrolled_ids | {normalized_id}
```

Example usage of the function:

```python
initial = frozenset({"sv-01"})

status, updated = register_student(2, initial, " sv-02 ")
assert status == "REGISTERED"
assert updated == frozenset({"sv-01", "sv-02"})
assert initial == frozenset({"sv-01"})  # Input is not mutated.

status, again = register_student(2, updated, "sv-02")
assert status == "ALREADY_REGISTERED"
assert again == updated

status, unchanged = register_student(2, updated, "sv-03")
assert status == "FULL"
assert unchanged == updated
```

Notable point: the function returns a new (immutable) set on success, making it easier to observe pre/post state. The `frozenset` input makes clear that a check operation must not silently mutate the initial state.

The steps in the function correspond directly to the decision table:

1. Check preconditions.
2. Check "already enrolled" first.
3. Check "full".
4. Add one member if seats remain.

**A program that seems to pass a few examples does not equate to a complete specification.** Code only shows what handling the programmer *chose*. If those choices have not been confirmed, tests may end up confirming behavior that differs from actual expectations.

### 8.1. Complexity Analysis Tied to Representation Choices

Let `m = |E|` be the number of already-enrolled students:

- Checking whether every ID in `E` is valid takes `O(m)` time.
- Checking element membership in a hash-table-backed set typically has `O(1)` average lookup cost, assuming bounded-length IDs and normal hashing behavior.
- Constructing `enrolled_ids | {normalized_id}` requires a new result set; in this implementation, that takes `O(m)` time and memory on the `REGISTERED` branch.
- Therefore, total time for a single call in this model is **`O(m)`**, and auxiliary memory can reach **`O(m)`** on a successful enrollment (excluding input data).

One should not claim "enrollment only takes `O(1)`" merely because set lookup has constant average cost; **input validation** and **copying state** are also part of the current algorithm. With persistently managed data, the implementation and analysis will differ.

## 9. Algorithm-Level Specifications Are Not Enough for Multi-User Systems

A real-world class can receive multiple API requests at the same time. Suppose only one seat remains, and two requests concurrently read the state "29/30 enrolled", both concluding a seat is available. If each request updates memory or writes to the database without proper coordination, the system risks issuing two seats.

That is a **race condition**: the outcome depends on the interleaving order of concurrent operations. To make "never exceed capacity" hold in a real system, more must be specified:

| Component | Additional details to specify |
| --- | --- |
| **API** | Requests must carry class ID, student ID, authenticated identity, and error formatting; semantics when a client retries a request. |
| **Database** | Unique constraint on `(class_id, student_id)`; how seat counts and enrollment status are stored. |
| **Atomicity** | Checking seat availability and writing the enrollment must belong to a properly synchronized operation/transaction to avoid overbooking. |
| **Concurrency** | Arbitration rule when two requests compete for one seat; consistency condition after all transactions finish. |
| **Network** | Handling when a request succeeded on the server but the response was lost, causing the client to retry. |
| **OS / Processes** | Do not assume processes share a single in-memory dataset; a safely shared source of state is required. |

A system-level specification can add:

> "Each valid enrollment request is processed as an atomic operation on the shared state of the class. After any number of concurrent requests, the number of confirmed enrollments does not exceed capacity. The same student has at most one confirmed enrollment in a class."

This is a **system-level behavioral requirement**. Choosing transactions, locks, or conditional updates is a design decision. In a relational database, it may be necessary to combine a **unique constraint** for the class/student pair with a **transaction and synchronization strategy** when checking seat count. A unique constraint alone does not guarantee capacity is not exceeded, because two different students do not violate the duplicate-key constraint.

At the same time, clarify what "who registered first" means: first by device send time, server receipt time, or transaction commit order? If fairness is a business requirement, the ordering rule must be specified and tested separately; the sequential example above does not address this.

### 9.1. From "Notify Immediately" to Non-Functional Requirements

"The system responds fast" is a subjective impression, not an objective test condition. An **illustrative target** could be:

> "In the described test environment, at a load of 100 requests/second and class data of up to 1,000 enrollments, at least 95% of valid requests receive a response within at most 300 ms, measured from when the API fully receives the request until the API returns the response."

These numbers are merely an **example of how to write a measurable target**, not an actual commitment level. When writing non-functional requirements, agree on load, data size, measurement percentile, environment, measurement tools, and how errors/timeouts are counted.

A specification can separate:

- **Functional correctness:** new users can enroll when seats are available, without exceeding capacity or duplicating.
- **Quality correctness:** responsiveness, reliability, recoverability, observability, and security meet measured criteria.

A fast system that overbooks seats is still wrong; a system that is always right but responds too slowly may also fail to meet user needs.

## 10. Avoiding Turning Assumptions into "Truth"

Requirement authors and programmers often know different parts of the system. Therefore, a specification document should mark the status of each statement:

| Category | Example | Appropriate handling |
| --- | --- | --- |
| **Confirmed** | "Each student enrolls only once per class." | Put into mandatory rules and tests. |
| **Assumption needing confirmation** | "There is no temporary seat hold feature." | Note who needs to answer; avoid treating it as official policy. |
| **Open question** | "If two people request the last seat at once, who gets priority?" | Cannot finalize corresponding acceptance criteria yet. |
| **Out of scope** | "Class transfers and refunds." | State explicitly so readers do not assume it has been solved. |
| **Technical constraint** | "Data must be stored in a designated database management system." | Verify support for the stated invariants. |

When two statements conflict, you cannot "average" the two requirements. For example:

1. "Any valid student can enroll."
2. "A full class does not accept more students."

The two sentences are only compatible if the first is understood as **any valid student *can request* enrollment**, and whether enrollment succeeds still depends on capacity. The specification must revise the phrasing rather than letting each side interpret it differently.

Another case: "never overbook" and "every request must succeed" conflict if the number of requests can exceed finite capacity. A decision is needed on which requirement takes priority or how to adjust scope—for example, allowing a waitlist without confirming seats beyond capacity.

## 11. Traceability: From Requirement Statements to Rules and Tests

To avoid writing a very detailed specification that misses the original goal, you can create a **traceability matrix**:

| Requirement ID | Clarified statement | Specification rule | Test cases |
| --- | --- | --- | --- |
| R01 | An unenrolled student when seats remain must be added. | `s ∉ E ∧ len(E) < C → REGISTERED` | T01, T04 |
| R02 | Do not accept more students when the class is full. | `s ∉ E ∧ len(E) = C → FULL` | T02, T05 |
| R03 | Re-enrollment requests do not occupy extra seats. | `s ∈ E → ALREADY_REGISTERED` | T03, T06 |
| R04 | State must never exceed capacity. | `0 ≤ len(E') ≤ C` | T01–T09 and property tests |
| R05 | Invalid input data must be rejected. | Preconditions + data error | T07, T08, T09 |

For every change, follow the chain **requirement → rule → example → code/tests**. For instance, if the product wants re-enrolling users to receive `REGISTERED` with an "already existed" flag, you need to update R03, the decision table, acceptance scenarios, and the implementation. Do not simply rename a status in code while leaving documentation describing the old behavior.

### 11.1. What Makes a Specification "Clear Enough"?

There is no mechanical rule that longer documents are better. Within the chosen scope, readers should be able to answer:

- Which inputs are accepted and which are rejected?
- For **each** valid combination of conditions, what are the result and post-operation state?
- How are boundary values handled?
- When data or rules conflict, what is the behavior?
- Can two independent people write a test and agree on the expected result?
- Do open assumptions affect correctness, or are they implementation details that can be decided later?

If two people still produce different results for the same input while both claiming to follow the document, the specification is not clear enough or does not cover that case.

## 12. Another Example: Evaluating Course Completion

To practice this transformation skill independently of the class enrollment problem, consider the requirement:

> "Issue a certificate to students who have studied all lessons and achieved a passing exam score."

We must determine at least:

1. Is "studied all lessons" measured by opening a lesson, watching enough duration, or marking it complete?
2. Does "all lessons" mean published lessons, mandatory lessons, or lessons in the course version the student enrolled in?
3. What number is a passing score, is it based on the last attempt or highest score, and does a score equal to the threshold pass?
4. If the course currently has no mandatory lessons, can a certificate be issued?
5. How should missing scores, invalid completion data, or unpublished exam results be handled?

**One specification option for practice** (values are illustrative only):

- Input: set `R` of mandatory lesson IDs, set `D` of completed lesson IDs, and exam `score` from 0 to 100.
- Require `R` to be non-empty; `score` is a valid number; lesson IDs are non-empty.
- A student is eligible if and only if `R ⊆ D` **and** `score ≥ 70`.
- If not eligible, return `NOT_ELIGIBLE`; if eligible, return `ELIGIBLE`; invalid data is rejected.

Logical condition:

```text
eligible = (R is non-empty) AND (R is a subset of D) AND (score >= 70)
```

Suppose `R={cs-01,cs-02}` and `D={cs-01,cs-02}`:

| Score | Result | Reason |
| --- | --- | --- |
| 69.99 | `NOT_ELIGIBLE` | Below threshold. |
| 70 | `ELIGIBLE` | Threshold is inclusive. |
| 100 | `ELIGIBLE` | All mandatory lessons completed and passing score achieved. |

If `D={cs-01}`, even a score of 100 yields `NOT_ELIGIBLE`. From here, we can build a check function independent of how progress is stored in the database. A real system must also add rules for trusted data sources, course versioning, and certificate issuance timing.

This example shows how good specification helps **identify an appropriate data structure** (sets for subset checks), **conditional logic** (AND and the `≥` operator), and **edge cases** (score exactly at the threshold, empty lesson set). That is the bridge from problem thinking to algorithms.

## 13. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Describing only "what the system does" on the happy path. | Misses errors, empty data, duplicates, and full capacity. | Add decision tables and boundary values. |
| Using "fast", "correct", "safe" without measurement. | Cannot conclude whether the requirement is met. | Define verification conditions, thresholds, and measurement context. |
| Equating goals with implementation details. | Locks the solution into one technology too early. | Write the behavioral contract first; choose algorithms and architecture later. |
| Not recording who decides an ambiguity. | Teams interpret differently, discovered late at integration. | Assign open questions to someone with authority to confirm. |
| Not defining invalid data and illegal states. | The program silently produces wrong results. | Set clear preconditions and error outputs. |
| Testing only typical examples. | Fails to catch missing branches or wrong comparison operators. | Test at thresholds, outside thresholds, and general properties. |
| Using a sequential function's spec to claim a concurrent system is always correct. | Encounters race conditions when multiple requests run together. | State the scope of guarantees and add storage-level atomicity requirements. |
| Not syncing documentation when requirements change. | Tests and code may be right against different versions. | Use requirement IDs and a traceability matrix when updating. |

## 14. Practice Exercises

### Exercise 1 — Clarifying a Concise Requirement

Requirement: "Display the five most popular lessons in the recent month."

Write at least eight clarifying questions: is popularity measured by views or unique viewers? How is a view defined? Is the recent month 30 days back from now or the previous calendar month? Which time zone is used? Are bot visits counted? How are ties broken? If there are only three lessons, return three or pad with empty rows? How is invalid data handled?

After locking in assumptions **clearly marked as illustrative assumptions**, create a table with inputs, outputs, and at least four test cases.

### Exercise 2 — Finding Gaps in a Specification

A specification reads: "If a student's score is greater than 70 then pass, otherwise fail. Scores are only in the range 0–100."

Answer: does a student with exactly 70 points pass? Is that truly what the product wants? What if the score is 70.5 or the string `"85"`? When the score is missing, should the "otherwise fail" rule apply? Rewrite it to distinguish **invalid data** from **valid but failing data**.

### Exercise 3 — Turning Policy into a Decision Table

A library allows borrowing a book when: copies are available to borrow; the reader has no overdue books; the number of currently borrowed books is **fewer than five**. List the key combinations of conditions, borrow/failure results, and messages when multiple conditions fail simultaneously. Write at least one invariant about remaining book copies and one rule for when two people borrow the last copy simultaneously.

### Exercise 4 — Writing a Function Contract

Design a function that takes a list of scores and returns the highest score. Ask yourself questions about empty lists, negative scores, scores above 100, `null` data, and string values. Then write:

- Preconditions on the input list.
- Postconditions for a non-empty list.
- Error rules for an empty list or invalid elements.
- At least five test cases with expected results.

**Hint:** there is no need to choose `max()` or a loop traversal algorithm before defining behavior for empty inputs and invalid data.

## 15. Reusable Short Specification Template

```text
PROBLEM NAME:
  ...

GOAL / USERS:
  ...

IN SCOPE / OUT OF SCOPE:
  ...

TERMS AND IDENTIFIERS:
  ...

INPUTS:
  Name, type, meaning, value domain, unit.

OUTPUTS:
  Result type, status codes, error-reporting rules.

PRECONDITIONS:
  ...

PROCESSING RULES:
  Condition 1 -> action / result 1
  Condition 2 -> action / result 2
  ...

POSTCONDITIONS AND INVARIANTS:
  ...

EDGE CASES / ERRORS / CONCURRENCY:
  ...

ACCEPTANCE CRITERIA:
  Input -> expected result, verifiable.

NON-FUNCTIONAL REQUIREMENTS:
  Measured thresholds, measurement conditions, environment (if applicable).

ASSUMPTIONS / OPEN QUESTIONS / APPROVER:
  ...

TRACEABILITY:
  Requirement ID -> rule -> test case.
```

This template can be shortened according to problem complexity. The core point is letting readers know **what is guaranteed, within what scope, and how it can be verified**.

## 16. Key Takeaways

1. **Natural language expresses desires; specifications turn desires into verifiable conditions.**
2. A good specification states **scope, data, rules, preconditions, postconditions, invariants, errors, and edge cases**; it does not describe only the happy path.
3. Words like "available", "duplicate", "all", "at least", "immediately", and "priority" must be defined for the specific problem.
4. **Decision tables and examples with expected outputs** help expose ambiguities before writing code.
5. **Illustrative assumptions differ from confirmed rules.** Open questions must be handled openly so all teams align.
6. A correct contract for a sequential function does not by itself guarantee system correctness when multiple processes, networks, and databases are involved; the scope of guarantees must be stated clearly.

A clearly stated problem lets analysts, programmers, and testers all answer one question together: **"Given this input and state, what result must the program return, and based on which rule?"** Once the answer is settled, choosing algorithms, data structures, and technologies has a solid foundation.
