# Merging Data and Resolving Update Conflicts

In the **Data Transformation** chapter of **Data-Oriented Programming (DOP)**, we do not just transform a single dataset into a new result; we also have to answer: **when multiple versions of the same data exist, by what rule is the final version produced?** One person edits a document while someone else is editing it; two services update an order status concurrently; an offline app sends changes after reconnecting. Choosing the wrong merge rule can lose data, break business invariants, or leave users unaware that their edits were overwritten.

DOP thinking addresses this with **explicit data contracts and transformation functions that accept versions as inputs and return either a merged result or explicit conflicts**. The orchestration layer handles reads/writes, authorization, and version control; the merge function focuses strictly on rules. At larger scales, partitioning, batching, and cache-friendly memory layouts can be layered in, yet **speed optimizations never replace defining the right conflict semantics**.

## 1. Distinguishing Merge, Update, and Conflict

| Concept | Meaning | Example |
|---|---|---|
| **Update** | Applying a change to a defined state | Changing an article's title |
| **Patch** | Describing only the fields or operations to change | `{ title: "New title" }` |
| **Merge** | Combining changes from multiple sources or versions | Taking A's title edit and B's summary edit |
| **Conflict** | Changes that cannot be safely combined under current rules | Both A and B edit the same title to different values |
| **Reconciliation** | Determining how to resolve conflicts or discrepancies | Requiring the user to pick one version, or applying a business rule |

**Concurrent updates do not always conflict.** If one user edits `title` and another edits `summary`, the two changes may be compatible. Conversely, edits to different fields can still conflict over **cross-field invariants**: updating `startAt` and `endAt` independently could leave the end time earlier than the start time.

Also distinguish:

- **Structural merge:** combining fields, arrays, and records by representation shape.
- **Semantic merge:** combining according to business meaning, ownership, and invariants; for example, an account balance cannot be resolved by arbitrarily picking the larger number.
- **Conflict detection:** recognizing that two branches modified the same piece of data.
- **Conflict resolution:** selecting or constructing an allowed outcome under the contract.

An algorithm may merge structures cleanly without raising errors and still produce **business-invalid data**. Therefore, whether automatic merging is permitted is itself part of the contract.

## 2. The Three-Version Model: Base, Local, and Remote

A classic collaboration and synchronization pattern is the **three-way merge**:

- **Base:** the common ancestor version from which both sides began editing.
- **Local:** the version edited by the current user or branch starting from base.
- **Remote:** the currently stored version, or another branch edited from the same base.

```mermaid
flowchart TD
    B["Base (common version)"] --> L["Local: A's changes"]
    B --> R["Remote: B's changes"]
    L --> M["Three-way merge"]
    R --> M
    B -. "compare changes" .-> M
    M --> D{"Are changes compatible?"}
    D -->|"Yes"| O["Produce merged state"]
    D -->|"No"| C["Return conflict for handling"]
```

**Why is `base` needed?** Looking only at `local` and `remote` does not reveal which field originally held a value and which side intentionally changed it. `base` distinguishes **unchanged** from **intentionally modified**.

Example:

| Field | Base | Local | Remote |
|---|---|---|---|
| `title` | "Introduction" | "Introduction to DOP" | "Introduction" |
| `summary` | "Overview" | "Overview" | "Extended overview" |
| `status` | `draft` | `draft` | `review` |

The edits do not collide: `local` edited `title`, while `remote` edited `summary` and `status`. When all document invariants still hold, the merged version can adopt **all three updated values**.

If both `local` and `remote` changed `title` from "Introduction" to two different strings, do not automatically pick one side unless an explicit policy authorizes it.

## 3. Decision Table for a Single Field

Consider the value of the same field across all three versions:

| Relationship | Explanation | Default Decision |
|---|---|---|
| `local == remote` | Both sides arrived at the same final value | Accept that value |
| `local == base` | Local did not modify this field | Accept `remote` |
| `remote == base` | Remote did not modify this field | Accept `local` |
| Both differ from `base` **and from each other** | Both sides produced incompatible values | Return a conflict |

Equality `==` in this table denotes **equality under defined semantics**, not necessarily JavaScript's `==` operator. Numbers, strings, or enums can use simple comparison; lists, sets, trees, or objects require defining equality by intent. For example, are two tag lists with the same items in different order considered equal? Decide this **before** writing the conflict resolver.

