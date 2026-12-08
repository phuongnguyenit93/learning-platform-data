# Designing Processes That Are Describable, Executable, and Verifiable

When solving a problem, saying “do the steps one by one until finished” is rarely enough. Others may interpret those steps differently; even worse, a computer cannot infer exception cases that the designer left unstated. In **computational thinking**, process design means turning a goal into a sequence of operations with defined inputs, rules, states, and outputs so that either humans or machines can execute and verify it.

This lesson focuses on three tightly linked requirements: **describable** (steps have unambiguous meaning), **executable** (every operation has conditions and a stopping point), and **verifiable** (independent criteria exist to judge results). This foundation connects problem decomposition, abstraction, logic, algorithms, data structures, complexity, and how software runs in practice.

## Learning Objectives

After this lesson, you can:

1. Turn a natural-language requirement into a specification containing inputs, outputs, rules, preconditions, and postconditions.
2. Decompose work into operations concrete enough to express via pseudocode or diagrams.
3. Use branches, loops, states, and invariants to design an executable process.
4. Explain why a process terminates, preserves key conditions, and produces correct results.
5. Design a test suite covering normal, boundary, and invalid-data cases; recognize limitations when deploying in real systems.

## 1. Three Criteria of a Good Process

| Criterion | Question to Answer | Sign of Meeting the Criterion |
| --- | --- | --- |
| Describable | Do others understand data, operations, and rules the same way we do? | Clear step names, inputs, outputs, order, conditions, and exceptions |
| Executable | Given valid input, can we move from the first step to the last? | Every operation has a definite meaning; branches are decidable; loops terminate |
| Verifiable | How do we tell a right result from a wrong one? | Success criteria, reference examples, invariants, and tests |

The three criteria reinforce each other. A neat diagram saying “process data appropriately” is hard to execute. A program that runs without stated business rules is hard to prove right. A test suite that only compares against the program's own output does not provide independent evidence.

A **process** can include human, hardware, and software actions (for example, verifying documents then sending a notification). An **algorithm** is the part of processing steps defined tightly enough to compute and terminate according to rules. A business process may invoke multiple algorithms and interact with multiple external systems.

~~~mermaid
flowchart TD
    A["Real-world need"] --> B["Specification: inputs, outputs, rules"]
    B --> C["Decompose into operations and decisions"]
    C --> D["Pseudocode, diagrams, state models"]
    D --> E["Execute or write program"]
    E --> F["Test and verify against criteria"]
    F --> G{"Meets requirements?"}
    G -- "No" --> B
    G -- "Yes" --> H["Operate and monitor"]
~~~

In practice, these steps iterate. Discovering an unspecified case is a legitimate reason to update the **specification**, rather than arbitrarily “patching” the program by guesswork.

## 2. Running Example: Reviewing Registrations for a Limited-Capacity Workshop

A center hosts a workshop with limited seats. Initial requirement: “Accept valid registrants in order; put the rest on a waiting list.”

This statement still has several ambiguities:

- Does “valid” mean verified info or paid?
- Are two registrations with the same participant ID counted twice?
- If the first entry is invalid/unverified yet a later one is valid, how is it handled?
- Once seats are full, does the waiting list preserve registration order?
- What if capacity is 0 or a participant ID is empty?

To reach a verifiable solution, we must **lock down conventions for the version being designed**.

### 2.1. Business specification of the example

1. Input consists of an **ordered list** of registration entries and a non-negative integer capacity C. List order already represents processing priority; if the system ingests data from multiple sources, that order must be established beforehand.
2. Each entry has a participant ID and a verified boolean flag. IDs have leading/trailing whitespace stripped; comparisons are case-sensitive.
3. An empty ID after normalization is rejected. An unverified entry is rejected and **does not reserve a seat**, nor does it lock the ID against a later verified entry.
4. Among entries with **valid IDs and verified status**, only **the first occurrence of each normalized ID** is considered. Subsequent verified entries with a duplicate ID are marked duplicate.
5. Unique valid entries are considered in order: up to C people enter the **accepted** list; remaining valid entries enter the **waiting** list, also in order.
6. For each input entry, the system returns exactly one decision label: ĐƯỢC_NHẬN, CHỜ, CHƯA_XÁC_MINH, TRÙNG_MÃ, or MÃ_KHÔNG_HỢP_LỆ.
7. This version only **classifies a fixed input list**. It does not yet send emails, collect payments, persist reservations, or handle new registrations arriving mid-run.

