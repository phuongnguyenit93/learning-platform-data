# Undo History and the Limits of a Single-Stack Model

In a text editor, you type `A`, then `B`, and then press **Undo**: the most recent action is reverted first. That is the **LIFO** (*Last In, First Out*) principle of a **Stack**. Yet if you press **Redo**, the app must know which action was just undone. And if after Undo you type something else, what happens to the old history branch?

Undo history is a classic stack application, and also an example showing how **one data structure may fit part of a requirement while falling short of the full business workflow**. In a data structures course, we must distinguish *invariants*, *representations*, *time complexity*, and *space cost* before choosing one stack, two stacks, a list with a history cursor, or a version tree.

After this lesson in the **Stacks** chapter, you will be able to:

- Explain why Undo typically follows LIFO order, and distinguish **current state** from **change history**.
- Build basic Undo history with **one stack**, stating the exact capabilities and limits of that model.
- Implement linear Undo/Redo with **two stacks**, preserving their invariants.
- Identify why **Redo is invalidated** when a new edit follows Undo.
- Compare **state snapshots** with **reversible commands**, calculating practical time and space costs.
- Analyze cases where a linear history falls short: version branching, grouped actions, concurrent edits, external side effects, and storage bounds.

## 1. How Does LIFO Fit Undo?

Suppose we start from an empty document and make three consecutive edits:

```text
S0: ""           (initial)
 |
 | type A
 v
S1: "A"
 |
 | type B
 v
S2: "AB"
 |
 | type C
 v
S3: "ABC"        (current)
```

When the user requests one undo step, the app typically reverts from `S3` back to `S2`; another undo reverts from `S2` to `S1`. In other words, **the newest change must be undone first** to avoid invalidating the context of later changes.

A stack supports three core operations:

| Operation | Meaning for history | Typical time |
|---|---|---|
| `push(x)` | Save a record so it can be undone later. | O(1) amortized with dynamic array, O(1) with head-linked list. |
| `pop()` | Retrieve the newest record and remove it from the stack. | O(1) for end-of-array removal under standard models. |
| `peek()` / `top()` | Inspect the newest record without removing it. | O(1). |

**LIFO invariant:** every removal from the stack retrieves the most recently added record among those not yet removed. This is an invariant of **history ordering**, which does not by itself prove that application state was restored accurately.

An Undo history must answer an additional question: **what does the stack store?** There are at least two common choices:

1. **State snapshots** taken before editing. Undo restores an old snapshot.
2. **Operation records (*commands/deltas*)** containing enough information to apply the inverse operation.

Both choices share LIFO ordering yet differ in cost and correctness conditions. We start with snapshots because they are easy to trace.

## 2. One Stack Supports Undo, But Cannot Retain Redo by Itself

A minimalist design stores the **current state** `current` and a **stack of past states**:

```text
undo_stack (top on the right)
+---------------------------+
| S0 | S1 | S2              |
+---------------------------+
               ^
              top

current = S3
```

When the user edits from `S3` to `S4`:

1. Push `S3` onto `undo_stack`.
2. Set `current = S4`.

When the user clicks Undo:

1. If the stack is empty, nothing remains to undo.
2. Pop the top state from the stack as the new `current`.

```python
class UndoOnlyText:
    def __init__(self, initial: str = "") -> None:
        self.current = initial
        self._undo: list[str] = []

    def edit(self, new_text: str) -> None:
        self._undo.append(self.current)
        self.current = new_text

    def undo(self) -> bool:
        if not self._undo:
            return False
        self.current = self._undo.pop()
        return True


doc = UndoOnlyText()
doc.edit("A")
doc.edit("AB")
doc.edit("ABC")

assert doc.current == "ABC"
assert doc.undo() and doc.current == "AB"
assert doc.undo() and doc.current == "A"
assert doc.undo() and doc.current == ""
assert not doc.undo()
```

In this example, the content is Python's **immutable** `str`: pushing a string reference onto the stack cannot cause the snapshot to be mutated in place. However, if the state is a mutable `list` or `dict`, simply running `_undo.append(current)` retains **the exact same object being mutated**, so the snapshot stops reflecting the old state. In that case, copy appropriately, use immutable structures, or record inverse operations.

