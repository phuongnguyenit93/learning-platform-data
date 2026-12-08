# Specifying a List Management Problem from Ambiguous Requirements

> **Chapter:** Fundamentals Practice  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Context:** Practice turning everyday descriptions into requirements suitable for algorithm design, data structure selection, programming, and testing. This practice exercise connects computational thinking, information representation, logic, complexity, and data storage.

## Learning Objectives

After this lesson, you will be able to:

1. Identify ambiguous, missing, or contradictory parts in a software requirement.
2. Ask clarifying questions about data entities, behaviors, boundary conditions, and scope.
3. Write specifications for inputs, outputs, business rules, error cases, and acceptance criteria.
4. Model data and invariants so that create, read, update, and delete operations do not produce invalid states.
5. Connect specifications to algorithms, data structures, computational cost, and storage choices.

**Deliverable:** a concise specification that is clear enough for two independent programmers to build systems producing equivalent results on the same test suite.

## 1. From a Statement to a Problem

Suppose a user gives the following requirement:

> "I want a to-do list. I must be able to add, edit, delete, search tasks, and see which tasks are done. It should be fast and not lose data."

This is a **statement of need**, not a specification that can be programmed directly. Different people can interpret the same statement differently:

- Is the "list" personal or shared by a team? Are there multiple lists or just one?
- Does "edit" allow changing the title, status, order, or all attributes?
- Does "search" match exact words, partial titles, case-insensitively, or ignore Vietnamese diacritics?
- Is "done" a two-value status, or are there additional states like "in progress" or "on hold"?
- What does "fast" mean in terms of response time, how many items, and on what device?
- Does "not lose data" mean keeping data after reopening the application, surviving a power outage, or syncing across multiple devices?

**Key thinking step:** separate what the user actually said from the assumptions that the system builder adds on their own.

| Statement | Unclear Part | Consequence of Guessing |
|---|---|---|
| "Add task" | Required fields, length limits, duplicate titles | Empty data or rejection depending on the programmer |
| "Edit task" | Identify task by title or ID; which fields can be edited | Editing the wrong item when two tasks share the same title |
| "Delete task" | Hard delete or move to a trash bin | Differences in recoverability |
| "Search task" | Text normalization, search scope | Returning different results for the same query |
| "Don't lose data" | Recovery guarantees required | An in-memory implementation may fail expectations |
| "Fast" | Data volume and latency threshold | No criteria for acceptance testing |

## 2. Eliciting Requirements with Purposeful Questions

When talking with the stakeholder, prioritize questions that affect the **data model, behavior, and testing**.

| Category | Question to Ask | Reason |
|---|---|---|
| Users | Single user or multiple users editing together? | Determines access control and concurrency handling |
| Entity | What information does each task need? | Defines record structure |
| Identity | Are two tasks with the same title valid? | Determines whether a separate unique ID is needed |
| Status | Can a task move from "done" back to "not done"? | Defines state transitions |
| Search | Search by partial title? Case-sensitive or diacritic-sensitive? | Defines matching rules |
| Ordering | In what order is the list displayed? | Results must be deterministic |
| Storage | Across which scenarios must data be preserved? | Determines storage mechanism and tests |
| Limits | Expected maximum number of tasks, and on what device? | Evaluates performance and data structures |

If you cannot meet the stakeholder yet, record unanswered questions and **mark temporary decisions as assumptions**, rather than writing them as confirmed facts.

### Illustrative Set of Assumptions for Version 1

To carry out a testable sample exercise, let us temporarily assume the following have been agreed upon:

- **A1:** A single user on one machine managing a single personal to-do list; no user accounts or team sharing.
- **A2:** Each task has a title; there are two statuses: "incomplete" and "completed". Two tasks are allowed to have the same title.
- **A3:** The user can add, view, rename, set status, delete, and search by partial title.
- **A4:** Data is preserved after closing and reopening the application normally. Recovery after power loss or device failure requires separate confirmation.
- **A5:** Displayed in creation order from oldest to newest. The initial version has a simple interface on a local machine.

This is **one illustrative scoping choice**, not the only valid interpretation of the original request. In a real project, every assumption that affects acceptance must be confirmed by an authorized stakeholder.

## 3. Framing the Problem and Scope

**Input:** user operations and existing list data.  
**Output:** updated list or item, search results, or deterministic error messages.  
**State:** set of tasks, the next ID to be issued, and data stored on the device.  
**Constraint:** every operation must maintain the validity of all items.

**In scope for version 1:** one list, add/view/rename/mark completed/delete/search, save and reload data.

**Out of scope for version 1:** multi-device users, network synchronization, team sharing, permissions, priorities, due dates, reminders, trash bin, recovery from hardware failure. These items may become new requirements after confirmation.

