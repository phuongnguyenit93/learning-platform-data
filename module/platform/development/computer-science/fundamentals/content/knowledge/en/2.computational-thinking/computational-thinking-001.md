# Decomposing a Problem into Parts with Clear Responsibilities

A program may solve a problem correctly at a small scale but become hard to understand, hard to test, and prone to bugs when requirements change. A common cause is mixing everything into a single block of processing: reading data, validating input, computing, storing results, and returning messages. **Problem decomposition** is a computational thinking skill that turns a large task into smaller parts with clear purposes, inputs, outputs, and responsibility boundaries.

This lesson belongs to the **Computational Thinking** chapter in the **COMPUTER_SCIENCE_FUNDAMENTALS** platform. This skill connects directly to information representation, logic, algorithms, data structures, and complexity; later on, the same way of thinking also helps design programs that interact with operating systems, networks, and databases.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why a problem should be split into parts with independent responsibilities, and distinguish *breaking down work* from *designing good boundaries*.
2. Identify goals, data, business rules, correctness conditions, and error scenarios before writing a program.
3. Sketch components through **responsibility – input – output – guarantees**, recognizing which component is taking on too much work.
4. Combine parts into a testable processing flow; evaluate time and memory costs and the impact of changes.
5. Recognize when to change the decomposition if the program must handle large data, concurrent access, or communication with external services.

## 2. What Is Decomposition, and What Makes a Responsibility Clear?

Consider the requirement: “From the learning logs, find the three most viewed lessons.” On the surface, we only need to count and sort. However, the logs may contain invalid lines, events resent when the network is unstable, multiple lessons with the same view count, and users may request a number of results other than three. If all of this is written in a single function, these rules easily get tangled together.

**Decomposition** is identifying subtasks and the relationships between them to achieve a shared goal. A part is considered to have a *clear responsibility* when it can answer:

- **What does it do?** One main purpose that can be described in a concrete sentence.
- **What does it take in and return?** The data types, the meaning of each field, and the result conventions are defined.
- **What does it guarantee?** Correctness conditions, edge cases, and how errors are reported are explicitly stated.
- **What does it depend on?** The data or components it needs to know in order to complete its own work.
- **When must it be modified?** A requirement change can be localized to the exact place responsible for it.

For example, “check whether an event has both an event ID and a lesson ID” is a concrete responsibility. “Handle all learning activities” is too vague to test or delegate. Conversely, splitting into functions that merely call one another without adding meaning brings no benefit either.

Two useful design properties:

| Criterion | Meaning | Positive Sign |
| --- | --- | --- |
| **High cohesion** | Operations within the same part serve a single purpose together. | The normalization component cares only about the representation and validity of an event. |
| **Low coupling** | A part needs to know as few internal details of other parts as possible. | The counter receives a list of valid events and does not need to know whether the data came from a file, API, or database. |

“One responsibility” does not necessarily mean “one line of code,” “one function,” or “one class.” Good boundaries are based on **rules and reasons to change**, not on line counts.

### How does decomposition relate to other computational thinking ideas?

| Idea | Core Question | Role in the Example |
| --- | --- | --- |
| **Decomposition** | What parts does the problem consist of? | Normalization, deduplication, counting, ranking. |
| **Pattern recognition** | Which parts repeat the same kind of processing? | Every event needs the same check on two ID fields. |
| **Abstraction** | Which information is kept, and which details are omitted? | The counter only needs the lesson ID, not the UI that sent the event. |
| **Algorithm design** | What steps must each part execute? | Use a hash table to record seen events and accumulate view counts. |

Decomposition also differs from **divide and conquer**. Divide and conquer is an algorithmic strategy: splitting data into subproblems of the same form, solving them, and combining them (for example, merge sort). Responsibility decomposition typically splits a problem into *different* tasks such as validation, computation, and presentation. The two approaches can be combined, but they are not synonymous.

## 3. Start from the Specification, Not from Function Names

We are building a statistics feature for a learning platform. Each time a lesson is opened, an event with two fields is generated:

| Field | Data Type | Meaning |
| --- | --- | --- |
| `event_id` | Non-empty string | Unique identifier for **a single view**; if the network resends the same view, this ID stays the same. |
| `lesson_id` | Non-empty string | Identifier of the lesson being viewed. |

Example input data:

```json
[
  {"event_id": "e-01", "lesson_id": "cs-01"},
  {"event_id": "e-02", "lesson_id": "net-01"},
  {"event_id": "e-01", "lesson_id": "cs-01"},
  {"event_id": "e-03", "lesson_id": "cs-01"}
]
```

The third event is a retry of `e-01`, so it must not be counted as a new view. The result when requesting the top two lessons is:

```text
[("cs-01", 2), ("net-01", 1)]
```

So that components can work consistently, we first define the **problem contract**:

1. The input is a collection of events; each event must contain `event_id` and `lesson_id` as non-empty strings after trimming leading and trailing whitespace.
2. Each `event_id` is counted only once **within the same processing run**. Resent duplicates with the same ID and the same lesson are ignored.
3. If two events have the same `event_id` but point to two different `lesson_id` values, the data is conflicting: raise an error, do not silently pick one record.
4. The number `k` of top lessons must be a non-negative integer; `k = 0` yields an empty result. If there are fewer than `k` lessons, return all present lessons.
5. Rank by view count descending; on ties, sort by lesson ID ascending so the output is deterministic.
6. Empty input returns an empty list. Invalid data must be reported as an error, not arbitrarily recorded as a valid result.
7. IDs are compared **case-sensitively**. Only leading and trailing whitespace is trimmed; do not arbitrarily merge distinct IDs.

These rules define the **invariants** of the system: a valid event is counted at most once; there are no phantom views from retries; every result follows the published ordering. Such a specification is the foundation for decomposition, testing, and detecting responsibility conflicts.

## 4. Decomposing by Data Flow and Responsibility

We draw the processing flow using steps that can be described independently:

```mermaid
flowchart TD
    A["Input events"] --> B["Validate and normalize"]
    B --> C["Deduplicate events"]
    C --> D["Count by lesson"]
    D --> E["Rank and select k lessons"]
    E --> F["Statistics result"]
```

The diagram describes **how data changes shape**, not merely the order in which code is written. When one step returns a clear data representation, the next step can operate without knowing the internal details of the previous step.

| Component | Main Responsibility | Input | Output / Guarantee |
| --- | --- | --- | --- |
| **Normalization** | Check the two required fields and strip extra whitespace. | One raw record. | A valid `(event_id, lesson_id)` pair or a clear error. |
| **Deduplication** | Decide whether an event has already appeared and detect conflicting IDs. | Normalized ID pairs. | Unique event pairs by `event_id`. |
| **Aggregation** | Accumulate view counts for each lesson. | Unique events. | Mapping `lesson_id → view_count`. |
| **Ranking** | Apply ordering rules and limit the results. | Count map and `k`. | List of at most `k` `(lesson_id, count)` pairs. |
| **Orchestration** | Connect the parts in the defined sequence. | Initial input and `k`. | Final result or error from the corresponding component. |

Note: the orchestrator *knows which steps to call*, but it does not re-implement deduplication or ranking rules itself. This is an important boundary. If the same rule is copied into multiple components, future changes can easily miss one of them.

### A “responsibility card” for each part

Before writing code, each part can be described with a template:

```text
Name: Event Deduplication
Purpose: Keep only one record per event_id within a processing run
Input: Sequence of valid (event_id, lesson_id) pairs
Output: List of unique events, preserving first-seen order
Rule: Same event_id + same lesson_id -> ignore subsequent records
Error: Same event_id + different lesson_id -> raise conflicting data error
Not responsible for: Network I/O, computing top k, writing to database
```

If it is hard to fill in the “Not responsible for” section, the boundary may still be too vague. Similarly, if two parts both claim responsibility for deciding whether an event is valid, one owner must be chosen for that rule.

## 5. Implementation in Python: One Purpose per Function