This is a **model**: it keeps essential problem details (order, validity rules, capacity) and discards irrelevant information (shirt color, occupation...). ID normalization rules and how unverified entries are handled must be published, because other choices yield different results.

### 2.2. Sample input and output

Suppose C = 2, and the input list is already sorted by registration order:

| Position | Provided ID | Verified? | Expected Outcome | Explanation |
| ---: | --- | :---: | --- | --- |
| 1 | A01 | Yes | ĐƯỢC_NHẬN | First valid entry |
| 2 | A02 | No | CHƯA_XÁC_MINH | Does not hold a seat or lock ID |
| 3 | A01 | Yes | TRÙNG_MÃ | A01 was already processed at position 1 |
| 4 | A03 | Yes | ĐƯỢC_NHẬN | Second seat |
| 5 | A04 | Yes | CHỜ | Both seats are taken |
| 6 | A02 | Yes | CHỜ | First valid entry for A02 |
| 7 | whitespace only | Yes | MÃ_KHÔNG_HỢP_LỆ | Empty ID after normalization |

Summary results: **accepted = [A01, A03]**, **waiting = [A04, A02]**. All seven entries receive a label; nobody is accepted more than once. These values form a “golden answer” worked out by manual reasoning before writing code.

## 3. Dividing the Problem into Parts with Clear Responsibilities

Computational thinking begins with **decomposition**: replacing one big task with smaller tasks that can be named, described, and tested individually.

| Component | Responsibility | Input → Output |
| --- | --- | --- |
| Config check | Ensure C is a non-negative integer | C → valid or error |
| ID normalization | Trim leading/trailing whitespace | Raw ID → normalized ID |
| Entry validation | Filter empty IDs, unverified entries, seen IDs | Entry + seen ID set → decision |
| Seat allocation | Accept at most C people; place others on waitlist | Valid ID + accepted count → accepted or waiting list |
| Result recording | Produce one label per entry | Decision → ordered label list |
| Aggregation | Return lists and labels | Final state → output |

Decomposition reveals two kinds of operations:

- **Pure computations:** trimming strings, comparing against capacity, checking whether an ID has appeared.
- **State-changing operations:** adding an ID to the seen set, appending a person to accepted or waiting lists, recording a decision label.

During design, clearly define **the state of the process**. In this example, state after each entry comprises the set of seen valid IDs, the accepted list, the waiting list, and the list of decision labels created so far. Without transparent state management, bugs like double-accepting a person or exceeding capacity easily creep in.

## 4. Describing the Process in Executable Steps

### 4.1. Pseudocode

Pseudocode uses structured phrasing to express an algorithm independently of any programming language:

~~~text
INPUT: ordered list of registration entries; capacity C
REQUIRE: C is a non-negative integer

SEEN     ← empty set
ACCEPTED ← empty list
WAITING  ← empty list
LABELS   ← empty list

FOR EACH entry IN registration list:
    ID ← strip leading/trailing whitespace from participant ID

    IF ID is empty:
        APPEND MÃ_KHÔNG_HỢP_LỆ to LABELS
        CONTINUE to next entry

    IF entry is not verified:
        APPEND CHƯA_XÁC_MINH to LABELS
        CONTINUE to next entry

    IF ID is in SEEN:
        APPEND TRÙNG_MÃ to LABELS
        CONTINUE to next entry

    ADD ID to SEEN

    IF length of ACCEPTED < C:
        APPEND ID to ACCEPTED
        APPEND ĐƯỢC_NHẬN to LABELS
    ELSE:
        APPEND ID to WAITING
        APPEND CHỜ to LABELS

RETURN ACCEPTED, WAITING, LABELS
~~~

In the pseudocode, “CONTINUE to next entry” skips the rest of the current entry's processing; it does not end the entire process. Because the loop iterates over a finite list, it stops after the last entry.

### 4.2. Per-entry decision diagram

