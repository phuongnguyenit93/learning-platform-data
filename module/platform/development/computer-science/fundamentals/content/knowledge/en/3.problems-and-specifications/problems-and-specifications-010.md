# Acceptance Criteria and Recognizing When a Problem Is Solved

> **Chapter:** Problems and Specifications  
> **Scope:** From a real-world need to verifiable conditions for concluding that a solution, program, or system meets requirements within a defined scope.

Suppose you are assigned to build an **online book-borrowing** feature. The program already has a "Borrow" button, and clicking it shows "Success." Has the problem been solved?

There is not enough information to conclude. If the library is out of copies, should the system still record another loan? If two people click simultaneously when only one copy remains, who gets to borrow it? If the network drops after the server records the loan, does clicking again deduct copies twice? When data holds book code `000127`, does the program preserve the leading zeros?

These questions show that **"the program runs"**, **"the algorithm returns the right answer"**, and **"the problem is solved per requirements"** are distinct judgments. Before deciding whether a solution can be accepted, we must first know **right by which standard, under what conditions, and based on what evidence**.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish need descriptions, problem statements, specifications, acceptance criteria, and test cases.
2. Write acceptance criteria that are unambiguous, observable, and measurable or verifiable.
3. Use preconditions, postconditions, and invariants to describe algorithmic correctness.
4. Classify evidence: testing, reasoning, performance measurement, integration checks, and user sign-off.
5. Handle edge cases, invalid data, system errors, concurrency, and unspecified situations.
6. Decide whether to accept or defer acceptance of a solution along with the limits of that conclusion.

## 2. What Does "Solving a Problem" Mean?

An engineering problem always stems from a **goal** and **constraints**. You cannot judge an answer without knowing the exact question.

For example, "find books fast" can mean several things:

- Find **exactly one book by identifier** in an internal catalog.
- Find all books where keywords appear in the title or author name.
- Find books whose content is **similar** to a reader's query.
- Return results within a time limit when many users access concurrently.

These tasks demand different data types, algorithms, and evaluation methods. If the requester expects fuzzy title matching while the program only matches exact codes, the program may execute accurately yet still fail the real need.

### 2.1. Five Layers of Questions to Answer

| Layer | Question | Example |
| --- | --- | --- |
| **Need** | What does the user want to achieve? | Know whether the book they want is still available to borrow. |
| **Problem statement** | What are inputs, outputs, and scope? | Enter a book code; return matching record or not-found status. |
| **Specification** | Which result counts as right? | Exact code match; six-digit code; do not alter source data. |
| **Acceptance criteria** | What do we observe or measure to decide pass/fail? | Code `000127` returns right book; absent code reports not found; p95 meets agreed threshold. |
| **Evidence** | Which verification results prove criteria are met? | Test reports, load measurements, correctness analysis, and acceptance sign-off. |

Saying "done" is meaningful only when stating **tested scope, applied criteria, and evidence**. No single universal criterion fits every computer science problem.

### 2.2. Correctness, Fitness for Purpose, and Feasibility

Distinguish three questions:

1. **Correctness:** For inputs within specification scope, do outputs satisfy required conditions?
2. **Fitness for purpose:** Do the specification and outputs genuinely address user needs in the usage context?
3. **Feasibility:** Does the solution run within acceptable time, memory, cost, reliability, and technology limits?

Linear search can be **correct** on a one-million-book list, yet if the system handles thousands of requests per second, that implementation may not be **fast enough**. Conversely, a system returning results very fast yet matching wrong book codes still hasn't solved the problem rightly.

## 3. Writing Specifications Before Writing Solutions

A systematic way to express a problem is:

\[
P=(I,O,A,C,Q,E)
\]

Where:

- \(I\) — **Input:** input data and events.
- \(O\) — **Output:** results, error codes, created data, or post-processing state.
- \(A\) — **Assumptions:** assumptions the solution is allowed to rely on.
- \(C\) — **Constraints:** mandatory rules and restrictions.
- \(Q\) — **Quality:** quality criteria like speed, reliability, security.
- \(E\) — **Environment:** execution environment, connected systems, and test conditions.

This is a **thinking framework** to avoid missing information, not a rigid mandatory notation for every project.

### 3.1. Example: Looking Up Books by Code

Instead of the vague "write a book lookup feature", build a specification:

| Component | Clarified content |
| --- | --- |
| Input | String `ma_sach`; e.g., `"000127"`. |
| Validity domain | Exactly six ASCII digits `0`–`9`; leading zeros preserved. |
| Source data | List of records; each book code is unique within the catalog. |
| Success output | Return the exact record whose code matches input. |
| Not-found output | Return a result distinguishable from input errors and system failures. |
| Input error | Malformed code reports an error; do not silently guess another code. |
| Side effects | Lookup operation does not alter records or book copy counts. |
| Scope limit | Searches **strictly by exact code**; no fuzzy or title search yet. |

