# Data Models Independent of the Operations That Use Them

In **Data-Oriented Programming (DOP)**, data is treated as the explicit input and output of processing operations. An important design decision is to build a **data model that has its own meaning**, independent of which functions, screens, or workflows currently use it. When designed this way, a dataset can be used for validation, computation, aggregation, persistence, or display without forcing those operations to be implemented inside the data structure itself.

This topic belongs to the chapter **Separating Data and Processing**. It is the foundation for writing understandable programs, reducing mutable state, testing each transformation independently, and, when needed, changing how data is organized for batch processing, memory locality, ECS, or SIMD. Those performance techniques are optional choices, not prerequisites for an independent data model.

## 1. What Does "Independent" Mean?

Suppose a learning progress record contains a learner ID, course ID, lesson ID, and completion status. The same record can be used by multiple requirements:

- The learner UI displays completed lessons.
- The system checks eligibility for issuing a certificate.
- The analytics team aggregates completion rates by course.
- A background job exports reports or synchronizes data to another service.

The **data model** answers: *What is this data, what fields does it contain, and what are the meaning and constraints of each field?* **Processing operations** answer: *Given this data, what needs to be computed or what result should be produced?* The **integration layer** answers: *How does data enter and leave over HTTP, SQL, files, or queues?*

An independent model has these characteristics:

1. **Represents domain concepts:** the `lessonId` field represents a lesson's identity, not the column name of a specific screen.
2. **Not tied to a single operation:** adding a progress-calculation feature does not require adding methods to each record.
3. **Has an explicit contract:** readers know the types, units, valid value sets, and invariants to maintain.
4. **Can cross multiple boundaries:** data can be mapped from a database to an in-memory structure and then to an API DTO without business logic depending on the transport mechanism.
5. **Easy to reason about and test:** sample data can be passed into a processing function and compared against the expected output.

"Independent" **does not mean having no relationship with processing operations**. The model still needs to be designed around domain needs and actual access patterns. Nor does it mean ignoring constraints, authorization, or data lifecycle; those rules must be enforced at the appropriate place.

## 2. Running Example: Learning Progress Data

An online learning platform needs to store **the current status of each lesson for each learner**. Let us start with pure data types in TypeScript:

```ts
type LessonStatus = "not_started" | "in_progress" | "completed";

type LessonProgress = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: LessonStatus;
  updatedAtIso: string; // Update timestamp, UTC ISO 8601
}>;

const progress: readonly LessonProgress[] = [
  {
    learnerId: "learner-01",
    courseId: "course-dop",
    lessonId: "lesson-01",
    status: "completed",
    updatedAtIso: "2026-12-01T09:00:00Z"
  },
  {
    learnerId: "learner-01",
    courseId: "course-dop",
    lessonId: "lesson-02",
    status: "in_progress",
    updatedAtIso: "2026-12-02T09:00:00Z"
  }
];
```

Each element describes **a status at a point in time**, containing no `display()`, `save()`, `sendNotification()`, or `calculateCompletion()` methods. The `LessonProgress` type does not need to know who will read it. This is a deliberate design choice: data and the behavior that consumes it are described separately.

### A Data Contract Needs to State More Than TypeScript Types

| Component | Meaning and rules |
|---|---|
| `learnerId`, `courseId`, `lessonId` | Non-empty identifiers; the tuple `(learnerId, courseId, lessonId)` is the unique key of a **current-status record**. |
| `status` | Accepts only `not_started`, `in_progress`, or `completed`. |
| `updatedAtIso` | Update timestamp following an agreed time standard; this example uses UTC ISO 8601 strings. |
| Record collection | No two current-status records share the same key; records belong to valid learners, courses, and lessons. |

The uniqueness constraint is part of the **dataset-level contract**, which cannot be expressed solely through the type of an individual object. In real implementations, database unique keys and input validation can be used. *Historical event* data (where each status transition is an event) will have a different model; it should not be mixed with a current-state snapshot.