Crucially, **do not treat field omission as identical to modification**. In a patch, an omitted field may mean "keep unchanged," whereas `null` or a `remove` operation may mean an intentional deletion.

## 4. TypeScript Example: Three-Way Merge Decoupled from I/O

Suppose a content management app needs to merge three article drafts. To keep the focus on the algorithm, the model below includes only text fields, a status, and a tag list. **Tags are compared in element order** in this example; if business rules treat tags as an unordered set, normalize them first.

```ts
type Article = Readonly<{
  title: string;
  summary: string;
  status: "draft" | "review" | "published";
  tags: ReadonlyArray<string>;
}>;

type ArticleField = keyof Article;

type MergeConflict = Readonly<{
  field: ArticleField;
  base: unknown;
  local: unknown;
  remote: unknown;
}>;

type Choice<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; conflict: MergeConflict }>;

type MergeResult =
  | Readonly<{ ok: true; value: Article }>
  | Readonly<{ ok: false; conflicts: ReadonlyArray<MergeConflict> }>;

function chooseField<T>(
  field: ArticleField,
  base: T,
  local: T,
  remote: T,
  equal: (left: T, right: T) => boolean = Object.is
): Choice<T> {
  if (equal(local, remote)) return { ok: true, value: local };
  if (equal(local, base)) return { ok: true, value: remote };
  if (equal(remote, base)) return { ok: true, value: local };
  return {
    ok: false,
    conflict: { field, base, local, remote },
  };
}

function sameTags(
  left: ReadonlyArray<string>,
  right: ReadonlyArray<string>
): boolean {
  return left.length === right.length &&
    left.every((tag, index) => tag === right[index]);
}

function mergeArticle(
  base: Article,
  local: Article,
  remote: Article
): MergeResult {
  const title = chooseField(
    "title", base.title, local.title, remote.title
  );
  const summary = chooseField(
    "summary", base.summary, local.summary, remote.summary
  );
  const status = chooseField(
    "status", base.status, local.status, remote.status
  );
  const tags = chooseField(
    "tags", base.tags, local.tags, remote.tags, sameTags
  );

  const conflicts: MergeConflict[] = [];
  if (!title.ok) conflicts.push(title.conflict);
  if (!summary.ok) conflicts.push(summary.conflict);
  if (!status.ok) conflicts.push(status.conflict);
  if (!tags.ok) conflicts.push(tags.conflict);
  if (conflicts.length > 0) return { ok: false, conflicts };

  // All field choices were verified successful above.
  if (!title.ok || !summary.ok || !status.ok || !tags.ok) {
    throw new Error("Inconsistent merge state");
  }

  const result: Article = {
    title: title.value,
    summary: summary.value,
    status: status.value,
    tags: [...tags.value],
  };
  return { ok: true, value: result };
}

const base: Article = {
  title: "Introduction",
  summary: "Overview",
  status: "draft",
  tags: ["data", "programming"],
};
const local: Article = {
  ...base,
  title: "Introduction to DOP",
};
const remote: Article = {
  ...base,
  summary: "Extended overview",
  status: "review",
};

const merged = mergeArticle(base, local, remote);
if (merged.ok) {
  console.log(merged.value);
  // title: "Introduction to DOP"
  // summary: "Extended overview"
  // status: "review"
  // tags: ["data", "programming"]
}

const conflictingRemote: Article = {
  ...remote,
  title: "Intro to Data Design",
};
const rejected = mergeArticle(base, local, conflictingRemote);
if (!rejected.ok) {
  console.log(rejected.conflicts.map((item) => item.field));
  // ["title"]
}
```

This exemplifies a **pure transformation over input values**: it accesses no database, reads no clock, mutates neither `base`, `local`, nor `remote`, and returns conflicts as data. It is easy to test for **no changes**, **single-side edit**, **identical edits on both sides**, and **conflicting edits on both sides**.

However, the example has limitations to keep in mind:

- All inputs must be validated against the `Article` contract before merging. TypeScript does not validate JSON at runtime.
- `ReadonlyArray` does not guarantee runtime immutability; clear ownership or stable snapshots are needed.
- Every field is merged independently. When fields share cross-field invariants, the merged result still needs a **business-domain validation** step.
- `tags` is treated as an atomic whole: if both sides edit the list differently, a conflict is reported even if each side added a different tag.
- The function only computes the **merged value**; it does not persist to the database and cannot prevent another concurrent write from occurring during the save.

