# Representing Nested Relationships or Linking by Identifier

## 1. Objectives and Context

In **Data Oriented Programming (DOP)**, data is modeled as structures with clear semantics; processing functions receive data through explicit contracts while minimizing hard-to-control mutable state. When two entities are related, the first question is usually: **should the related entity's data be placed inside the parent object, or should only an identifier be stored to reference it?**

These two representations affect correctness, contract clarity, update mechanics, read patterns, and memory access costs. There is no universal answer for every system: a small configuration tree, a course's lesson list, and millions of learner enrollments have vastly different access patterns.

After this lesson, you will be able to:

1. Distinguish **nested relationships** (*embedding/nesting*) from **identifier-based relationships** (*ID references*).
2. Choose a representation based on ownership, lifecycle, cardinality/size, read/write frequency, and business invariants.
3. Write data types, transformations, and lookup functions with explicit inputs and outputs.
4. Identify dangling reference, duplicate copy, reference cycle, partial update, and N+1 query bugs.
5. Distinguish **logical data models** from physical implementations in SQL, document stores, or memory.

## 2. Two Ways to Represent the Same Relationship

Suppose a learning platform has courses composed of multiple lessons. There are two logical options:

### 2.1. Nesting Child Entity Data Inside the Parent Entity

~~~json
{
  "courseId": "course-42",
  "title": "Lập trình hướng dữ liệu",
  "lessons": [
    {
      "lessonId": "lesson-1",
      "title": "Dữ liệu và xử lý",
      "durationMinutes": 15
    },
    {
      "lessonId": "lesson-2",
      "title": "Hợp đồng dữ liệu",
      "durationMinutes": 20
    }
  ]
}
~~~

A course directly holds the data of the lessons it owns. To render an overview page showing each lesson's title and duration, a single logical record read can supply all required information.

**Important condition:** this works well when lessons in this example are sub-elements belonging to the course, moderate in scale, typically used together with the course, and mutation rules align with the course boundary. Do not extrapolate that all real lesson content must live inside one giant document.

### 2.2. Linking by Identifier

~~~json
{
  "courseId": "course-42",
  "title": "Lập trình hướng dữ liệu",
  "lessonIds": ["lesson-1", "lesson-2"]
}
~~~

~~~json
{
  "lessonId": "lesson-1",
  "courseId": "course-42",
  "title": "Dữ liệu và xử lý",
  "durationMinutes": 15
}
~~~

The course keeps a list of identifiers; detailed lesson content resides elsewhere. To display lesson titles, the system must look up or join the corresponding data. If only processing one large lesson, there is no need to load the entire course.

**Modeling note:** the example intentionally includes both `lessonIds` on the course and `courseId` on the lesson for clarity, yet storing both fields can create two inconsistent sources of relationship truth. In real implementations, **choose an authoritative source**, or clearly designate one field as derived/synchronized data. Storing both directions is not always necessary.

### Visual Comparison

~~~text
Nested (one logical data structure)

Course(course-42)
  |-- Lesson(lesson-1)
  |-- Lesson(lesson-2)
  '-- Lesson(lesson-3)

Linked by identifier (multiple independent entities)

Course(course-42) -- lesson-1 --> Lesson(lesson-1)
                  -- lesson-2 --> Lesson(lesson-2)
                  '-- lesson-3 --> Lesson(lesson-3)
~~~

In both approaches, `lessonId` can still be valuable: identifying a specific lesson when reordering, editing content, or submitting update requests. **Nesting does not mean having no identifiers.** The difference lies in whether child data is transferred and mutated within the same structure or resolved through a reference relationship.

## 3. Decision Criteria

| Criterion | Favors Nesting | Favors ID References |
|---|---|---|
| **Ownership** | Child element is clearly owned by a single parent | Shared by multiple parents or entity has an independent lifecycle |
| **Lifecycle** | Deleting parent usually means deleting child; child has no standalone meaning | Child survives when a link is removed; shared across multiple contexts |
| **Size Bounds** | Few children, practically bounded and stable size | Child collection can grow large, unbounded, or require pagination |
| **Read Pattern** | Parent and children are usually read together | Children are frequently queried independently or in multiple ways |
| **Write Pattern** | Multiple parent/child fields change as a single consistent unit | Entities are updated independently or very frequently |
| **Reuse** | Child belongs to only one context | Child is referenced from multiple contexts |
| **Queryability** | Mainly navigating from parent to child elements | Requires searching, indexing, joining, and multi-directional relationship queries |
| **Performance** | Fewer lookups when reading an entire small group | Selective reads, avoiding unneeded payload; requires join/batch strategy |

