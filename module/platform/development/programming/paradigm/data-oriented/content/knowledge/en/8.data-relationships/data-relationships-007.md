# Ordering, Sets, and Uniqueness in Relationships

## 1. Lesson Objectives

In **Data Oriented Programming (DOP)**, relationships between entities should be described using explicit data and contracts rather than relying merely on object references or whatever order a database happens to return results in. When saying "a course has many lessons" or "learners participate in a course," three critical questions remain:

- **Ordering:** does swapping element positions alter business meaning?
- **Sets:** do we only need to know whether an element is present, or must we also record occurrence counts?
- **Uniqueness:** which key and scope determine whether two links count as duplicates?

These three decisions affect API contracts, data transformations, update policies, queries, and concurrency control. This lesson helps you select suitable structures, write explicit validation and update logic, and understand how to protect invariants at persistence boundaries.

In the examples, a course has lessons ordered as chosen by the author, whereas active learners in a course generally have no business ordering. The same platform can use multiple relationship styles depending on requirements.

## 2. Sequence, Set, Multiset, and Ordered Set

| Logical Structure | Business Order | Duplicates Allowed | Example |
|---|---|---|---|
| **Sequence** | Yes | Yes | Action audit logs, individual message delivery attempts |
| **Set** | No | No | Permissions of a role, normalized tags |
| **Multiset** | No | Yes; occurrence count is meaningful | Error-code frequencies, item quantities |
| **Ordered set** | Yes | No | Unique lessons ordered by author curriculum |

~~~text
Sequence:    [A, B, A, C]       # A appears twice
Set:          {A, B, C}        # Only membership matters
Multiset:    {A: 2, B: 1, C: 1} # Occurrence counts matter
Ordered set: [A, B, C]        # Both ordering and uniqueness matter
~~~

This is a **semantic classification**, not a mandate to use four distinct storage types. A JSON array can represent a sequence, set, or ordered set, yet an array itself does not enforce element uniqueness. Conversely, using a container named `Set` does not automatically define comparison rules, scope limits, or business ordering.

Evaluate both axes independently: **ordered vs. unordered** and **duplicates allowed vs. disallowed**. Never assume "having multiple elements" means an array may contain duplicates.

## 3. When Does Ordering Carry Meaning?

Before adding a `position` field or calling `sort()`, distinguish these types of ordering:

1. **Author-chosen business order:** an introductory lesson must precede an advanced one; editors can reorder items. Reordering is a business mutation.
2. **Display order:** the same learner set sorted by name, progress, or join date in the UI. Changing sort criteria does not alter membership.
3. **Temporal order:** logs must distinguish when an event occurred, arrived, or was persisted. Those values may differ.
4. **Priority order:** high-priority items rank first, while equal-priority items need tie-breaker rules if results must be deterministic.
5. **Dependency order:** A and B must both finish before C, without requiring A before B or vice versa.

### Total Order and Partial Order

A **total order** defines a before/after relationship between every pair of elements. A **partial order** constrains only certain pairs.

~~~text
 A ----\
        >---- C ---- D
 B ----/

A and B must both finish before C; A and B are independent.
~~~

Both `[A, B, C, D]` and `[B, A, C, D]` are valid topological orders of this graph. If business rules only specify prerequisites, storing a single linear array as "the truth" obscures the independence of A and B. If the UI needs a default display order, store that choice separately or derive it via an explicit tie-break rule.

**Timestamps do not always establish a reliable total order.** Two events can share identical timestamps, or clocks across processes can skew. When processing order dictates outcomes, consider sequence numbers, version keys, or scope-defined ordering mechanisms.

## 4. Set Relationships: Membership vs. Position

Example of learners enrolled in a course:

~~~json
{
  "courseId": "course-42",
  "learnerIds": ["L1", "L2", "L3"]
}
~~~

If the requirement is simply "who is enrolled?", payloads `["L1", "L2", "L3"]` and `["L3", "L1", "L2"]` represent the exact same **set**. Array order exists in JSON syntax, not in the business contract. The system may sort learners by name on display and should document that sort rule.

For lessons:

~~~json
{
  "courseId": "course-42",
  "lessonIds": ["intro", "contracts", "batch"]
}
~~~

Changing to `["intro", "batch", "contracts"]` can be a real business change if curriculum order is specified. This relationship is typically an **ordered set**: each lesson appears at most once, and its position matters.