## 5. Conflict Detection and Safe Persistence Are Two Separate Stages

Suppose a user loads a document at `version = 12`. While they are editing, someone else saves version 13. If the first user submits the entire document and the server overwrites unconditionally, the version 13 changes are silently lost (**lost update**).

A standard workflow is **optimistic concurrency control (OCC)**:

1. On read, return the content along with its current version number.
2. On update, send changes together with the version that was read.
3. Persist only if the stored version still equals the caller's expected version.
4. On version mismatch, read the latest data; perform a `base`/`local`/`remote` merge or report a conflict.
5. Validate the merged result and **persist conditionally on the latest version still being unchanged**. If the condition fails again, apply a bounded retry policy or prompt the user.

Illustrative protocol example:

```text
GET /articles/42
  -> { version: 12, value: { ... } }

PUT /articles/42
  If-Match: "12"
  Body: { ...localValue }

  -> Succeeds if current stored copy is still version 12
  -> 412 Precondition Failed if ETag/version has changed
```

`If-Match` is HTTP's conditional mechanism using ETag; the example assumes ETag is tied to the record version. Other systems pass `expectedVersion` in the request body or use an equivalent mechanism. **Never treat reading the version and checking it in a separate read statement as sufficient**: the check and the write must be atomic inside the storage engine.

### Conditional Update Example in a Database

```sql
UPDATE articles
SET payload = :validated_payload,
    version = version + 1
WHERE id = :article_id
  AND version = :expected_version;
```

If affected rows equal 0, either the record was deleted or the version changed; determine which case occurred and return the appropriate outcome. This statement is a **conceptual pattern**; placeholder syntax and affected-row retrieval depend on the library/database.

**Note:** a merge computed successfully against version 13 must not be written unconditionally if storage has already advanced to version 14. That gap is prone to *time-of-check/time-of-use* races. Merging must be paired with a conditional write or a transaction at an appropriate isolation level.

```mermaid
flowchart TD
    A["Read base and version"] --> B["User creates local"]
    B --> C["Conditional write on version"]
    C --> D{"Succeeded?"}
    D -->|"Yes"| E["Done"]
    D -->|"No"| F["Fetch remote + new version"]
    F --> G["Three-way merge"]
    G --> H{"Has conflicts?"}
    H -->|"Yes"| I["Require resolution / return error"]
    H -->|"No"| J["Validate result"]
    J --> K["Conditional write with new version"]
    K --> D
```

The diagram shows the control logic; in production, **bound the number of retries**, because data can change continuously.

## 6. Choose Resolution Policies Based on Data Semantics

No single strategy fits every field. Design **per-field or per-operation policies** and document them in the contract.

| Strategy | Good Fit For | Risk or Precondition |
|---|---|---|
| **Reject on version mismatch** | Data requiring accuracy where guessing is unacceptable | User must reload or resolve manually |
| **Field-level three-way merge** | Relatively independent fields | Does not enforce cross-field invariants on its own |
| **Server wins** | Fields managed exclusively by the server | Can discard client intent if misapplied |
| **Client wins** | Client designated as the authoritative field owner | Can unintentionally overwrite newer data |
| **Last-write-wins (LWW)** | Soft data where dropping an update is acceptable | Clock skew, silent data loss; unsuited for balances/audits |
| **Operation-based merge** | Accumulating views via `increment` operations | Requires deduplication and ordering rules |
| **Set merge** | Adding independent tags | Must define deletion, duplicates, ordering, and ownership |
| **Manual resolution** | Two people editing the same meaningful prose | Extra effort, but avoids silent guessing |

**LWW** often relies on timestamps or system-defined ordering. Never trust client device clocks as absolute proof of causal order; clocks drift or can be altered. Some systems use logical clocks, monotonic sequences, or causal metadata to establish order. Even when ordering is technically sound, LWW still **discards one side's intent**.

### Value Updates Differ from Operation Updates

Suppose a counter starts at 10; A reads 10 and increments to 11; B also reads 10 and increments to 11. Merging the two final values with "equal values win" gives 11, whereas **two independent increments** require 12.

