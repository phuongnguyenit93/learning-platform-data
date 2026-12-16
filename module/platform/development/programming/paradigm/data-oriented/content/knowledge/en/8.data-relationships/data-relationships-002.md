# Nested Data vs. Normalized Record Collections

In **DATA_ORIENTED_PROGRAMMING**, deciding whether one object directly embeds another or merely holds a **reference key** to a separate record is a critical design choice. Both represent the same business relationship, yet lead to very different read paths, update mechanisms, consistency checks, and memory layouts. This decision impacts your ability to separate processing from data, minimize mutable state, and state explicit contracts.

This lesson belongs to the **Data Relationships** chapter and focuses on two representations: **nested/embedded representation** and **normalized record collections**. We use a learning platform with students, courses, and enrollments to illustrate one-to-many and many-to-many relationships, avoiding inconsistent updates, data transformations, and trade-offs regarding access patterns, memory, batch processing, ECS, and SIMD.

## 1. Learning Outcomes

After this lesson, you can:

- Identify **one-to-one**, **one-to-many**, and **many-to-many** relationships in data, determining which entities have independent identity.
- Compare the costs and invariants of nested representations versus collections of records linked by ID.
- Design contracts covering **primary keys**, **foreign/reference keys**, **composite keys**, ordering rules, and update/deletion policies.
- Write transformations from nested data into normalized records without mutating inputs; detect duplicate keys or conflicting data.
- Build a nested *view* for display from normalized data; avoid unnecessary repeated lookups.
- Choose a representation based on actual access patterns and measure costs before optimizing memory layout, batching, or SIMD.

## 2. Starting Example: Students Enrolling in Courses

A student can enroll in many courses; a course can have many students. Learning progress belongs to the **student–course pair**, while the course title is shared information across all students.

An API response tailored for a student list screen might **nest** courses inside each student:

```json
[
  {
    "studentId": "S-01",
    "name": "An",
    "enrollments": [
      {
        "course": { "courseId": "C-TS", "title": "TypeScript" },
        "progressPercent": 80
      },
      {
        "course": { "courseId": "C-DOP", "title": "Data-Oriented Programming" },
        "progressPercent": 20
      }
    ]
  },
  {
    "studentId": "S-02",
    "name": "Binh",
    "enrollments": [
      {
        "course": { "courseId": "C-TS", "title": "TypeScript" },
        "progressPercent": 40
      }
    ]
  }
]
```

This shape is convenient for UI rendering: grab a student and iterate over `enrollments` to display courses and progress. However, information for course `C-TS` appears twice. If the course title changes, the two copies can diverge if one update path misses a record.

That does not mean nesting data is always wrong. If child data **belongs exclusively to a parent**, shares the parent's lifecycle, and is usually read together with the parent, nesting can be a simple and efficient design. Problems arise when an entity **has an independent identity, lifecycle, or update source**, yet gets duplicated across multiple places.

## 3. Normalized Representation: Separating Entities and Links

We can store the same business state using three record collections:

**Students**

| studentId | name |
| --- | --- |
| S-01 | An |
| S-02 | Binh |

**Courses**

| courseId | title |
| --- | --- |
| C-TS | TypeScript |
| C-DOP | Data-Oriented Programming |

**Enrollments**

| studentId | courseId | progressPercent |
| --- | --- | ---: |
| S-01 | C-TS | 80 |
| S-01 | C-DOP | 20 |
| S-02 | C-TS | 40 |

Each course has a single shared descriptor record; the join collection `Enrollments` holds attributes of the **relationship**. The logical key for an enrollment in this example is `(studentId, courseId)`, because the system specifies that each student has only one active progress record per course. If business rules allow retaking a course multiple times, you must add `attemptId`, `enrollmentId`, or another discriminator field and adjust duplicate rules.

```mermaid
flowchart LR
    S["Students<br/>studentId, name"]
    E["Enrollments<br/>studentId, courseId, progressPercent"]
    C["Courses<br/>courseId, title"]
    S -->|"1 student has many links"| E
    C -->|"1 course has many links"| E
```

In this representation, `studentId` and `courseId` in `Enrollments` are **logical references** to records in the corresponding collections. From these collections, we can construct a nested view for a screen, compute learner counts per course, or find all courses a student enrolled in without duplicating course metadata in every enrollment.

