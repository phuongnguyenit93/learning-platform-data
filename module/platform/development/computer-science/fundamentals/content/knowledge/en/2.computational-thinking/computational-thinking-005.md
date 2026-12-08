# Modeling States and State Transitions

> **Chapter:** Computational Thinking  
> **Topic:** Turning a process or system that changes over time into a model with states, events, transition rules, and verifiable conditions.

A library application receives book-borrowing requests. Right after submitting a request, the reader sees **Pending**; once approved, the request becomes **Borrowed**; when the book is returned, it becomes **Returned**. If the request is canceled before approval, the application displays **Canceled**.

These labels are not just UI decoration. They represent the **state** of an object at each point in time and govern which operations are allowed next. For example, you cannot return a book that has not been borrowed; a canceled request cannot be arbitrarily approved either. Explicitly describing states and how they change helps developers turn business rules into algorithms, tests, and reliable system designs.

That is the goal of **state modeling** and **state transitions**, an important tool in computational thinking, logic, algorithms, software engineering, and systems that interact over time.

## 1. Learning Outcomes

After this lesson, you can:

1. Identify the state of an object or system at a level of abstraction suited to the problem.
2. Distinguish **state**, **event**, **guard condition**, **action**, and **state transition**.
3. Represent transitions using diagrams, tables, and transition functions; reason about valid states, unreachable states, and invariants.
4. Design how to handle invalid, duplicate, delayed, or concurrent events.
5. Translate the model into code and tests, and connect it to operating systems, networks, and databases.

## 2. What Is State?

**State** is the set of information needed about an object or system at a given point in time to determine allowed behaviors and how the system responds to the next event, within the scope of the model under consideration.

Consider a borrow request with four states:

| State | Meaning | Allowed Operations in the Simple Model |
| --- | --- | --- |
| `CHO_DUYET` | The reader submitted a request; no decision yet. | Approve, reject, or cancel the request. |
| `DANG_MUON` | The request was approved; the reader is borrowing the book. | Record book return. |
| `DA_TRA` | The book has been returned; the borrowing process is complete. | View history only. |
| `DA_HUY` | The request was not fulfilled due to cancellation or rejection. | View reason and history only. |

In this example, `DA_TRA` and `DA_HUY` are **terminal states**: the model defines no transitions from them to any other state. This is a design choice for the problem at hand; it does not mean every system must forbid reopening requests.

### 2.1. How does state differ from data and events?

- **Data** are stored values, such as `ma_sach = "000127"` or `so_ban_con = 2`.
- **State** is the perspective on those values that affects behavior, such as a request currently in `CHO_DUYET` with two copies available in stock.
- **Event** is something that has happened or is requested to be processed, such as `PHE_DUYET` or `TRA_SACH`.
- **State transition** is the result of applying an event, under appropriate conditions, to turn a prior state into a subsequent state.

The `TRA_SACH` event is not the same as the `DA_TRA` state. A return request might be sent while the record is still `CHO_DUYET`; in that case the event is invalid and the state should not change.

### 2.2. What counts as “enough” state?

If we only want to decide whether to show the **Return book** button, the label `DANG_MUON` may suffice. However, to decide **whether a borrow request can be approved**, knowing `CHO_DUYET` alone is not enough: the system must also know how many copies remain available, whether the user is eligible to borrow, and possibly the limit on currently borrowed books.

Therefore, the full state of the model may be a tuple of values:

```text
global_state = (
    request_state,
    available_copies,
    borrower_eligibility,
    ...
)
```

A model **does not need to contain every detail** of the real world. It only needs to keep information relevant to the question being solved. For instance, a book's cover color usually does not affect approval; overdue history may affect it. This is **abstraction**: keeping essential characteristics and discarding details that do not determine behavior.

A model that stores only a state label while forgetting an important variable can produce two unexplainable results for the same input. That is a sign to add state data or declare an **external input**.

## 3. State Transitions: Events, Guards, and Actions

A transition is often described with the template:

```text
BEFORE_STATE
    -- event [guard] / action -->
AFTER_STATE
```

Where:

- **Before state:** starting point of the transition.
- **Trigger event:** the event the system just received or detected.
- **Guard:** a boolean expression that must be true for the transition to occur.
- **Action:** work to perform during the transition, such as updating copy counts or writing history.
- **After state:** the new state when the transition is accepted.

For example, consider the rule:

```text
CHO_DUYET
  -- PHE_DUYET [so_ban_con > 0 AND nguoi_muon_hop_le]
     / so_ban_con := so_ban_con - 1 -->
DANG_MUON
```

If stock has no copies left or the user is ineligible, the guard is `false`, so this transition **does not occur**. The system may return a failure reason, ask to retry, or process another event, depending on the specification. It should never silently change state when conditions are unmet.

### 3.1. State diagrams

Diagrams help readers visualize valid paths:

```mermaid
stateDiagram-v2
    [*] --> CHO_DUYET: Create request
    CHO_DUYET --> DANG_MUON: PHE_DUYET [copies available and eligible]
    CHO_DUYET --> DA_HUY: HUY_YEU_CAU
    CHO_DUYET --> DA_HUY: TU_CHOI
    DANG_MUON --> DA_TRA: TRA_SACH
    DA_TRA --> [*]
    DA_HUY --> [*]
```

The initial `[*]` arrow indicates the **starting point** of creating a request. Nodes `DA_TRA` and `DA_HUY` lead to the end point because the request's lifecycle in this model is finished.

There is no arrow `DA_HUY → DANG_MUON`, so approving a canceled request is an invalid operation. The diagram states clearly a rule that would easily be missed if we only wrote “the app allows borrowing and returning books.”

### 3.2. State transition tables

For implementation and testing, tables are often more convenient than diagrams:

| Before State | Event | Guard | After State | Action |
| --- | --- | --- | --- | --- |
| `CHO_DUYET` | `PHE_DUYET` | `so_ban_con > 0` and valid user | `DANG_MUON` | Decrement available copies by one; record borrow loan. |
| `CHO_DUYET` | `HUY_YEU_CAU` | Cancellation is permitted | `DA_HUY` | Record cancellation. |
| `CHO_DUYET` | `TU_CHOI` | Handler has permission to reject | `DA_HUY` | Record rejection reason. |
| `DANG_MUON` | `TRA_SACH` | Return verified | `DA_TRA` | Increment available copies by one; record return date. |

The table above describes only **allowed** transitions. State–event pairs that do not appear, such as `(DA_TRA, TRA_SACH)`, are **undefined**. In code, a clear choice must be made: return an error, log a rejected event, or handle repeats safely if the same request was already recorded earlier.

A **self-transition** is a transition whose before and after states share the same label. For example, from `DANG_MUON` receiving `GUI_NHAC_HAN` stays in `DANG_MUON` while recording that a reminder was sent. Self-transitions can produce side effects even though the state label does not change; you must decide whether repeated sends are accepted.

## 4. Exact Representation with a Mathematical Model

For a simple **finite-state machine** (*FSM*), we can write:

\[
M = (S, E, \delta, s_0)
\]

Where:

- \(S\) is the set of states, such as \(\{\text{CHO\_DUYET}, \text{DANG\_MUON}, \text{DA\_TRA}, \text{DA\_HUY}\}\).
- \(E\) is the set of events: \(\{\text{PHE\_DUYET}, \text{HUY\_YEU\_CAU}, \text{TU\_CHOI}, \text{TRA\_SACH}\}\).
- \(s_0\) is the initial state, here \(\text{CHO\_DUYET}\) after creating a request.
- \(\delta\) is the **transition function**: takes a state and an event, returning the next state if the transition is valid.

With this definition, some pairs \((s,e)\) have no result. We call \(\delta\) a **partial function**:

\[
\delta: S \times E \rightharpoonup S.
\]

For example:

\[
\delta(\text{DANG\_MUON},\text{TRA\_SACH}) = \text{DA\_TRA}.
\]

Conversely, \(\delta(\text{DA\_HUY},\text{TRA\_SACH})\) is undefined.

### 4.1. Guards and data variables extend the model

A state machine with only state labels cannot usually express conditions like `so_ban_con > 0`. We can extend the model with variables:

```text
x = (request_state, so_ban_con, ...)
```

And define:

\[
\delta(x,e) = x'
\]

only when the corresponding transition's guard is true. This is the perspective of an **extended finite-state machine** (*EFSM*). When variables have large domains, the concrete state space can become huge or cease to be finite under model assumptions; in that case diagrams use labels alongside guards to avoid enumerating every combination.

We should distinguish:

1. **Control states:** phases `CHO_DUYET`, `DANG_MUON`, ...
2. **State variables:** remaining copy count, due date, renewal count, ...
3. **Inputs/events:** approval request, return signal, current time passed into rules, ...