The solution is not adding two `11`s together. When the business operation is "increment by one," store/apply **increment operations** together with duplicate-prevention metadata:

```ts
type IncrementEvent = Readonly<{
  eventId: string;
  counterId: string;
  delta: number;
}>;

type CounterState = Readonly<{
  counterId: string;
  value: number;
  appliedIds: ReadonlySet<string>;
}>;

function applyIncrement(
  state: CounterState,
  event: IncrementEvent
): CounterState {
  if (event.counterId !== state.counterId || !event.eventId.trim()) {
    throw new Error("Event does not match counter or missing eventId");
  }
  if (!Number.isSafeInteger(event.delta)) {
    throw new Error("delta must be a safe integer");
  }
  if (state.appliedIds.has(event.eventId)) return state;

  const next = state.value + event.delta;
  if (!Number.isSafeInteger(next)) {
    throw new Error("Value exceeds safe range");
  }
  return {
    counterId: state.counterId,
    value: next,
    appliedIds: new Set([...state.appliedIds, event.eventId]),
  };
}

let counter: CounterState = {
  counterId: "views",
  value: 10,
  appliedIds: new Set<string>(),
};
counter = applyIncrement(counter, {
  eventId: "event-a",
  counterId: "views",
  delta: 1,
});
counter = applyIncrement(counter, {
  eventId: "event-b",
  counterId: "views",
  delta: 1,
});
counter = applyIncrement(counter, {
  eventId: "event-b",
  counterId: "views",
  delta: 1,
});
console.log(counter.value); // 12
```

This example shows the effect of `eventId` and idempotency when **processing a sequence of events against one state**. It **does not guarantee safety when multiple processes write concurrently**; the set of applied IDs and counter value must be updated atomically in storage. At high scale, retaining every `eventId` in RAM forever is impractical; use storage strategies, retention windows, or database uniqueness constraints depending on replay policy.

## 7. Conflicts on Arrays, Nested Records, and Deleted Data

### 7.1. Arrays Can Be Lists or Sets

Two sides add two different tags to the same tag collection. If tags form an unordered **set**, element-wise merging works, though **tag removal** and concurrent add/remove must be defined. Conversely, for a priority list where **position matters**, set union corrupts semantics. Do not reuse one generic "merge array" helper for both.

### 7.2. Nested Records and Merge Depth

Suppose:

```json
{
  "profile": {
    "displayName": "Linh",
    "contact": { "email": "a@example.org", "phone": "0123" }
  }
}
```

If A edits `displayName` while B edits `contact.phone`, a shallow merge on `profile` sees both sides changing the same object and flags a conflict. Deep merging can combine them, **only if child fields are semantically independent**. A coupled pair such as `currency` and `amount` often must move together; blind deep merging can create a state neither side ever intended.

### 7.3. Deletion Is Not Empty Value

In a patch, an absent field can mean "unchanged," `null` can be a valid domain value, and a `delete` operation requests removal. In distributed synchronization, record deletion must be represented explicitly—sometimes with a **tombstone** (deletion marker)—otherwise a delayed replica could accidentally "resurrect" deleted data. Deletion policies must also account for tombstone retention windows and replicas that have not yet synchronized.

### 7.4. Cross-Field Invariants

A scheduling system has `startAt` and `endAt`. A shifts the start time forward; B shifts the end time backward. Even though the two fields do not overlap, merging can yield `endAt <= startAt`. Therefore, the merge process must include a **business-domain re-validation step**, not merely field-by-field comparison.

## 8. Versions, Causal Order, and Distributed Systems

In a single-writer or centralized system, an integer `version` incremented on each write suffices to **detect concurrent updates** on a record. However, in multi-replica systems accepting offline writes, an immediate global order is not always available.

Useful concepts:

- **Sequence/version:** monotonic counter assigned by an authoritative owner. Fits centralized write stores.
- **ETag / If-Match:** conditional update enforcement at HTTP interfaces.
- **Lamport clock:** establishes relative ordering among events, though the resulting total order alone cannot tell whether two changes were causally independent.
- **Vector clock or version vector:** detects concurrent states lacking causal relation (given proper metadata and protocol).
- **CRDT (Conflict-free Replicated Data Type):** structures such as counters or sets designed so independent updates converge when merged; requires understanding the specific CRDT's semantics and metadata cost.