The following example uses Python 3.10 or later. The core functions **do not read files, send network requests, or write to databases**; they transform the data passed into them. As a result, each part can be tested without spinning up the entire system.

```python
from collections.abc import Iterable, Mapping

Event = tuple[str, str]  # (event_id, lesson_id)


def normalize_event(raw: Mapping[str, object]) -> Event:
    """Validate and normalize a raw event."""
    if not isinstance(raw, Mapping):
        raise ValueError("Event must be a key-value record")

    event_id = raw.get("event_id")
    lesson_id = raw.get("lesson_id")
    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError("event_id must be a non-empty string")
    if not isinstance(lesson_id, str) or not lesson_id.strip():
        raise ValueError("lesson_id must be a non-empty string")

    return event_id.strip(), lesson_id.strip()


def deduplicate(events: Iterable[Event]) -> list[Event]:
    """Keep the first event for each event_id; reject conflicting IDs."""
    seen: dict[str, str] = {}
    unique: list[Event] = []

    for event_id, lesson_id in events:
        if event_id in seen:
            if seen[event_id] != lesson_id:
                raise ValueError(
                    f"event_id {event_id!r} associated with multiple lesson_ids"
                )
            continue

        seen[event_id] = lesson_id
        unique.append((event_id, lesson_id))

    return unique


def count_by_lesson(events: Iterable[Event]) -> dict[str, int]:
    """Count events by lesson."""
    counts: dict[str, int] = {}
    for _event_id, lesson_id in events:
        counts[lesson_id] = counts.get(lesson_id, 0) + 1
    return counts


def top_k(counts: Mapping[str, int], k: int) -> list[tuple[str, int]]:
    """Sort by count descending, ID ascending, taking at most k lessons."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        raise ValueError("k must be a non-negative integer")

    ordered = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return ordered[:k]


def summarize_views(
    raw_events: Iterable[Mapping[str, object]], k: int
) -> list[tuple[str, int]]:
    """Orchestrate the steps to produce lesson statistics."""
    normalized = (normalize_event(raw) for raw in raw_events)
    unique = deduplicate(normalized)
    counts = count_by_lesson(unique)
    return top_k(counts, k)
```

Usage:

```python
events = [
    {"event_id": "e-01", "lesson_id": "cs-01"},
    {"event_id": "e-02", "lesson_id": "net-01"},
    {"event_id": "e-01", "lesson_id": "cs-01"},
    {"event_id": "e-03", "lesson_id": "cs-01"},
]

print(summarize_views(events, 2))
# [('cs-01', 2), ('net-01', 1)]
```

Observe the key points:

- `normalize_event` handles only a single event and does not know how long the full list is.
- `deduplicate` knows that an event ID uniquely identifies a single view; it does not need to know how ranking works.
- `count_by_lesson` only receives events already deduplicated according to the pipeline contract. It accumulates counts using a mapping.
- `top_k` does not need to know where events came from or how many times they were resent.
- `summarize_views` is where the *processing story* can be read. Each line describes a meaningful step.

Function names and return types form the **interfaces between parts**. If the output of one function breaks the promised interface, errors can propagate through downstream functions. Therefore, boundaries not only help divide work, they also pinpoint **where to verify**.

### Why not write one really long function?

Suppose the requirement changes from “lesson ID ascending on ties” to “lesson ID descending.” With the decomposition above, the change sits in `top_k` and its corresponding tests. If the business decides that `event_id` must match a new format pattern, mainly `normalize_event` needs updating. A single function carrying the entire flow forces the maintainer to re-read everything and risks affecting unrelated parts.

However, **do not decompose mechanically**: splitting a single addition statement into three functions just to increase the function count can make the flow harder to follow. Split only when there is a meaningful responsibility, a distinct rule, reusability, or testing value.

## 6. Testing at the Right Boundaries

Because each part has its own contract, we can test from small to large. The snippet below uses Python's `assert` for illustration; in a real project, these can be turned into automated tests with the project's test framework.