Under this specification, `"000127"` is an **identifier string**, not integer 127. Converting input to an integer would strip leading zeros and violate the requirement.

### 3.2. Stating Scope and Assumptions Explicitly

A complete specification need not cover every situation on earth. However, items **out of scope** must be stated clearly, for instance:

- Does book lookup need to support accented and unaccented titles?
- Does the catalog permit two records sharing a code?
- Should a valid code absent from the catalog return `404`, an empty list, or `None`?
- Can source data change during lookup?
- Is a database connection error treated as "not found"?

Never return "not found" for every failure case. **No matching record exists** differs from **unable to conclude because the query failed**.

## 4. What Are Acceptance Criteria?

**Acceptance criteria** are testable conditions determining whether a requirement, feature, or product satisfies agreed expectations.

A useful criterion clarifies:

- **Target:** which feature or quality is under check?
- **Initial condition:** which data, state, and environment are assumed?
- **Action:** which action, request, or event is applied?
- **Expected outcome:** what must be observed, and what must not happen?
- **Verification method:** which test, measurement, evidence, or baseline decides pass/fail?

Criteria should be **unambiguous, testable, adequately detailed, and traceable** back to original requirements. One sentence may involve related rules, yet if you cannot tell whether it passed, split or rewrite it.

### 4.1. From Vague Sentences to Testable Criteria

| Vague requirement | Issue | Clearer criterion |
| --- | --- | --- |
| "Find books accurately." | Unclear which field must match. | Looking up `"000127"` returns the record with `ma_sach == "000127"`, never a record with a different code. |
| "Handle invalid codes." | Unclear what is invalid and how to respond. | Strings not consisting of six ASCII digits are rejected with error code `INVALID_BOOK_CODE`; no borrow query runs. |
| "Run really fast." | No threshold or measurement condition. | Under the agreed load scenario and environment, 95th percentile response time is at most 300 ms. |
| "Error-free with many users." | Contention scenarios undefined. | With one copy left and two valid concurrent borrow requests for that title, at most one succeeds; inventory stays non-negative. |
| "Keep data secure." | Unclear which permissions and data. | User A cannot view B's private borrowing history via UI or API without corresponding authorization. |

The 300 ms threshold here is **one illustrative choice**. In real projects, thresholds must match needs, cost, and usage environment; they cannot be blindly applied to every system.

### 4.2. Given–When–Then Format

For business rules, criteria can follow:

> **Given** — initial state/conditions; **When** — action occurs; **Then** — observable outcome.

Example:

```gherkin
Feature: Look up book by code

  Scenario: Exact code found
    Given catalog contains book code "000127" titled "Introduction to Algorithms"
    When user looks up code "000127"
    Then system returns record with code "000127"
    And does not change inventory counts

  Scenario: Valid code not present
    Given catalog lacks book code "999999"
    When user looks up code "999999"
    Then system returns "not found" result

  Scenario: Invalid code
    When user looks up code "ABC127"
    Then system returns code-format error
    And does not treat this as "not found"
```

Given–When–Then helps communicate with users and translate into tests. Yet **writing a scenario does not mean it has run**, nor does it guarantee all cases were listed.

### 4.3. Acceptance Criteria vs. Tests and Definition of Done

| Concept | Role | Example |
| --- | --- | --- |
| **Specification** | Describes behavior/properties the system must satisfy. | Book code is six digits; lookup mutates no data. |
| **Acceptance criteria** | Sets conditions for pass/fail decisions. | Invalid code reports error; valid code returns matching record. |
| **Test case** | Supplies concrete data, steps, and expected output to check one or more criteria. | Input `"000127"`, verify code and title in output. |
| **Test evidence** | Shows what verification actually produced. | Run results, logs, comparison data, failure records. |
| **Definition of Done** | Shared team convention on work completion, potentially including quality and process steps. | Tested, code reviewed, documented, ready for handoff. |

A feature might **meet several functional criteria** yet miss Definition of Done due to missing security checks or ops docs. Conversely, having written code, reviewed it, and run generic test suites does not prove business criteria are met.

## 5. Using Logic to Describe "Correct"

Computer science does not describe results only through examples. We can write precise conditions for an entire input class.

### 5.1. Preconditions, Postconditions, and Invariants

Consider the book-lookup function:

- **Precondition:** input is a valid book code; catalog has unique codes; record structures are well-formed.
- **Postcondition:** if found, the result's code matches the target code; if not found, no record with that code exists in the catalog.
- **Invariant:** the catalog does not change due to lookup; inside a linear-search loop, previously inspected records all lack matching codes if the algorithm has not yet returned.

Written generally, for a solver \(f\), input \(x\), and output \(y=f(x)\):

\[
\operatorname{Pre}(x)\ \land\ \text{solver terminates}
\ \Longrightarrow\ \operatorname{Post}(x,y).
\]