### The Limit Lies in the Pop Operation

After undoing from `S3` to `S2`, `S2` was popped from the stack, while **`S3` is the state just left behind**. In the single-stack code above, `S3` is not moved to any other storage. Thus, the model **"only `current` and one stack of past states, discarding the departed state on pop"** lacks the information needed for general Redo.

This does **not** mean Redo is mathematically impossible with a single storage container. You can use an array of versions with a **current-position cursor**, a replayable log, or another history structure. The exact limitation is: **a pure LIFO single-stack model that holds only prior states and discards info on pop does not preserve the future for Redo**.

## 3. Two Stacks: One for the Past, One for the Redoable Future

The familiar linear solution uses:

- **`undo_stack`:** states recoverable via Undo.
- **`redo_stack`:** states recoverable via Redo.
- **`current`:** the state currently displayed.

On Undo, push `current` onto `redo_stack` **before** popping a state from `undo_stack`. On Redo, do the reverse. Each stack's top is the **closest step available in that direction**.

```text
Before Undo:
undo_stack = [S0, S1]    current = S2    redo_stack = []

After Undo:
undo_stack = [S0]        current = S1    redo_stack = [S2]

After Redo:
undo_stack = [S0, S1]    current = S2    redo_stack = []
```

### State Transition Table

| Event | Undo stack | Current | Redo stack |
|---|---|---|---|
| Start | `[]` | `S0` | `[]` |
| Edit to S1 | `[S0]` | `S1` | `[]` |
| Edit to S2 | `[S0, S1]` | `S2` | `[]` |
| Undo | `[S0]` | `S1` | `[S2]` |
| Redo | `[S0, S1]` | `S2` | `[]` |
| Undo again | `[S0]` | `S1` | `[S2]` |
| Edit to S3 | `[S0, S1]` | `S3` | **`[]`** |

In the table, **the stack top is on the right**. The last row is crucial: after returning to S1, the user makes a **new** edit to S3. The old path to S2 is no longer the default Redo path in linear history, so **`redo_stack` must be cleared**.

```mermaid
flowchart LR
    S0["S0"] -->|"edit 1"| S1["S1"]
    S1 -->|"edit 2"| S2["S2"]
    S1 -. "new edit after Undo" .-> S3["S3"]
```

In the linear two-stack model, path S1 → S2 is dropped from redo history once execution moves to S3. If an app needs to **retain both S2 and S3 for branch selection**, a branching history model is required, analyzed in section 6.

## 4. Linear Undo/Redo Implementation in Python

We use immutable `str` text state so retaining snapshot references is safe. The code explicitly distinguishes **new edits** (`edit`), **Undo**, and **Redo**, and rejects Undo/Redo when no history entry remains.

```python
class UndoRedoText:
    def __init__(self, initial: str = "") -> None:
        self._text = initial
        self._undo: list[str] = []
        self._redo: list[str] = []

    @property
    def text(self) -> str:
        return self._text

    def edit(self, new_text: str) -> bool:
        if new_text == self._text:
            return False  # Do not create a history entry for a no-op edit.

        self._undo.append(self._text)
        self._text = new_text
        self._redo.clear()  # A new action starts a new linear branch.
        return True

    def undo(self) -> bool:
        if not self._undo:
            return False

        self._redo.append(self._text)
        self._text = self._undo.pop()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False

        self._undo.append(self._text)
        self._text = self._redo.pop()
        return True


doc = UndoRedoText()
assert doc.edit("A")
assert doc.edit("AB")
assert doc.text == "AB"

assert doc.undo()
assert doc.text == "A"

assert doc.redo()
assert doc.text == "AB"

assert doc.undo()
assert doc.text == "A"

assert doc.edit("AX")
assert doc.text == "AX"
assert not doc.redo()      # The branch to "AB" was cleared.
assert not doc.edit("AX")  # No-op: adds no history.
```