~~~mermaid
flowchart TD
    A["Read next entry"] --> B["Normalize ID"]
    B --> C{"ID empty?"}
    C -- "Yes" --> X["Record MÃ_KHÔNG_HỢP_LỆ"]
    C -- "No" --> D{"Verified?"}
    D -- "No" --> Y["Record CHƯA_XÁC_MINH"]
    D -- "Yes" --> E{"ID already seen?"}
    E -- "Yes" --> Z["Record TRÙNG_MÃ"]
    E -- "No" --> F["Add ID to seen set"]
    F --> G{"C people accepted?"}
    G -- "No" --> H["Add to accepted list"]
    G -- "Yes" --> I["Add to waiting list"]
    H --> J["Record label ĐƯỢC_NHẬN"]
    I --> K["Record label CHỜ"]
    X --> L["Finish entry processing"]
    Y --> L
    Z --> L
    J --> L
    K --> L
~~~

This diagram describes only **one entry**. The full process repeats it for each registration entry. Avoid mistaking a flowchart for an automatic guarantee that an algorithm is right: constraints and edge cases still require examination.

### 4.3. Choosing the right level of detail

“Check duplicate ID” can be clear enough when the reader already knows the checking mechanism. When programming, specify **comparing normalized IDs** and looking up in **the set of already-processed valid IDs**, not scanning the entire raw list.

The pragmatic rule is: each step should have **defined inputs**, **observable actions**, and **clear decision conditions**. At the algorithm design level, you do not need to describe individual CPU instructions or mechanical operations.

## 5. Hand-Tracing (Dry Run) to Catch Errors Early

A **dry run** (manual simulation) helps track state changes before writing code.

| After Entry | Valid IDs Seen | Accepted | Waiting | Label Created |
| ---: | --- | --- | --- | --- |
| 0 | ∅ | [] | [] | None yet |
| 1 | {A01} | [A01] | [] | ĐƯỢC_NHẬN |
| 2 | {A01} | [A01] | [] | CHƯA_XÁC_MINH |
| 3 | {A01} | [A01] | [] | TRÙNG_MÃ |
| 4 | {A01, A03} | [A01, A03] | [] | ĐƯỢC_NHẬN |
| 5 | {A01, A03, A04} | [A01, A03] | [A04] | CHỜ |
| 6 | {A01, A03, A04, A02} | [A01, A03] | [A04, A02] | CHỜ |
| 7 | {A01, A03, A04, A02} | [A01, A03] | [A04, A02] | MÃ_KHÔNG_HỢP_LỆ |

One point to observe: at entry 2, A02 is unverified so it is not added to the seen set. Thus at entry 6, A02 is processed as its first valid entry. Missing this rule when coding would produce output violating the specification.

## 6. Establishing Preconditions, Postconditions, and Invariants

Verifying an algorithm is not just running a few examples. We can also state properties that must **always hold**.

### 6.1. Preconditions and postconditions

**Preconditions** describe what the solution may assume:

- C is a non-negative integer; in the Python example below, boolean values are not treated as valid counts.
- The registration list is finite and clearly ordered.
- Each record has a string ID and a boolean verified flag.

**Postconditions** describe what the output must satisfy if preconditions hold:

- The number of accepted people does not exceed C.
- Every ID in the accepted and waiting lists corresponds to a valid entry.
- Each unique valid ID appears at most once across **the union of both lists**.
- The accepted list is the prefix of up to C people from the ordered sequence of unique valid IDs; the waiting list is the remainder.
- The number of decision labels equals the number of input entries, and each label matches the entry evaluation rules.

### 6.2. Loop invariants

An **invariant** is a statement true at the start of a loop and still true after each iteration. In this example, after processing the first i entries:

1. The number of labels created equals i.
2. Accepted and waiting lists contain no duplicate IDs, including within either list.
3. The number of accepted elements does not exceed C.
4. Concatenating accepted and waiting in order yields the exact sequence of unique valid IDs from the first i entries.
5. The seen set contains the exact IDs in that unique valid sequence.

We can reason by **induction on the entry index**:

- **Initialization:** at i = 0, all lists and sets are empty; label count is 0; all properties hold.
- **Maintenance:** if the next entry is invalid or duplicate, only one label is appended; selection sets/lists stay unchanged. If it is a new valid entry, exactly one ID is added to the seen set and to **one of** accepted or waiting. The capacity check decides where it goes, keeping count at most C and preserving order.
- **Termination:** after iterating through all n entries, the invariant at i = n shows that the postconditions on capacity, uniqueness, order, and label count are all satisfied.

### 6.3. Why does the process terminate?

The loop advances the processed entry count by 1 at each step. The quantity “remaining unprocessed entries” starts at n, is non-negative, strictly decreases, and reaches 0. No branch inserts new entries into the input list. Hence the process terminates after n iterations.

A good algorithm needs both **partial correctness** (if it finishes, the output meets the specification) and **termination** (on valid input, it actually finishes). Together they establish problem-solving capability under the chosen model.

## 7. Implementing the Process in Python

The following example uses **list** to preserve order and **set** to detect duplicate IDs. The function does not send notifications or write to a database: outputs are values that can be inspected independently.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Registration:
    person_id: str
    verified: bool


@dataclass(frozen=True)
class Allocation:
    accepted: list[str]
    waiting: list[str]
    decisions: list[str]


def allocate_workshop(
    registrations: list[Registration],
    capacity: int,
) -> Allocation:
    if type(capacity) is not int or capacity < 0:
        raise ValueError("Capacity must be a non-negative integer")

    seen: set[str] = set()
    accepted: list[str] = []
    waiting: list[str] = []
    decisions: list[str] = []

    for registration in registrations:
        person_id = registration.person_id.strip()

        if not person_id:
            decisions.append("MA_KHONG_HOP_LE")
            continue
        if not registration.verified:
            decisions.append("CHUA_XAC_MINH")
            continue
        if person_id in seen:
            decisions.append("TRUNG_MA")
            continue

        seen.add(person_id)
        if len(accepted) < capacity:
            accepted.append(person_id)
            decisions.append("DUOC_NHAN")
        else:
            waiting.append(person_id)
            decisions.append("CHO")

    return Allocation(accepted, waiting, decisions)


registrations = [
    Registration("A01", True),
    Registration("A02", False),
    Registration("A01", True),
    Registration("A03", True),
    Registration("A04", True),
    Registration("A02", True),
    Registration("   ", True),
]

allocation = allocate_workshop(registrations, capacity=2)
print(allocation.accepted)  # ['A01', 'A03']
print(allocation.waiting)   # ['A04', 'A02']
print(allocation.decisions)
# ['DUOC_NHAN', 'CHUA_XAC_MINH', 'TRUNG_MA',
#  'DUOC_NHAN', 'CHO', 'CHO', 'MA_KHONG_HOP_LE']
~~~

Label names in source code use unaccented uppercase ASCII for convenience across systems; they correspond one-to-one with the Vietnamese labels in the specification. Renaming representations must never alter the **meaning** of rules.

The program assumes records already have valid types and order. In a real service, data from forms or APIs must be validated before constructing records; do not rely on Python allowing string methods to substitute for validating external data.

### Complexity and data structure choice

Let n be the number of registration entries. Each entry is inspected once; checking/inserting an ID in a set typically takes expected O(1) time with a suitable hash function. Thus processing time is **expected O(n)**, plus the cost of reading and trimming ID strings. Extra memory is at most **O(n)** to hold the seen set, decision labels, and accepted/waiting lists.

If a list were used to scan linearly for duplicate IDs, each entry could compare against O(n) prior IDs, pushing total time toward **O(n²)**. This is a small example of how **data structure** selection directly impacts performance. The O(n) bound counts entries assuming bounded ID lengths; if ID length is unbounded, character-processing costs must also be included.

## 8. Verification: From Individual Examples to General Properties

A test suite should be written against the **specification**, not against whatever the algorithm “happened” to implement.