### 3.1. Ask Who Owns the Data

A **shipping address at checkout time** can be part of an order: if the user later changes their profile address, past orders still retain the confirmed delivery address. Conversely, a **customer account** has its own lifecycle, referenced by many orders.

Two distinct roles appear here:

- **Reference to a live entity:** `customerId` tells which account the order belongs to; to fetch current account details, look it up by ID.
- **Business snapshot:** `shippingAddressAtCheckout` is data frozen with the order; it must not change when the customer's profile changes.

Do not merge both needs into one field just because their contents happen to match when the order is created.

### 3.2. Ask How Large the Data Can Grow

A list of three contact addresses can be nested inside a profile. A list of millions of user activity events is unsuitable for unbounded nesting inside a single record.

Risks of an unbounded nested list include: bloated records, loading excessive data when only one item is needed, contention when multiple tasks edit the same parent, and difficulty paginating. You can split them into records carrying `parentId`, query by range, or keep a small summary in the parent.

### 3.3. Ask Whether Parts Must Change in One Transaction

If an operation must always update a group of fields and is only valid when **all** updates succeed, keeping them inside a small aggregate can make rules easier to reason about. However, **nesting data inside a JavaScript object does not automatically create atomicity** during database writes.

Conversely, entities updated independently at high frequency may need separate identifiers and write protocols, even if the UI displays them side by side.

### 3.4. Ask What Kind of Relationship It Is

- **One-to-one:** small detail attributes can often be nested, though data with separate access permissions or lifecycles should be considered for splitting.
- **One-to-many:** can be nested if the child set is small, owned by the parent, and read together; use IDs if the child set is large or requires independent querying/updating.
- **Many-to-many:** typically requires join tables/link objects using IDs. For instance, learners enroll in many courses and a course has many learners.
- **Graphs or trees with cross-links:** ID references generally prevent infinite duplication or cycles during serialization; define traversal rules and depth limits.

## 4. Key Example: Courses, Lessons, and Enrollments

Within the same system, **you do not have to pick a single representation for every relationship**. We can nest a summary list of lessons inside a course while linking enrollments via IDs:

~~~typescript
type LessonSummary = Readonly<{
  lessonId: string;
  title: string;
  durationMinutes: number;
}>;

type Course = Readonly<{
  courseId: string;
  title: string;
  version: number;
  lessons: readonly LessonSummary[];
}>;

type Enrollment = Readonly<{
  enrollmentId: string;
  courseId: string;
  learnerId: string;
  status: "active" | "completed" | "cancelled";
  enrolledAtIso: string;
}>;

type Learner = Readonly<{
  learnerId: string;
  displayName: string;
}>;
~~~

Each `LessonSummary` lives inside `Course` because it is concise, reasonably bounded, and typically served together on the course page. Each `Enrollment` carries `courseId` and `learnerId` because courses and learners have separate lifecycles and accumulate many enrollment links over time.

The data contract must specify:

1. `courseId`, `learnerId`, and `enrollmentId` are unique identifiers within their defined scope; identifiers are not arbitrarily reused.
2. `version` tracks structural edits to the course to support update conflict detection.
3. `durationMinutes` is a non-negative integer in minutes; `enrolledAtIso` must be a timestamp with a standardized time zone per the contract.
4. `lessonId` values within the same course must not duplicate if used as update keys.
5. An enrollment can only be created when references to the course and learner satisfy business rules.
6. If only one active enrollment is allowed per (`courseId`, `learnerId`) pair, an enforcement mechanism is required even under concurrent requests.

TypeScript `type` declarations support compile-time checks yet **do not validate JSON at runtime**. The system must still validate identifiers, timestamps, value ranges, and invariants when ingesting external data.

### 4.1. Updating Nested Data Without Mutating Inputs

A transformation that adds a lesson can accept the whole course and return a new course:

~~~typescript
function addLesson(
  course: Course,
  lesson: LessonSummary
): Course {
  if (
    lesson.lessonId.trim() === "" ||
    lesson.title.trim() === "" ||
    !Number.isSafeInteger(lesson.durationMinutes) ||
    lesson.durationMinutes < 0
  ) {
    throw new Error("Thông tin bài học không hợp lệ");
  }

  if (course.lessons.some(
    current => current.lessonId === lesson.lessonId
  )) {
    throw new Error("lessonId đã tồn tại trong khóa học");
  }

  return {
    ...course,
    version: course.version + 1,
    lessons: [...course.lessons, lesson],
  };
}
~~~

The function explicitly enforces the "no duplicate lesson IDs" invariant and does not mutate the input `course.lessons` array. `version` increments on the resulting record, yet **only prevents lost updates** if storage supports atomic version checks, such as `saveIfVersionMatches(courseId, expectedVersion, next)`. For large records, copying the array on every edit can be costly; in that case, revisit aggregate boundaries or update strategies.

### 4.2. Looking Up a Relationship by Identifier

Suppose the course collection has been loaded into memory as a `ReadonlyMap`:

~~~typescript
type CourseLookup =
  | Readonly<{ ok: true; course: Course }>
  | Readonly<{
      ok: false;
      reason: "MISSING_COURSE_REFERENCE";
      courseId: string;
    }>;

function findCourseForEnrollment(
  enrollment: Enrollment,
  coursesById: ReadonlyMap<string, Course>
): CourseLookup {
  const course = coursesById.get(enrollment.courseId);
  if (course === undefined) {
    return {
      ok: false,
      reason: "MISSING_COURSE_REFERENCE",
      courseId: enrollment.courseId,
    };
  }
  return { ok: true, course };
}
~~~

The function does not call a database itself and does not invent a default course when a reference is missing. Returning a tagged outcome helps callers handle broken links explicitly. In real applications, loading `coursesById` can be done via **batch queries** rather than one network call per enrollment.

## 5. Identifiers: Semantics and Contracts

An ID is not a memory address or an absolute path to a record. An ID is a **value carrying identifying meaning within a scope**: a learner code within an organization, a course code on a platform, or an event code within a stream.

A good ID contract must clarify:

| Property | Question |
|---|---|
| **Uniqueness scope** | Unique system-wide, within a tenant, or only within a single course? |
| **Stability** | Does renaming, moving, or sorting data change the ID? |
| **Lifecycle** | Can IDs of deleted elements be reused? |
| **Type and shape** | String, integer, UUID, or namespaced type? |
| **Lookup authorization** | Does knowing an ID grant permission to read the referenced entity? |
| **Broken-link policy** | Return an error, leave unresolved state, flag a dangling reference, or run data repair? |

**Do not use IDs as an authorization mechanism.** Even if IDs are hard to guess, APIs must still verify whether the user is permitted to access the referenced entity. If IDs are publicly visible, avoid embedding sensitive information directly inside them.

If an ID is unique only per tenant, reference keys must include both `tenantId` and `entityId` (or use an equivalently scoped ID type). If multiple entity types all use the string `"42"`, distinguish `courseId` from `learnerId` in the contract to prevent mismatched links.

### Stable Identifiers Differ from Array Indexes

Do not use element index `i` in an array as a long-lived identifier if the list can be sorted, inserted into, or deleted from. An array index is a **current position**; an ID is a **logical identity**.

In systems handling huge entity counts like ECS or SoA structures, IDs may be mapped to array slots for fast access. If slots are reused, use safeguards such as a **generation counter** or mapping validation to prevent stale references from pointing to a newly allocated entity. This is a memory-implementation concern, independent of how business relationships are described with IDs.

## 6. Logical Model and Physical Storage Are Two Separate Decisions

A **logically nested** relationship does not have to sit inside a single JSON column. For instance, `Course { lessons: [...] }` can be stored across two relational tables:

~~~sql
CREATE TABLE course (
  course_id VARCHAR(100) PRIMARY KEY,
  title VARCHAR(500) NOT NULL,
  version BIGINT NOT NULL
);

CREATE TABLE lesson (
  lesson_id VARCHAR(100) PRIMARY KEY,
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  title VARCHAR(500) NOT NULL,
  duration_minutes INTEGER NOT NULL CHECK (duration_minutes >= 0),
  position INTEGER NOT NULL
);