`Readonly<T>` and `readonly T[]` prevent certain reassignments during type checking, but **do not automatically make data immutable at runtime**, do not validate external JSON, and do not prevent every kind of deep mutation. If runtime immutability is required, references must be controlled, copied, or protected with appropriate guards.

## 3. Writing Operations as Separate Functions

With the data structure defined, operations can take and return explicit values. For example, a function that counts completed lessons and a function that builds a status list for the UI share the same `LessonProgress` type:

```ts
function countCompleted(
  rows: readonly LessonProgress[],
  learnerId: string,
  courseId: string
): number {
  return rows.filter(
    row =>
      row.learnerId === learnerId &&
      row.courseId === courseId &&
      row.status === "completed"
  ).length;
}

function lessonStatesForLearner(
  rows: readonly LessonProgress[],
  learnerId: string,
  courseId: string
): ReadonlyArray<Readonly<{ lessonId: string; status: LessonStatus }>> {
  return rows
    .filter(row => row.learnerId === learnerId && row.courseId === courseId)
    .map(row => ({ lessonId: row.lessonId, status: row.status }));
}

console.log(countCompleted(progress, "learner-01", "course-dop"));
// 1

console.log(lessonStatesForLearner(progress, "learner-01", "course-dop"));
// [{ lessonId: 'lesson-01', status: 'completed' },
//  { lessonId: 'lesson-02', status: 'in_progress' }]
```

The two functions do not depend on each other, do not require extending a `LessonProgress` class with new methods, and do not mutate the input array. To add an operation that counts in-progress lessons, you can add **a new function** with the same data contract.

This is also why pure processing functions are convenient to test: there is no need to spin up a database or mock a browser just to prove that two sample records contain exactly one completed lesson.

### Update Operations Can Also Be Expressed Explicitly

An operation that changes progress does not have to mutate a shared record in place. It can take old data and return **a new value**:

```ts
type ProgressKey = Pick<
  LessonProgress,
  "learnerId" | "courseId" | "lessonId"
>;

function sameKey(row: LessonProgress, key: ProgressKey): boolean {
  return row.learnerId === key.learnerId &&
    row.courseId === key.courseId &&
    row.lessonId === key.lessonId;
}

function markCompleted(
  rows: readonly LessonProgress[],
  key: ProgressKey,
  updatedAtIso: string
): readonly LessonProgress[] {
  const completed: LessonProgress = {
    ...key,
    status: "completed",
    updatedAtIso
  };

  const exists = rows.some(row => sameKey(row, key));

  return exists
    ? rows.map(row => sameKey(row, key) ? completed : row)
    : [...rows, completed];
}

const updated = markCompleted(
  progress,
  { learnerId: "learner-01", courseId: "course-dop", lessonId: "lesson-02" },
  "2026-12-03T10:00:00Z"
);

console.log(countCompleted(updated, "learner-01", "course-dop")); // 2
console.log(countCompleted(progress, "learner-01", "course-dop")); // 1
```

The `markCompleted` function does not call `Date.now()` and does not write directly to a data store; the update timestamp is **passed in via a parameter**, so the same inputs produce the same output. The input array remains unchanged. The function assumes the record collection already satisfies the uniqueness constraint stated above; if duplicate keys exist from an external source, errors must be handled or normalized beforehand.

Creating a new array helps limit the blast radius of a change. However, copying arrays has a cost proportional to data size; when processing large batches, locally owned memory regions and controlled in-place updates can be used once performance requirements are proven.

## 4. Separating the Model from Databases, APIs, and UI

A common design mistake is using the raw **storage format** or **display format** directly as the shared model across every layer. For example, a SQL column might be named `learner_id`, whereas a public API might expect `learnerId` and return only a subset of fields. If business logic accesses SQL column names or knows HTML page structure, it becomes coupled to the technical details of its consumers.

We can arrange the boundaries as follows:

```mermaid
flowchart TD
    DB[(Database)] --> A[Map and validate data]
    API[HTTP / messages] --> A
    A --> M[LessonProgress: domain contract]
    M --> F1[Count completed lessons]
    M --> F2[Update progress]
    M --> F3[Aggregate reports]
    F1 --> OUT[Format result for consumer]
    F2 --> OUT
    F3 --> OUT
    OUT --> UI[UI / API]
    OUT --> S[Persist state via adapter]
```

The diagram illustrates a **conceptual flow**, not a requirement that every computation must read from both sources or that every result must be written back to the database. In an actual workflow, the orchestration layer selects the needed task, calls the functions, and coordinates side effects.

Example of mapping a validated row from the database to the shared model:

```ts
type ValidatedProgressRow = Readonly<{
  learner_id: string;
  course_id: string;
  lesson_id: string;
  state: LessonStatus;
  updated_at_iso: string;
}>;

function fromDatabaseRow(row: ValidatedProgressRow): LessonProgress {
  return {
    learnerId: row.learner_id,
    courseId: row.course_id,
    lessonId: row.lesson_id,
    status: row.state,
    updatedAtIso: row.updated_at_iso
  };
}

function toLearnerApiView(row: LessonProgress) {
  return {
    lessonId: row.lessonId,
    status: row.status,
    lastUpdatedAt: row.updatedAtIso
  };
}
```

The name `ValidatedProgressRow` serves as a reminder that the declared type here is only safe **after the input has been validated**. Data read from JSON, a SQL driver, or a queue may be missing fields, have wrong types, or violate constraints; it does not become valid just because a TypeScript type assertion was applied. Checking `status`, identifiers, timestamps, and unique keys must happen at the appropriate data boundary.

Once the mapping layer is separated, you can swap out the SQL access library, rename storage columns, or change the presentation format without forcing `countCompleted` and `markCompleted` to know about those changes. Conversely, if the *business meaning* of `status` changes, the data contract and related operations may **have** to change intentionally; independence does not replace schema versioning.

## 5. Separating Pure Processing Functions from Side Effects

An independent data model usually goes hand in hand with a clear boundary between **computation** and **interaction with the outside world**.

| Responsibility | Where to perform it | Why |
|---|---|---|
| Input validation and access control | System boundary / orchestration layer | Data is untrusted; operations may depend on caller identity. |
| Counting completed lessons | Function taking `LessonProgress[]` | Deterministic from inputs, easy to test. |
| Creating a new progress state | Data transformation function | Before/after values are clear without causing durable writes. |
| Getting the current time | Orchestration layer / injected clock | Time is an external dependency. |
| Writing SQL, calling HTTP, sending notifications | Adapter / orchestration service | These are side effects; subject to network failures, transactions, and retries. |

Example workflow for marking a lesson completed:

```text
1. Receive request and verify the learner has permission to update the lesson.
2. Read the current status record by key (learner, course, lesson).
3. Validate the received data contract.
4. Create the new state using an explicit transformation function.
5. Persist the state using an upsert/transaction appropriate for concurrency rules.
6. Read or recompute the result to return; emit events if required.
```

Two concurrent update requests can race over data. A pure function **does not solve atomicity** of the write step; the storage layer must still use unique constraints, transactions, locks, or version control when needed. If sending notifications, you must decide whether sending occurs after the transaction succeeds and how to handle retries, avoiding spurious or unintended duplicate notifications.

This separation makes it clear which category a failure belongs to: invalid input data, incorrect transformation logic, or failed communication with an external service.

## 6. Adding New Operations Without Breaking the Model

An independent model pays off as the product evolves. Suppose the system needs both to display individual progress and to find how many learners have completed a specific lesson. The following analytics function can be added without modifying the `LessonProgress` type:

```ts
function countLearnersCompletedLesson(
  rows: readonly LessonProgress[],
  courseId: string,
  lessonId: string
): number {
  return new Set(
    rows
      .filter(row =>
        row.courseId === courseId &&
        row.lessonId === lessonId &&
        row.status === "completed"
      )
      .map(row => row.learnerId)
  ).size;
}
```