**Terminology note:** "normalizing into record collections" in data modeling is the idea of separating entities and links to reduce duplicated information. It relates to *database normalization*, though it does not automatically imply satisfying all relational normal forms such as 1NF, 2NF, 3NF, or BCNF. Concluding strictly under relational theory requires analyzing **functional dependencies** and specific schema constraints.

## 4. Four Contract Decisions Before Choosing Storage

### 4.1. Identity: What Has a Stable ID?

If `Course` has an independent ID and is referenced by many students, it fits as a separate entity. Having the same display name is not enough to prove two courses are the same: two courses can share a name while having distinct IDs. Conversely, an `Address` object representing only the shipping address *at order placement time* should likely be snapshotted and nested into the order, because changing the customer's current address **must not** alter past orders.

### 4.2. Ownership and Lifecycle

Who creates, updates, or deletes a record? An annotation existing only inside a single document may be owned by that document. However, `Course` data can be updated by an administrator independently of students. If two places both edit copies of content, a synchronization mechanism is needed; instead, you can designate a single authoritative update source.

### 4.3. Relationship Invariants

For the three collections in our example:

1. Each `studentId` appears at most once in `Students`.
2. Each `courseId` appears at most once in `Courses`.
3. Each pair `(studentId, courseId)` appears at most once in `Enrollments`.
4. Every enrollment must point to **an existing student and course** within the same snapshot.
5. `progressPercent` is a finite number in the range `0–100`; this example allows fractional values.

Without condition 4, we get a **dangling reference** and cannot reliably reconstruct views.

### 4.4. Is Ordering Part of the Data?

A many-to-many relationship does not inherently have a "first item" order. If the UI needs to display courses in enrollment order, the contract must explicitly store `enrolledAt` or `position`. If only a deterministic order by ID is needed, the view-building step can sort by ID. **Map insertion order, SQL query order without ORDER BY, or record placement on disk** do not substitute for business ordering rules.

## 5. Advantages and Costs of Both Representations

| Criterion | Nested Data | Normalized Record Collections |
| --- | --- | --- |
| Reading a full object with child data | Often convenient, fewer join steps | Requires looking up/joining related records or building a view |
| Information referenced by multiple objects | May be duplicated across many places | Shared information typically has one record per ID |
| Updating shared metadata | Must decide whether to update all copies or accept snapshots | Update one shared record; readers see the new data |
| Integrity checks | Tree relationships are often reflected via parent–child structure | Requires checking keys, references, and deletion behavior |
| Getting all students in a course | May require scanning many student trees | Can build an index by `courseId` or run a join query |
| Syncing via API | Self-contained, convenient for a UI-oriented response | Flexible for syncing changes per individual entity |
| Size and locality | Can be contiguous when stored per object; may also duplicate metadata | Reduces duplication but adds IDs, indexes, and joins; locality depends on layout |
| Update rules | A singly owned tree is easy to update consistently | Must coordinate multiple collections when changing relationships |

**Neither nesting nor normalizing inherently determines speed.** Both designs can have vastly different costs depending on workload: reading one order with 5 line items differs from updating the title of a course taken by millions of learners; choose based on access frequency, size, and consistency requirements, then measure.

## 6. TypeScript: Defining Types for Both Representations

This example uses student data that has already undergone **shape validation at the boundary**. `studentId`, `courseId`, `name`, and `title` are assumed to be valid strings with codes normalized into technical identifiers; `progressPercent` is range-checked during transformation. Course titles are uniform attributes within **a single catalog snapshot**. If ingesting records from multiple catalog versions, include the version in the contract or select the authoritative snapshot before normalizing.

```ts
type NestedCourse = Readonly<{
  courseId: string;
  title: string;
}>;

type NestedEnrollment = Readonly<{
  course: NestedCourse;
  progressPercent: number;
}>;

type NestedStudent = Readonly<{
  studentId: string;
  name: string;
  enrollments: readonly NestedEnrollment[];
}>;

type StudentRow = Readonly<{
  studentId: string;
  name: string;
}>;

type CourseRow = Readonly<{
  courseId: string;
  title: string;
}>;

type EnrollmentRow = Readonly<{
  studentId: string;
  courseId: string;
  progressPercent: number;
}>;

type NormalizedData = Readonly<{
  students: readonly StudentRow[];
  courses: readonly CourseRow[];
  enrollments: readonly EnrollmentRow[];
}>;

type NormalizeError = Readonly<{
  code:
    | "DUPLICATE_STUDENT"
    | "CONFLICTING_COURSE"
    | "DUPLICATE_ENROLLMENT"
    | "INVALID_PROGRESS";
  studentId: string;
  courseId?: string;
}>;

type NormalizeResult =
  | Readonly<{ ok: true; value: NormalizedData }>
  | Readonly<{ ok: false; error: NormalizeError }>;
```