**Partial correctness** guarantees the postcondition if the program terminates. **Total correctness** adds proof that the program terminates for all inputs in the stated scope. These two levels differ: a loop might never return and thus fail to finish the problem, even though it never returns a wrong answer.

### 5.2. Sorting Example: "Ascending" Alone Is Insufficient

Weak spec: "Output an ascending sorted sequence."

On input `[5, 2, 2]`, the program returns `[2, 5]`. The output is ascending, yet **dropped an element**. The spec needs two conditions:

1. **Ordered:** for all valid indices \(i\), \(b_i \le b_{i+1}\).
2. **Multiset preservation:** for every value \(v\), the count of \(v\) in \(a\) and \(b\) is identical.

Expressed as:

\[
\begin{aligned}
&\forall i\in\{0,\ldots,n-2\}: b_i\le b_{i+1},\\
&\forall v:\operatorname{count}(a,v)=\operatorname{count}(b,v).
\end{aligned}
\]

The second condition implies length stays unchanged and no element is added, dropped, or altered. When records share sort keys and relative order of equal-key records must remain, also require **stable sorting**.

Within sorting numbers under a defined comparison relation, these two conditions describe the desired output. Specifications can add **do not mutate input**, memory limits, or complexity targets if needed.

### 5.3. Distinguishing Necessary and Sufficient Conditions

"Ascending output" is a **necessary** but **not sufficient** condition to claim a sorting algorithm works. Likewise:

- Borrowing returning `201 Created` is insufficient if inventory went negative.
- Service responding in 50 ms is insufficient if it returns someone else's data.
- Tests executing every line of code are insufficient to prove every valid input works properly.

When writing criteria, ask: **Could any wrong output still satisfy the current description?** If yes, the specification lacks constraints.

## 6. From Criteria to a "Test Oracle"

A **test oracle** is the mechanism determining whether actual outcomes are right per defined requirements. An oracle can be:

- Expected values computed independently.
- Logical conditions or invariants checked programmatically.
- A simple, trusted reference model.
- Comparison against verified data or services.
- Expert or user judgment under agreed standards.

A simple "reference answer" is not always available. For instance, book recommendations can have many reasonable suggestions; you then need criteria on evaluation datasets, ranking quality, satisfaction, or business impact rather than matching one fixed list.

### 6.1. Python Example: Lookup Algorithm and Checker

In this model, book codes are exactly six ASCII digits; each code appears at most once. The function operates **in memory**, without API, database, or network.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Sach:
    ma: str
    tieu_de: str
    so_ban_con: int


def ma_hop_le(ma: str) -> bool:
    return (
        isinstance(ma, str)
        and len(ma) == 6
        and ma.isascii()
        and ma.isdigit()
    )


def tim_theo_ma(danh_muc: list[Sach], ma: str) -> Sach | None:
    if not ma_hop_le(ma):
        raise ValueError("INVALID_BOOK_CODE")

    for sach in danh_muc:
        if sach.ma == ma:
            return sach
    return None


danh_muc = [
    Sach("000127", "Introduction to Algorithms", 2),
    Sach("000128", "Databases", 0),
]

# Criterion: exact match, preserve leading zeros.
ket_qua = tim_theo_ma(danh_muc, "000127")
assert ket_qua is not None
assert ket_qua.ma == "000127"
assert ket_qua.tieu_de == "Introduction to Algorithms"

# Criterion: valid code absent from catalog.
assert tim_theo_ma(danh_muc, "999999") is None

# Criterion: source data remains unchanged.
assert danh_muc[0].so_ban_con == 2

# Criterion: format error is not equated with "not found".
try:
    tim_theo_ma(danh_muc, "ABC127")
    raise AssertionError("Accepted an invalid code")
except ValueError as exc:
    assert str(exc) == "INVALID_BOOK_CODE"
```

This snippet **illustrates turning criteria into checks**, not verified test results run in a deployment environment. It also does not cover full datasets, duplicate codes, or speed requirements.

Linear search over a catalog of \(n\) books has worst-case time complexity \(O(n)\) and auxiliary memory \(O(1)\) excluding the input catalog. This assumes an in-memory list access model. Moving to a database makes cost depend additionally on indexes, storage I/O, caches, and system factors.

### 6.2. Testing Rules, Not Just a Few Examples

Testing only a few familiar examples can miss bugs. Partition inputs into **equivalence classes**:

| Class | Example | Outcome to check |
| --- | --- | --- |
| Valid code, in catalog | `"000127"` | Exact matching record, data unchanged. |
| Valid code, absent | `"999999"` | "Not found" status. |
| Shorter than six chars | `"00127"` | Format rejection. |
| Longer than six chars | `"0000127"` | Format rejection. |
| Contains letters | `"ABC127"` | Format rejection. |
| Contains whitespace | `"000127 "` | Reject or handle per specified normalization rule; this example rejects. |
| Non-ASCII Unicode digits | `"０００１２７"` | Reject under "six ASCII digits" contract. |
| Empty catalog | `[]` | "Not found" for valid codes. |

**Boundary-value analysis** tests right at boundaries, such as lengths 5–6–7 or stock 0–1. Boundary bugs often slip past tests focused only on typical cases.

### 6.3. Property-Based and Metamorphic Testing

For sorting, we can check properties across many inputs:

```python
from collections import Counter