| Case | Setup | What to Verify |
| --- | --- | --- |
| Reference example | Seven entries, C = 2 | Accept [A01, A03], wait [A04, A02], seven correct labels |
| Empty list | Zero entries, C = 2 | All three output lists are empty |
| Zero capacity | Two new valid IDs, C = 0 | Nobody accepted; both go to waiting in order |
| Exact capacity | Two new valid IDs, C = 2 | Both accepted; nobody waiting |
| Multiple duplicates | One valid ID repeated multiple times | Only the first valid entry is allocated |
| Unverified first | Unverified A01 then verified A01 | Later entry is still evaluated normally |
| ID with whitespace | “ A01 ” then “A01” both valid | Second is marked duplicate after normalization |
| Empty ID | Whitespace-only string | Rejected, takes no seat |
| Negative or non-integer C | C = -1, C = 1.5 | Raises input error |
| Case sensitivity | “a01” then “A01” valid | Treated as two distinct IDs per published convention |

Checks can be expressed directly in Python:

~~~python
assert allocation.accepted == ["A01", "A03"]
assert allocation.waiting == ["A04", "A02"]
assert allocation.decisions == [
    "DUOC_NHAN",
    "CHUA_XAC_MINH",
    "TRUNG_MA",
    "DUOC_NHAN",
    "CHO",
    "CHO",
    "MA_KHONG_HOP_LE",
]

empty = allocate_workshop([], capacity=2)
assert empty.accepted == []
assert empty.waiting == []
assert empty.decisions == []

no_seat = allocate_workshop(
    [Registration("B01", True), Registration("B02", True)],
    capacity=0,
)
assert no_seat.accepted == []
assert no_seat.waiting == ["B01", "B02"]
assert no_seat.decisions == ["CHO", "CHO"]

normalized = allocate_workshop(
    [Registration(" A01 ", True), Registration("A01", True)],
    capacity=1,
)
assert normalized.decisions == ["DUOC_NHAN", "TRUNG_MA"]
~~~

These test snippets are **learning examples for the reader to run**; appearing in documentation does not imply they have already been executed as part of a project test suite.

Beyond specific outputs, we can verify **properties** over many automatically generated inputs:

- The length of the decisions list always equals the number of input records.
- The number of accepted people is always less than or equal to capacity.
- No duplicate IDs appear across the combined accepted and waiting lists.
- Increasing C while keeping the input fixed does not change the order of unique valid IDs; only the split point between accepted and waiting shifts.
- Re-running the function with the same inputs and C produces identical results, because the function does not depend on clocks, randomness, or external state.

This combines **example-based testing** and **property-based testing**. Still, every test must derive from the right rules: if the business convention is wrong, software can pass all tests and still fail the actual need.

## 9. From an In-Memory Algorithm to a Real Operational Process

In the example, data sits in a list and allocation has no side effects. When turning this into a registration platform feature, the process involves operating systems, networks, databases, and actions that can fail.

~~~mermaid
sequenceDiagram
    participant U as Registrant
    participant W as Web UI
    participant S as Registration service
    participant D as Database
    U->>W: Submit ID and registration info
    W->>S: Send request over network
    S->>S: Validate data
    S->>D: Record registration entry
    D-->>S: Write result
    S-->>W: Acknowledge receipt
    Note over S,D: When finalizing roster, read a consistent dataset
    S->>D: Read registrations in defined order
    D-->>S: Input records
    S->>S: Run allocation algorithm
    S->>D: Save results with concurrency control
    D-->>S: Save confirmation
~~~

In a real system, additional definitions are required:

**Consistency and ordering.** Two nearly simultaneous requests may lack an obvious order. The system must define evaluation order using a deterministic sortable key, such as server-assigned receipt time paired with a unique sequence ID. Do not blindly trust timestamps supplied by user browsers.

**Atomicity and concurrency.** If remaining seats or the accepted list change during allocation, two processes could both grant the final spot. Use transactions, conditional updates on write, locks, or equivalent mechanisms to protect the **do not exceed capacity** invariant.

**Retries and idempotency.** On network drops, users may resend the same request. Services need ways to recognize duplicate requests, such as idempotency keys or suitable unique constraints, so retries do not create unwanted side effects. A pure function producing repeatable outputs **does not automatically** make sending notifications or processing payments safe when called multiple times.

**Observability and error handling.** The process must specify what happens when verification fails, the database stops responding, a write succeeds yet the response is lost, or notification sending fails. Logs and status codes help distinguish “unprocessed,” “processing,” “saved,” and “needs retry.”

