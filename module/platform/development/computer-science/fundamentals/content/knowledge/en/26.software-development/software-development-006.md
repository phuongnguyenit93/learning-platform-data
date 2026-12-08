# Code Reading, Code Review, and Coordinating Changes in a Team

Code reading, code review, and coordinating changes are three closely linked skills in software development. A programmer needs to understand **what a program is currently doing**, evaluate **whether a change is correct and safe**, and communicate so the whole team integrates changes while keeping the system stable.

This topic connects directly to computer science fundamentals: data structures tell how information is organized; control flow and logic tell which conditions execute a branch; algorithms and complexity help predict performance; operating systems, networking, and databases explain effects beyond the scope of a single function. Good code reading connects those concepts to actual software behavior.

## 1. Code reading is building a behavioral model

**Code reading does not mean reading line by line sequentially.** The goal is to form an accurate enough model to answer a specific question, such as: "Why are unpaid orders still counted toward revenue?", "Where can this API call fail?", or "Which places are affected by changing this data structure?"

Three layers of information should be distinguished:

| Layer | Question to answer | Clues in code |
| --- | --- | --- |
| Intent | What outcome is the feature meant to achieve? | Function names, business requirements, API descriptions, tests |
| Mechanism | How does the program implement that intent? | Conditionals, loops, function calls, data structures |
| Actual behavior | Given concrete data and environment, what happens? | Input values, state, exceptions, I/O, logs, test results |

Function names and comments describe *intent*, but do not prove *behavior*. Conversely, a line of code that looks reasonable in isolation may still be wrong within a larger processing flow. Therefore, cross-check code against input–output contracts and boundary conditions.

### 1.1. Question-driven code reading workflow

1. **Define the reading goal.** Write a verifiable question, e.g., "Does the summation function include only paid orders?"
2. **Find the entry point.** For web apps, this may be a route/controller; for libraries, a public API; for CLI programs, a command handler.
3. **Scope dependencies.** Trace calls to helper functions, data types, database accesses, and external systems. Expand scope only as needed.
4. **Trace data and conditions.** Where does data originate, how is it transformed, which branches might skip processing, where do side effects occur?
5. **Verify hypotheses.** Use small examples, existing tests, appropriate logs, or step through with a debugger. Distinguish what is observed from what is merely guessed.
6. **Record conclusions.** State inputs, conditions, results, locations found, and unverified parts so others can reproduce them.

A typical request path can be pictured as follows:

```mermaid
flowchart LR
    A[Input or request] --> B[Validation and branching]
    B --> C[Data transformation]
    C --> D[(Database or service)]
    D --> E[Return result]
    B --> F[Error branch]
    D --> F
```

This diagram helps locate testable points: input values, filtering conditions, data transformations, I/O outcomes, and error handling. Real systems may also include queues, caches, asynchronous tasks, or multiple processes; in those cases, boundaries between components must also be traced.

### 1.2. Important technical questions

- **Contract:** What are the input data types and value domains? Can values be empty, missing fields, negative, duplicated, or malformed? What is guaranteed about the output?
- **Invariants:** What conditions must always hold—such as positive item quantities, never accessing another user's data, or never double-counting a balance?
- **Control flow:** Are there `if` branches, early `return`s, exceptions, or loops that make execution diverge from expectations?
- **State and side effects:** Does the function only compute, or does it also write files, update databases, call APIs, emit logs, or send notifications?
- **Complexity:** If data grows 100x, how does processing cost grow? Nested loops, repeated linear lookups, or queries inside loops can slow execution considerably.
- **Concurrency:** Can parallel requests contend over state, lose updates, invoke operations twice, or execute out of order?
- **Security and errors:** Are inputs validated at trust boundaries? How are errors handled and recorded? Could passwords, tokens, or sensitive data accidentally be logged?

For instance, key lookup in a Python `dict` typically has average cost near `O(1)`, whereas finding an element by scanning a list costs `O(n)`. Yet that matters only when knowing data size, how the dictionary is built, and operation frequency. Avoid suggesting optimizations based solely on complexity notation without evidence of an actual bottleneck.

## 2. Running example: reading code and spotting issues

Suppose a team is building a total revenue report for **paid** orders. The agreed conventions are:

- Include only orders with `status == "paid"`.
- Each line item has `unit_price` as a non-negative decimal string and `quantity` as a positive integer.
- The result is the total amount across line items, rounded to two decimal places **once at the end of the calculation**.
- This example assumes all orders share one currency and does not yet consider taxes, shipping fees, or refunds.

Here is the code submitted for review:

```python
def total_revenue(orders):
    total = 0
    for order in orders:
        if order["status"] != "cancelled":
            for item in order["items"]:
                total += item["unit_price"] * item["quantity"]
    return round(total, 2)
```

The snippet is short, yet raises the following questions:

| Observation | Impact | How to verify |
| --- | --- | --- |
| Filters everything except `cancelled` | `pending` orders are included too, violating requirements | Create a `pending` order and observe the result |
| `unit_price` per contract is a string | Multiplying a string by an integer in Python repeats the string; adding to a number raises `TypeError` | Try `"12.50" * 2` |
| `total` starts as an integer; no money rule | Prone to type errors or rounding discrepancies when converting to float | Test with decimals, especially values requiring rounding |
| Does not validate `quantity` | `0`, negative values, or `bool` values can slip into the sum | Test with invalid data cases |

Under the assumed requirements, an illustrative Python fix is:

```python
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")

def total_revenue(orders: list[dict]) -> Decimal:
    total = Decimal("0")

    for order in orders:
        if order["status"] != "paid":
            continue

        for item in order["items"]:
            raw_price = item["unit_price"]
            quantity = item["quantity"]

            if not isinstance(raw_price, str):
                raise TypeError("unit_price must be a decimal string")

            price = Decimal(raw_price)

            if not price.is_finite() or price < 0:
                raise ValueError("unit_price must be non-negative")
            if type(quantity) is not int or quantity <= 0:
                raise ValueError("quantity must be a positive integer")

            total += price * quantity

    return total.quantize(CENT, rounding=ROUND_HALF_UP)
```

The key point is not always having to use this exact snippet. One must check whether the contract truly calls for rounding at the end, raising exceptions for bad values, and skipping statuses other than `paid`. For example, a policy of rounding each line item before summing gives different results in some cases. If rules are unclear, reviewers should ask the business owner rather than guessing.

A few tests expressing the contract:

```python
from decimal import Decimal
import pytest

def test_only_paid_orders_count():
    orders = [
        {"status": "paid", "items": [
            {"unit_price": "10.25", "quantity": 2}
        ]},
        {"status": "pending", "items": [
            {"unit_price": "99.00", "quantity": 1}
        ]},
    ]
    assert total_revenue(orders) == Decimal("20.50")

def test_empty_orders_total_zero():
    assert total_revenue([]) == Decimal("0.00")

def test_reject_negative_quantity():
    orders = [{"status": "paid", "items": [
        {"unit_price": "3.00", "quantity": -1}
    ]}]
    with pytest.raises(ValueError):
        total_revenue(orders)
```

Tests verify several specific behaviors, but do not automatically prove all inputs and integrations are right. In a real product, tests should also cover boundaries fetching data from databases or APIs, especially when input types and currency policies are determined by another component.

## 3. What does code review evaluate?

Code review is the process where one or more people inspect changes before merging into a shared branch. It creates an opportunity to catch logic errors, security issues, performance problems, maintainability issues, and mismatches between requirements and implementation. It is also a way to share knowledge about the system.

An effective review usually answers five groups of questions:

1. **Functional correctness:** Does the change satisfy requirements, including boundary data and error paths?
2. **No regressions:** Is existing working behavior broken? Are there suitable tests or evidence?
3. **Readability and maintainability:** Are variable names, function structure, error handling, data, and responsibility boundaries clear?
4. **Adequate security and performance:** Have access permissions, external inputs, sensitive data, queries, and concurrency been examined proportional to risk?
5. **System fit:** Are API formats, data interfaces, business rules, and deployment compatible with related components?

Distinguish review comment severity so the author knows what to prioritize:

| Severity | When to use | Example |
| --- | --- | --- |
| **Blocking / Must fix before merge** | Evidence of correctness, security, or serious risk issues | "`pending` orders are currently added to revenue. Need to filter for `paid` and add a test." |
| **Suggestion** | Useful improvement that does not make the change wrong | "Data validation could be extracted into a separate function if reused elsewhere." |
| **Nit / Minor detail** | Naming, formatting, or style details not yet handled by tooling | "Naming it `raw_price` helps distinguish raw input from `Decimal`." |
| **Question / Needs clarification** | Requirement or design decision is not clear enough | "Is rounding done per line item or for the entire order?" |

Avoid personal remarks like "This is so hard to read" or "Why did you do it like this?" A helpful comment identifies **location, reproduction condition, consequence, and suggested direction**.

Example pull request comment:

> **Blocking — in `total_revenue`:** The condition `status != "cancelled"` currently still includes `pending` orders. Since the report requirement counts only paid orders, an input with a `pending` order priced at `99.00` incorrectly inflates the total by `99.00`. Suggest changing the condition to `status == "paid"` and adding a test for this case.

The author can respond with evidence:

> Changed the filter condition and added `test_only_paid_orders_count`. The new test fails on the old code and passes on the fix. Could you also confirm the rounding rule within this same change?

If two people disagree due to missing requirements, lock down the contract with the responsible stakeholder before deciding implementation. The goal of review is product quality and shared understanding, not winning an argument.

### 3.1. How to read a diff for review

A **diff** shows additions, deletions, and modifications between two versions. It is helpful for focusing on changes but often lacks context; open the full function, call sites, and related tests.

A sensible sequence:

1. Read the title and change description: what problem is solved, what is expected behavior, and how was it verified?
2. Inspect the list of modified files, checking for out-of-scope edits or unexpected auto-generated files.
3. Read changes at the data-flow level: input → processing → side effects → output.
4. Look for failure branches, data boundaries, compatibility impacts, and access permissions.
5. Read new tests and evaluate whether they verify requirements rather than merely mirroring implementation.
6. Leave prioritized comments, resolve discussions, and verify the final revision before approving.

Unchanged lines can still contain the root cause of a bug. An API change may require updating calling code elsewhere, documentation, or error handling. Therefore, do not restrict review solely to highlighted lines.

## 4. Coordinating changes via Git and pull requests

When multiple members collaborate, a version control system like Git records history, identifies who changed what, and supports integrating work branches. A pull request (PR) or merge request (MR) gathers changes for the team to discuss and verify.

A common workflow:

```mermaid
flowchart TD
    A[Receive requirement and agree on scope] --> B[Create working branch]
    B --> C[Make small changes and self-check]
    C --> D[Commit and open PR]
    D --> E[Automated checks and review]
    E --> F{Meets requirements?}
    F -- Not yet --> G[Fix and respond]
    G --> E
    F -- Yes --> H[Merge per team rules]
    H --> I[Monitor after deployment]
```

Example commonly used commands in a project directory (branch name is illustrative):

```bash
git switch -c fix/paid-order-total
git status
git diff
git diff --check
# Run the project's appropriate test suite here
git add path/to/revenue.py path/to/test_revenue.py
git commit -m "Fix revenue calculation for paid orders"
```

`git status` shows which files are modified; `git diff` helps self-review before submitting; `git diff --check` catches some whitespace errors. Test commands depend on the project, such as `pytest` if the team uses Python and has pytest installed. When opening a PR, the description should state the failure scenario, before/after behavior, and check results. Never include personal data, tokens, or secrets in commits or attached logs.

### 4.1. Dividing work to reduce conflicts

A team can work in parallel on UI, business logic, and tests; however, if people edit the same function or modify shared data types simultaneously, conflicts can still arise.

Before modifying a shared interface, agree on:

- **Who owns** the code and final decision.
- **Which contract changes:** data fields, function names, return types, error codes, protocols, or storage formats.
- **Integration order:** which component must be updated first, and whether backward compatibility is needed.
- **Shared verification:** unit tests, integration tests, data migration, deployment checks.
- **Communication:** notify who is impacted and when branches should sync.

For example, if `total_revenue` changes from a float to a `Decimal`, every call site performing arithmetic, JSON serialization, or database writes may need updating. That is a data-interface change, not merely a one-line code edit.

### 4.2. Handling merge conflicts

Textual conflicts occur when Git cannot automatically combine changes in the same region of code. Yet **having no textual conflicts** does not guarantee **having no semantic conflicts**. Two branches might edit different functions while introducing incompatible assumptions.

To handle conflicts:

1. Identify the intent of both changes and the final contract to preserve.
2. Compare the common ancestor and both conflicting versions; ask the authors if unclear.
3. Edit the code into a single version with consistent behavior, rather than mechanically picking all "ours" or all "theirs."
4. Re-check for remaining conflict markers, run relevant tests, and have an authorized reviewer inspect the integrated result.

If one branch renames `price` to `unit_price` while another branch writing a report still reads `price`, Git may merge cleanly yet the program will fail. Integration tests and communicating contract changes help catch such situations.

## 5. Communicating during review

A good review cycle keeps turnaround short and feedback actionable.

**For PR authors:** Keep changes small enough for others to understand, explain reasons behind tricky decisions, attach requirements or reproduction examples, and describe test results. When receiving comments, acknowledge understanding, fix, and reply with evidence; if you disagree, explain the specific technical constraint or requirement.