def dap_ung_dac_ta_sap_xep(a: list[int], b: list[int]) -> bool:
    co_thu_tu = all(
        b[i] <= b[i + 1] for i in range(len(b) - 1)
    )
    giu_nguyen_phan_tu = Counter(a) == Counter(b)
    return co_thu_tu and giu_nguyen_phan_tu


assert dap_ung_dac_ta_sap_xep(
    [5, 2, 2], [2, 2, 5]
)
assert not dap_ung_dac_ta_sap_xep(
    [5, 2, 2], [2, 5]
)
```

In **property-based testing**, tools generate many input lists and verify these properties. In **metamorphic testing**, we verify relationships across executions—for example, permuting input must not alter the sorted output's multiset; re-sorting an already sorted sequence must yield the same sequence if the comparison order is deterministic.

These techniques complement concrete example tests. They do not replace specifications on allowed inputs, termination, or non-functional requirements.

## 7. A Complete Set of Acceptance Criteria for Book Borrowing

Let us expand lookup into **borrowing a book copy** to see why checking only return values falls short.

### 7.1. Scope and Assumptions of the Scenario

Suppose in an illustrative system:

- Books are identified by six ASCII digits; `"000127"` is valid.
- Users must be logged in and satisfy borrowing policy.
- A book title tracks `available_copies` remaining to borrow, always non-negative.
- A successful borrow decrements `available_copies` by 1 and creates a loan record.
- Each request includes an operation identifier so retries are recognized.
- The illustrative API uses `POST /loans`; response codes below are a **proposed contract for this problem**, not a universal standard for every app.

### 7.2. Criteria Matrix

| ID | Acceptance criterion | How to prove |
| --- | --- | --- |
| **AC-01** | Valid book codes look up accurately; `"000127"` is never turned into `"127"`. | Test leading-zero codes and similar-looking records. |
| **AC-02** | Malformed code returns invalid-request error; valid absent code returns not-found. | Test both input classes for distinct responses. |
| **AC-03** | When borrower is eligible and stock has at least one copy, borrowing creates **exactly one** loan and decrements stock by **exactly one**. | Check response, persisted loan, and before/after stock values. |
| **AC-04** | When stock is 0, borrow request is rejected; no loan created and stock unchanged. | Test 0 and 1 boundary. |
| **AC-05** | With one copy left and two valid concurrent borrow requests, **at most one** succeeds and stock stays non-negative. | Concurrent integration tests, verify storage state. |
| **AC-06** | Resending the same operation with the same request key creates no extra loan and deducts stock no further. | Retry after lost response; inspect transaction and saved outcome. |
| **AC-07** | Unauthenticated or unauthorized users cannot create loans or read private data outside their permissions. | API permission tests and verify data unchanged on rejection. |
| **AC-08** | If stock update succeeds yet loan creation fails, no half-finished business state remains. | Inject faults mid-transaction, inspect post-recovery data. |
| **AC-09** | Under agreed load, environment, and baseline data, latency and error rate stay within thresholds. | Load-test report with clear methodology, sample size, and conditions. |
| **AC-10** | Every successful operation records minimal audit history without exposing sensitive data to unauthorized users. | Inspect event records and audit-read permissions. |

This set is a **bounded example**, not a complete spec for a real library: loan duration, max books per user, holds/reservations, cancel/renew/return, late fees, librarian permissions, UI accessibility, and personal-data rules also exist. In a project, business owners must confirm which requirements belong in the release under acceptance.

### 7.3. Defining the Observable Protocol Clearly

Suppose the system agrees to return:

| Situation | Illustrative API response |
| --- | --- |
| Borrow succeeded | `201 Created` with `loan_id` and loan status. |
| Malformed book code | `400 Bad Request` with error code `INVALID_BOOK_CODE`. |
| User not logged in | `401 Unauthorized` per API auth policy. |
| Valid code does not exist | `404 Not Found`. |
| Out of stock or state conflict | `409 Conflict` with defined reason. |
| Transient system failure | Dedicated system-error response, safe to retry per contract. |

**Acceptance must match the actual agreed contract.** Never hardcode `404` or `409` as universal answers for every API; what matters is distinguishing cases and maintaining end-to-end consistency.

### 7.4. State Both Before-State and After-State

Criterion AC-03 can be written as a contract:

```text
PRE:
    user.authorized = true
    books["000127"].available_copies = 2
    no loan exists for operation_id = "op-42"