This aggregation does not need to know which dashboard page will display the result. `Set` also prevents double-counting a learner in the function's own output; however, if the status dataset contains multiple records with the same key and conflicting `status` values, **the contract violation still needs to be handled** rather than treating `Set` as a tool to fix source data.

Many other operations can be added: filtering in-progress lessons, generating daily reports, preparing inputs for a recommendation model, or exporting data for analytics. These operations share the data structure and rules; they can be implemented, changed, and tested independently when dependency boundaries are respected.

### When Must the Model Be Modified?

You should not keep the model immutable at all costs. If the domain introduces genuinely new information—for example, **quiz attempt count** or **completion verification source**—the contract may need new fields. In that case, you should:

1. Determine whether the new field is **source data** or a **derived value**. Do not store the completed-lesson count in every record if it can be reliably computed from those records and duplicate storage risks inconsistency.
2. Choose an explicit migration path from the old data version to the new one; define the meaning of missing fields instead of silently guessing.
3. Update readers/writers, validation rules, affected operations, and test cases.
4. In multi-service systems, consider forward/backward compatibility and deployment ordering of schema, writers, and readers.

**Principle:** adding operations may only require adding functions; changing the meaning of data requires a controlled contract change.

## 7. Relationship to Memory Layout and Performance

Representations like `readonly LessonProgress[]` are very convenient for business logic, APIs, and moderate data volumes. In an analytics loop over millions of records, a program might only care about `status` or `courseId`. At that point, you need to examine **how data is read in memory**.

```text
Array of Structures (AoS):
records = [
  { learnerId, courseId, lessonId, status, updatedAtIso },
  { learnerId, courseId, lessonId, status, updatedAtIso },
  ...
]

Structure of Arrays (SoA):
learnerIds     = [ ..., ... ]
courseIds      = [ ..., ... ]
lessonIds      = [ ..., ... ]
statusCodes    = [ ..., ... ]
updatedAtTimes = [ ..., ... ]
```

In SoA, elements at the same index must belong to **the same logical record**. Data can be encoded as numbers—for example `statusCodes = [0, 1, 2]`—once an encoding table is agreed upon. The domain model can still use meaningful status names; converting to a columnar form is a decision for the processing path that needs optimization.

Separating the model and operations opens up these options:

- **Batch processing:** read a group of records and filter/aggregate in one pass, avoiding per-record initialization and service-call overhead.
- **Memory locality:** placing data that needs to be read contiguously can reduce unnecessary memory accesses and make better use of CPU caches.
- **SIMD:** uniform numerical operations over suitably encoded columns can be vectorized, depending on language, compiler, runtime, and data types.
- **ECS (Entity Component System):** in systems with many entities and component types, components hold data and systems operate over component sets. This is a separated way of organizing data and processing, especially common in games and simulations; there is no need to apply ECS to every learning-progress management app.

**Do not assume that SoA, batching, or SIMD is always faster.** Transforming data layout takes time and memory; operations that read an entire record may suit AoS better. Measure processing time, allocations, bytes read, and conversion cost on realistic workloads before choosing an optimization structure.

More importantly, **an independent logical model does not necessarily imply a fixed physical layout**. A domain data type can be mapped to JSON at the API, SQL columns in storage, and SoA arrays for an analytics job while maintaining a consistent semantic contract.

## 8. Comparison with Attaching Operations to Objects

Object-oriented programming can bundle state and behavior within the same entity, such as `progress.markCompleted()` or `progress.toReportRow()`. This organization is useful when an object needs to protect invariants or coordinate a complex lifecycle. However, if every new data-reading requirement adds another method to the same class, the class easily ends up knowing about display, queries, reporting, and persistence.