```python
# Normalization: strip leading/trailing whitespace.
assert normalize_event({
    "event_id": " e-01 ", "lesson_id": " cs-01 "
}) == ("e-01", "cs-01")

# Deduplication: resent duplicates do not become new views.
assert deduplicate([
    ("e-01", "cs-01"),
    ("e-01", "cs-01"),
    ("e-02", "net-01"),
]) == [("e-01", "cs-01"), ("e-02", "net-01")]

# Aggregation: tested independently without calling the source system.
assert count_by_lesson([
    ("e-01", "cs-01"),
    ("e-02", "cs-01"),
    ("e-03", "net-01"),
]) == {"cs-01": 2, "net-01": 1}

# Ranking: on ties, sort by ID ascending.
assert top_k({"z": 2, "a": 2, "m": 1}, 2) == [
    ("a", 2), ("z", 2)
]

# Overall flow and edge cases.
assert summarize_views(events, 2) == [
    ("cs-01", 2), ("net-01", 1)
]
assert summarize_views([], 3) == []
assert summarize_views(events, 0) == []
```

We must also test cases that **must be rejected**, such as empty IDs, negative `k`, and two records with the same `event_id` but different `lesson_id`:

```python
try:
    summarize_views([
        {"event_id": "e-01", "lesson_id": "cs-01"},
        {"event_id": "e-01", "lesson_id": "net-01"},
    ], 2)
except ValueError:
    pass  # Matches contract: conflicting data is rejected.
else:
    raise AssertionError("Must detect conflicting event_id")
```

A useful test suite also checks the **contracts between parts**: the deduplicator receives normalized pairs, the counter receives unique events, and the ranker receives a count map. If a change breaks a contract, we know where to start looking for the bug instead of only seeing “the final report is wrong.”

## 7. Choosing Data Representations and Evaluating Complexity

Decomposition does not stop at naming components; we must choose data structures that match **the questions each component must answer**.

| Question | Structure in the Example | Reason |
| --- | --- | --- |
| Has this event ID appeared before, and which lesson does it belong to? | `dict[event_id] = lesson_id` | Efficient lookup and conflict detection. |
| Which events are retained? | `list[(event_id, lesson_id)]` | Preserves first-seen order. |
| How many views does each lesson have? | `dict[lesson_id] = count` | Updates the count per lesson ID. |
| Which lessons are at the top? | List of pairs after `sorted` | Applies ordering by two criteria. |

Let:

- `n`: number of input events, including retries;
- `u`: number of events with a unique `event_id`;
- `p`: number of lessons appearing in the unique events; thus `p ≤ u ≤ n`.

Assuming hashing and ID comparisons take constant average time (IDs are not excessively long), we have:

| Step | Estimated Time | Extra Memory |
| --- | --- | --- |
| Normalize then deduplicate | `O(n)` average | `O(u)` for the seen-ID map and retained list |
| Count by lesson | `O(u)` average | `O(p)` for the count map |
| Sort `p` lessons and take `k` | `O(p log p)` | Up to `O(p)` for the ranked list |
| **Overall** | **`O(n + p log p)` average** | **`O(u + p)`** beyond input data |

Splitting into more parts **does not automatically make a program faster**. On the contrary, keeping the `unique` list can use extra memory in exchange for clarity and testability. For very large datasets, deduplication and counting can be combined in a streaming fashion to reduce intermediate memory, while preserving the contract that “each `event_id` is counted once.” If only a small `k` is needed when `p` is very large, a heap-based top-`k` selection algorithm can be considered instead of sorting everything.

Here, **correctness is established first**, while optimization is guided by measured data and practical constraints. A good decomposition helps show which step consumes time or memory without forcing changes across every component.

## 8. When Requirements Change, Are the Boundaries Still Useful?

A responsibility design can be tested by proposing changes:

| New Requirement | Primary Part to Change | Parts That Should Stay Unchanged |
| --- | --- | --- |
| Reject `event_id` containing disallowed characters. | Input normalization/validation. | Counting and ranking. |
| A retry must be rejected instead of ignored. | Deduplication rule. | Normalization and counting by lesson. |
| Include all lessons tied for the last rank. | Result selection rule in ranking. | Deduplication and counting. |
| Receive events from a message queue instead of a file. | External data ingestion outside the computation flow. | Computation functions, provided they receive the same data types. |
| The UI requires results in JSON format. | Presentation/serialization after statistics. | Statistical rules. |