Static types describe the **communication contract**; they do not automatically guarantee that JSON received over the network matches the structure. An adapter must read inputs as `unknown` and validate fields, arrays, and ID strings before constructing `NestedStudent`. Casting with `as NestedStudent[]` does not replace decoding. Relational constraints such as duplicate keys or conflicting metadata are handled in the subsequent step.

## 7. Transforming Nested Data into Record Collections

The `normalizeStudents` function below neither writes to a database nor mutates source data. It produces new record collections in a single pass, checks for duplicate keys, and detects when the same `courseId` has different titles. So that output does not depend on input arrival order for valid data, the three result collections are sorted by technical ID; for ASCII-normalized IDs, `<`/`>` comparison provides a deterministic order.

```ts
function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function normalizeStudents(
  input: readonly NestedStudent[]
): NormalizeResult {
  const students: StudentRow[] = [];
  const coursesById = new Map<string, CourseRow>();
  const enrollments: EnrollmentRow[] = [];
  const seenStudentIds = new Set<string>();

  for (const student of input) {
    if (seenStudentIds.has(student.studentId)) {
      return {
        ok: false,
        error: {
          code: "DUPLICATE_STUDENT",
          studentId: student.studentId,
        },
      };
    }
    seenStudentIds.add(student.studentId);
    students.push({
      studentId: student.studentId,
      name: student.name,
    });

    const seenCoursesForStudent = new Set<string>();

    for (const enrollment of student.enrollments) {
      const course = enrollment.course;
      const courseId = course.courseId;

      if (seenCoursesForStudent.has(courseId)) {
        return {
          ok: false,
          error: {
            code: "DUPLICATE_ENROLLMENT",
            studentId: student.studentId,
            courseId,
          },
        };
      }
      seenCoursesForStudent.add(courseId);

      if (
        !Number.isFinite(enrollment.progressPercent) ||
        enrollment.progressPercent < 0 ||
        enrollment.progressPercent > 100
      ) {
        return {
          ok: false,
          error: {
            code: "INVALID_PROGRESS",
            studentId: student.studentId,
            courseId,
          },
        };
      }

      const knownCourse = coursesById.get(courseId);
      if (knownCourse !== undefined && knownCourse.title !== course.title) {
        return {
          ok: false,
          error: {
            code: "CONFLICTING_COURSE",
            studentId: student.studentId,
            courseId,
          },
        };
      }
      if (knownCourse === undefined) {
        coursesById.set(courseId, {
          courseId,
          title: course.title,
        });
      }

      enrollments.push({
        studentId: student.studentId,
        courseId,
        progressPercent: enrollment.progressPercent,
      });
    }
  }

  // Only sort local arrays created by this function.
  students.sort((a, b) => compareId(a.studentId, b.studentId));
  const courses = [...coursesById.values()].sort(
    (a, b) => compareId(a.courseId, b.courseId)
  );
  enrollments.sort(
    (a, b) =>
      compareId(a.studentId, b.studentId) ||
      compareId(a.courseId, b.courseId)
  );

  return {
    ok: true,
    value: { students, courses, enrollments },
  };
}
```

Usage example with structurally validated data:

```ts
const nested: readonly NestedStudent[] = [
  {
    studentId: "S-01",
    name: "An",
    enrollments: [
      {
        course: { courseId: "C-TS", title: "TypeScript" },
        progressPercent: 80,
      },
      {
        course: {
          courseId: "C-DOP",
          title: "Data-Oriented Programming",
        },
        progressPercent: 20,
      },
    ],
  },
  {
    studentId: "S-02",
    name: "Binh",
    enrollments: [
      {
        course: { courseId: "C-TS", title: "TypeScript" },
        progressPercent: 40,
      },
    ],
  },
];

const normalized = normalizeStudents(nested);
if (normalized.ok) {
  console.log(normalized.value.students.length);    // 2
  console.log(normalized.value.courses.length);     // 2
  console.log(normalized.value.enrollments.length); // 3
}
```