WHEN:
    receive borrow request ("000127", operation_id="op-42")

POST (success):
    exactly 1 loan corresponds to operation_id = "op-42"
    loan belongs to requester and book "000127"
    books["000127"].available_copies = 1
    other books remain unchanged
```

Checking only that the server returns `201` without verifying loans and stock can still miss violations. For **state-mutating** operations, observe effects on authoritative data.

## 8. When Correctness Meets Operating Systems, Networks, and Databases

A solution can pass unit tests on a pure function yet fail in production. That is why acceptance requirements must consider the **real execution path**.

```mermaid
flowchart TD
    A["User sends request"] --> B["API authenticates and validates input"]
    B --> C["Check permissions and status"]
    C --> D["Transaction updates stock and creates loan"]
    D --> E{"Transaction succeeded?"}
    E -->|Yes| F["Save operation outcome"]
    F --> G["Return success response"]
    E -->|No| H["Return meaningful error or allow safe retry"]
```

This diagram shows the **logical flow**. When saving operation outcomes for deduplication, recording the operation ID, loan, and stock must coordinate with no gap allowing the same operation to execute twice.

### 8.1. Transactions and Atomicity

Suppose stock has one copy left. Two concurrent requests both read value 1, then each creates a loan. Without coordinating reads and writes, **two successful loans for one book copy** can occur.

A conditional update in a relational DBMS:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = '000127'
  AND available_copies > 0;
```

The application must check the **affected row count**, while placing stock decrement and loan creation inside **one suitable transaction** if in the same database. If loan creation fails, roll back uncommitted changes per transaction rules. Across multiple services or databases, consistency needs dedicated design; a single SQL statement cannot protect an entire distributed workflow.

Acceptance criteria must cover the **final state of the entire business operation**, not merely that one DB call succeeded.

### 8.2. Duplicate Events and Lost Network Responses

When the server has created a loan yet the response is lost on the network, users may assume failure and resend. "Sent once" does not imply "processed once by the server."

An illustrative acceptance policy:

- Same `operation_id`, same user, and same request payload must yield **the same business outcome**; create no extra loan.
- Same `operation_id` with different payload must be rejected per contract to prevent key misuse.
- Return the stored outcome when the original request succeeded yet the response was dropped.
- Saving the operation ID must stay consistent with the loan-creation transaction; checking IDs only in one server's memory fails under multiple servers.

This is a design for **idempotency**. Retrying safely without unintended side effects is an essential criterion for many write APIs.

### 8.3. Operating Systems and Execution Resources

A program can be logically right yet run out of RAM, lack file-read permissions, block too long on locks, or be killed by the OS upon exceeding limits. Thus acceptance criteria may be needed for:

- Peak memory footprint under the specified data scenario.
- Handling allocation failures, file-access errors, power loss, or restarts.
- Recovering state after a process terminates.
- Stability when multiple threads/processes execute concurrently.

A test passing on a developer laptop cannot automatically confirm stability on a different deployment infrastructure.

### 8.4. Security and Privacy Are Part of Correctness

If a lookup returns **someone else's** borrowing history, the program might match database records yet violate access-control specifications. Criteria must tie to **who requests, what permissions they hold, and which data may be viewed**.

For instance, if user A lacks permission to view B's history, requesting B's history must be denied without leaking details in responses, standard logs, or error payloads. Verify across multiple permission levels, including direct API calls.

## 9. Non-Functional Criteria Must Have Measurement Methods

"The system must be fast, stable, secure" is insufficient for acceptance. These attributes need measurement methods, scope, and sign-off owners.

### 9.1. Response Time and Load Capacity

An **illustrative** load criterion could read:

> In the configured acceptance environment, with a catalog of 100,000 titles, uniformly prepared data, and 100 requests/second for 30 minutes after warm-up, p95 response time of successful lookups does not exceed 300 ms and server error rate does not exceed 0.5%.

The numbers are **hypothetical examples for learning criterion phrasing**, not mandatory benchmarks.

Clarify further:

1. When does measurement start and stop; is **warm-up** excluded?
2. Do test data and request mix represent real usage?
3. Is time measured at the client or inside the server? Does it include network latency?
4. Are failed and timed-out requests included in latency?
5. Are total concurrent requests and connection creation rates bounded?
6. Which threshold is compared against, in what environment, and who approves?

**p95** means roughly at least 95% of measurements **do not exceed the 95th percentile threshold**, depending on percentile calculation method. Never report only mean latency and claim p95 passed. A few very slow requests are easily masked by averages.

**Throughput** (e.g., requests/second) and **latency** (e.g., ms/request) are distinct metrics. A system handling many requests per second can still keep some users waiting long; inspect both latency distribution and error rate.

### 9.2. Algorithm Complexity Does Not Replace Real Measurement

Big O describes cost growth with input size inside a computation model:

| Method | Assumption | Lookup cost |
| --- | --- | --- |
| List scan | Ordinary list unindexed for key lookup. | \(O(n)\) worst case. |
| Binary search | Array sorted by key with efficient midpoint access. | \(O(\log n)\) worst case. |
| Hash table | Suitable hash distribution and implementation. | \(O(1)\) average; worst case can be \(O(n)\). |

If linear search handles only a few dozen elements, real latency may completely pass. If a database uses an index yet queries cross a slow network, total response time can still miss the threshold. Acceptance criteria should specify **observable performance**; complexity analysis helps explain and predict scaling behavior.

### 9.3. Reliability and Availability

For example, an operational agreement might specify **availability of at least 99.9% in a calendar month**, with clear definitions for downtime, maintenance, scope, and data sources.

You cannot verify a long-term target with a few-minute test. Distinguish:

- **Pre-release acceptance criteria:** recovery tests, simulated network drops, monitoring and alerting checks.
- **Post-release operational metrics:** tracking availability, error rates, and recovery times over sufficient duration.

Both play distinct roles in evaluating a solution, yet report accurately **what has been verified** and **what awaits operational data**.

## 10. Choosing Verification Methods for Each Criterion Type

No single test type suffices for all requirements.

| Evidence type | Good for verifying | Limits to understand |
| --- | --- | --- |
| **Unit tests** | Function logic, guards, boundaries, error handling. | Cannot verify full network, database, or multi-server setups. |
| **Integration tests** | Component coordination, transactions, APIs, and storage. | Needs environment and data close to usage to generalize broadly. |
| **End-to-end tests** | Workflows from user action to final result. | Often slow, environment-sensitive, and doesn't cover all data permutations. |
| **Load tests** | Latency, throughput, errors, resources under defined load. | Speaks only to tested conditions; doesn't guarantee all scales. |
| **Security tests** | Permissions, trust boundaries, identified abuse vectors. | Never proves total absence of vulnerabilities. |
| **Reasoning / formal verification** | Proving logical properties from assumptions and models. | Value depends on model accuracy and alignment with code. |
| **User acceptance** | Fit with real workflow, understanding, and operations. | Feedback must tie back to concrete goals and criteria. |
| **Operational monitoring** | Behavior and stability post-release. | Needs time, data, and reliable alerting. |

### 10.1. Verification and Validation

Two common terms:

- **Verification:** does the solution meet the **stated specification**? E.g., the function always keeps stock non-negative sequentially.
- **Validation:** do the specification and solution meet **real user needs**? E.g., do readers need a hold queue when out of stock instead of just an "Out of stock" error?

You can successfully verify a specification aimed at the wrong goal. Acceptance criteria should therefore be cross-checked against both **business goals** and **implementation correctness**.

### 10.2. Testing Does Not Prove All Possibilities

Even a huge test suite observes only finitely many cases. With vast input spaces, untested cases still remain.

To increase confidence, combine:

1. Meaningful input classes, boundary cases, and anomalous inputs.
2. Covering decision branches, state transitions, and errors.
3. Checking properties and invariants across generated inputs.
4. Reasoning about algorithms and stating assumptions used in proofs.
5. Testing concurrency, partial failures, and system recovery.
6. Testing with users in real usage contexts.

"Achieving 100% line coverage" measures code executed, **not proof that all behavior is right**. In particular, tests can lack assertions or inspect only happy paths.

## 11. Building a Traceability Matrix from Requirements to Evidence

A criterion is ready for acceptance when testers know **what to run, where to inspect outcomes, and which rule determines pass/fail**.

Example matrix for the book-borrowing system:

| Requirement | Criteria | Method | Expected evidence |
| --- | --- | --- | --- |
| Find exact book | AC-01, AC-02 | Unit and API integration tests. | Results for leading-zero, absent, and malformed codes. |
| Borrow within stock | AC-03, AC-04, AC-05 | Transaction and concurrency tests. | Pre/post state, loan count, remaining copies; non-negative. |
| Safe retries | AC-06 | Resend same operation, simulate lost response. | No extra loans or further stock deduction. |
| Proper user permissions | AC-07 | Auth and authorization tests. | Unauthorized requests rejected; no data leaked. |
| No half-committed state | AC-08 | Inject faults across transaction steps. | Business state rolled back or recovered cleanly. |
| Handle load | AC-09 | Load test with fixed dataset and environment. | Report p95, throughput, error rate, measurement conditions. |
| Auditable | AC-10 | Inspect audit logs and log-read permissions. | Events hold traceable info, no unauthorized access. |

Benefits of the matrix:

- No criteria missed when multiple contributors collaborate.
- Spots criteria lacking verification methods.
- When requirements change, reveals which tests must be updated.
- Traces root causes when a criterion fails.

In real projects, evidence can link to version IDs, environment configs, input datasets, test runs, and timestamps—making conclusions **reproducible and independently auditable**.

## 12. Decision Workflow for Accepting a Solution