Framing helps apply **problem decomposition**: breaking the "list management" requirement into small operations with clear contracts and tests.

## 4. Data Specification

### 4.1. Each Task Is a Record

| Field | Logical Type | Rules |
|---|---|---|
| `id` | Positive integer | Auto-generated, unique, immutable, and never reused after deletion |
| `title` | Unicode string | Trim leading and trailing whitespace, NFC-normalized, length 1 to 100 Unicode code points after normalization |
| `completed` | Boolean | `false` when newly created; `true` means completed |
| `createdAt` | UTC timestamp | Assigned at creation; unchanged when renaming or updating status |

An illustrative record:

```json
{
  "id": 7,
  "title": "Ôn tập cấu trúc dữ liệu",
  "completed": false,
  "createdAt": "2026-11-29T09:00:00Z"
}
```

**Why is `id` needed?** If there are two tasks both titled "Mua sữa", the operation "delete task Mua sữa" does not specify which item. A unique identifier solves this problem.

**Why specify Unicode explicitly?** "100 characters" could be counted in bytes, Unicode code points, or user-perceived characters. In this sample exercise we use **Unicode code points after NFC**; for example, a combined emoji may occupy multiple code points. User-facing interfaces may require different counting rules in the future.

### 4.2. Overall List State

Logical representation:

```text
State = {
    nextId: positive integer,
    items: collection of Task, each Task looked up by id
}
```

An **invariant** is a condition that must always hold before and after every successful operation:

1. Every `id` is a positive integer and unique.
2. `nextId` is greater than every `id` ever issued; deleting a task does not decrease `nextId`.
3. Every `title` conforms to the normalization and length rules.
4. `completed` takes only `true` or `false`.
5. `createdAt` is never modified after creation.
6. A failed operation must not alter the persisted state.

The two states of a task are modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> Incomplete: Create new task
    Incomplete --> Completed: Set completed = true
    Completed --> Incomplete: Set completed = false
    Incomplete --> [*]: Delete
    Completed --> [*]: Delete
```

Setting the same status again is considered **valid and leaves the value unchanged**. This rule prevents "mark completed" twice from accidentally toggling a task back to incomplete.

## 5. Behavioral Specification via Operation Contracts

For every write operation, the system reports success only after the new state has been persisted. If persistence fails, return `STORAGE_ERROR` and keep the pre-operation state intact.

| Code | Operation | Input & Preconditions | Output & Effects on Success |
|---|---|---|---|
| R1 | `add(title)` | `title` is a valid string after normalization | Create task with `id = nextId`, `completed = false`, increment `nextId`; return the new record |
| R2 | `list()` | No input required | Return all tasks, ordered by ascending `id`; return `[]` if empty |
| R3 | `rename(id, title)` | `id` exists, new title is valid | Update only `title`; return the updated record |
| R4 | `setCompleted(id, value)` | `id` exists, `value` is Boolean | Set `completed = value`; return the updated record |
| R5 | `remove(id)` | `id` exists | Delete exactly one task; return deletion confirmation |
| R6 | `search(query)` | `query` is a string | Return tasks whose title contains query, ordered by ascending `id` |
| R7 | `reopen()` | Valid persisted data exists from previous run | Restore tasks and `nextId`; do not reissue previously used IDs |

### Error Handling Rules

- `INVALID_TITLE`: title is not a string, is empty after trimming whitespace, or exceeds 100 Unicode code points after NFC.
- `INVALID_ID`: provided ID is not a positive integer; in Python, Boolean values are also not considered valid IDs even though `bool` is a subclass of `int`.
- `NOT_FOUND`: valid ID, but no matching task exists.
- `INVALID_STATUS`: status value is not a Boolean.
- `INVALID_QUERY`: search query is not a string.
- `STORAGE_ERROR`: unable to read/write data per the storage contract; never report success when persistence fails.
- `INTERNAL_ERROR`: candidate state violates an invariant; this is an implementation bug that must be logged and fixed, not a user error.

**Validation order:** validate input types and values first; then check whether `id` exists; finally apply the change and persist. On error, return a clear error code instead of silently fixing data beyond the stated normalization rules.

### Exact Search Rules

1. Trim leading and trailing whitespace from the query; normalize both query and title to NFC.
2. Perform substring matching after converting to case-insensitive form via Unicode `casefold`.
3. **Preserve Vietnamese diacritics:** `"ca"` does not automatically match `"cá"`.
4. A query that is empty after trimming whitespace is treated as "no filter", returning the entire list.
5. Results preserve ascending `id` order.

For example, the query `"ÔN"` matches `"Ôn tập cấu trúc dữ liệu"`; the query `"on"` may not match that item because diacritics are preserved. This is a testable specification decision, not the default behavior of every search system.

### Walkthrough Example

Starting with `items = []` and `nextId = 1`:

1. `add("  Mua sữa  ")` creates `{id: 1, title: "Mua sữa", completed: false}`.
2. `add("Ôn giải thuật")` creates a task with `id = 2`.
3. `setCompleted(1, true)` marks task 1 as completed.
4. `search("MUA")` returns task 1; task 2 does not match.
5. `remove(2)` deletes task 2, but `nextId` remains 3.
6. Close and reopen the application: task 1 is still there, and the next added task receives `id = 3`.

If the system reissued `id = 2` after step 6, it would violate the "do not reuse IDs" decision, even though ID 2 is not currently in the list.

## 6. Algorithm and Storage Sketch

A specification does not force a specific programming language, but it should indicate a feasible implementation. For version 1, we can use an in-memory `id → Task` map and persist the entire state to a local JSON file.

A minimal persisted file:

```json
{
  "schemaVersion": 1,
  "nextId": 3,
  "items": [
    {
      "id": 1,
      "title": "Mua sữa",
      "completed": true,
      "createdAt": "2026-11-29T09:00:00Z"
    }
  ]
}
```

**Application-level safe write workflow:** create a copy of the new state, validate invariants, write JSON to a temporary file, replace the data file using an OS-appropriate rename operation, and only then report success and update the active in-memory state. On read, validate `schemaVersion`, data types, and ID uniqueness. If the file is corrupted, report an error and preserve the file for diagnosis; do not silently initialize an empty list and overwrite it.

Using a temporary file reduces the risk of a partially written file in some scenarios, but **does not by itself guarantee protection against data loss during power outages or disk failures**. Requirements for that level of guarantee must be clarified and may lead to databases, transactions, backups, and recovery strategies.

Pseudocode for the add operation:

```text
function add(rawTitle):
    if rawTitle is not a string:
        return INVALID_TITLE

    title = NFC(trim(rawTitle))
    if length_in_code_points(title) < 1 or length_in_code_points(title) > 100:
        return INVALID_TITLE

    candidate = copy_of(state)
    task = {
        id: candidate.nextId,
        title: title,
        completed: false,
        createdAt: current_UTC_time()
    }
    candidate.items[task.id] = task
    candidate.nextId += 1

    if not validate_invariants(candidate):
        return INTERNAL_ERROR
    if not persist(candidate):
        return STORAGE_ERROR

    state = candidate
    return task