A useful sanity check: **if you swap two elements while preserving membership, does business meaning change?** If not, you may be modeling a set that the UI happens to sort; if yes, ordering must be stored, tested, and protected as data.

## 5. Uniqueness: Key and Scope Must Be Defined

"No duplicates" only has meaning once you define which slice of data constitutes relationship identity.

| Relationship | Suggested Unique Key | Scope and Meaning |
|---|---|---|
| Lesson in course | `(courseId, lessonId)` | A lesson placed at most once in one course |
| Enrolled learner | `(courseId, learnerId)` | One active membership relationship at evaluation time |
| Lesson tag | `(lessonId, normalizedTag)` | One normalized tag appears once per lesson |
| Role permission | `(roleId, permissionId)` | A permission assigned once per role |
| Course slug | `(tenantId, slug)` | Slug unique per tenant, not necessarily globally |
| External incoming event | `(sourceId, eventId)` | Identify issuer ID to prevent duplicate delivery |

If IDs are only unique per tenant, never use `lessonId` as a global key and accidentally merge lessons from different tenants.

### Comparison and Normalization Rules

Are `"Data"`, `"data"`, and `" DATA "` one tag or three? The contract must decide upfront:

- For case-insensitive tags, normalize whitespace and casing before checking.
- For system-issued IDs, arbitrarily lowercasing or trimming can cause unintended collisions.
- For personal names and Unicode text, proper comparison may require locale rules, Unicode normalization, and appropriate collation.

Never silently deduplicate via a technical shortcut when duplicates should be reported as errors. And never apply a single generic normalization across every key type.

### Uniqueness by Status and Time

"A learner can have only **one active enrollment** per course" differs from "a learner can enroll in that course **only once in a lifetime**."

The first rule allows retaining multiple historical attempts such as `cancelled` and `expired`. The second forbids re-enrollment altogether. When retaining history, records usually need their own `enrollmentId`, while the "unique active" constraint must factor in status. Overly broad unique constraints will reject valid operations.

## 6. A Data Contract for a Course Lesson List

In the course example, we define invariants:

1. `courseId` identifies the course; `lessonIds` stores lesson order.
2. All IDs are valid strings referencing existing lessons.
3. No two positions contain the same `lessonId`.
4. Position is an attribute of the **lesson-in-course relationship**, not the lesson's durable identity.
5. Ordering changes only through defined update operations.
6. Concurrent edits by two authors must detect conflicts or reconcile under an explicit rule.

An in-memory data function can validate (2)–(3), whereas checking existence and permissions may require queries, and (6) requires atomic updates at the storage layer.

## 7. Validating Shape, Order, and Uniqueness in TypeScript

API inputs must be treated as `unknown` prior to validation. The validator below preserves incoming order while rejecting duplicate lessons.

~~~typescript
type CourseOutline = Readonly<{
  courseId: string;
  version: number;
  lessonIds: readonly string[];
}>;

type Issue = Readonly<{
  path: string;
  code: string;
  message: string;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; data: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function validateOutline(
  input: unknown,
  knownLessonIds: ReadonlySet<string>
): ValidationResult<CourseOutline> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "INVALID_OBJECT",
        message: "Expected an object" }]
    };
  }

  const issues: Issue[] = [];
  if (typeof input.courseId !== "string" ||
      input.courseId.trim() === "") {
    issues.push({
      path: "courseId", code: "INVALID_COURSE",
      message: "Invalid course ID"
    });
  }
  if (typeof input.version !== "number" ||
      !Number.isSafeInteger(input.version) || input.version < 0) {
    issues.push({
      path: "version", code: "INVALID_VERSION",
      message: "Version must be a non-negative integer"
    });
  }

  if (!Array.isArray(input.lessonIds)) {
    issues.push({
      path: "lessonIds", code: "INVALID_ARRAY",
      message: "Lesson list must be an array"
    });
  } else {
    const seen = new Set<string>();
    for (let i = 0; i < input.lessonIds.length; i++) {
      const id: unknown = input.lessonIds[i];
      const path = "lessonIds[" + i + "]";

      if (typeof id !== "string" ||
          id.trim() === "" || id.trim() !== id) {
        issues.push({
          path, code: "INVALID_ID",
          message: "Invalid lesson ID"
        });
        continue;
      }
      if (seen.has(id)) {
        issues.push({
          path, code: "DUPLICATE_LESSON",
          message: "Lesson already present in course"
        });
      }
      seen.add(id);

      if (!knownLessonIds.has(id)) {
        issues.push({
          path, code: "UNKNOWN_LESSON",
          message: "Lesson is not in known ID set"
        });
      }
    }
  }

  if (issues.length > 0) return { ok: false, issues };

  return {
    ok: true,
    data: {
      courseId: input.courseId as string,
      version: input.version as number,
      lessonIds: [...(input.lessonIds as string[])]
    }
  };
}
~~~