A practical six-step process:

### Step 1 — Lock Problem and Scope

Confirm users, inputs, outputs, validity conditions, out-of-scope items, and target environment. If stakeholders disagree on goals, resolve before designing tests.

### Step 2 — Turn Requirements into Criteria

Each criterion must specify observable behavior or attributes. Check failure scenarios, boundaries, permissions, and side effects. Express quality levels via **thresholds and measurement methods**, not vague adjectives.

### Step 3 — Organize Verification Methods

Assign one or more suitable evidence types per criterion. For instance, sorting correctness can use invariants and property tests; API latency needs measurements; concurrent consistency needs integration tests with proper transactions.

### Step 4 — Prepare Data and Environment

Record program version, config, test data, initial state, network/DB dependencies, permissions, and pass thresholds. Changing measurement conditions can render results incomparable.

### Step 5 — Collect Results and Investigate Deviations

Never lower expectations after seeing poor results just to turn a test into "pass." If an original requirement turns out unsuitable, consult authorized owners, **update specs/criteria with change history**, and rerun related checks.

### Step 6 — Record Decision and Limitations

The decision should answer:

- Which criteria passed and with what supporting evidence?
- Which criteria failed, were untested, or lack data?
- What residual risks remain and what conditions must hold before rollout?
- Who confirms the criteria set solves the right need?

A problem is **accepted within the agreed scope** when mandatory criteria are met with proper evidence and any exceptions are decided by authorized owners. Never turn that conclusion into a promise that the system will never fail under any circumstance.

### Example Verifiable Acceptance Report

```text
Feature: Book borrowing by code
Scope: Borrow one book copy via authenticated API
Tested version: <version-id>
Environment: <test-configuration>
Test date: <execution-date>

AC-01: PASS — exact lookup by code verified
AC-02: PASS — format errors distinguished from not-found
AC-03: PASS — created one loan, decremented one copy
AC-04: PASS — rejected when out of stock
AC-05: PENDING — no concurrency test evidence yet
AC-06: PENDING — lost response and retry not yet tested
AC-07: PASS — permission tests within defined scope
AC-08: PENDING — mid-transaction fault not yet tested
AC-09: PENDING — load not yet measured in standard environment
AC-10: PASS — audit history and read permissions verified

Conclusion: NOT YET READY FOR ACCEPTANCE
Reason: AC-05, AC-06, AC-08, AC-09 lack evidence.
```

This is an **illustrative reporting template**, not a report on an already tested system. Using `PENDING` is vital: "not yet tested" must never be equated with "passed", nor does it automatically prove the feature is broken.

## 13. Tricky Cases When Determining "Solved"

### 13.1. Multiple Valid Answers Exist

A pathfinding problem may have several routes of equal shortest length. If the specification asks only for *a valid shortest path*, tests should not hardcode vertices of one pre-chosen route. Use a test oracle checking:

- Route connects start and end properly.
- Every consecutive pair has a valid edge.
- Total weight matches graph data.
- Length equals the optimal length found by an independent reference method on the test set.

This is why we specify **properties of the answer**, not just one example output.

### 13.2. Approximate or Randomized Results

An optimization algorithm may return near-optimal answers; a machine learning model may yield probabilistic outputs. Criteria then may require:

- Accuracy or error bounds on a defined evaluation dataset.
- Computational cost limits.
- Published statistical conditions and evaluation methods.
- Quality monitoring when real-world data distributions shift.

If outcomes vary across runs, do not rely on a single lucky run to conclude pass. Confidence levels must match application risk.

### 13.3. Today's Right Answer Can Be Wrong Tomorrow

A program computing fee rules, borrowing schedules, or permissions may match current rules yet fail when policy changes. Acceptance criteria need **versioning** or effective dates when rules and data are time-dependent.

Changed requirements do not automatically mean the old solution failed the old spec; they may mean **the current problem has changed**. Re-specify, update related tests, and evaluate regressions.

### 13.4. Some Problems Have No General Algorithm

Computer science also studies **computability** and **complexity**. Certain general problems cannot be solved by any algorithm that always halts and always answers rightly for every input—famously the halting problem. Others are theoretically solvable yet prohibitively expensive at real scale.

When absolute goals cannot be met, "solving the problem" may shift to agreeing on a **narrowed scope**, sufficient conditions, approximation algorithms, error bounds, or resource budgets. Always state **which guarantees changed**; never call a heuristic an exact solution without valid proof.