If the environment affects decisions, the model must represent it as known variables or transition inputs. When all such information is determined and precedence rules are clear, the model can be **deterministic**: the same state and same valid event/input always lead to the same result.

A **non-deterministic** model may allow multiple next states from the same abstract situation. This is a useful theoretical tool when describing multiple unknown possibilities, such as a packet arriving or being lost; it does not necessarily mean the program makes a random choice.

### 4.2. Transition sequences and reachability

An **execution trace** is a sequence of states and events over time:

```text
CHO_DUYET
  -- PHE_DUYET -->
DANG_MUON
  -- TRA_SACH -->
DA_TRA
```

A state is **reachable** if at least one valid sequence of transitions from the initial state leads to it.

For example, `DA_TRA` is reachable via `CHO_DUYET → DANG_MUON → DA_TRA`; meanwhile a hypothetical “state” `DA_TRA_VA_DANG_MUON` does not belong to the defined state set. A state that is unreachable due to misconfiguration or lacking a valid path often hints at a missing rule, a redundant state, or an error in initial data.

The distinction between the *set of imaginable states* and the *set of reachable states* is crucial when verifying programs.

## 5. Designing a Model from Real Requirements

The following steps apply to the lifecycle of a borrow request, order, login session, background job, or network connection.

### Step 1 — Choose the object and boundary

Determine “the state of **what**?” In the example above it is **a single borrow request**, not the entire library. Inventory count is shared data that can affect many requests; you should not confuse a request's label with a book's or user's label.

A clear specification sentence:

> “Track the lifecycle of a borrow request from the moment it is created until it is canceled or the book is returned.”

### Step 2 — List behaviorally distinct states

Ask: when in this state, which operations are valid and what conditions must hold? If two labels share all the same rules, they might not need to be separated. Conversely, if the system has very different permitted actions under the same label, the model may be missing a state or variable.

Do not rush to create a separate state for every flag or attribute. For example, “borrowed and reminder sent” can be represented as `trang_thai = DANG_MUON` together with `da_nhac_han = true`, instead of creating a new label for every combination.

### Step 3 — List events and their sources

Distinguish a **command** “please approve the request” from a past-tense domain **event** “the request was approved.” A `PHE_DUYET` request can fail when books are out of stock; only after acceptance does the business event “approved” occur. In academic examples, we use “event” for input signals, but when designing real systems these two message types should be clearly separated.

| Signal | Possible Source | Checks Required |
| --- | --- | --- |
| `PHE_DUYET` | Librarian or approval service | Approval permission, remaining copies, borrower eligibility. |
| `HUY_YEU_CAU` | Reader | Requester has permission to cancel, request is still pending. |
| `TU_CHOI` | Librarian | Handler has permission to reject, valid reason. |
| `TRA_SACH` | Staff or return kiosk | Correct request, correct copy, return not already recorded. |

### Step 4 — Write guards and actions

Every arrow on the diagram should be explained by a testable rule. Example:

```text
Preconditions:
    request.trang_thai = CHO_DUYET
    so_ban_con > 0
    nguoi_muon_hop_le = true

Transition:
    request.trang_thai := DANG_MUON
    so_ban_con := so_ban_con - 1

Postconditions:
    request.trang_thai = DANG_MUON
    new_so_ban_con = old_so_ban_con - 1
```

This is a form of **preconditions** and **postconditions**. Preconditions describe when an operation may be used; postconditions describe what must be true after the operation finishes successfully.

### Step 5 — Identify invariants

An **invariant** is a property that must always hold in valid system states. Examples:

- Available copies are non-negative: \(available \ge 0\).
- A request in `DA_TRA` is not simultaneously in `DANG_MUON`.
- In a model disallowing over-borrowing, available copies plus borrowed copies equal total circulating copies, **if** there are no reserved, lost, or damaged states and total copy count is not adjusted out-of-band.
- Only a request in `DANG_MUON` may accept the `TRA_SACH` transition.

Invariants differ from UI rules: hiding the “Return book” button helps users act properly, but does not protect the system if an unauthorized request is sent directly to the API. Invariants must be enforced at the authoritative place where data is updated.

### Step 6 — Design errors and edge cases

Situations that require explicit decisions:

- Out of stock at approval time: stay in `CHO_DUYET` and report out of stock, or move to a “Waiting for restock” state if the domain requires it?
- Cancellation sent at the exact moment staff approves: which operation wins?
- A request already in `DA_TRA` receives `TRA_SACH` again: report duplicate, return the same result, or log an error?
- If the system fails halfway between decrementing stock and saving the request, how is data recovered?
- If the user no longer has permission, is the API call rejected before transitioning state?

There is no single fixed answer for every system. The value of the model is forcing those choices to become **explicit and verifiable**.

## 6. Implementing a State Machine in Python

To separate transition logic from storage and UI, we can write a **pure transition function**: it takes state and event, and returns a new state without directly making network calls or writing to a database.

The example below models **a single borrow request together with available copies of a book title**. It illustrates rules at a single-process level; a multi-user system also needs data synchronization mechanisms as shown later.

```python
from dataclasses import dataclass
from enum import Enum, auto


class TrangThai(Enum):
    CHO_DUYET = auto()
    DANG_MUON = auto()
    DA_TRA = auto()
    DA_HUY = auto()


class SuKien(Enum):
    PHE_DUYET = auto()
    HUY_YEU_CAU = auto()
    TU_CHOI = auto()
    TRA_SACH = auto()


@dataclass(frozen=True)
class DuLieu:
    trang_thai: TrangThai
    so_ban_con: int


def chuyen(du_lieu: DuLieu, su_kien: SuKien, *,
           nguoi_muon_hop_le: bool = False) -> DuLieu:
    """Return new state or raise an error if the transition is invalid."""
    if du_lieu.so_ban_con < 0:
        raise ValueError("Invalid inventory data")

    if du_lieu.trang_thai == TrangThai.CHO_DUYET:
        if su_kien == SuKien.PHE_DUYET:
            if not nguoi_muon_hop_le:
                raise ValueError("Borrower is not eligible")
            if du_lieu.so_ban_con == 0:
                raise ValueError("No copies available")
            return DuLieu(
                trang_thai=TrangThai.DANG_MUON,
                so_ban_con=du_lieu.so_ban_con - 1,
            )

        if su_kien in (SuKien.HUY_YEU_CAU, SuKien.TU_CHOI):
            return DuLieu(TrangThai.DA_HUY, du_lieu.so_ban_con)

    if (du_lieu.trang_thai == TrangThai.DANG_MUON
            and su_kien == SuKien.TRA_SACH):
        return DuLieu(TrangThai.DA_TRA, du_lieu.so_ban_con + 1)

    raise ValueError(
        f"Cannot apply {su_kien.name} when in "
        f"{du_lieu.trang_thai.name}"
    )


# A valid path
ban_dau = DuLieu(TrangThai.CHO_DUYET, so_ban_con=2)
da_duyet = chuyen(
    ban_dau, SuKien.PHE_DUYET, nguoi_muon_hop_le=True
)
da_tra = chuyen(da_duyet, SuKien.TRA_SACH)

assert da_duyet == DuLieu(TrangThai.DANG_MUON, 1)
assert da_tra == DuLieu(TrangThai.DA_TRA, 2)
assert ban_dau.so_ban_con == 2  # Input is not mutated
```

Notable points:

1. `Enum` allows only declared state/event names, preventing mismatches across free-form strings.
2. `@dataclass(frozen=True)` creates data objects whose fields cannot be reassigned after creation in normal usage; `chuyen` creates a new value instead of mutating the old object.
3. Guards are checked **before** changing data.
4. Transitions absent from the table are rejected with clear errors.
5. Because the function has no external side effects, each case can be tested simply in isolation.

This function is intentionally simple: it does not yet model actor identity, reject/cancel permissions, due dates, transaction history, or atomicity when multiple requests update stock concurrently. Those responsibilities must be added at the appropriate layers when building a real system.

### 6.1. Do not use multiple boolean variables instead of mutually exclusive states

An error-prone design:

```python
# Can create contradictory states:
da_duyet = True
da_huy = True
da_tra = True
```

Three independent booleans produce \(2^3 = 8\) combinations, whereas the request lifecycle above has only four mutually exclusive states. Most combinations are meaningless. Using an `Enum` for the **primary phase** makes the valid state domain much clearer.

However, not every attribute must be crammed into the same Enum. For instance, `da_gui_thong_bao` can be a flag independent of `DANG_MUON`, if business behavior needs to track that flag. The modeling rule is: use a mutually exclusive state for **mutually exclusive phases**, and use separate variables for genuinely independent dimensions of information.