Testing the validator:

~~~typescript
const knownLessons = new Set(["intro", "contracts", "batch"]);

const valid = validateOutline({
  courseId: "course-42",
  version: 3,
  lessonIds: ["intro", "contracts", "batch"]
}, knownLessons);

const invalid = validateOutline({
  courseId: "course-42",
  version: 3,
  lessonIds: ["intro", "batch", "intro"]
}, knownLessons);

// valid.ok === true
// invalid.ok === false, reports DUPLICATE_LESSON at lessonIds[2]
~~~

**Important limitation:** `knownLessonIds` is only a point-in-time ID snapshot during validation; it does not prove the lesson still exists or the user still holds link permissions at write time. Systems must protect existence/authorization at the appropriate boundary. Before iterating over user-supplied payloads, also bound payload size and maximum lesson count per contract.

`readonly string[]` only aids compile-time checking. The validator creates a fresh array to detach from the input array, yet it is not runtime-frozen; if shared across components, design ownership or appropriate immutability safeguards.

## 8. Moving Positions Without Altering Membership

When reordering, we want to change **positions** while keeping the lesson set identical. The function below returns a fresh value and leaves inputs untouched:

~~~typescript
type MoveResult =
  | Readonly<{ ok: true; data: CourseOutline }>
  | Readonly<{
      ok: false;
      reason: "LESSON_NOT_FOUND" | "INVALID_INDEX" | "VERSION_OVERFLOW";
    }>;

function moveLesson(
  outline: CourseOutline,
  lessonId: string,
  targetIndex: number
): MoveResult {
  const size = outline.lessonIds.length;
  if (!Number.isSafeInteger(targetIndex) ||
      targetIndex < 0 || targetIndex >= size) {
    return { ok: false, reason: "INVALID_INDEX" };
  }
  const fromIndex = outline.lessonIds.indexOf(lessonId);
  if (fromIndex < 0) {
    return { ok: false, reason: "LESSON_NOT_FOUND" };
  }
  if (fromIndex === targetIndex) {
    return { ok: true, data: outline };
  }
  if (!Number.isSafeInteger(outline.version + 1)) {
    return { ok: false, reason: "VERSION_OVERFLOW" };
  }

  const nextIds = [...outline.lessonIds];
  const [moved] = nextIds.splice(fromIndex, 1);
  nextIds.splice(targetIndex, 0, moved);
  return {
    ok: true,
    data: {
      ...outline,
      version: outline.version + 1,
      lessonIds: nextIds
    }
  };
}
~~~

~~~typescript
const outline: CourseOutline = {
  courseId: "course-42",
  version: 7,
  lessonIds: ["intro", "contracts", "batch"]
};
const result = moveLesson(outline, "batch", 1);

// On success, new order is ["intro", "batch", "contracts"].
// outline.lessonIds retains its original order.
~~~

**Precondition:** `outline` has already been validated to contain no duplicate IDs. If an ID appears twice, moving the first occurrence becomes ambiguous. This function also defines `targetIndex` as the 0-based index **after moving**.

With arrays, copying and shifting elements takes `O(n)`. For a few dozen lessons, this is clear and easy to test. For massive structures with frequent insertions/deletions, measure before considering alternative structures. The incremented `version` is merely data: to prevent lost updates, the storage layer must **compare versions and write atomically**.

## 9. Set Operations in Data Processing

For membership relationships without business ordering, add, remove, intersection, union, and difference operations fit better than index-based manipulation.

~~~typescript
function addMember(
  members: ReadonlySet<string>,
  learnerId: string
): ReadonlySet<string> {
  if (members.has(learnerId)) return members;
  const next = new Set(members);
  next.add(learnerId);
  return next;
}

function intersect(
  a: ReadonlySet<string>,
  b: ReadonlySet<string>
): ReadonlySet<string> {
  return new Set([...a].filter(id => b.has(id)));
}