### Invariants to Maintain

1. **Chronological order:** top of `_undo` is the closest state to revert to; top of `_redo` is the closest state to reapply.
2. **Never lose `current`:** before Undo, push `current` to redo; before Redo, push `current` to undo.
3. **New edit clears linear Redo:** after an `edit` with real change, `_redo` must be empty.
4. **No-ops create no extra Undo steps:** if business logic forbids empty history steps, detect them before pushing history.
5. **Never mutate old snapshots:** either use immutable state, or copy/record deltas to avoid aliasing mutable data.
6. **Consistent state:** edits and history updates must stay coordinated; never update the stacks if updating the document fails partway.

### Is Every Operation Actually O(1) in Practice?

Counting only **reference push/pop** on two Python lists, that part is O(1) amortized under the dynamic-array model. However, **that is not the total cost of a document edit**:

- Checking `new_text == _text` can inspect up to **O(L)** characters, where `L` is text length.
- Creating the new text string at the `edit` call site can take **O(L)** time and space because `str` is immutable.
- `_redo.clear()` may have to release/decref **r** redo entries, costing **O(r)**; hence `edit` cannot be claimed O(1) in every scenario.
- Retaining old string snapshots increases memory in proportion to total lengths of retained versions.

**Accurate conclusion:** O(1) amortized **stack operations** do not automatically make the **entire Undo/Redo feature** O(1). You must also include the cost of creating, applying, restoring, and clearing **domain data**.

## 5. Store Full State or Inverse Commands?

There are two broad history models.

### 5.1. Snapshots: Simple, Yet Potentially Memory-Heavy

On every edit, store a snapshot of the prior state. Undo restores state from the snapshot:

```text
undo_stack = [snapshot S0, snapshot S1, snapshot S2]
current = S3
```

**Pros:** easy to understand, no need to write inverse functions for every operation. Suits small documents, immutable state, or apps with structural sharing.

**Cons:** if each snapshot copies an object of `L` elements, one save can take **Θ(L) time and Θ(L) space**. Storing `m` independent states of size Θ(L) each can cost **Θ(mL)** total memory.

When using **mutable arrays or dictionaries**, a shallow copy may not suffice:

```python
state = {"items": [{"name": "A", "done": False}]}
wrong_snapshot = state.copy()

state["items"][0]["done"] = True
assert wrong_snapshot["items"][0]["done"] is True  # Snapshot was affected.

from copy import deepcopy

state = {"items": [{"name": "A", "done": False}]}
safe_snapshot = deepcopy(state)

state["items"][0]["done"] = True
assert safe_snapshot["items"][0]["done"] is False
```

Nor should you assume `deepcopy` suits external resources, callbacks, sockets, or objects with custom copy semantics. If state uses **immutable structures with structural sharing**, versions can reuse unchanged parts to lower cost; actual savings depend on the structure and how many nodes change.

### 5.2. Command/Delta: Storing What Changed

Instead of full snapshots, an Undo entry can record:

- Operation kind: insert, delete, replace, move, set property, etc.
- Target position or object identifier.
- **Before** and **after** values, or enough info to reconstruct the prior state.

Example of replacing text:

```text
Before:   "con mèo"
Command:  replace "mèo" at index 4 with "chó"
After:    "con chó"

Undo:     replace "chó" at index 4 with "mèo"
Redo:     replace "mèo" at index 4 with "chó"
```

A short record can use far less memory than a snapshot of a long document. Yet the command **must carry complete inverse data**: recording only "delete from index 4 to 7" without saving the deleted text cannot restore the exact prior text on Undo.

## 6. Python Example: History of Reversible Replacement Commands

The implementation below uses two stacks storing **commands** instead of full snapshots. Each command knows how to apply forward (`forward`) and revert (`backward`). We check **preconditions** so we never silently overwrite data that no longer matches expectations.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ReplaceEdit:
    pos: int
    before: str
    after: str

    def _replace(self, text: str, old: str, new: str) -> str:
        end = self.pos + len(old)
        if (
            self.pos < 0
            or self.pos > len(text)
            or text[self.pos:end] != old
        ):
            raise ValueError("Text does not match command precondition")
        return text[:self.pos] + new + text[end:]

    def forward(self, text: str) -> str:
        return self._replace(text, self.before, self.after)

    def backward(self, text: str) -> str:
        return self._replace(text, self.after, self.before)