## 7. Verification Using Invariants, Safety, and Liveness

A neat diagram is not enough. We must check whether all valid paths satisfy what is desired.

### 7.1. Safety

Safety states that **bad things must never happen**. For example:

- Do not allow borrowing when no available copies remain in stock.
- Never record a negative book count.
- Never execute `DA_HUY → DANG_MUON` outside the workflow.
- Do not allow unauthorized users to approve requests.

In the Python example, assume valid input has `so_ban_con >= 0`. When approving, the function decrements only when `so_ban_con > 0`, so the result stays non-negative. Other transitions preserve or increment the count. Thus, **within a sequential call to the function**, the non-negative invariant is maintained.

This argument follows **induction on the number of transition steps**:

1. The invariant holds in the initial state.
2. For each valid transition, if the invariant holds before the step, it still holds after the step.
3. Therefore the invariant holds after any sequence of valid transitions starting from the initial state.

If a new transition is added without revisiting step 2, the guarantee may no longer hold.

### 7.2. Liveness

Liveness states that **good things eventually happen** under certain assumptions. For example: “every `CHO_DUYET` request processed by the system eventually receives a decision, provided handlers exist, the service is running, and requests are not dropped.”

Liveness cannot be deduced from the transition table alone. If nobody approves a request, it can sit in `CHO_DUYET` forever. To ensure a request does not wait indefinitely, a system can add processing deadlines, expiration events, and monitoring jobs; it also requires assumptions that schedulers and services actually run.

### 7.3. Stuck states and terminal states

A **model deadlock** can occur when the system still needs to progress yet no transition can execute. Do not call `DA_TRA` a deadlock: it is an **intentional** terminal state. Conversely, a pending request in a workflow that must complete, yet lacks handlers or an expiration mechanism, can be a liveness issue.

In concurrent systems, “deadlock” also specifically means threads/processes waiting on each other's resources in a cycle. The concepts are related, yet must be distinguished from a valid terminal state.

## 8. Time: Current State and Derived Conditions

A common question: **Must “Overdue” be a separate state?**

Suppose a request has:

```text
trang_thai = DANG_MUON
han_tra = 2026-12-05T17:00:00+07:00
```

At evaluation time, we can compute:

```text
qua_han = (trang_thai == DANG_MUON) AND (hien_tai > han_tra)
```

In this design, “overdue” is a **derived condition** from state and time, not necessarily stored as a separate label. The same loan can be both borrowed and overdue simultaneously, so merging both concepts into one Enum can make expression awkward.

If the business requires a dedicated workflow when overdue—such as sending a one-time alert, applying a fine, or escalating the case to special handling—the model can add an `HET_HAN` event, a `da_nhac_han` variable, or a secondary state machine. What matters is stating clearly **at what point** something is considered overdue and who emits/records the event.

**Note:** system time and time zones must be handled consistently. A time without date/time-zone info may not be enough to determine “overdue.” In tests, allow passing “current time” into functions instead of depending entirely on the machine clock.

## 9. Multiple Objects and Concurrent Events

A single request's state is local; remaining book stock is shared across many requests. This is the boundary where state modeling meets **concurrency**.

Suppose only one copy remains, and two requests A and B are both `CHO_DUYET`:

```text
Initially: available = 1
Staff A reads available = 1
Staff B reads available = 1
Staff A approves A
Staff B also approves B
Potential outcome: two requests approved for a single copy
```

Checking `available > 0` on separate copies of data is not enough. What must be guaranteed is that **checking the condition and updating the count are processed atomically** where the data is owned, coordinated with saving the request's state.

### 9.1. Global state model

When there are multiple requests, the global state can be written:

\[
X = (\text{state A},\text{state B},\text{available copies},\ldots).
\]

A transition of A can change both `state_A` and `available_copies`. Then B's transition must observe the inventory value updated under a consistent mechanism.

When combining many independent state machines, the number of combinations grows rapidly. If each object has 4 states, \(n\) objects have up to \(4^n\) label combinations before applying constraints. This is **state-space explosion**, which is why abstraction, decomposition, invariants, and suitable verification tools are needed.

### 9.2. Database transactions and conditional updates

An example of updating available copies in a relational database:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = '000127'
  AND available_copies > 0;