CRDTs are not a "universal merger." An increment counter may suit a CRDT, while a bank balance with non-negativity constraints, capacity-limited reservations, or conditional state transitions still requires coordinated enforcement. The system must also decide its required **consistency level**: linearizable writes, session consistency, or eventual convergence.

## 9. Organizing the Flow in DOP

Separating data from processing clarifies each responsibility:

```mermaid
flowchart LR
    A["Request / Event"] --> B["Parse + validate<br/>contract"]
    B --> C["Read base, remote,<br/>version"]
    C --> D["merge(base, local, remote)<br/>processing function"]
    D --> E["Check invariants<br/>and authorization"]
    E --> F["Conditional write<br/>CAS / transaction"]
    F --> G["Result: saved / conflict"]
```

In the pure processing step, numerous scenarios can be tested using just three values and an expected output. In the orchestration step, verify:

1. **Who is allowed to modify which fields?** Never allow clients to "merge" a server-managed field.
2. **Is `base` trustworthy?** Do not trust a client-supplied snapshot as historical proof; the server needs versioned history or a protected protocol token.
3. **Is the stored version checked atomically?** A correct merge paired with an unconditional write still risks lost updates.
4. **Do final invariants still hold?** Validate after merging, prior to persisting.
5. **How are errors classified?** Separate expected conflicts from network failures, timeouts, bugs, and permission denials.
6. **Can operations be replayed?** Writes that emit events, trigger payments, or send emails need dedicated idempotency beyond record-version checks.

### Distinguishing Business Conflicts from Infrastructure Errors

An API can return explicit outcomes:

```ts
type SaveOutcome<T> =
  | Readonly<{ kind: "saved"; version: number; value: T }>
  | Readonly<{ kind: "conflict"; currentVersion: number }>
  | Readonly<{ kind: "invalid"; issues: ReadonlyArray<string> }>
  | Readonly<{ kind: "forbidden" }>;
```

Lost connections, database unavailability, and timeouts also need clear error handling at the I/O layer. Do not catch all failures into `kind: "conflict"`, or callers will retry merging when the true cause is an infrastructure outage.

## 10. Batch Merging and Performance Considerations

Merging can apply to a single document or millions of records. At scale, data organization and loops strongly affect cost:

| Workload Pattern | Option to Evaluate | What Must Remain Correct |
|---|---|---|
| Merging many independent records | Partition by ID, process in batches | Never mix state/versions across IDs |
| Only a few fields updated | Schema-validated patch, project relevant fields | Validate invariants and write permissions, even involving fields absent from patch |
| Tracking changes from original version | Store version/diff/controlled change log | Retain enough history to identify `base` |
| High-volume event updates | Deduplicate event IDs, use keyed accumulators | Idempotency and ordering must follow the contract |
| Uniform math over numeric arrays | SoA, chunking, batch processing | Do not misalign element indices or skip failed elements |
| Many ECS component reads and writes | Stage systems by read/write access | Prevent data races or unintended component overwrites |