```

Pseudocode for search:

```text
function search(rawQuery):
    if rawQuery is not a string:
        return INVALID_QUERY

    key = casefold(NFC(trim(rawQuery)))
    result = []

    for task in all_tasks:
        titleKey = casefold(NFC(task.title))
        if key is a substring of titleKey:
            append task to result

    sort result by id ascending
    return result
```

**Note:** substring matching on normalized Unicode representations is the rule for this sample exercise; a real multilingual search application may need more sophisticated matching policies.

### Data Structure Choices and Complexity

Let `n` be the number of tasks and ignore string-length processing cost when comparing at a high level.

| Work | Illustrative Structure / Algorithm | Expected Cost |
|---|---|---|
| Lookup by `id` | Hash map / dictionary | Average `O(1)` in memory |
| Insert, update, delete in hash map | Keyed operation | Average `O(1)` in memory, excluding file write |
| List by ascending `id` | Sort `n` items | `O(n log n)` |
| Substring search across all titles | Scan `n` items, sort `k` results | `O(n + k log k)` at record level, plus string matching cost |
| Rewrite entire JSON | Serialize all items | `O(n)` in item count if record length is bounded |
| Memory footprint | Store `n` records | `O(n)` |

Because this sample rewrites **the entire JSON file on every write operation**, the total cost of an add/update/delete is no longer `O(1)` even though the hash map operation is `O(1)` on average. This is why we must distinguish **data structure complexity** from **end-to-end system cost**. When the item count and write frequency grow large, SQLite with appropriate query indexes can be considered.

In this local design, there are no network calls. If multiple users later access the system via a server, the specification must add authentication, authorization, conflict handling, and transactional guarantees for concurrent updates.

## 7. Turning Specifications into Acceptance Tests

A good requirement must be verifiable from observable behavior. The table below is derived from R1–R7:

| Test ID | Data / Operation | Expected Result |
|---|---|---|
| T01 | Add `"  Mua sữa  "` to an empty list | Creates item `id = 1`, title `"Mua sữa"`, status `false` |
| T02 | Add `"   "` | `INVALID_TITLE`; item count and `nextId` unchanged |
| T03 | Add a title of 101 code points after NFC | `INVALID_TITLE`; not added |
| T04 | Add two items with the same title | Both exist with different `id`s |
| T05 | Rename task 1 to a valid title | Only the `title` field of task 1 changes |
| T06 | Rename a non-existent task | `NOT_FOUND`; data unchanged |
| T07 | `setCompleted(1, true)` twice | Item 1 stays completed; status is not toggled |
| T08 | `setCompleted(1, "true")` | `INVALID_STATUS` because input is a string |
| T09 | Search `"MUA"` when `"Mua sữa"` exists | Match returned; case-insensitive |
| T10 | Search `"ca"` when only `"cá"` exists | No match because diacritics are preserved |
| T11 | Search `"   "` | Returns full list ordered by ascending `id` |
| T12 | Delete `id = 2`, reopen, add a new item | Deleted item does not return; new ID is greater than all previously issued IDs |
| T13 | Simulate file write error during rename | `STORAGE_ERROR`; after reopening, old title remains |
| T14 | Open a save file containing two items with duplicate `id` | Report data error; do not silently skip items or overwrite the file |
| T15 | `list()` on an empty list | Returns `[]`, no error |

Example acceptance criterion in **Given–When–Then** format:

> **Given** the list contains two items with the same title "Mua sữa" with IDs 4 and 9.  
> **When** the user calls `remove(4)`.  
> **Then** only item ID 4 is deleted, item ID 9 remains intact, and after reopening the program the result stays the same.

In actual testing, the initial state must be explicitly set up for each test case; never implicitly depend on the outcome of a previous test.

### Simple Traceability Matrix

| Requirement | Illustrative Tests |
|---|---|
| R1 – Add | T01, T02, T03, T04 |
| R2 – List | T11, T15 |
| R3 – Rename | T05, T06, T13 |
| R4 – Set status | T07, T08 |
| R5 – Delete | T12 and Given–When–Then scenario |
| R6 – Search | T09, T10, T11 |
| R7 – Restore | T12, T13, T14 |

The matrix helps identify **requirements without tests** or **tests not linked to any requirement**. In larger projects, it is also a way to manage change when specifications are revised.

## 8. Hands-On Exercise

**Prompt:** You receive new feedback: "I want to sort the list to make it easier to scan, and sometimes I need to recover deleted tasks." Do not write code immediately. Revise the specification following this process:

1. Write at least **six clarifying questions**. For example: sort by title or time; ascending or descending; applied temporarily or persisted; how long can tasks be recovered; does restoration preserve the original ID; how is permanent deletion performed?
2. Label confirmed decisions and unconfirmed assumptions; state their impact on the data structure.
3. Add contracts for `sort(mode)` and `restore(id)`, including inputs, outputs, errors, and invariants.
4. Add at least **eight test cases** for sorting, soft deletion, and restoration.
5. Analyze the difference between storing deleted tasks in the same table with a `deleted` flag versus moving them to a separate `trash` area; comment on the impact on `list()`, `search()`, complexity, and recoverability.

**Check your direction:** if there is a trash bin, you must decide whether deleted items appear in normal search results. If sorting by name, you need Vietnamese string comparison rules and tie-breaking for duplicate titles. Every choice must be written as an observable rule, with corresponding tests added.

### Self-Assessment Criteria

| Criterion | Met When |
|---|---|
| Requirement clarification | Every important ambiguous term has a question or explicit decision |
| Data model | Each field has a clear type, meaning, and constraints |
| Behavior | Each operation has inputs, outputs, errors, and state effects |
| Consistency | Invariants hold across add/edit/delete/restore and on storage errors |
| Testing | Includes normal cases, boundary conditions, invalid data, and reload recovery |
| Feasibility | Data structures and storage fit the scale, with costs and limits clearly stated |

## 9. Common Specification Mistakes

- **Confusing wishes with rules:** "Easy to use" does not specify which actions, how many steps, or what is measured.
- **Failing to define record identity:** using title as the key while allowing two tasks with the same name.
- **Describing only the happy path:** omitting empty titles, non-existent IDs, file write errors, and corrupted storage data.
- **Failing to define display order:** same dataset produces different ordering across runs.
- **Not distinguishing in-RAM state from on-disk state:** returning success before writing, then losing data on restart.
- **Choosing a data structure without considering dominant operations:** optimizing ID lookup while ignoring string search, sorting, and file rewrite costs.
- **Locking in assumptions as official requirements:** building "correct code" that misses the actual need.

## Practice Conclusion

From an ambiguous request, we produced **a specification with scope, a data model, invariants, operation contracts, error rules, a storage strategy, and acceptance tests**. Computational thinking lives inside this process: decomposing the problem, abstracting data, using logic to constrain state, choosing algorithms according to operation types, and evaluating execution cost.

A specification is satisfactory when someone else can read it to **implement and test** without having to re-decide the core questions on their own.