**For reviewers:** Read the goal first, ask questions when lacking context, distinguish mandatory bugs from personal preference, and acknowledge addressed items. If you spot issues outside the PR scope that do not block merging, suggest creating a separate work item with the owner.

**For maintainers/coordinators:** Ensure reviewers have sufficient context, make sure shared-interface changes are reviewed by affected teams, and keep clear criteria for resolving comments. When prolonged disagreements arise over business logic or architecture, escalate the decision to the accountable owner.

A concise, effective exchange often follows this template:

```text
Observation: Pending orders still pass through the revenue addition branch.
Impact: Revenue report is higher than the actually paid amount.
Evidence: With 1 pending order of 99.00, the total increases erroneously by 99.00.
Suggestion: Count only status == "paid" and add a corresponding test.
Status: Blocking until the contract and test are satisfied.
```

This information is enough for the author to understand, implement, and prove the resolution.

## 6. Verifying changes proportionally to risk

Not every change needs the same testing depth. Renaming a local variable differs from modifying money calculations, authorization rules, or database interfaces.

| Change type | Appropriate verification |
| --- | --- |
| Reorganizing code while preserving behavior | Existing behavioral tests, checking call sites |
| Modifying algorithms or business conditions | Typical inputs, boundary inputs, and reproducing past bugs |
| Changing data structures or APIs | Compatibility tests between providers and consumers, error formats |
| Data access, permissions, sensitive info | Access control tests, invalid inputs, error paths, and logs |
| Asynchronous or multi-process handling | Retries, update contention, idempotency, and processing order |
| Performance changes | Before/after benchmarks with representative data volume, memory and timing tracking |

**CI** (continuous integration) automatically runs steps such as building, testing, linting, and security checks as configured. CI catches many errors early but does not replace understanding requirements or review. A green test suite only means *the checks that ran* passed—not that every scenario is correct.

A completed review workflow should ensure: requirements are checked; blocking issues are resolved; required checks pass; interface changes are communicated; and monitoring/rollback plans are considered for high-risk changes.

## 7. Common mistakes and how to avoid them

| Mistake | Why it is harmful | Better habit |
| --- | --- | --- |
| Reading every file from top to bottom without a question | Wastes time, easily loses focus | Start from entry points and testable hypotheses |
| Trusting function names or comments over behavior | Intent and implementation may diverge | Trace conditions, data, and tests |
| Looking only at the diff, ignoring call sites | Misses cross-component impact | Check contracts and dependency paths |
| Commenting only on formatting, missing logic bugs | Misjudges risk levels | Prioritize correctness, security, data, and tests |
| Giving vague or personal comments | Hard to act on, sparks arguments | Include location, evidence, impact, and suggestion |
| Merging immediately once CI is green | CI may miss crucial scenarios | Combine automated tests, review, and acceptance criteria |
| Resolving conflicts by blindly choosing one side | May drop features or break contracts | Understand both intents, verify integration |
| Bundling unrelated tasks in one PR | Hard to review, hard to trace regressions | Split changes into clearly scoped steps |

## 8. Practice exercise

Work through the following scenario on paper or in a test project:

**Context:** The `total_revenue` function from the first example is used for an end-of-day report. One team member adds a `refunded` status to order data. Another member is updating how total revenue is displayed in the UI.

1. Write the updated contract: should `refunded` orders be excluded entirely or have refunded amounts subtracted? How are partial refunds represented? Explicitly note anything undecided.
2. Build a minimal table covering `paid`, `pending`, `cancelled`, `refunded`, negative quantity, and values requiring rounding. Record expected outputs under the chosen contract.
3. Write two review comments: one **blocking** with a reproduction example, and one **question** about unclear business logic.
4. Identify where the UI could be affected if the return type changes to `Decimal`; propose an integration test.
5. Describe the communication and merge sequence so the two members do not build against two different data formats.

**Self-check criteria:** Someone else can read the contract, reproduce the bug, understand why a comment is mandatory, and identify components needing verification before merge. If a business rule remains unanswered, record the open question and decision-maker rather than guessing.

## 9. Reminders when working with others' code

When encountering unfamiliar code, start with a question and evidence, then trace data, conditions, and side effects. During review, focus on whether the change honors its contract without breaking dependents; phrase feedback with concrete examples and clear priority. When collaborating, keep interfaces consistent, make changes small and verifiable, and merge only once critical issues are resolved.

These three skills reinforce one another: **code reading** builds understanding, **review** turns understanding into verifiable feedback, and **change coordination** helps the team integrate solutions consistently into the system.