**Role of the platform.** The operating system allocates resources to processes; the network carries requests and responses; the database stores durable state and manages transactions; the program executes rules. A correct algorithm is necessary, yet a **reliable operational process** also needs mechanisms coordinating those components.

## 10. Common Design Mistakes

| Mistake | Why Is It Dangerous? | How to Fix |
| --- | --- | --- |
| Using vague verbs like “handle appropriately” | Implementers do not know which branch to pick | Specify conditions, outputs, and exception cases |
| Leaving valid inputs undefined | Empty or mistyped data crashes the process unexpectedly | State preconditions and error reporting |
| Not specifying duplicate-ID handling | One person gets two seats, another loses a chance | Specify normalization and ID ordering rules |
| Failing to manage state | Easy to exceed capacity or misorder waitlist | Define state variables and invariants |
| Loops without termination conditions | Process may run forever | Identify a decreasing quantity or stopping condition |
| Testing only happy paths | Misses bugs at C = 0, empty data, duplicate IDs | Test boundary values and properties |
| Treating source code as the sole specification | No independent standard to tell where code is wrong | Write rules and expected outputs first |
| Assuming one write success means everything succeeded | Network drops or mid-way failures can occur | Define states, transactions, and safe retries |

## 11. Practice Exercises

### Exercise 1 — Write a specification

A store wants to process a list of orders in receipt order, shipping only if sufficient stock remains. Write inputs, outputs, invalid cases, preconditions, and postconditions. Identify at least three questions that must be clarified before a clear algorithm can be designed.

### Exercise 2 — Spot the bug in pseudocode

A student puts “add ID to seen set” **before** checking the verified flag. Given “A02 unverified” followed by “A02 verified,” what will the algorithm output? Does that match the rules in Section 2?

*Hint:* The second entry may get labeled TRÙNG_MÃ and skipped, because the unverified entry locked the ID too early.

### Exercise 3 — Prove the invariant yourself

Consider the invariant “the number of accepted people does not exceed C.” Explain why the statement holds at initialization and continues holding in all four cases: empty ID, unverified, duplicate ID, and new valid ID.

### Exercise 4 — Test the boundaries

Design at least five input datasets to test C = 0; empty list; two IDs differing only by case; an ID with surrounding whitespace; and all entries unverified. Predict the exact three output lists.

### Exercise 5 — Upgrade the process

Organizers decide to prioritize people needing special accommodations **ahead of** registration order. Point out which parts of the model, pseudocode, correctness argument, and test suite must change. Explain why you cannot just rename a label in the program.

### Exercise 6 — Place in a real environment

Two servers concurrently process registrations when only one seat remains. Describe how both might see “seat available” and explain which mechanism must protect the rule that accepted count never exceeds C.

## 12. Checklist Before Handing Off a Process

Check a new process against these questions:

1. **Goal:** Are the real-world problem and definition of success clearly stated?
2. **Data:** Are inputs, outputs, types, ordering, and units clear?
3. **Rules:** Are all branches, boundary cases, and assumptions documented?
4. **Operations:** Can each step be executed, observed, and explained independently?
5. **State:** Which data mutates; which rules must hold throughout the entire process?
6. **Termination:** Does every loop have a guaranteed reason to finish on valid input?
7. **Evidence:** Are there hand-traced examples, boundary tests, and properties to preserve?
8. **Environment:** If networks, databases, or external actions are involved, are failures, retries, and concurrency addressed?

## Key Takeaways

- **Describable** means inputs, conditions, steps, and outcomes do not rely on guesswork by the reader.
- **Executable** means every branch has a concrete action, state is managed, and loops terminate on valid input.
- **Verifiable** means evaluation criteria, invariants, and test cases are built from the specification.
- Decomposition, abstraction, logic, and data structure selection turn a business requirement into a clear algorithm; complexity analysis predicts scalability.
- In real software, correctness also depends on data consistency, concurrency, transactions, and failures across operating systems, networks, or databases.

**Self-check question:** If two people read the same specification yet handle a duplicate registration entry in two different ways, which rule needs clarifying, which step in the process needs updating, and what test should be added to prevent the discrepancy from recurring?