```

The application must check the number of updated rows; if it is 0, the request is not approved under that condition. Updating stock and moving the request to `DANG_MUON` should be coordinated within **the same transaction** if the same database supports appropriate transactions, or via an explicitly designed consistency mechanism if data is distributed across services.

The SQL example shows only part of the operation; it is not the full borrowing workflow. Beyond updated row count, you must also check permissions, request identity, transactions, history logging failures, and business policies.

### 9.3. Event ordering can change the result

Two events `HUY_YEU_CAU` and `PHE_DUYET` arriving nearly simultaneously can lead to two different outcomes:

| Accepted Order | Outcome in the Model |
| --- | --- |
| Cancel first, approve second | Request transitions to `DA_HUY`; subsequent approval is rejected. |
| Approve first, cancel second | Request transitions to `DANG_MUON`; cancellation under the pending-only cancel rule is rejected. |

A correct system must establish an ordering point where state is updated, check conditions against **the latest state**, and ensure both conflicting operations are not accepted. The rule may rely on transaction locks, conditional updates, version numbers (*optimistic concurrency control*), or equivalent mechanisms.

A local state machine with a correct function is not enough to prove a concurrent system correct. You must also study how transitions are **serialized or coordinated** in the real environment.

## 10. Duplicate Events, Retries, and Partial Failures

When an app sends an approval request, the server may process it successfully, yet the connection drops before the response reaches the user. The app retries the same request. If receiving `PHE_DUYET` always subtracts stock, stock could be subtracted twice.

How to handle this depends on the intended semantics:

- **Reject invalid transitions:** if the request is already `DANG_MUON`, a second approval command is rejected. This prevents some wrong updates, though the app needs to understand why the response differs from the first attempt.
- **Safe retry handling:** use a unique identifier for the operation (*idempotency key*) and store the processing result so resending the same operation creates no additional updates.
- **Ensure exactly-once business effect:** coordinate between command receiver, state storage, and stored operation results. Message delivery can happen multiple times; do not assume the network guarantees at-most-once delivery.

**Idempotency** of an operation means applying it repeatedly has the same effect as applying it once according to the defined semantics. “Returning the same result for the same request ID” is one way to design an idempotent API; merely swallowing every error in the current state is rarely enough.

### 10.1. Recording history and reconstructing state

A system can store the **current state**, such as `DANG_MUON`, plus an **event history**:

```text
10:00 TAO_YEU_CAU (request #M41)
10:05 DA_PHE_DUYET (request #M41)
16:10 DA_TRA_SACH (request #M41)
```

With history, operators can see *why* a request is in its current state. In **event sourcing**, the event stream is the source of truth for reconstructing state; however, not every system with an event log uses event sourcing. How history is saved, how write errors are handled, and how state is reconstructed depend on specific requirements.

When designing a state machine, distinguish between:

1. **Input request:** “Please approve the request.”
2. **Decision:** “Should this operation be accepted in the current state?”
3. **Domain event that occurred:** “The request has been approved.”
4. **New state:** `DANG_MUON` and associated data.

Distinguishing these layers helps reason cleanly during retries, reconciliation, or failure recovery.

## 11. State-Model-Based Testing

Testing individual functions without consulting the transition diagram/table easily misses paths or illegal events. From the model, we can build a systematic test suite.

### 11.1. Testing valid transitions

| Initial State | Event / Data | Expected Result |
| --- | --- | --- |
| `CHO_DUYET`, 2 copies left | Approve, eligible borrower | `DANG_MUON`, 1 copy left. |
| `CHO_DUYET`, 2 copies left | Cancel request | `DA_HUY`, still 2 copies left. |
| `CHO_DUYET`, 2 copies left | Reject | `DA_HUY`, still 2 copies left. |
| `DANG_MUON`, 1 copy left | Return book | `DA_TRA`, 2 copies left. |

### 11.2. Testing invalid transitions and boundaries

| Scenario | Expected Result |
| --- | --- |
| Approve when 0 copies remain | Reject; do not decrement stock and do not move to `DANG_MUON`. |
| Approve when borrower is ineligible | Reject; keep data unchanged. |
| Return book when request is `CHO_DUYET` | Reject transition. |
| Approve when request is already `DA_HUY` | Reject transition. |
| Return book a second time after `DA_TRA` | Do not increment stock a second time. |
| Input state has `so_ban_con = -1` | Report invalid data. |
| Two approval requests for the same single copy | Only one request is accepted under a consistent transaction. |

Several testing techniques:

- **State coverage:** visit every valid state.
- **Transition coverage:** traverse every arrow in the diagram at least once.
- **Transition-pair coverage:** test consecutive pairs of steps to detect history-dependent bugs.
- **Guard testing:** test both true and false guard cases, especially boundaries `0` and `1`.
- **Property testing:** generate many event sequences and verify invariants like `so_ban_con >= 0` hold across all valid steps.
- **Concurrency testing:** issue conflicting commands close together and verify approved request count, stock, and history remain consistent.

**Covering every arrow does not prove a system is completely bug-free.** Guards, boundary data, concurrency, and partial failures still need dedicated tests; for critical systems, formal verification methods may also be used.

## 12. Distinguishing State Diagrams from Flowcharts

The two diagram types are related, yet serve different questions.

| Criterion | Flowchart | State Diagram |
| --- | --- | --- |
| Focus | Steps and conditions of a **processing procedure**. | Lifecycle and **possible states** of an object. |
| Nodes | Processing steps, inputs/outputs, decisions. | States or groups of states. |
| Arrows | Control flow moving from one step to the next. | Transitions triggered by events and guards. |
| Useful when | Describing algorithms for summing, searching, data validation. | Describing login sessions, orders, network connections, processes. |

For example, the algorithm handling `PHE_DUYET` can use a flowchart with steps “check permission → check stock → update.” Meanwhile, the request lifecycle from `CHO_DUYET` to `DA_TRA` fits a state diagram. A large system often needs **both**: the state diagram specifies valid transitions, while flowcharts or code show how each transition executes.

### State machines vs. continuous processing procedures

Not every problem needs an FSM. Computing the average of an array is usually described with a loop and accumulator variables, even though those variables can still be viewed as a form of computation state. State modeling is especially useful when **behavior depends on history**, many types of events arrive over time, or there are distinct waiting/terminal states.

## 13. Connections to Operating Systems, Networks, and Databases

The concept of state does not appear only in library apps:

| Domain | Stateful Object | Example Transitions | Things to Watch |
| --- | --- | --- | --- |
| **Operating systems** | Process/thread | `READY → RUNNING` when scheduled on CPU; `RUNNING → WAITING` when waiting for I/O. | CPU scheduling, resources, and synchronization. |
| **Networking** | TCP connection | States such as `LISTEN`, `SYN_SENT`, `ESTABLISHED`, and `TIME_WAIT`. | Messages can be delayed, lost, duplicated; must follow protocol. |
| **Databases** | Transaction | `ACTIVE → COMMITTED` or `ACTIVE → ABORTED` in a simple model. | Atomicity, isolation, consistency, and recovery. |
| **Web apps** | Login session | `CHUA_DANG_NHAP → DA_XAC_THUC → HET_PHIEN`. | Expiration, permissions, session revocation, concurrent logins. |
| **Background systems** | Queued job | `CHO_XU_LY → DANG_CHAY → HOAN_TAT` or `THAT_BAI`. | Retries, deduplication, max failure limits. |

The state names in the table are **illustrative** for specific models, not an exhaustive list for every OS, protocol, or database.

For operating systems, state lets the scheduler know which process can run. For networks, state machines let both endpoints react properly to packets and timeouts. For databases, transaction rules protect validity against concurrent operations. The same modeling mindset applies across technical layers, though each layer's constraints must be expressed separately.

## 14. Common Modeling Mistakes

**Mistake 1 — Confusing events with states.** Writing `CLICK_HUY` as a state when it is a user-initiated request. Ask: *what situation is the object currently in*, and *what just happened*?

**Mistake 2 — Overly vague labels.** `DANG_XU_LY` can hide multiple situations with different allowed transitions. If waiting for payment, waiting for approval, and waiting for shipping must be distinguished, add appropriate phases or variables.

**Mistake 3 — Missing exception transitions.** Modeling only the happy path and forgetting rejections, expirations, cancellations, connection errors, or retries.

**Mistake 4 — Allowing every event in every state.** A handler that checks only the event type without checking the current state may allow returning a book twice or illegally reviving a canceled request.

**Mistake 5 — Stuffing everything into one giant Enum.** Combining borrow status, notifications, permissions, payments, and sync into hundreds of labels makes verification hard. Decompose into appropriate state dimensions and specify relationships between them.

**Mistake 6 — Equating UI checks with business guarantees.** Hiding an approve button on screen does not stop another API call from executing an illegal transition. Rules must be validated at the authoritative processing component.

**Mistake 7 — Forgetting concurrency and duplicate events.** A transition that works in a sequential program can fail when multiple requests modify data concurrently; transactions, ordering, and retry handling must be designed.

## 15. Guided Practice Exercises

### Exercise A — Keycard door access

A smart door has two states `KHOA` and `MO`. Possible events include `QUET_THE`, `DONG_CUA`, and `HET_THOI_GIAN`.

Do the following:

1. Determine the initial state on system startup according to the problem's safety rules.
2. Build a transition table for valid card, invalid card, closing door, and timeout.
3. State an invariant: e.g., when the door is `KHOA`, an unlock command is accepted only with valid authorization.
4. Explain why the **electronic lock** state does not necessarily equal the **physically closed door** state.
5. Propose what variables or states to add so the model handles sensor failures or power loss.

*Hint:* This problem highlights an important **model boundary**: the latch can be “unlocked” while the physical door remains shut; if physical safety guarantees are required, both sensors and control mechanisms must be modeled.

### Exercise B — Checking a book-borrowing model

Suppose requests have `trang_thai = CHO_DUYET` and stock has one copy left. Two staff members concurrently send `PHE_DUYET` for two different requests. Answer:

1. Why can two independent `so_ban_con > 0` checks be insufficient?
2. What information must be brought into the global state to analyze concurrency?
3. State how to protect the invariant `so_ban_con >= 0` **and** prevent two requests from being approved for one copy.
4. If a client resends a command after not receiving a response, how do you identify it as a duplicate request?
5. Which cases beyond the happy path must be tested?

*Solution outline:* checking and updating inventory in storage must be coordinated atomically with changing the request's state; transaction outcome decides which request is approved. Repeated requests must be identified via operation ID and stored processing results. Test concurrency, out-of-stock, canceled requests, and lost responses.

### Exercise C — Finding minimal state

A ticketing page has attributes: `da_thanh_toan`, `da_huy`, `da_gui_email`, and `da_xuat_ve`. Determine which attributes represent **mutually exclusive primary phases** and which represent independent information; design a model that prevents “canceled” and “ticket still valid for entry” from coexisting simultaneously.

*Hint:* Try building a table of valid combinations before creating an Enum. Clarify what happens if payment succeeded and then the order is canceled—whether the system refunds, retains the charge, or follows another policy; do not assume one universal rule for every service.

## 16. Design Self-Check Table

Before implementing a state model, ask yourself:

| Question | Sign That the Model Is Clear |
| --- | --- |
| What is the object and scope? | There is a single concrete boundary statement. |
| Is the state set clearly defined? | Each state has distinct behavior and conditions; labels do not overlap accidentally. |
| Where are initial/terminal states? | Creation, completion, and (if applicable) reopening rules exist. |
| Where do events come from? | Users, systems, timers, or other services are identified. |
| Do guards have enough data? | Not relying on unmodeled info or undefined inputs. |
| How are side effects handled? | Clear when data updates, events emit, and history is written. |
| What are the key invariants? | Can be stated logically and verified across transitions. |
| What happens on invalid or duplicate events? | Responses and retry policies are specified. |
| Is there concurrency? | Know where transactions, locks, versions, or equivalent coordination are needed. |
| Have all main paths and boundaries been tested? | State, transition, guard, and error coverage, plus concurrency tests if needed. |

## 17. Summary

State modeling turns vague statements like “the app handles book borrowing” into precise rules:

> **Current state + event + valid condition → next state and corresponding action.**

Key takeaways:

1. **State** must be sufficient to explain behavior within the problem boundary; an event triggers change, not a state label.
2. **Diagrams and transition tables** clarify valid paths, while **guards**, preconditions/postconditions, and **invariants** help verify correctness.
3. **Abstraction** and **decomposition** prevent models from growing too large or containing meaningless combinations.
4. **Concurrency, duplicate events, and partial failures** can break correctness guarantees that held in a sequential function; real systems need data coordination and error handling.
5. The same mindset appears in **operating system processes, network connections, database transactions, login sessions, and job queues**.

As you continue studying algorithms, data structures, operating systems, or computer networks, always ask three questions: **What state is the system in? What is allowed to change it? What property must continue to hold after every transition?**