class CommandHistory:
    def __init__(self, initial: str = "") -> None:
        self._text = initial
        self._undo: list[ReplaceEdit] = []
        self._redo: list[ReplaceEdit] = []

    @property
    def text(self) -> str:
        return self._text

    def execute(self, edit: ReplaceEdit) -> None:
        updated = edit.forward(self._text)  # Validate before mutating history.
        self._undo.append(edit)
        self._text = updated
        self._redo.clear()

    def undo(self) -> bool:
        if not self._undo:
            return False
        edit = self._undo[-1]
        updated = edit.backward(self._text)
        self._undo.pop()
        self._text = updated
        self._redo.append(edit)
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        edit = self._redo[-1]
        updated = edit.forward(self._text)
        self._redo.pop()
        self._text = updated
        self._undo.append(edit)
        return True


history = CommandHistory("cat")
history.execute(ReplaceEdit(3, "", "s"))       # cat -> cats
history.execute(ReplaceEdit(0, "cat", "dog"))  # cats -> dogs

assert history.text == "dogs"
assert history.undo() and history.text == "cats"
assert history.redo() and history.text == "dogs"

assert history.undo() and history.text == "cats"
history.execute(ReplaceEdit(0, "cat", "rat"))
assert history.text == "rats"
assert not history.redo()
```

**Command invariant:** Undo must reverse the exact effect Redo applied; Redo must reproduce the exact outcome given **the state the command expects**. That is why the example verifies the old substring at the saved offset before applying edits. If another component mutates the text outside `CommandHistory`, saved positions can become stale; the system must forbid out-of-band mutations, remap offsets, or design synchronization.

### Command Costs Are Not Automatically O(1)

- `push/pop` of command records: O(1) amortized under the dynamic-array model.
- Storing each command: O(`|before|+|after|`) for command payload instead of copying the entire text; metadata has constant cost.
- `_replace` on Python `str` builds a new string by concatenating slices: **O(L + |new|)** time and result space in typical cases, where `L` is current string length.
- Replacing the text buffer with a *gap buffer*, *rope*, or *piece table* changes command execution cost; you still account for locating positions, rebalancing, or moving buffers.

Thus, **command history can save history storage space**, yet cannot automatically make every edit on an immutable string O(1).

## 7. Major Limit of Two Stacks: History Is Strictly Linear

Suppose the user creates:

```text
S0 -> S1 -> S2 -> S3
            ^
            current after one Undo
```

If at `S2` the user edits to `S4`, history is no longer a single line:

```text
            S3
           /
S0 -> S1 -> S2
           \
            S4 (new state)
```

**Linear two-stack** designs choose a simple policy: discard states on the redo stack upon a new edit. This is a reasonable choice for many editors, yet **it is not mandatory to the concept of Undo**.

If you want to keep multiple branches and let the user revisit either `S3` or `S4`, you need representations such as:

- **History tree**: each version points to its parent and can have multiple children.
- **Version graph / DAG** when merges or shared history exist by design.
- **Persistent data structures**: multiple immutable versions share unchanged nodes.
- **Event log** or versioning system with periodic snapshots and command replay when business requirements demand it.

### A History Array and Cursor Can Also Implement Linear Undo/Redo

Instead of two stacks, you can use:

```text
states = [S0, S1, S2, S3]
                   ^
                 cursor=2