Here **Data-Oriented Design** highlights *locality* and memory access counts. For instance, version fields, IDs, and dirty flags can be scanned sequentially in batches. Uniform numeric operations may allow vectorization/**SIMD**. However, resolving conflicts over nested objects or branch-heavy logic rarely vectorizes well; putting data into SoA **does not automatically produce SIMD**. Profile and compare conversion, synchronization, history storage, and temporary buffer costs.

**Premature optimization danger here:** saving one traversal pass while dropping an important update costs far more. Establish correctness first, then measure latency, throughput, retry counts, conflict rates, and memory usage.

## 11. Essential Test Suite

The test cases below directly reflect the merge contract and persistence workflow:

| Test Case | Input | Expected Result |
|---|---|---|
| Neither side changed | `local` and `remote` equal `base` | Keep `base` |
| Only `local` changed | `remote` equals `base` | Accept `local` |
| Only `remote` changed | `local` equals `base` | Accept `remote` |
| Both sides made identical change | `local` equals `remote`, differs from `base` | Accept shared value |
| Both sides made different changes | `local` and `remote` differ from `base` and each other | Return conflict |
| Independent fields edited | `local` edits title, `remote` edits summary | Auto-merge if invariants valid |
| Cross-field invariant broken | Merge yields invalid time range | Reject at post-merge validation |
| Delete vs. edit on same item | One side deletes, other updates | Follow defined policy, no accidental resurrection |
| Duplicate event delivery | Same event ID processed twice | Not applied twice when idempotency required |
| Concurrent writes | Version changed after read | CAS fails; retry or return conflict |
| Reordered events | Two independent events arrive in reverse order | Contract-compliant outcome, especially for commutative ops |

For pure merge functions, tests just construct `base`/`local`/`remote` and assert `MergeResult`. For the persistence layer, add integration tests with **two concurrent writers on the same record** to confirm no lost updates occur. Include tests for ordering sensitivity, deletion markers, schema version differences, invalid payloads, and field ownership.

### Minimal Unit Test Example for Three-Way Merge

```ts
const unchanged = mergeArticle(base, base, base);
if (!unchanged.ok || unchanged.value.title !== base.title) {
  throw new Error("Merge failed to preserve unchanged state");
}

const disjoint = mergeArticle(base, local, remote);
if (!disjoint.ok ||
    disjoint.value.title !== "Introduction to DOP" ||
    disjoint.value.status !== "review") {
  throw new Error("Merge failed on independent fields");
}

const conflict = mergeArticle(base, local, conflictingRemote);
if (conflict.ok ||
    !conflict.conflicts.some((item) => item.field === "title")) {
  throw new Error("Must report title conflict");
}
```

## 12. Practical Implementation Workflow

1. **Write the data contract:** specify IDs, versions, writable fields, derived fields, and invariants.
2. **Classify operations:** replace, patch, increment, append, delete; clarify the semantics of omitted fields and `null`.
3. **Define source of truth and versioning:** know exactly where `base` comes from, who issues versions, and which store commits final state.
4. **Choose per-field-group merge policies:** auto-mergeable or require manual conflict resolution?
5. **Implement pure transformations:** accept `base`/`local`/`remote` or state + operations; return values or structured conflicts.
6. **Re-validate invariants, permissions, and schema compatibility:** even when field-level merge reports no conflict.
7. **Persist conditionally:** CAS, transactions, or equivalent synchronization; handle version mismatches properly.
8. **Observe in production:** measure conflict rate, retries, rejected updates, merge latency, and sync errors.
9. **Optimize from measurements:** batching, partitioning, memory layout, copy reduction; always re-verify correctness.

## 13. Self-Check Exercises

**Scenario A — Two users edit a document.** Base has `title = "A"`, `summary = "B"`. Local changes `title` to "C"; remote changes `summary` to "D". Should an automatic merge succeed?

> **Hint:** Yes, field-level merge yields `title = "C"` and `summary = "D"` if the two fields are independent and invariants still hold. Save with a new version via a conditional write.

**Scenario B — Two users edit the same price.** Base has `price = 100`; local sets 90, remote sets 110. Should we pick the higher price or use LWW?

> **Hint:** Neither is safe without knowing pricing rules and ownership. Return a conflict or apply an authoritative business policy. Price changes may require approval and effective timestamps.

**Scenario C — Two counter increments.** Base is 10; two users tap "increment by 1" offline and sync later. Seeing both records hold `11`, can a value-based three-way merge yield `12`?

> **Hint:** No. Value-based three-way merge sees two equal branches and yields `11`. Represent the two increments as distinct operations with event IDs/idempotency and appropriate aggregation, or use a counter CRDT if distributed requirements dictate.

**Scenario D — Delete during edit.** A deletes a record; B edits its description from the old base and submits afterward. With field-level union, what can happen?

> **Hint:** The deleted record could be resurrected unintentionally. Define explicit deletion rules, tombstones/versions, and a clear delete-vs-update policy.

## Conclusion

**Merging data and resolving update conflicts** is not merely joining two objects. It is the process of **identifying changes from an ancestor version, determining which changes are compatible, surfacing conflicts that cannot be resolved automatically, and persisting outcomes with mechanisms that prevent lost updates**. DOP models `base`/`local`/`remote`, policies, and results as explicit contracts; merge functions can stay pure, testable, and decoupled from I/O. DOD helps optimize batch paths and access patterns when needed, yet every optimization must preserve business semantics, invariants, write authority, and update ordering. Before picking "latest wins," establish **latest by what mechanism, who holds authority, and what changes might be lost**.