| Design question | Data model and separate functions | Object containing state and behavior |
|---|---|---|
| Adding a new report | Usually add a function taking existing data | May add a method or a service taking the object |
| Passing over an API or queue | Simple data is usually easy to serialize | May need DTOs/mapping to avoid sending behavior or internal details |
| Testing a calculation | Pass specific input values | May need to construct objects satisfying class invariants |
| Protecting complex state transitions | Requires clear transition functions and orchestration layer | Encapsulation in an object can express this naturally |
| Processing large record sets | Can choose scan, grouping, and data layout per task | Still optimizable, but requires considering the object graph and access patterns |

The two approaches are not mutually exclusive. You can keep a class coordinating study sessions, transactions, and authorization while progress calculations use explicit data records. Nor should one conclude that every model with methods is bad or every pure data model is faster: sound decisions depend on requirements and measurements.

## 9. Common Design Mistakes and How to Spot Them

| Sign | Why it causes problems | How to improve |
|---|---|---|
| Model contains `saveToSql()`, `renderHtml()`, and `sendEmail()` | Depends on multiple external systems; UI/storage changes touch the model | Move I/O and presentation to adapters; keep data and business logic separate |
| Every value is `Record<string, any>` | Loses the contract; hard to catch field and state errors | Use explicit data types, finite unions, and runtime validation |
| Each screen has its own copy of the domain model | Meanings and rules easily drift apart | Maintain a core domain contract; only map to specialized DTOs at boundaries |
| Function silently mutates a passed-in object | Causes hard-to-trace side effects and testing difficulty | Prefer returning new values or explicitly declaring where mutation is allowed |
| Recomputing totals/groups per element via repeated scans | Can scale quadratically on large datasets | Batch operations, use indexes/`Map`, or push suitable aggregations down to SQL |
| New data changes the meaning of old fields without changing schema | Consuming services may misinterpret and miscalculate | Version contracts, migrate data, and update dependent parties |

Avoid both extremes. On one hand, **do not turn the data model into an unregulated key-value bag**. On the other hand, **do not force every business decision into a single class with dozens of methods** just to prove encapsulation. The data contract must be clear enough, and functionality should live where responsibility fits.

## 10. Workflow for Applying This in a Project

When designing a new feature with a data-centric mindset, you can follow this sequence:

1. **Identify the facts to represent.** Name entities, fields, units, states, keys, and relationships between records. Distinguish source data from derived data.
2. **Document contracts and invariants.** Define required fields, valid value sets, uniqueness, timestamps, update rules, and how missing data is handled.
3. **List consuming operations.** For example: counting completed lessons, displaying progress, verifying certificate eligibility, exporting reports.
4. **Write functions with explicit inputs and outputs.** Pass system clocks, configuration, and needed data via parameters; avoid hiding external dependencies inside calculation logic.
5. **Place I/O at the boundaries.** Normalize/validate data from HTTP, SQL, and queues; map from the model to formats tailored for each consumer.
6. **Review concurrency and performance.** Protect writes with constraints and transactions; optimize according to actual instruction/access patterns if measurements show bottlenecks.
7. **Test against the contract.** Test valid data, invalid types, missing fields, duplicate keys, state transitions, concurrent updates, and empty sets.

### Practice Scenario

The system wants to add a feature to **send reminders to learners who have not continued studying for seven days**. Try designing it without modifying `LessonProgress` just to attach a `sendReminder()` method:

- What pure function takes the progress list and **a passed-in current timestamp** to return the list of reminder candidates?
- What additional data is needed to distinguish "has not continued studying" from "has already completed the entire course" (for example, the list of lessons belonging to the course)?
- Which layer handles checking notification preferences, preventing duplicate sends, and actually sending the notification?
- If you need to filter millions of records, would you try batch processing in the application or an indexed database query first? What metrics would you measure?

**Key takeaway:** An independent data model is a **contract with clear meaning and clear boundaries**. Processing operations take data as input and produce results or new state; external reads/writes are orchestrated separately. This organization makes programs easier to explain, easier to extend, and gives a solid basis for optimizing data access when performance requirements actually arise.