```

Undo does `cursor -= 1`; Redo does `cursor += 1` if states remain. When making a new edit at `cursor=2`, truncate states after the cursor before appending the new version if linear history is desired.

This model uses **an array and cursor**, not pure LIFO stacks. Using two stacks vs. array+cursor is an **implementation detail**; the key limitation shared by both when keeping a single path is **inability to preserve multiple independent branches** without adding new structures or rules.

## 8. Granularity of Undo: Keystroke, Word, or Transaction?

One **`push`** does not necessarily correspond to one keystroke. Users usually expect **Ctrl+Z to revert one meaningful action**:

- Typing a continuous word can be merged into one step.
- Pasting a large block should usually undo in one step.
- Dragging a shape across 100 coordinates while holding the mouse button can coalesce into one "move shape" action.
- Multi-line edits from "replace all" may need to revert as **one transaction**.

Command coalescing/grouping must define **the boundary of an Undo step**. Boundaries can rely on event type, cursor position, pauses between edits, timestamps, or explicit application commands. Grouping too aggressively makes Undo surprising; grouping too little forces repeated Undo clicks.

### Grouped Operations Must Reverse in Exact Order

Suppose a composite command consists of three sub-operations `A`, `B`, `C` executed in that order. On Undo, they must revert in order:

```text
Execute: A -> B -> C
Undo:    undo(C) -> undo(B) -> undo(A)
```

This is LIFO once more, **inside a single operation group**, not just across the outer history of groups.

When one sub-operation fails, explicitly decide whether to **rollback** already-succeeded sub-operations or record partial state. If business rules demand atomicity, design transactions/reversibility before treating a group as one undoable unit.

## 9. Memory Limits and History Lifetime

If an app retains infinite history, memory can grow unboundedly. Cost is not just the entry count of the two stacks, but **all data kept alive by each record**.

| History representation | Memory per step | When appropriate? |
|---|---|---|
| Full deep snapshot of size `L` | Usually Θ(L) | Small state, easy to copy, independent restoration needed. |
| Immutable snapshot reference | O(1) for the reference, though retained versions consume space | Immutable state; can share regions or store distinct versions. |
| Insert/delete/replace command | Proportional to delta and metadata, often far smaller than L | Operation set has clear inverse semantics. |
| Persistent branching structure | Proportional to newly created/updated nodes, per representation | Many versions needed without full copies. |
| Log + periodic snapshots | Log total, snapshots, and replay cost | Balancing recovery time against storage budget. |

Example: appending 1 character to a string `n` times, creating and retaining a new string snapshot of length 1, 2, ..., n each time. For independent snapshots, total retained characters are:

\[
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2).
\]

For a history storing only **a one-character delta** per keystroke, total delta payload can be Θ(n), excluding metadata. However, if the document itself uses immutable `str` and builds a new string on every append, **state creation cost** still grows with length; saving log memory does not make every activity O(1).

### Bounding History by Step Count or Storage Budget

An application can:

1. Retain at most the `M` most recent Undo steps.
2. Cap total bytes of snapshots/deltas, evicting oldest entries to stay within budget.
3. Coalesce small operations to reduce entry count.
4. Save periodic snapshots and keep only deltas between checkpoints.
5. Offload older history to disk if long-term retention is needed.

If using Python `list.pop(0)` to drop the **oldest** entry, it shifts remaining elements and costs O(M) for an `M`-item list. `collections.deque` fits better when dropping from the left in O(1); `deque(maxlen=M)` automatically evicts the oldest entry when full.

Dropping the oldest entry means **limiting Undo reach**: once reverted to the oldest retained state, further Undo is impossible without the lost info. The UI should reflect this limit clearly.

## 10. Not Every Action Is Fully Reversible

Some changes occur outside in-memory state:

- Sending emails, publishing posts, dispatching notifications.
- Payments or calls to third-party services.
- Writing data already read and acted upon by external systems.
- Modifying devices, files, or un-snapshotted resources.

**Reverting application state** does not revert **external side effects**. For instance, "undoing" a "send email" action by removing a "sent" badge from the screen does not pull the email out of the recipient's inbox.

For workflows with side effects, systems often need a **compensating action** such as "cancel order if still permitted", "issue refund", or "send correction notice". Compensation can fail, have preconditions, incur delays, or fail to return the world to the exact prior state. Never treat every task as a perfectly reversible `do()/undo()` pair.

**Design rule:** separate **internal representation restoration**, **local command inversion**, and **business compensation**. If auditing is required, never erase the audit trail of executed actions just because a user clicked Undo.

### Concurrent Editing by Multiple Users

If user A edits, and user B then edits based on A's result, undoing A's action may no longer apply cleanly at the original offset. Collaborative documents must address **conflicts, position remapping, transformation order**, or collaboration models like operational transformation / CRDTs depending on the app.

Two local stacks cannot decide **who may undo whose changes** or how to preserve others' edits. That is a limit of **event-ordering and ownership models**, not a minor flaw in `push` or `pop`.

## 11. Complexity Table and Choosing a Structure

Let `m` be history entries, `L` be current state size, `r` be entries on the redo stack, and `d` be data size in one delta. The bounds below are meaningful only with explicit data and operation models.

| Operation / design | History-management cost | Additional non-stack cost to include |
|---|---|---|
| Undo via one snapshot stack | O(1) to `pop` reference | Restoring snapshot can be O(1) via immutable reference swap, or O(L) if copying data. |
| Undo via two stacks | O(1) amortized for push/pop | Restoring state or applying inverse command has its own cost. |
| Redo via two stacks | O(1) amortized for push/pop | Replaying command or rebuilding state has its own cost. |
| New edit after Undo | O(1) for push, though `clear` redo can be O(r) | Building new state, no-op check, and saving snapshot/delta. |
| Save deep snapshot | O(1) to push reference | Creating snapshot is usually Θ(L) time and space. |
| Save delta command | O(1) to push record | Storing payload Θ(d); applying/reversing depends on data structure. |
| Search a non-top history item | Not directly supported by a pure stack | May need O(m) scan or an indexed structure. |
| Drop oldest item from `list` | O(m) due to shifting | Use deque if dropping from the front frequently. |
| Retain version branches | Beyond linear two-stack model | Requires tree/DAG, version IDs, and memory management policy. |

### Choosing a Model by Requirement

| Requirement | Model to consider |
|---|---|
| Only nearest Undo needed, small state | Single snapshot stack, or inverse command log. |
| Undo and Redo along a single timeline | Two stacks or version array with cursor. |
| Users want to revisit multiple history branches | Version tree/graph; optionally combine with persistent data structures. |
| Large document, frequent small edits | Command/delta paired with suitable text buffer; avoid full snapshots every edit. |
| Memory-bounded history | Bounded-length deque, byte budget, or periodic checkpoints + log. |
| External side effects, audit required | Command log, compensating actions, business rules, and immutable event logs. |
| Concurrent multi-user editing | Collaboration and conflict-resolution models, not just local LIFO. |

**Key takeaway:** Stacks solve **record retrieval ordering** cleanly. They do not decide what records contain, whether commands are invertible, which versions are valid, how much storage is used, or what happens when history branches.

## 12. Common Implementation Mistakes

1. **Losing Redo:** popping old snapshots without saving the departed state.
2. **Wrong Redo after a new edit:** forgetting to clear redo stack, replaying a state no longer on the active branch.
3. **Aliasing mutable objects:** pushing references to the same mutated list/dict and mistaking them for independent snapshots.
4. **Incomplete inverse command data:** deleting text without storing the deleted content.
5. **Skipping precondition checks:** Undo/Redo overwriting state whose context changed, especially with edits outside history.
6. **Equating O(1) push/pop with O(1) for the whole feature:** ignoring copy, rebuild, and redo-clear costs.
7. **Forgetting empty history:** calling pop on an empty stack and causing an unhandled error.
8. **Creating entries for no-ops:** an Undo click changes nothing, making the app feel broken.
9. **Bad action granularity:** splitting continuous typing into too many steps, or merging unrelated actions into one unpredictable Undo.
10. **Ignoring memory bounds:** retaining infinite large snapshots until RAM grows without bound.
11. **Using a linear stack for branching requirements:** unable to return to versions discarded from linear redo.
12. **Treating executed side effects as fully reversible:** UI undo cannot unsend an email or recall an external transaction.
13. **Corrupting history on failed operations:** moving entries between stacks before confirming state restoration succeeds.
14. **Unsynchronized concurrent edits:** two threads mutating state/history cause invalid invariants or lost edits.

## 13. Self-Check

**Question 1.** Given states `S0 → S1 → S2 → S3`, if current is S3 and undo stack holds `[S0,S1,S2]` (top on the right), after two valid Undos what are current and undo stack? Under section 2's single-stack model, what information was not saved for Redo?

**Question 2.** With two stacks starting from S0, execute `edit(S1)`, `edit(S2)`, `undo()`, `edit(S3)` in order. Give current, undo, and redo after each step. Why can't Redo return to S2 under the linear policy?

**Question 3.** Why isn't `history.append(state)` enough for a safe snapshot if `state` is a dictionary containing mutable nested lists? Suggest two solutions.

**Question 4.** An editor saves a full snapshot after every appended character. After `n` appends, text length grows from 1 to n. What order is the total character count stored across independent snapshots? If saving a one-character delta each time, what order is the history payload memory?

**Question 5.** The top of the Undo stack is a command "delete 5 characters at position 10", yet the record does not store the deleted characters. Why can't this command have an exact Undo?

**Question 6.** A user undoes from S3 to S2 and creates S4; later they still want to pick either S3 or S4. Does the linear two-stack structure support this directly? What kind of history representation is needed?

**Question 7.** Python `list.pop(0)` is used to remove the oldest entry when history is full. With `m` entries, what is its complexity, and what structure should be used when removing from the front frequently?

**Question 8.** A "place order" business command has been sent and processed by an external service. Why isn't a UI-state Undo enough to act as if the order never happened?

**Question 9.** A command consists of three actions A, B, C run in that order. When undoing the whole command, in what order must the sub-actions be undone, and what happens if one inverse step fails?

### Answer Hints

1. After two Undos: **current = S1**, `undo_stack = [S0]`. In the pop-and-discard model, departed states `S3` and `S2` are not moved to a redo stack or equivalent store, so no full Redo path exists.
2. Start: S0, `undo=[]`, `redo=[]`. After edit S1: S1, `undo=[S0]`. After edit S2: S2, `undo=[S0,S1]`. After Undo: S1, `undo=[S0]`, `redo=[S2]`. After edit S3: S3, `undo=[S0,S1]`, `redo=[]`. Under the linear policy, a new edit clears the old redo branch.
3. The dictionary and nested lists remain shared by reference, so edits leak into snapshots. Use **deep copying suited to the data contract**, or **immutable structures / command deltas** with controlled mutation.
4. Total length is `1+2+...+n = Θ(n²)`. Payload of a one-character delta per step is **Θ(n)**, excluding metadata and text buffer representation.
5. To undo a deletion, you must know the **exact deleted text** (and valid position/preconditions) to reinsert it. Length and offset alone cannot recover the lost characters.
6. **No** under the linear two-stack model that clears redo on new edits. A **version tree/graph** or another history capable of storing and selecting multiple branches is needed.
7. `list.pop(0)` costs **O(m)** because remaining elements must shift. Use `collections.deque` with `popleft`, or an appropriate bounded-step mechanism.
8. The order was already processed externally; changing the screen does not undo external effects. Check for valid cancellation/compensating actions, processing status, and audit requirements.
9. Undo in order **C, B, A**. If one inverse step fails, the system needs a rollback, error-reporting, and state/history consistency policy rather than assuming every command is always invertible.

## Takeaways

**Stacks** fit Undo naturally because the newest change is reverted first (**LIFO**). In simple models, **one stack of past states** supports Undo yet **does not retain departed states for Redo**. **Two stacks** or a **version array with cursor** handle Undo/Redo along **a single timeline**; when a new edit occurs after Undo, linear policies normally clear old redo history.

Limits go beyond `push`/`pop`: history must also manage **snapshots vs. deltas, invertibility, action granularity, memory bounds, version branching, and external side effects**. When selecting a data structure for Undo, always account for **state execution/restoration costs** and define **business invariants**, not merely stack operation complexity.