If every small change forces edits in many unrelated places, that can be a sign that **the boundaries are misplaced**. Conversely, if each change only needs edits in one place and its impact can be tested, the decomposition is working well.

Not every requirement touches only one part. When a **business rule** genuinely changes—for example, switching from “unique views” to “unique users”—we may need to add `user_id`, change the deduplication key, and change the definition of counting itself. Decomposition is valuable because it makes clear which contracts must change together, not because it guarantees every change is completely isolated.

## 9. From an Algorithm to a Real-World Operating System

The Python example runs on in-memory data, which is great for understanding the algorithm. In a real application, data may travel across multiple machines and outlive a single run. At that point, we need an additional **boundary between computation and external side effects**.

```mermaid
flowchart LR
    A["Learning app"] -->|HTTP / events| B["Ingestion layer"]
    B --> C["Data validation"]
    C --> D[("Event database")]
    D --> E["Statistics processor"]
    E --> F["API / reports"]
```

### 9.1. Networks: resending does not mean a new view

When a network connection fails, the sender may not know whether the request was received and may retry sending it. Therefore, a stable `event_id` is needed across retries of **the same event**. This is the basis of *idempotency*: processing an event again does not change the recorded view count.

In the in-memory example, the `seen` map exists only for a single call to `summarize_views`. Calling the function again on another batch creates a new map. Thus, **deduplicating within one batch does not prevent double-counting across batches or processes**. If the system needs a guarantee across the entire history, the rule must be persisted in durable storage.

### 9.2. Databases and concurrency

Suppose two processes receive the same `event_id` at the same time. A two-step “check if absent, then insert” approach can fail as follows:

1. Process A checks: `e-01` is not seen yet.
2. Process B checks: `e-01` is not seen yet either.
3. Both A and B insert, causing the view count to increase twice.

This is a **race condition**. The responsibility of ensuring each `event_id` is recorded once must be enforced by an appropriate atomic mechanism, such as a **UNIQUE constraint on `event_id` within a single write/transaction** in the database. The counter is incremented only when recording the new event actually succeeds. The exact design depends on the database engine and consistency requirements; a separate “SELECT then INSERT” is not sufficient.

### 9.3. Operating systems and state scope

Processes typically have separate memory spaces; a `seen` table in one process does not automatically appear in another. Even within a single multi-threaded process, concurrent modifications to a shared data structure must be properly synchronized. Therefore, responsibility boundaries also help determine **who owns the state, how long it lives, and which operations must be atomic**.

### 9.4. Logical decomposition does not require splitting into services

Splitting into functions or modules **does not mean** each part must run on a separate machine, process, or microservice. Splitting into services over a network introduces latency, communication failures, observability overhead, and data consistency challenges. For a small statistics feature, a single application containing well-defined modules is usually enough. Only change deployment boundaries when there are real requirements around scale, governance, security, or operations.

## 10. How to Spot Poor Boundaries

Some common mistakes when decomposing:

| Sign | Harm | Adjustment |
| --- | --- | --- |
| A single function calls an API, validates data, computes metrics, saves to DB, and formats a report. | Hard to test; external failures mix with algorithmic bugs. | Separate I/O, rules, and presentation along data contracts. |
| Two modules both decide what makes an `event_id` valid. | Rules can drift apart after edits. | Assign one component to own the validation rule. |
| A component receives a huge object but uses only two fields. | Depends on many unnecessary details. | Pass the minimal meaningful structure, e.g., an ID pair. |
| A step silently swallows errors and returns an empty result. | Cannot distinguish “no views” from “invalid data.” | Define explicit error conventions at the interface. |
| Too many tiny functions without domain-meaningful names. | Flow becomes scattered and hard to read. | Group operations that serve the same responsibility. |
| Changing one rule requires editing code in many unrelated places. | Tight coupling, prone to regression bugs. | Review rule ownership and component interfaces. |