If a student enrolls in `C-TS` twice, the transformation returns `DUPLICATE_ENROLLMENT`. If `C-TS` appears under two students with conflicting titles, the result is `CONFLICTING_COURSE`, instead of silently picking the title seen first. If business rules genuinely allow metadata records to differ over time, the contract must be extended with `catalogVersion` or a course version; avoid using an unversioned `title` field without temporal context.

The arrays and records in the result are **fresh values** containing only `string` and `number`; they share no object references with the input. However, `Readonly` in TypeScript only restricts assignment at type-check time; the resulting arrays and objects are **not runtime-frozen**. If multiple consumers share `NormalizedData` and runtime immutability must be enforced, apply explicit ownership, defensive copying, or deep freezing at each structural level.

## 8. Building a Nested View from Record Collections: Joining Properly

For a single-student screen, we often want to turn normalized data back into a nested form. If each enrollment line scans all of `courses`, cost grows rapidly as courses and enrollments increase. Building **temporary indexes** from the available collections makes lookups much faster:

```ts
type StudentView = Readonly<{
  studentId: string;
  name: string;
  enrollments: readonly Readonly<{
    course: CourseRow;
    progressPercent: number;
  }>[];
}>;

function buildStudentViews(data: NormalizedData): StudentView[] {
  const courseById = new Map(
    data.courses.map((course) => [course.courseId, course] as const)
  );

  const enrollmentsByStudent = new Map<string, EnrollmentRow[]>();
  for (const enrollment of data.enrollments) {
    const group = enrollmentsByStudent.get(enrollment.studentId) ?? [];
    group.push(enrollment);
    enrollmentsByStudent.set(enrollment.studentId, group);
  }

  return data.students.map((student) => {
    const rows = enrollmentsByStudent.get(student.studentId) ?? [];
    const details = rows.map((row) => {
      const course = courseById.get(row.courseId);
      if (course === undefined) {
        // Snapshot referential invariant violated.
        throw new Error("Missing course: " + row.courseId);
      }
      return {
        course: { courseId: course.courseId, title: course.title },
        progressPercent: row.progressPercent,
      };
    });

    return {
      studentId: student.studentId,
      name: student.name,
      enrollments: details,
    };
  });
}

if (normalized.ok) {
  const views = buildStudentViews(normalized.value);
  console.log(views[0].studentId); // "S-01" with sample data
  console.log(views[0].enrollments.length); // 2
}
```

Assuming valid IDs and complete references, `buildStudentViews` purely transforms data; it does not call a storage repository or HTTP API. Output `CourseRow` objects are copied by value so the view does not accidentally retain a mutable object reference from the input collection. If records have deeper nesting, mutable nested fields must also be accounted for.

Algorithmically, building indexes and assembling views typically takes **O(S + C + E)** expected time with hash maps, where `S` is students, `C` is courses, and `E` is enrollments. When building a view for just *one student*, you can reuse an `enrollmentsByStudentId` index maintained alongside the snapshot instead of rebuilding indexes every time. However, if an index acts as a long-lived cache, it must have an explicit contract for **refreshing or invalidating** when data changes.

One important point: `normalizeStudents` only reconstructs courses that **appear in the passed-in nested payload**. If the catalog contains courses with no enrolled students yet, those courses will **not automatically appear** in `courses`. This is **extraction from a view**, not a default replacement for the full catalog store. To normalize overall system state, fetch from the authoritative source for each collection.

## 9. Updates, Deletions, and Referential Integrity

Suppose an administrator renames `C-TS` to "Advanced TypeScript":

- **Nested representation:** if the title inside enrollment is a copy meant to reflect **current metadata**, all copies must be found and updated. If it is defined as a historical snapshot, it **must not** be updated.
- **Normalized representation:** edit the single `CourseRow` record with `courseId = C-TS`. Views rebuilt from the new snapshot will show the updated title.

For An's progress in `C-TS`, both representations have a field belonging to the **relationship**. In normalized form, the update targets the exact `(S-01, C-TS)` pair; in nested form, it locates the corresponding enrollment in the student's tree.

Deleting data requires concrete policies:

| Action | Questions to Settle |
| --- | --- |
| Delete student | Delete related enrollments, reject deletion, or archive history via another mechanism? |
| Delete course | Is deletion allowed while students are enrolled? Use soft delete or retain reporting snapshots? |
| Delete enrollment | Delete only the relationship or also the course record? Typically deleting a link **does not delete** a shared entity |
| Update ID | Are ID changes allowed? If so, how are all references updated within the same transaction? |