const active = new Set(["L1", "L2", "L3"]);
const completed = new Set(["L2", "L4"]);
const both = intersect(active, completed); // Contains only L2
~~~

In JavaScript, `Set<string>` checks uniqueness by string value. However, `Set<object>` compares objects by **reference identity**:

~~~typescript
const learners = new Set([
  { learnerId: "L1" },
  { learnerId: "L1" }
]);
console.log(learners.size); // 2
~~~

If the contract demands uniqueness by `learnerId`, use `Set<string>` or `Map<string, Learner>` with validated keys; never rely solely on a `Set` of objects. If duplicates are a business error, never silently invoke `new Set(ids)` to drop duplicates: report the error explicitly or apply an intentional merge policy.

## 10. Multiset: Counting Occurrences

Not all repeated elements are errors. If three timeouts occur within a time window, they are three events that must be counted. Using a set would discard that information.

~~~typescript
const failures = ["TIMEOUT", "TIMEOUT", "VALIDATION", "TIMEOUT"];

function frequencies(values: readonly string[]): Map<string, number> {
  const result = new Map<string, number>();
  for (const value of values) {
    result.set(value, (result.get(value) ?? 0) + 1);
  }
  return result;
}

const counts = frequencies(failures);
// TIMEOUT -> 3; VALIDATION -> 1
~~~

A **multiset** uses keys to represent element kinds and counts to represent occurrence frequencies. However, if three `TIMEOUT` messages are three redeliveries of **the exact same event** from an external system, idempotency may be needed to avoid double-counting. Distinguish between multiple valid events and multiple deliveries of one event.

## 11. SQL: Membership Uniqueness and Position Uniqueness

For lessons in a course, two constraints are distinct:

- A lesson cannot appear multiple times in the same course: unique on `(course_id, lesson_id)`.
- Two lessons cannot occupy the same position in the same course: unique on `(course_id, position)`.

~~~sql
CREATE TABLE course_lesson (
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  lesson_id VARCHAR(100) NOT NULL REFERENCES lesson(lesson_id),
  position INTEGER NOT NULL CHECK (position >= 0),
  PRIMARY KEY (course_id, lesson_id),
  CONSTRAINT unique_course_position
    UNIQUE (course_id, position)
);
~~~

This example assumes `course` and `lesson` tables already exist; exact syntax may vary across DBMSs. Both unique constraints enforce their respective rules yet **do not guarantee contiguous positions**: values `0, 2, 10` are permitted by this schema. If business rules demand `0, 1, 2, ...`, collective updates must enforce contiguity too.

To read in stored order:

~~~sql
SELECT lesson_id, position
FROM course_lesson
WHERE course_id = :course_id
ORDER BY position ASC, lesson_id ASC;
~~~

**Without `ORDER BY`, SQL makes no row-order guarantee.** Even if past queries always seemed to return rows by primary key, that is not an ordering contract. For learner sets sorted only by name for display, use `ORDER BY display_name, learner_id` in the query rather than baking display positions into the relationship.

### Reordering Multiple Rows

Swapping two lessons can momentarily violate `position` uniqueness if rows update one by one while the constraint is checked immediately. Options include transactions, temporary intermediate positions, renumbering algorithms, or deferred unique constraints if supported by the DBMS.

These mechanisms are **not equivalent across all databases**. Test concurrent edits by two users, mid-way rollbacks, and ordering conflicts. A common pattern is checking `expectedVersion` on the entire outline, writing only if versions match, and incrementing the version atomically.

### Contiguous Indexes vs. Sparse Ranks

| Ordering Representation | Example | Advantages | Trade-offs |
|---|---|---|---|
| Contiguous indexes | `0, 1, 2, 3` | Easy to understand and validate | Inserting in the middle may update many rows |
| Sparse ranks | `100, 200, 300` | Inserting `150` avoids renumbering everything | Gaps eventually exhaust, requiring rebalancing |
| String-based rank keys | Strings with custom collation rules | Fits certain collaborative systems | Requires algorithms, conflict handling, and length limits |

Do not naively use floating-point numbers to insert endlessly "between two positions" while ignoring precision limits. Pick storage based on edit volume, list size, and measured concurrency requirements.

## 12. Concurrency and Uniqueness at the Storage Layer

Application-level duplicate checks hold true only at a single instant. Two requests can both read "not found" and then both write:

~~~text
Request A: read -> not found (course-42, L1)
Request B: read -> not found (course-42, L1)
Request A: write (course-42, L1)
Request B: write (course-42, L1)
~~~

If a learner–course pair may have only one membership row, a database constraint protects uniqueness:

~~~sql
CREATE TABLE course_member (
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  learner_id VARCHAR(100) NOT NULL REFERENCES learner(learner_id),
  PRIMARY KEY (course_id, learner_id)
);
~~~

This models **current membership state** and cannot hold multiple historical enrollments. If history is needed while forbidding two concurrent `active` enrollments, give records a separate `enrollment_id` and apply a conditional uniqueness rule; implementation depends on database features.

**Idempotency differs from uniqueness:** idempotency prevents re-executing side effects when **the same request** is retried; uniqueness forbids two **equivalent relationships**, even when created by two distinct requests. Systems often need both to handle retries, dropped network responses, and concurrent updates.

Ordering also risks **lost updates**: user A moves lesson A to the top while user B moves lesson C to the top against the same version; the last write can wipe out the earlier user's edit. Atomic version checks or rule-based merge mechanisms detect and resolve such conflicts.

## 13. Relationship Graphs and Edge Uniqueness

A "lesson prerequisite" relationship is a set of graph edges:

~~~json
{
  "prerequisites": [
    { "lessonId": "C", "requiresLessonId": "A" },
    { "lessonId": "C", "requiresLessonId": "B" },
    { "lessonId": "D", "requiresLessonId": "C" }
  ]
}
~~~

Array order of edges carries no business meaning. The unique key for an edge is typically `(lessonId, requiresLessonId)`. However, **unique edges alone are not enough** for a valid graph: when circular dependencies are forbidden, check for cycles; e.g., A requiring B and B requiring A cannot be completed in learning order.

Distinguish clearly:

- `lessonId`: identity of a lesson.
- `(courseId, lessonId)`: identity of lesson membership in a course when each lesson has one position.
- `position`: positional attribute of the relationship, which can change.
- `(lessonId, requiresLessonId)`: identity of a dependency edge.

If business rules allow the same lesson to appear multiple times in one course, assign a `placementId` for **each placement** rather than forcing `lessonId` to be unique. Then `lessonId` still references shared content while `placementId` identifies each slot.

## 14. Performance and Physical Structure Selection

Data-oriented thinking separates **relationship semantics** from **runtime representation**. An ordered set can be backed by a validated ID array, an array paired with a lookup table, or an SQL table with a position column.

| Need | Commonly Suitable Approach | What to Measure |
|---|---|---|
| Sequential traversal in order | Array/sequence | Iteration throughput, memory bandwidth |
| Check if ID is a member | Set or Map with normalized keys | Memory footprint and lookup latency |
| Maintain both order and uniqueness | Array + ID check, or hybrid structure | Insert/delete cost, position updates |
| Keep history of multiple occurrences | Event with own ID, multiset, or attempt records | Storage size, history queries |
| Query relationships at scale | Join table, indexes, pagination, or batching | Query count, latency, transaction cost |

In JavaScript, `Set` iterates in insertion order, yet if the contract specifies only an "unordered membership set," callers must not depend on that order. With `Set<object>`, uniqueness relies on object reference rather than business ID.

For massive workloads, data may be laid out in contiguous arrays, SoA, indexed structures, or ECS to improve access locality and batch processing. **No single structure is universally faster** across all scenarios. Measure on representative data, factoring in allocations, GC, CPU cache, concurrent updates, I/O, and maintainability.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using arrays without stating if duplicates are allowed | One layer allows duplicates while another deduplicates | Explicitly contract sequence/set/multiset/ordered set |
| Calling `new Set` to silently drop duplicates | Masks bugs or loses data | Return errors or publish explicit merge rules |
| Using array indexes as long-term IDs | Sorting makes links point to wrong records | Use stable IDs; treat indexes purely as positions |
| Trusting default SQL result order | Output shifts with query plans | Always specify `ORDER BY` when order matters |
| Checking uniqueness only in application code | Concurrent requests still insert duplicates | Enforce unique constraints or atomic write protocols |
| Forgetting tenant scope | Merges entities across organizations | Include scope in composite keys |
| Forbidding duplicates permanently when re-enrollment is allowed | Cannot retain accurate history | Distinguish historical attempts from active relationships |
| Storing both directions without a canonical source | Links drift out of sync after edits | Pick an authoritative source or sync mechanism |
| Enforcing unique positions when contiguous positions are needed | Leaves unwanted gaps like `0, 3, 10` | Enforce contiguity inside transactions |
| Sorting by name and overwriting user-chosen order | Destroys business ordering | Separate display sorting from persisted order data |
| Using timestamps as absolute order | Duplicate timestamps or clock skew | Define sequence numbers or deterministic tie-breakers |