## 14. Common Mistakes When Writing and Evaluating Criteria

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing "fast", "easy to use", "stable" without metrics. | No basis to agree on pass/fail. | Specify measurement conditions, thresholds, observations, and approver. |
| Testing only the success path. | Misses data errors, resource exhaustion, permissions, duplicates. | Cover errors, boundaries, invalid inputs, and abnormal states. |
| Equating "not found" with "query error". | Masks incidents; users receive wrong info. | Specify distinct result and error types. |
| Checking only the response, ignoring stored data after update. | Returns success while data is wrong or missing. | Check postconditions and invariants in authoritative storage. |
| Testing an algorithm in memory and concluding the whole system works. | Ignores network, transactions, concurrency, permissions, config. | Add integration, end-to-end, and operational checks in scope. |
| Testing only through the UI and skipping the API. | System can be called directly with unauthorized actions. | Enforce rules at the authoritative layer. |
| Choosing overly similar test inputs. | Misses boundary cases and other error classes. | Partition classes, test boundaries, and generate varied data. |
| Adjusting thresholds after seeing results without requirement approval. | Breaks acceptance meaning and traceability. | Version criteria, log change reasons, approve, and re-test. |
| Treating "100% test pass" as absolute proof. | False confidence if tests are incomplete or have bad oracles. | Review criteria quality, scope, and assumptions too. |

## 15. Practice Exercises: Defining "Solved" Yourself

### Exercise A — Specifying Maximum-Element Algorithm

Initial requirement: "Write a function returning the largest number in an integer list."

Answer:

1. What should be returned if the list is empty? Is a "non-empty list" precondition needed?
2. Which postcondition accurately characterizes the maximum, beyond "the result is a number in the list"?
3. Write at least five test cases, including negative numbers, duplicates, single element, and maximum at the end.
4. Which loop invariant proves a single-pass scan algorithm?
5. If inputs contain millions of elements, what time and auxiliary space complexities are expected?

*Hint:* For a non-empty list \(a\), output \(m\) must **belong to the list** and satisfy \(\forall x\in a: x\le m\). Together these two conditions specify the maximum. A right single-pass scan runs in \(O(n)\) time and can use \(O(1)\) auxiliary memory.

### Exercise B — Writing Criteria for a Ticket Vending Machine

A ticket machine takes payment, issues a ticket, and returns clear errors if payment fails. Write acceptance criteria for:

1. Payment succeeds and exactly one ticket is issued.
2. Payment is declined.
3. Customer clicks pay twice.
4. Network drops after payment provider confirmed charge.
5. Two people try to reserve the last seat at once.
6. Response time under high load.

*Hint:* Separate **payment collected** from **ticket issued**; for multi-component actions, specify handling when only one part succeeds. Any "exactly once" claim must be defined at the **business-effect** level rather than assuming the network delivers messages only once.

### Exercise C — Classifying and Fixing Vague Criteria

Examine these statements:

1. "Data is always accurate."
2. "The program must support many users."
3. "Only authorized people may view the information."
4. "Sort the list in ascending order."

Identify **missing information** in each sentence, rewrite a verifiable version, and state how to collect evidence. For instance, sentence 4 needs **sort key, comparison relation, element preservation, and stability** if business rules demand it.

### Exercise D — Self-Evaluating a Solution You Wrote

Pick a feature you built, even a small one like password validation or GPA calculation:

1. Write one sentence stating the user goal.
2. Record inputs, outputs, assumptions, limits, and environment.
3. List at least five acceptance criteria, including one boundary and one error criterion.
4. Pair each criterion with its suitable evidence type.
5. Write a report: `PASS`, `FAIL`, or `PENDING` for each criterion, with limits of the conclusion.

## 16. Reusable Short Template for New Problems

```text
PROBLEM NAME:
USER GOAL:
IN SCOPE / OUT OF SCOPE:

INPUTS:
OUTPUTS:
ASSUMPTIONS:
CONSTRAINTS / INVARIANTS:
EXECUTION ENVIRONMENT:

AC-01:
  Given: ...
  When: ...
  Then: ...
  Verified by: ...

AC-02:
  Given: ...
  When: ...
  Then: ...
  Verified by: ...

QUALITY CRITERIA:
  Metric: ...
  Pass threshold: ...
  Measurement conditions: ...

RESULTS:
  AC-01: PASS / FAIL / PENDING
  AC-02: PASS / FAIL / PENDING
  Evidence: ...
  Verification limits: ...
  Acceptance decision: ...
```

This template helps shift from "I think I'm done" to "stakeholders can inspect together and reach a well-founded decision."

## 17. Summary

**Acceptance criteria** connect real-world problems to technical evidence. A trustworthy solution must perform three tasks in sequence:

1. **Specify the right goal:** define inputs, outputs, assumptions, constraints, quality, and environment.
2. **Set verifiable conditions:** use observable behavior, pre/postconditions, invariants, boundary cases, and proper metrics.
3. **Gather evidence and decide within scope:** combine testing, reasoning, measurement, and user sign-off; disclose what has not been tested.

Three questions should always be asked before claiming a problem is solved: **"Right according to which specification?"**, **"What evidence shows it is right?"**, and **"Under which conditions does this conclusion still hold?"** They guide learners from "writing code that runs" to designing and evaluating computer science solutions responsibly.