CREATE TABLE enrollment (
  enrollment_id VARCHAR(100) PRIMARY KEY,
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  learner_id VARCHAR(100) NOT NULL REFERENCES learner(learner_id),
  status VARCHAR(20) NOT NULL,
  enrolled_at TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

This is an **illustrative sketch**: the `learner` table must exist before creating `enrollment`; syntax and constraint support vary by database engine. Uniqueness constraints for lesson positions, allowed status values, the "one active enrollment" constraint, and deletion policies are not shown in full.

The application can load `lesson` rows for a `courseId`, sort by `position`, and assemble the `Course` structure with nested `lessons`. That keeps business functions operating on an understandable aggregate while the database still benefits from tables and indexes.

Conversely, a document store can store `Enrollment` with `courseId` and `learnerId`: using a document database does not compel embedding every relationship into a single document. Logical organization and physical storage must be bridged by an explicit mapping layer.

### Transaction Boundaries Matter More Than JSON Shape

For updates requiring atomicity, specify which data must change together and where that guarantee is enforced:

- A small course and its lesson list can be persisted as one aggregate with a `version` check.
- Course enrollment involves both learner and course; it may require database transactions and uniqueness constraints.
- If entities belong to separate services or data stores, events, idempotency, compensation, and intermediate states may be necessary. Merely nesting data does not create cross-service transactions.

## 7. Dangling References, Updates, and Deletion Policies

A **dangling reference** occurs when a record holds an ID whose target entity no longer exists or is no longer accessible in the required context.

For example: `Enrollment.courseId = "course-42"` while the course has been deleted. The system must define this case as:

- **Invalid:** prevent deleting a course with active enrollments using referential constraints.
- **Allowed intentionally:** the course is hidden or discontinued, while records remain for historical viewing.
- **Recovered or reconciled:** detect records with missing references, log incidents, and repair data through a dedicated workflow.

Do not default to cascading deletes everywhere. Deleting a course may not mean deleting certificates, payment histories, or enrollments needed for auditing.

| Policy | When Suitable | Risks to Consider |
|---|---|---|
| **RESTRICT / disallow deletion** | Entity is still validly referenced | Requires deprecation or archival workflows |
| **CASCADE / dependent deletion** | Child truly belongs to parent and needs no separate retention | Can delete more data than users intend |
| **Soft delete / tombstone** | Need to retain history and prevent reusing old IDs | Every query and retention policy must account for deleted status |
| **Transaction-time snapshot** | Need to preserve price, name, address, or terms as finalized | Name clearly so it is not confused with live data |
| **Periodic reconciliation** | Links span multiple service stores with eventual consistency | Requires mechanisms to detect, monitor, and resolve drift |

### Updating Shared Data

If multiple orders embed a copy of customer info and those copies are interpreted as **live** data, renaming the customer requires updating many places. Conversely, if it represents the name **at checkout time**, not updating past orders can be the correct behavior.

Therefore, before copying a field from a related entity into a parent entity, document:

1. Is this field a **historical snapshot**, a **derived cache/copy**, or **writable canonical data**?
2. Who has permission to update it and when must it synchronize?
3. If two copies diverge, which one is the authoritative source?
4. Do copies require regeneration, repair, or consistency checks?

## 8. Performance: Reading Together, Reading Separately, and Join Costs

Placing data side by side in one structure can make processing convenient, yet actual costs still depend on memory, network, storage engine, data size, and access patterns.

| Scenario | Where Nesting May Help | Where IDs May Help |
|---|---|---|
| Opening a course summary page with 10 small lessons | Titles and ordering are ready in a single logical read | Requires joins or extra lookups if only IDs are stored |
| Opening only one long lesson's content | May load unnecessary sibling data | Loads only the needed lesson |
| Thousands of learners enrolled in one course | No need to duplicate the whole course per enrollment | Each enrollment stores `courseId`, avoiding duplicated content |
| Multiple processes editing different lessons | Writing the whole aggregate can cause contention | Allows updating individual lessons independently |
| Scanning several fields sequentially in a hot loop | Check record layout and size | Can group data by column/ID, though random lookups also carry overhead |

### Watch Out for N+1 Queries

Example: fetching 100 enrollments, then calling the database 100 times to fetch the course title for each `courseId`. This is an **N+1 query** pattern; response latency typically degrades due to repeated I/O round-trips.

Remediation approaches include:

- Collect unique course IDs and load them in **one batch** via `WHERE course_id IN (...)` or equivalent.
- Use `JOIN` when appropriate and related data is needed in the same query.
- Read from a cache with explicit expiration and consistency policies.
- Duplicate only a small summary when justified by business or performance needs, with a defined update mechanism.

Using IDs does not mean accepting row-by-row queries; the data access layer must be designed around actual usage patterns.

### Connection to Memory Locality, ECS, and Batch Processing

When processing large datasets, an array of scattered nested objects in memory can force the CPU to chase many pointers. Organizing into contiguous arrays, Structure of Arrays (SoA), or an ECS can sometimes be more effective if the program repeatedly iterates over the same few fields.

However, **IDs in a business model do not automatically make data contiguous in RAM**. Optimizing requires profiling, understanding access patterns, and picking an appropriate layout. Batch processing and SIMD only pay off for operations that permit them, not as a reason to turn every relationship into IDs.

## 9. Trees, Graphs, and Cyclic Relationships

For tree-like data such as categories or menus, nesting children inside parents reflects the natural structure when depth and size are bounded. Difficult cases include:

- **Deep or huge trees:** serialization or recursion can consume excessive memory and hit depth limits.
- **Cross-links:** a node belonging to multiple groups causes full embedding to duplicate data.
- **Cyclic relationships:** person A references person B, and B references A; nesting full objects inside one another can cause non-terminating traversal.
- **Moving nodes:** editing tree structure may require updating a large subtree if full paths or nested structures are stored.

In graphs, using IDs to represent edges is usually clearer:

~~~json
{
  "nodes": [
    { "id": "a", "label": "Bài A" },
    { "id": "b", "label": "Bài B" },
    { "id": "c", "label": "Bài C" }
  ],
  "edges": [
    { "fromId": "a", "toId": "b" },
    { "fromId": "b", "toId": "c" },
    { "fromId": "c", "toId": "a" }
  ]
}
~~~

This graph contains a cycle. Storing `edges` by ID serializes cleanly, though traversal algorithms must track visited IDs and enforce appropriate work bounds. If business rules require an **acyclic dependency graph**, cycle-prevention validation is still needed; IDs alone do not enforce correctness.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Nesting full related objects inside every record | Massive data duplication; every edit must sync many copies | Reference independent entities by ID; keep snapshots only when meaningful |
| Keeping only IDs for every tiny attribute | Unnecessary joins, extra I/O, added complexity | Nest small child data sharing the same lifecycle and read together |
| Using array indexes as durable keys | Insertions or sorting break links | Use stable IDs and lookup tables when needed |
| Having both `childIds` and `parentId` without a canonical source | Both sides of the link can diverge | Pick one authoritative source or explicit sync/validation checks |
| Updating nested JSON without version locks | Concurrent requests overwrite each other's edits | Atomic version checks or conditional update operations |
| Checking ID existence in app code only before writing | Concurrent deletes/edits create dangling references | Database constraints, transactions, or proper consistency protocols |
| Assuming cached data is always fresh | Displays or acts on stale relationships | Define acceptable staleness, invalidation, and fallbacks |
| Embedding unbounded history inside parent records | Bloated size, slow reads/writes, hard pagination | Split history into separate records/events; keep summaries if needed |
| Deleting a parent and cascading to all children/references by default | Loses data with independent lifecycles or retention obligations | Classify ownership; pick restrict, cascade, tombstone, or snapshot |
| Equating JSON shape with database schema | Design gets locked into a single storage engine | Separate logical model from physical storage mapping |

## 11. Selection Workflow for a New Relationship

**Step 1 — State the semantics.** Describe how the two entities relate, which has an independent lifecycle, and who owns what.

**Step 2 — List invariants.** Define uniqueness, cardinality, mandatory links, existence rules, lifecycle, and deletion conditions.

**Step 3 — Catalog access patterns.** Who reads the relationship, in which direction, how many items are needed, whether pagination applies, and how concurrent writes happen.

**Step 4 — Estimate scale.** Average/peak element counts, item size, growth rate, and handling of unexpected extremes.

**Step 5 — Choose logical representation.** Nest values owned by the parent and accessed together; use IDs for independent entities or many-to-many links; if a snapshot is needed, name and version it clearly.

**Step 6 — Design update mechanics.** Concurrency control, transactions, unique/foreign keys, derived-data sync, and deletion policies.

**Step 7 — Map to storage.** Choose tables, documents, indexes, memory layouts, and batch/join strategies without altering business semantics.

**Step 8 — Test and measure.** Test broken references, duplicate updates, deletions, pagination, N+1 queries, and latency/size under representative workloads.

### Quick Decision Matrix

| Question | If the Answer Is "Yes" |
|---|---|
| Does the child exist only with the parent and have strictly bounded size? | Consider nesting |
| Is the small child portion always read together with the parent? | Consider nesting or summary projections |
| Can the child have multiple parents, be shared, or have its own lifecycle? | Prefer linking by ID |
| Is the child set very large or in need of independent pagination/queries? | Prefer separate records and ID references |
| Must information stay as it was at transaction time even if the source changes? | Use a semantically named business snapshot |
| Must multiple entities update together to preserve invariants? | Design transactions/consistency protocols, regardless of representation |

## 12. Practice Exercises

### Exercise A — Shopping Carts and Products

A cart has multiple line items. Each line holds `productId`, quantity, and unit price at checkout. Explain:

1. Why can line items be nested inside the cart?
2. Why should the full product catalog be referenced by `productId`?
3. Should unit price in a finalized order be treated as live data or a snapshot?
4. If a cart has tens of thousands of lines, how would you change the representation or pagination?

**Pass Criteria:** distinguishes ownership, independent-entity IDs, and historical snapshots; does not depend on picking SQL vs. a document store.

### Exercise B — Lessons and Learner Progress

A lesson has content, practice questions, and millions of learner progress records. Design at least two data types: `Lesson` and `LearningProgress`.

**Hint:** content can belong to the lesson; progress is data for each learner–lesson pair and must be queried/updated independently. Add IDs, uniqueness invariants, and an example query for "get a learner's progress in a course."

**Pass Criteria:** does not duplicate full lesson content into every progress record; includes a batch loading strategy to avoid N+1.

### Exercise C — Deletion and Dangling References

Given `Enrollment` referencing `Course`, list what happens when a course is hidden, closed for enrollment, soft-deleted, or hard-deleted. Write decisions for each state: can history be viewed, are new enrollments allowed, and should existing enrollments be deleted?

**Pass Criteria:** deletion policy reflects business rules and preserves required records; includes detection for unresolvable references.

### Exercise D — Graph Data

Given lessons with `prerequisiteLessonIds`, design a function checking that IDs exist and form no cycles while bounding visited node counts. Test with links A → B, B → C, C → A.

**Pass Criteria:** understands why IDs can represent cycles yet do not automatically verify an "acyclic" invariant.

## 13. Self-Assessment Checklist

- [ ] Relationships are described in business terms before choosing tables, JSON, or storage tech.
- [ ] Ownership and lifecycle of each entity are clearly defined.
- [ ] Link counts, size bounds, and growth over time are documented.
- [ ] IDs have uniqueness scopes, stability, non-reuse policies, and access checks.
- [ ] Live data references are distinguished from historical snapshots and derived copies.
- [ ] Strategies exist for dangling references, deletions, and relationship changes.
- [ ] Concurrent updates and cross-entity invariants have appropriate enforcement mechanisms.
- [ ] Batch reads, joins, or caches are planned to avoid N+1 where needed.
- [ ] Data contracts are validated at boundaries; not relying solely on static types.
- [ ] Layout/memory optimizations are decided solely from access patterns and measurements.

## Conclusion

**Nesting** fits when child data truly belongs to the parent, shares the parent's lifecycle, has manageable scale, and is normally processed together. **Linking by identifier** fits when entities exist independently, are shared, grow large, or are accessed and updated differently. Many good systems use both within the same model.

Always ask **what the data represents, who owns it, how it changes, and which invariants must hold** before choosing between nesting and ID references. Only then select storage formats, loading strategies, and optimizations for locality, batch processing, or ECS if workloads genuinely warrant them.