## 16. Workflow for Analyzing a New Relationship

**Step 1 — Describe the meaning.** Is the relationship "belongs to," "participates in," "precedes," "depends on," or "appears in a log"?

**Step 2 — Pick the semantics.** Does business ordering exist? May the same element appear multiple times? Do occurrence counts matter?

**Step 3 — Define key and scope.** Is uniqueness scoped by ID, composite key, tenant, time, or active status?

**Step 4 — Write invariants.** For example: valid members, no duplicates, non-conflicting positions, acyclic graph, or cardinality bounds.

**Step 5 — Choose the logical representation.** Array, set, map, ID-bearing relationship, attempt record, graph edge, or a combination.

**Step 6 — Design transformations.** Add, remove, reorder, count, and lookup operations need explicit inputs/outputs, error checking, and invariant preservation.

**Step 7 — Protect at persistence.** Apply unique keys, transactions, version checks, idempotency, and reconciliation where appropriate.

**Step 8 — Test and measure.** Exercise duplicates, missing items, concurrency, pagination, and large sets; measure real query and update costs.

## 17. Practice Exercises

### Exercise A — Classify Relationships

Classify a course's lesson list, a lesson's tags, login history, and error-code statistics into sequence, set, multiset, or ordered set. For each, explain whether swapping positions or adding duplicates alters meaning.

**Passing criteria:** distinguish semantics clearly even when all four cross APIs as JSON arrays.

### Exercise B — Validate Uniqueness

Write a validator accepting a `learnerIds` list. Reject empty IDs, duplicate IDs, and IDs outside the allowed tenant scope. Test two strings differing in casing and whitespace; decide upfront whether normalization applies.

**Passing criteria:** errors pinpoint duplicate positions, unique keys, and scope clearly; never silently drop elements.

### Exercise C — Reorder Lessons

Given `[A, B, C, D]`, move D to index 1, then move A to index 3 using a function that does not mutate input. Test negative indexes, out-of-bounds indexes, missing IDs, and two requests editing from the same version.

**Passing criteria:** membership remains unchanged, ordering updates accurately, and update conflicts are detected.

### Exercise D — Enrollment History

A learner can cancel and re-enroll in a course, yet may have only one `active` enrollment. Design a distinct key for historical attempts and a uniqueness mechanism for the active status. Explain how to prevent two concurrent `active` requests.

**Passing criteria:** history is preserved; distinguish unique constraints from idempotency.

### Exercise E — Dependency Ordering

Given C requires A and B, and D requires C, produce two valid topological orders. Add a constraint that A requires D and explain why the graph now contains a cycle. State how to detect cycles before publishing a course.

**Passing criteria:** understand that total display order is a choice, whereas dependencies may form only a partial order.

## 18. Self-Assessment Checklist

- [ ] Explicitly chose sequence, set, multiset, or ordered set for each relationship.
- [ ] Distinguished business order from display sorting.
- [ ] Defined unique keys, comparison rules, and scope.
- [ ] Distinguished stable IDs from positions/indexes and individual occurrences.
- [ ] Clarified when duplicates are errors vs. when occurrence counts carry meaning.
- [ ] Validator rejects invalid inputs before running transformations.
- [ ] Insertions, deletions, and reorders preserve invariants.
- [ ] Constraints needing external data are enforced at appropriate boundaries.
- [ ] Queries requiring order have explicit `ORDER BY`.
- [ ] Concurrent writes have mechanisms preventing duplicates and lost updates.
- [ ] Memory/storage layout optimizations are backed by measurements.

## Conclusion

When modeling a relationship, determine **whether ordering carries meaning, whether elements may repeat, and which key and scope define "duplicate."** The four models—sequence, set, multiset, and ordered set—capture very different rules even though externally all may look like arrays or tables.

In data-oriented programming, these rules must appear in contracts, transformations, and tests. When multiple writers exist, databases or transactional protocols must continue enforcing invariants; only then optimize memory layout, locality, batching, or SIMD on realistic workloads.