A useful self-check question is: **“If rule X changes tomorrow, who is responsible for updating it?”** If there is no clear answer, or multiple places each interpret X on their own, revisit the boundaries.

## 11. A 7-Step Process Applicable to Other Problems

You do not immediately need object classes, complex diagrams, or multi-layer architectures. For a new problem, follow this sequence:

1. **Rewrite the goal as a measurable outcome.** Example: “Take events and return at most `k` lessons ordered by unique views.”
2. **List data, edge cases, and correctness rules.** Who generates IDs? How is missing data handled? How are ties broken?
3. **Split along meaningful verbs.** Validate, deduplicate, aggregate, rank, present; avoid generic names like “process 1” or “process 2.”
4. **Assign one owner per rule.** Only one part defines “duplicate event” logic and one part defines ordering rules.
5. **Define contracts between parts.** Specify inputs, outputs, errors, and assumptions already guaranteed by prior steps.
6. **Assemble the flow and test from unit to end-to-end.** Prioritize small examples, empty inputs, duplicates, conflicts, and tests when requirements change.
7. **Evaluate cost and deployment boundaries.** Check time/memory, data scale, and where state lives; add complexity only when requirements demand it.

You can picture the whole approach as a mental formula:

> **Large problem → clear specification → owned subtasks → data contracts → per-part algorithms → test and compose.**

Importantly, **iterate on the process** when ambiguities surface. The first decomposition is a design hypothesis that can be refined, not an immutable structure.

## 12. Practice Exercises

### Exercise 1 — Decompose an order-total calculation

A store needs to compute the total amount from a list of items. Each line item has a product ID, unit price, and quantity. Discounts follow a separate policy; shipping fees depend on total weight; the result must be displayed in a currency format.

Draw a data flow diagram and define inputs/outputs for at least four responsibilities: **validate order, compute merchandise subtotal, apply discount, calculate shipping, format result**. Then answer:

- Why should the merchandise subtotal component not know the shipping address?
- If the discount policy changes, which components actually need to be modified?
- Which rules must be clarified before calculating: round per line item or only on the total; apply discount before or after shipping fees?

Hint: define interfaces between steps with clear data structures; for currency, establish rounding rules and exact numeric representation rather than defaulting to binary floating-point numbers.

### Exercise 2 — Extend the statistics counter

Suppose users need to filter views by a time range. Each event gains an `occurred_at` field. Decide which responsibility handles:

1. Validating and normalizing timestamps, including time zones.
2. Filtering events within the requested range.
3. Ensuring two retries with the same `event_id` do not become two views.
4. Ranking after filtering.

Consider the tricky question: if two records share the same `event_id` with different timestamps, are they an updated event or conflicting data? Choose and document the rule before implementing. **The order of filtering and deduplication can change the result** if the specification is unclear; try constructing a small dataset that demonstrates this.

### Exercise 3 — Evaluate a decomposition

A team proposes three modules: `Processor` receives and processes all data; `Utils` holds the remaining functions; `Database` reads/writes all tables. The team remarks that because the system is split into three parts, it is easy to maintain.

Use the two criteria *high cohesion* and *low coupling* to evaluate the proposal. Rename and redefine the responsibilities for the view-statistics problem. Describe **one requirement change** to test whether your design isolates the location of edits.

## 13. Key Takeaways

- Good decomposition starts from **specifications and correctness rules**, not from trying to create as many functions as possible.
- Each part needs a **primary purpose, clear interface, guarantees, and rule ownership**.
- Data structures must serve the responsibility: looking up seen events, accumulating views, then sorting results.
- Testing at boundaries catches local defects; complexity analysis reveals the cost of each step.
- When moving from an in-memory algorithm to a system with networks, processes, and databases, you must redefine state scope, atomicity, and retry handling.

A successful decomposition lets readers **understand each part individually, see clearly how the parts collaborate, and predict where edits belong when requirements change**. That is the foundation for programs that are correct, extensible, and explainable.