In relational databases, **primary keys**, **unique constraints**, **foreign keys**, and **transactions** can enforce many invariants. In memory, indexes must stay synchronized with record collections; under concurrent updates, you need atomic snapshot publication or appropriate synchronization. Checking before writing alone **does not guarantee** another transaction hasn't altered the data in between.

## 10. Hybrid Pattern: Normalize to Manage, Nest to Exchange

You do not need to force the entire system into a single shape:

1. **Source of truth:** store shared entities by ID and links as separate records; enforce key/relationship constraints.
2. **Business processing:** execute transformations over collections or suitable indexes with clear inputs/outputs and no direct I/O inside pure computation functions.
3. **View/DTO:** intentionally construct nested payloads for screens or API responses; specify which point-in-time snapshot the data represents, which fields are included, and what ordering applies.
4. **Cache:** store pre-rendered views only when measurements prove it necessary; attach versions or invalidation policies so stale info is not mistaken for current.

```mermaid
flowchart LR
    A["Data Source<br/>Students / Courses / Enrollments"] --> B["Take snapshot + index"]
    B --> C["Transformations<br/>join / group / filter"]
    C --> D["Nested view for UI/API"]
    B --> E["Per-course statistics"]
    B --> F["Batch processing"]
```

This is often a pragmatic design: **internally**, prioritize entity contracts and integrity; **at boundaries**, prioritize formats convenient for specific consumers. Exchanging nested JSON does not force data to be stored nested on disk. Likewise, storing data in normalized tables does not force every caller to issue dozens of separate queries to join data.

### Avoiding the N+1 Problem When Fetching from Services or Databases

A pure view-building function joins collections **already in memory** very efficiently. However, looping over 1,000 enrollments and calling the database/API to fetch each `Course` individually can trigger 1,000 extra I/O round trips — the **N+1 query problem**. The fix is to batch-load related keys, perform joins in an appropriate query, or cache with explicit policies, then pass the data into the transformation. Separating I/O from joining makes this cost visible and controllable.

## 11. Performance: Logical Relationship Model vs. Physical Layout

Normalization is a decision about **identity, references, and avoiding duplicated information**; AoS (*array of structures*) and SoA (*structure of arrays*) are decisions about **in-memory data layout**. The two axes are related but not identical.

For example, `Enrollments` can be stored as:

```ts
// AoS: each row contains all fields
const enrollmentsAoS = [
  { studentId: "S-01", courseId: "C-TS", progressPercent: 80 },
  { studentId: "S-02", courseId: "C-TS", progressPercent: 40 },
];

// SoA: columns sharing an index represent one row
const enrollmentColumns = {
  studentIds: ["S-01", "S-02"],
  courseIds: ["C-TS", "C-TS"],
  progressPercents: new Float64Array([80, 40]),
};
```

SoA can be advantageous when scanning only `progressPercent` to compute averages or filter by threshold, since numeric values sit contiguously. However, if operations traverse relationships via `studentId` and `courseId`, indexes or ID-mapping structures are what matter most. Converting between AoS and SoA has overhead; a layout optimal for one tight loop is not necessarily optimal for every query.

**Batch processing:** group course and enrollment fetches into a small number of I/O calls instead of fetching one record at a time; use key indexes to avoid rescanning all data on every step.

**ECS (Entity Component System):** the same principle of separating entities and related data can aid ID-based access, though ECS usually optimizes grouping and scanning *components* to run systems quickly; **it is not a direct equivalent of database normalization**. When choosing component representations, evaluate common queries and the cost of moving entities between groups.

**SIMD:** arithmetic operations on uniform numeric arrays can be vectorized, such as computing progress across a batch of enrollments. However, joining relationships by string IDs, querying hash maps, or handling errors does not automatically gain SIMD speedups simply because data is normalized.

**Measurement:** compare designs on realistic workloads via query latency, I/O count, storage bytes, metadata copy counts, index overhead, allocated bytes, GC, cache misses, and p95/p99 latency. An approach that eliminates duplication yet slows down the most frequent read view may be unsuitable; conversely, nesting shared entities into millions of records incurs heavy update and memory costs.

## 12. Testing Against Relationship Invariants

Test both **output shape** and **relationship semantics**:

| Scenario | Expected Outcome |
| --- | --- |
| Two students enroll in `C-TS` with the same title | One `CourseRow`, two `EnrollmentRow` records with different students |
| One student appears twice in input | `DUPLICATE_STUDENT` |
| One student has two enrollments for the same `courseId` | `DUPLICATE_ENROLLMENT` |
| Two records share `courseId` but have different `title` | `CONFLICTING_COURSE`, do not pick based on input order |
| `progressPercent = -1`, `101`, `NaN`, or `Infinity` | `INVALID_PROGRESS` |
| Two valid inputs with the same records in different orders | Identical output collections in the published order |
| Caller mutates input array objects after transformation | Produced output remains unchanged |
| Enrollment references a course absent from `Courses` when building view | Detected as a referential invariant violation |
| A course has no enrolled students yet | Included in `Courses` only if provided by the catalog source; never fabricated from student views |

Useful properties for property-based/generated tests:

- IDs within `students` and within `courses` do not duplicate **within each collection**.
- Every key pair in `enrollments` is unique; every referenced ID has a matching record.
- Total enrollment count across valid input equals the output `enrollments` record count.
- Converting `nested → normalized → student views` preserves **business relationships and progress**; ordering may change per published policy, and unrelated metadata must not be added.
- Normalization does not mutate input; calling it again on the same stabilized snapshot yields equivalent values.

Note: *round-trip* tests do not guarantee byte-for-byte restoration of the original JSON. If normalization sorts by ID, drops unused fields, or normalizes strings at boundaries, structural formatting may differ while **contract semantics** are preserved.

## 13. Common Mistakes

1. **Nesting every entity that has an independent ID:** causes data duplication, skewed updates, and difficult reverse-relationship lookups.
2. **Splitting every field into its own collection:** leads to excessive joins and complex contracts even when child data belongs to one parent and is always read with it.
3. **Confusing IDs with display names:** names can collide or change; identifiers need stability rules matching the domain.
4. **Skipping dangling-reference checks:** enrollments pointing to missing students/courses cause view failures or force guessing data.
5. **Forgetting composite keys on relationships:** in many-to-many links, duplicate ID pairs can slip in without unique constraints or equivalent checks.
6. **Assuming record order is guaranteed:** relationship sets have no business order unless the contract stores or computes it.
7. **Mixing historical snapshots with current metadata:** changing a course title should not necessarily alter the title recorded on an old certificate; decide semantics upfront.
8. **Sharing mutable Maps/indexes without lifecycle management:** indexes can drift out of sync with collections after updates; rebuild from snapshots or update atomically.
9. **Creating N+1 queries when building views:** in-memory joins do not automatically ensure efficient I/O; batch-load source data.
10. **Conflating logical normalization with CPU-optimal layouts:** normalization reduces duplication whereas SoA/AoS, batching, and SIMD depend on hot algorithms and measurements.

## 14. Practice Exercises

A project management app has `Projects`, `Members`, and `Assignments`; a member can join multiple projects, and each assignment has `role` and `joinedAt`.

1. Write a JSON payload **nested by project** with at least two projects where one member participates in both. Identify which data is duplicated and whether it represents current metadata or a historical snapshot.
2. Convert it to three record collections, assigning primary keys to projects/members and a composite key to assignments. Specify whether a member can hold multiple roles within the same project.
3. Design `normalizeProjects(input)` returning success or structured errors for duplicate IDs, conflicting member metadata, or duplicate assignment keys.
4. Design `buildProjectView(projectId, records)` using indexes to retrieve members and roles. Define display order and missing-reference handling.
5. Give examples of updating a member's name, leaving a project, and deleting a project; describe the invariants that must hold across collection updates.
6. With 1 million assignments, propose two access patterns to benchmark (e.g., listing members of a project and counting projects per member). Compare ID-based indexes against sequential scans, and state when SoA/batching is worth considering.

**Self-check:** nested and normalized representations must express the same chosen business rules. If an entity has a shared identity, decide where authoritative data is managed; if a field belongs to the relationship itself, attach it to the appropriate link. Invariants covering IDs, references, ordering, and lifecycles are part of the contract.

**Takeaway:** nesting data makes a view self-contained and easy to read; normalizing into record collections cleanly represents shared entities and many-to-many relationships. Separating the relationship model from joins and I/O makes systems easier to test, while choosing the right layout, indexes, and batching must rely on actual access patterns and measurements.
