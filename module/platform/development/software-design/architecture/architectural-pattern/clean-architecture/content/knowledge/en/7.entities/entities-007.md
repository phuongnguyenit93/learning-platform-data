# Controlling Relationships, Collections, and Mutability to Prevent Unintended State Changes

In Clean Architecture, **Entities** contain business rules that must stay protected even when the UI, database, or framework changes. Yet placing rules inside Entity methods is still not enough: if external code can directly modify a list, swap child objects, or mutate a shared reference, **business invariants can be broken without passing through any validating method**.

This lesson belongs to the **Entities** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module's goal is applying the **Dependency Rule** to separate business policy from the UI, database, and frameworks; learners design Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests to refactor systems toward greater adaptability.

Here, the focus is three questions:

1. When Entities have relationships, **who is permitted to change that relationship**?
2. When an Entity holds a **collection** (array, Map, Set), **who is allowed to add, remove, and reorder elements**?
3. When an object passes across multiple layers, **how do we prevent unintended state mutation via shared references**?

Core principle throughout: **the object owning state must control the operations capable of changing that state**. Keeping source-code dependencies pointing inward toward Entities does not automatically guarantee Entity state stays valid.

## 1. State, Invariants, and Mutability in Entities

**State** is an object's current data, such as the list of lessons belonging to a course. **Mutability** indicates whether an object's state can change after creation. A **business invariant** is a condition that must hold across all valid states.

For a `Course` Entity managing `Lesson` items, suppose the rules are:

- The course ID must be valid.
- A course cannot contain two lessons with the same ID.
- A lesson title cannot be blank.
- Lesson order changes only via an explicit operation; no lessons may be lost or duplicated during reordering.
- External operations such as viewing the lesson list must not arbitrarily mutate internal data.

Business conditions differ from storage constraints. A unique constraint in the database helps prevent duplicate IDs, yet **the Entity must also enforce the rule in memory**, such as inside unit tests or with another adapter.

### Why Do Public Collections Create Risk?

~~~typescript
// Problematic example: business state is exposed
type Lesson = { id: string; title: string };

class Course {
  constructor(
    readonly id: string,
    public lessons: Lesson[]
  ) {}

  addLesson(lesson: Lesson): void {
    if (this.lessons.some(item => item.id === lesson.id)) {
      throw new Error("DUPLICATE_LESSON");
    }
    this.lessons.push(lesson);
  }
}

const items = [{ id: "lesson-1", title: "Introduction" }];
const course = new Course("course-1", items);

course.addLesson({ id: "lesson-2", title: "Architecture" });
// Bypasses addLesson and its validation rule:
course.lessons.push({ id: "lesson-1", title: "Duplicate" });

// Shares the same array reference passed to the constructor:
items.length = 0; // course.lessons is wiped clean too
~~~

Even though `addLesson()` checks for duplicate IDs, the program still has at least two paths that mutate state **without going through rules**: calling `course.lessons.push()` directly and mutating the `items` array passed to the constructor.

The root cause is **aliasing**: multiple variables referencing the same mutable object. Any object with write access effectively becomes part of the state-control surface even if the designer never intended that.

## 2. Distinguishing Entities, Value Objects, and Aggregates When Designing Relationships

An Entity has an **identity** and a lifecycle. A Value Object is identified by its **value** and is typically designed to be immutable. An Aggregate is a **consistency boundary** comprising a root and the objects under the root's control for rules that must hold simultaneously.

| Concept | Characteristics | Example |
| --- | --- | --- |
| **Entity** | Has identity, behavior, and controlled mutable state | `Course` with `courseId`, `Lesson` with `lessonId` |
| **Value Object** | Relies on no separate identity; prefers immutability and value equality | `LessonTitle`, `Duration`, `Money` |
| **Aggregate Root** | Valid entry point for interacting with aggregate state | `Course` managing lessons within the same curriculum |
| **External Object** | Has its own lifecycle and consistency rules | `Learner`, `Enrollment`, `Payment` |

**Not every data relationship requires nesting one object inside another.** What matters is which rules must hold immediately during a single change and which object owns responsibility for protecting them.

~~~mermaid
flowchart LR
    UC["Use Case<br/>EditCourseCurriculum"] --> ROOT["Course<br/>Aggregate Root"]
    ROOT --> CHILD["Lesson A / Lesson B<br/>Internal Entity"]
    UC --> REPO["CourseRepository<br/>Port"]
    SQL["Persistence Adapter"] --> REPO
    ENROLL["Enrollment Aggregate<br/>references courseId"] -.-> ROOT
~~~

The diagram is a simplified responsibility model. `Course` handles adding, renaming, and reordering lessons. `Enrollment` holds only the course ID when it does not need synchronous operations over the entire course graph.

### Two Types of Relationships to Distinguish

**Relationships inside an aggregate:** for example, `Course` contains `Lesson`s and ordering rules. Child objects can be kept inside, provided **all changes affecting `Course` invariants go through `Course`**.

**Relationships between two aggregates:** for example, `Enrollment` references `Learner` and `Course`. Generally hold **IDs** of other aggregates rather than live object references that let one aggregate mutate another arbitrarily. Use Cases coordinate multiple aggregates and ports when a workflow requires cross-aggregate data.

There is no single aggregate size right for every system. If a course contains tens of thousands of lessons and every edit forces loading all of them, you may need to split boundaries and adjust consistency rules. Aggregates should be designed around **invariants and rate of change**, not purely around foreign-key relationships.

## 3. Encapsulating Collections: Allowing Changes Only via Named Behaviors

Instead of letting callers own the Entity's array, the Entity keeps internal state private and exposes **business behaviors** such as `addLesson`, `renameLesson`, and `reorderLessons`. Each behavior validates before mutating.

The TypeScript example below uses `#lessons` to hide the collection at runtime using modern JavaScript private fields.

~~~typescript
// domain/Course.ts — complete illustrative version
export type LessonSeed = Readonly<{
  id: string;
  title: string;
}>;

export type LessonView = Readonly<{
  id: string;
  title: string;
}>;

class Lesson {
  readonly id: string;
  #title: string;

  constructor(id: string, title: string) {
    if (!id.trim()) throw new Error("INVALID_LESSON_ID");
    this.id = id;
    this.#title = Lesson.validateTitle(title);
  }

  get title(): string {
    return this.#title;
  }

  rename(nextTitle: string): void {
    this.#title = Lesson.validateTitle(nextTitle);
  }

  private static validateTitle(title: string): string {
    const normalized = title.trim();
    if (!normalized) throw new Error("EMPTY_LESSON_TITLE");
    return normalized;
  }
}

export class Course {
  readonly id: string;
  #lessons: Lesson[] = [];

  constructor(id: string, initialLessons: readonly LessonSeed[] = []) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
    this.id = id;

    // Create fresh internal objects; retain no references to external arrays or seeds.
    for (const seed of initialLessons) {
      this.addLesson(seed.id, seed.title);
    }
  }

  addLesson(id: string, title: string): void {
    if (this.#lessons.some(lesson => lesson.id === id)) {
      throw new Error("DUPLICATE_LESSON");
    }
    const lesson = new Lesson(id, title);
    this.#lessons.push(lesson);
  }

  renameLesson(id: string, nextTitle: string): void {
    const lesson = this.#lessons.find(item => item.id === id);
    if (!lesson) throw new Error("LESSON_NOT_FOUND");
    lesson.rename(nextTitle);
  }

  reorderLessons(orderedIds: readonly string[]): void {
    if (orderedIds.length !== this.#lessons.length ||
        new Set(orderedIds).size !== orderedIds.length) {
      throw new Error("INVALID_LESSON_ORDER");
    }

    const byId = new Map(this.#lessons.map(lesson => [lesson.id, lesson] as const));
    const reordered: Lesson[] = [];

    // Validate the entire list before replacing the current collection.
    for (const id of orderedIds) {
      const lesson = byId.get(id);
      if (!lesson) throw new Error("INVALID_LESSON_ORDER");
      reordered.push(lesson);
    }

    this.#lessons = reordered;
  }

  listLessons(): ReadonlyArray<LessonView> {
    const views = this.#lessons.map(lesson =>
      Object.freeze({ id: lesson.id, title: lesson.title })
    );
    return Object.freeze(views);
  }
}
~~~

Key design decisions in this example:

1. **Do not retain input references:** the constructor accepts `LessonSeed` items and creates new `Lesson` instances. Mutating the caller's original array or its elements cannot mutate `Course`.
2. **Do not return internal objects:** `listLessons()` constructs view objects holding readable fields instead of returning live `Lesson` objects or the `#lessons` array.
3. **Block mutation at the boundary:** `Object.freeze()` prevents mutating the array and shallow views in this example; elements hold only strings, so no nested objects need freezing.
4. **Named behaviors:** `renameLesson()` and `reorderLessons()` express business intent far more clearly than exposing `sort()` or indexed element replacement from outside.
5. **Validate before mutating:** `reorderLessons()` verifies length, duplicate IDs, and missing IDs before swapping the array; on failure, the existing list stays intact.
6. **Internal state mutation is valid:** `Course` and `Lesson` can still change state; what is restricted is **uncontrolled mutation paths**.

`addLesson()` currently blocks duplicate IDs. Additional rules—such as "a published course cannot delete required lessons"—can be added in the root or an appropriate domain policy; never let controllers edit the array directly to bypass rules.

### Why Must Child Entities Not Be Returned Directly?

If `Course.listLessons()` returned `Lesson[]` containing live `Lesson` instances, a caller could invoke `lesson.rename(...)`, bypassing `Course`-level checks such as published-course restrictions or lesson ordering. In this example, `Lesson` is used only inside the aggregate, while outsiders see `LessonView`.

This does not mean child Entities may **never** have their own behavior. Children can still hold local rules. What matters is that operations affecting aggregate-root invariants are **controlled through the root**.

## 4. `readonly`, `private`, and Immutable: Distinct Mechanisms

In TypeScript/JavaScript, similar-looking keywords provide guarantees at very different levels.

| Mechanism | What It Protects | What It Does Not Protect |
| --- | --- | --- |
| `readonly property` in TypeScript | Prevents property reassignment during type checking | Does not prevent mutating nested objects/arrays; zero runtime guarantee |
| `ReadonlyArray<T>` | Prevents calling `push/splice/sort` on readonly-typed variables at compile time | Underlying array can still be mutated via aliases or plain JS if not copied/frozen |
| `private` in TypeScript | Restricts access in type-checked TypeScript code | Privacy is mostly compile-time, not absolute runtime isolation |
| `#field` in JavaScript | Hides fields at runtime from normal property access | Does not make inner data immutable if methods leak references |
| `Object.freeze(object)` | Prevents adding/removing/overwriting own properties at runtime | **Shallow** only; does not freeze nested objects or special built-in objects |
| **Defensive copy** | Prevents input/output aliases from mutating the same internal object | Shallow copies still share mutable nested elements |
| **Immutable data model** | Every change produces a new value; callers cannot mutate old values | Requires reference-update conventions, performance checks, and concurrency handling |

The snippet below shows `readonly` **does not mean deep immutability**:

~~~typescript
type CourseData = {
  readonly id: string;
  readonly lessons: readonly { id: string; title: string }[];
};

const rawLessons = [{ id: "l1", title: "Initial" }];
const data: CourseData = {
  id: "c1",
  lessons: rawLessons
};

// data.lessons.push(...) is rejected by TypeScript during type-checking.
rawLessons[0].title = "Modified"; // Completely legal!
console.log(data.lessons[0].title); // "Modified"
~~~

To stay safe, **copy at ownership boundaries** and control reference mutability. `readonly` types are very helpful, yet they are only part of the solution.

### `Object.freeze` Is Not a General "Deep Freeze"

~~~typescript
const state = Object.freeze({
  title: "Clean Architecture",
  settings: { published: false }
});

// state.title = "..."; // Blocked on the outer object.
state.settings.published = true; // Nested object can still be mutated.
~~~

For complex object graphs, use immutable value objects, defensive copies at each level, immutable data structures, or a carefully designed deep-freeze helper. Do not assume a single `Object.freeze()` call protects an entire graph; types like `Date`, `Map`, `Set`, and special objects require tailored handling.

## 5. Relationships and Ownership: Hold Objects or Hold IDs?

Two aggregates can be associated in the business domain without holding object references to each other.

For example, `Enrollment` links a learner to a course:

~~~typescript
// domain/Enrollment.ts
export class Enrollment {
  constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private status: "ACTIVE" | "CANCELLED" = "ACTIVE"
  ) {}

  cancel(): void {
    if (this.status === "CANCELLED") {
      throw new Error("ALREADY_CANCELLED");
    }
    this.status = "CANCELLED";
  }

  currentStatus(): "ACTIVE" | "CANCELLED" {
    return this.status;
  }
}
~~~

Here `Enrollment` holds `learnerId` and `courseId` rather than live mutable `Learner` and `Course` objects. This avoids:

- Loading a massive object graph just to load an `Enrollment`.
- Letting one aggregate arbitrarily mutate another aggregate's state through a reference.
- Blurring each aggregate's lifecycle and transaction boundaries.
- Preventing Use Cases from reading `Course`/`Learner` state only when a workflow truly needs it.

If a rule requires inspecting data across multiple aggregates, a Use Case or domain service can coordinate those objects and ports. **Do not turn an Entity into a place that queries the database directly or accepts every repository just to "check everything itself."**

### On Many-to-Many Relationships

Many learners joining many courses is commonly represented by a linking Entity such as `Enrollment`. If the relationship carries an identity, status, enrollment timestamp, progress, or cancellation rights, it is a **business concept with its own lifecycle**, not merely two symmetric arrays `course.learners` and `learner.courses`.

Avoid manually synchronizing two collections across two separate aggregates to keep "both sides" consistent. Maintain a single source of truth for the relationship and dedicated read projections; when strong consistency across multiple records is required, define explicit transactions and data constraints.

## 6. Managing Ordering, Duplicates, and Controlled Deletion

Collections inside an Entity usually carry **domain meaning**, not just data-structure utility.

| Structure | Suitable When | Risks to Consider |
| --- | --- | --- |
| **Array/List** | Lesson order is an important rule | Duplicates, bad indexes, incomplete reorders, leaked via getter |
| **Set** | Need a unique set of IDs or values | JS `Set` compares objects by reference, not by business ID |
| **Map** | Fast lookup by business key | Returning a `Map` directly lets callers invoke `set/delete/clear` |
| **Immutable collection** | Many readers, few mutations; snapshot preferred | Allocation cost and identity/version handling |
| **Repository query** | Large collections or data owned by another aggregate | Avoid loading whole graphs when the Use Case needs only a few items |

### `Set` Does Not Automatically Prevent Duplicate Entities by ID

~~~typescript
const a = { id: "lesson-1", title: "A" };
const b = { id: "lesson-1", title: "B" };

const lessons = new Set([a, b]);
console.log(lessons.size); // 2, because a and b have distinct references
~~~

If the rule is **no duplicate `lessonId`**, check IDs explicitly or use a `Map` keyed by ID. Never assume `new Set(objects)` enforces business-key uniqueness.

### Reordering Must Be an Atomic Valid Operation

Suppose a `Course` has lessons `["l1", "l2", "l3"]`. A valid reorder request must:

1. Contain **the exact count** of existing lessons.
2. Have **no duplicate IDs**.
3. Contain **no unknown IDs**.
4. **Lose none** of the existing IDs.
5. Replace the list only after every check passes.

In the `reorderLessons()` method from the earlier example, all these checks run. If the input is `["l1", "l2", "l2"]`, the method throws and the prior state remains untouched.

If the business enforces "the introduction lesson must come first" or "published modules cannot be reordered," this is the right place to enforce those checks rather than relying on the UI.

### Deletion and Cascades Are Also Policies

For instance, when deleting a lesson, learner progress or grades may reference it. Whether to "delete the lesson and all related progress" must be decided based on **business rules and data lifecycle**. Do not blindly treat `ON DELETE CASCADE` as the complete definition of business behavior.

The aggregate root may forbid deleting required lessons or archive them instead of deleting. Storage adapters implement the mechanism matching that decision. Rules spanning multiple aggregates belong in use cases/domain services with appropriate transactions or workflows.

## 7. Common Sources of Mutability Leaks

### 7.1. Returning an Internal Array via a Getter

~~~typescript
// Unsafe
class BadCourse {
  private items: string[] = ["l1", "l2"];

  getItems(): string[] {
    return this.items;
  }
}

const course = new BadCourse();
course.getItems().push("l3"); // Directly mutates internal state.
~~~

The getter looks like a read operation yet grants **indirect write access**. Return a copy, a readonly snapshot, or a dedicated projection instead.

### 7.2. Shallow Copies of Nested Objects

~~~typescript
const original = {
  settings: { published: false },
  lessons: [{ id: "l1", title: "Lesson 1" }]
};

const copied = { ...original };
copied.settings.published = true;
copied.lessons[0].title = "Changed";

// Both original.settings and original.lessons[0] were mutated.
~~~

Object spread only copies the **outermost layer**. Create new objects for nested data or use immutable value objects.

### 7.3. `Date` Is a Mutable Object

~~~typescript
class EnrollmentTime {
  #createdAt: Date;

  constructor(createdAt: Date) {
    this.#createdAt = new Date(createdAt.getTime());
  }

  get createdAt(): Date {
    return new Date(this.#createdAt.getTime());
  }
}

const input = new Date("2026-01-01T00:00:00.000Z");
const value = new EnrollmentTime(input);

input.setUTCFullYear(2030);
const output = value.createdAt;
output.setUTCFullYear(2040);

// value still keeps the original timestamp.
~~~

If a constructor retains the input `Date` directly or a getter returns the internal `Date`, callers can invoke methods like `setTime()` to mutate it even if the property is marked `readonly`.

For timestamps in the domain, consider storing numeric timestamps, canonical ISO strings, or immutable value objects. Choose the representation that fits the domain's time-zone and precision rules.

### 7.4. `Map`/`Set` Remain Mutable Despite `readonly` Properties

~~~typescript
class BadEnrollmentIndex {
  readonly ids = new Set<string>();

  add(id: string): void {
    this.ids.add(id);
  }
}

const index = new BadEnrollmentIndex();
index.ids.clear(); // readonly does not stop mutating methods on Set.
~~~

Keep `Set` or `Map` in private fields, expose only required behaviors, and return primitives/snapshots on read. Even `Object.freeze(new Set(...))` does not stop `add()` or `clear()`, because `Set` state lives in internal slots.

### 7.5. Events, Caches, and Callbacks Holding Live References

If an Entity passes an internal object into an event or callback, the receiver can store and mutate that reference later. Pass **events carrying immutable value data** rather than live Entities or mutable collections.

For instance, an event should carry `courseId`, `lessonId`, and needed snapshots, never the aggregate's internal `#lessons` array. Adapters can serialize the event for a message broker without dragging domain objects into infrastructure code.

## 8. Data Crossing Boundaries: Create Snapshots, Never Export Live Objects

A Use Case may need to return a lesson list to a controller. It should return an **output DTO** or readable view model rather than returning the aggregate root and child objects for frameworks to serialize and mutate freely.

~~~mermaid
sequenceDiagram
    participant UI as HTTP Controller
    participant UC as GetCourseCurriculum Use Case
    participant C as Course Aggregate
    participant R as CourseRepository Port
    participant A as Database Adapter
    UI->>UC: execute(courseId)
    UC->>R: findById(courseId)
    R->>A: dispatch through port
    A-->>R: Rehydrated Course
    R-->>UC: Course
    UC->>C: listLessons()
    C-->>UC: readonly snapshot
    UC-->>UI: CurriculumOutput DTO
~~~

The diagram shows a separate `Course Aggregate` participant to highlight where the snapshot is created; at runtime, the `Course` instance is returned by the repository, not necessarily a standalone service.

Output DTO example:

~~~typescript
// application/GetCourseCurriculum.ts
import { Course, LessonView } from "../domain/Course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export type CurriculumOutput = Readonly<{
  courseId: string;
  lessons: ReadonlyArray<LessonView>;
}>;

export class GetCourseCurriculum {
  constructor(private readonly courses: CourseReader) {}

  async execute(courseId: string): Promise<CurriculumOutput> {
    const course = await this.courses.findById(courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");

    return Object.freeze({
      courseId: course.id,
      lessons: course.listLessons()
    });
  }
}
~~~

The Use Case knows the contracts of the repository and inner Entity. The HTTP adapter converts `CurriculumOutput` into JSON; the payload needs no ORM models, framework requests, or child Entity references.

A **snapshot** can become stale immediately after being returned if another request edits the course. Snapshots being safe from aliasing **does not mean** they are always up to date; concurrent updates require separate mechanisms.

## 9. Reconstructing Entities from the Database While Upholding Invariants

Persistence adapters must never bypass constructors or arbitrarily overwrite private fields to create invalid states. They must convert rows/documents into valid inputs so the Entity re-establishes its rules.

~~~typescript
// adapters/persistence/courseMapper.ts
import { Course } from "../../domain/Course";

type CourseRecord = {
  id: string;
  lessons: Array<{ id: string; title: string }>;
};

export function toDomain(record: CourseRecord): Course {
  return new Course(
    record.id,
    record.lessons.map(item => ({
      id: item.id,
      title: item.title
    }))
  );
}

export function toRecord(course: Course): CourseRecord {
  return {
    id: course.id,
    lessons: course.listLessons().map(lesson => ({
      id: lesson.id,
      title: lesson.title
    }))
  };
}
~~~

If database data has duplicate IDs or blank titles, the constructor rejects it. That signals **persisted data violates invariants**; adapters/applications must handle it via verification, migrations, or explicit error reporting rather than silently ignoring it "to keep running."

When data is large or has many historical states, a dedicated rehydration factory can be defined, yet never leave a loophole letting unvalidated data enter the Entity. Certain invariants can also be reinforced via database constraints and transactions alongside domain checks.

### Mapping vs. Pulling ORM Models into Entities

A class with ORM decorators, lazy-loaded collections, or proxies is tied to database sessions/transactions. Bringing those objects into the domain and returning them from getters can cause innocent reads to trigger queries or let callers mutate persistence state unintentionally.

Clean Architecture favors **keeping persistence models in adapters** and mapping to the domain model as needed. The exact degree of separation depends on the project, but the core principle is that Entities do not need to know ORMs to protect invariants.

## 10. Protecting State Against Concurrent Updates

Encapsulating collections solves **unintended mutation via in-memory references**. It **does not by itself solve** two requests updating persisted data simultaneously.

Suppose two requests load `Course` at version 8:

1. Request A adds lesson `l3`.
2. Request B renames `l2`.
3. A saves version 9.
4. B saves its full stale snapshot as version 9, wiping out `l3` if overwritten unchecked.

This is a **lost update**. One solution is **optimistic concurrency control** via versioning.

A port owned by the application or domain can express versioned persistence without depending on SQL:

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export type SaveCourseResult = "SAVED" | "VERSION_CONFLICT";

export interface CourseRepository {
  load(courseId: string): Promise<LoadedCourse | null>;

  save(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseResult>;
}
~~~

The database adapter can implement a version-checked write:

~~~sql
UPDATE courses
SET serialized_lessons = :newLessons,
    version = version + 1
WHERE id = :courseId
  AND version = :expectedVersion;
~~~

If 0 rows are updated, distinguish **missing record** from **changed version** per the system contract. The Use Case can report a conflict, prompt the user to reload, or perform controlled retries when changes can be safely reapplied.

**Never auto-retry every operation blindly:** when rules depend on lesson order or involve side effects outside the database, determine reapplication semantics and idempotency before retrying.

When stronger consistency is needed, transactions, locks, or another architecture may be required. Aggregate boundaries define which invariants must be protected together; adapters provide the technical mechanism to enforce them.

## 11. Testing Invariants and Reference Leaks

To verify an Entity controls relationships, collections, and mutability, test **unauthorized mutation paths** in addition to the happy path.

### 11.1. Retaining No References from the Constructor

~~~typescript
// tests/Course.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";

test("Course does not change when caller mutates input seeds", () => {
  const seeds = [{ id: "l1", title: "Lesson 1" }];
  const course = new Course("c1", seeds);

  seeds[0].title = "Mutated externally";
  seeds.push({ id: "l2", title: "Lesson 2" });

  assert.deepEqual(course.listLessons(), [
    { id: "l1", title: "Lesson 1" }
  ]);
});
~~~

### 11.2. Getters Do Not Allow Mutating Internal Collections

~~~typescript
test("listLessons returns a frozen snapshot", () => {
  const course = new Course("c1", [
    { id: "l1", title: "Lesson 1" }
  ]);
  const views = course.listLessons();

  assert.equal(Object.isFrozen(views), true);
  assert.equal(Object.isFrozen(views[0]), true);

  // Runtime type casting cannot create write access.
  assert.throws(() => {
    (views as unknown as Array<{ id: string; title: string }>).push({
      id: "l2",
      title: "Lesson 2"
    });
  }, TypeError);

  assert.deepEqual(course.listLessons(), [
    { id: "l1", title: "Lesson 1" }
  ]);
});
~~~

This is a TypeScript test using standard modules; configure test/transpile tooling accordingly. `Object.freeze()` protects flat objects at runtime in this example, while `ReadonlyArray` lets the compiler reject mutating calls in valid TypeScript code.

### 11.3. Failed Operations Leave No Partial State

~~~typescript
test("failed reorder preserves previous order", () => {
  const course = new Course("c1", [
    { id: "l1", title: "Lesson 1" },
    { id: "l2", title: "Lesson 2" }
  ]);

  assert.throws(
    () => course.reorderLessons(["l1", "l1"]),
    /INVALID_LESSON_ORDER/
  );
  assert.throws(
    () => course.reorderLessons(["l1", "unknown"]),
    /INVALID_LESSON_ORDER/
  );

  assert.deepEqual(
    course.listLessons().map(item => item.id),
    ["l1", "l2"]
  );

  course.reorderLessons(["l2", "l1"]);
  assert.deepEqual(
    course.listLessons().map(item => item.id),
    ["l2", "l1"]
  );
});
~~~

### 11.4. Addition and Rename Rules

~~~typescript
test("disallows duplicate lesson IDs or blank titles", () => {
  const course = new Course("c1", [
    { id: "l1", title: "Lesson 1" }
  ]);

  assert.throws(
    () => course.addLesson("l1", "Duplicate"),
    /DUPLICATE_LESSON/
  );
  assert.throws(
    () => course.renameLesson("l1", "   "),
    /EMPTY_LESSON_TITLE/
  );

  assert.deepEqual(course.listLessons(), [
    { id: "l1", title: "Lesson 1" }
  ]);
});
~~~

These tests observe state through the valid public API without using reflection to inspect private fields. Beyond unit tests, write **persistence adapter integration tests** proving data still satisfies invariants after saving and reloading, and that versioning prevents lost updates.

## 12. Common Mistakes When Refactoring Entities

| Symptom | Risk | Remedy |
| --- | --- | --- |
| `public lessons: Lesson[]` | Callers add/delete/edit directly, bypassing checks | Private collection; `add/rename/reorder` behaviors |
| Constructor accepts `Lesson[]` and assigns it directly | Mutating caller's input array mutates the Entity | Defensive copy and construct newly owned elements |
| Getter returns `this.#lessons` | Leaks live reference outside | Return snapshot/DTO or protected readonly view |
| Using `readonly Lesson[]` and assuming runtime immutability | Mutable via aliases or plain JS | Copy at boundaries; consider freezing/immutable values |
| `new Set(lessonObjects)` to prevent duplicate `lessonId` | Compares references, not IDs | Validate business keys or use a `Map` keyed by ID |
| Two aggregates hold object references to each other and sync both ways | Circular dependencies, huge graphs, hard consistency | Reference by ID; Use Case coordinates |
| Entity returns internal `Date` or `Map` | Callers invoke mutating methods | Return copies or plain data |
| ORM model used directly as Entity everywhere | Framework leakage; proxies/lazy loading cause side effects | Map at persistence adapters where needed |
| Two requests write the whole aggregate without version checks | Lost update | Optimistic locking / appropriate transactions |
| Entity blocks edits, yet a controller updates the row directly | Policies still bypassed through another path | Route write paths through Use Cases/ports, restrict DB access |

Another limitation to keep in mind: **freezing the entire object graph is not always best**. Sometimes a well-encapsulated mutable model is clearer, faster, and safer. Conversely, for small, widely shared value objects, a fully immutable design generally lowers risk.

## 13. Checklist for Designing Entities with Relationships and Collections

Before allowing other code to consume an Entity, verify:

- [ ] Identity, lifecycle, and invariants of the Entity are clear.
- [ ] Aggregate boundaries derive from consistency rules, not solely foreign keys.
- [ ] Callers cannot alter collections or child objects while bypassing business behaviors.
- [ ] Constructors/factories copy mutable input data when needed.
- [ ] Getters never expose live arrays, `Map`s, `Set`s, `Date`s, or nested mutable objects.
- [ ] Add/remove/rename/reorder operations are explicitly named and fully guarded.
- [ ] Failed operations never leave partially mutated state behind.
- [ ] Cross-aggregate relationships use IDs or appropriate read-only references with clear loading strategies.
- [ ] Persistence adapters reconstruct Entities through invariant-checking factories/constructors.
- [ ] DTOs and domain events are built from safe snapshots.
- [ ] When concurrent writes occur, versioning/transactions and conflict handling exist.
- [ ] Unit tests verify both valid behaviors and unauthorized mutation paths.

This checklist does not mandate using `Object.freeze()`, `Map`, aggregate roots, or optimistic locking on every Entity. Choose mechanisms proportionate to **risk, invariants, and real requirements**.

## 14. Practice Scenarios

**Scenario A.** A `Course` Entity has `private readonly lessons: Lesson[]` and a getter returning `this.lessons`. Can callers call `push()` on the returned array?

**Answer:** Yes. `readonly` prevents reassigning the property in TypeScript, not mutating the array; the getter exposes the exact same reference. Return a snapshot or an access mechanism that grants no write access.

**Scenario B.** Two distinct `Lesson` objects with the same `id` are inserted into a `Set<Lesson>`. Does `Set` automatically reject the second element?

**Answer:** No, if the two objects have different references. `Set` compares objects by object identity, not `lesson.id`. Uniqueness by ID must be checked explicitly.

**Scenario C.** A Use Case receives `Enrollment` and calls `enrollment.course.close()`, mutating `Course` from inside another aggregate. What deserves review?

**Hint:** Review ownership and aggregate boundaries. `Course` should likely be its own aggregate root; `Enrollment` should hold `courseId`, while the Use Case decides when to load and update `Course`.

**Scenario D.** `listLessons()` returns a new array via `[...this.lessons]`, while its elements are the original mutable objects. Is that safe yet?

**Answer:** No. The new array stops adding/removing elements on the internal array, yet the inner objects are still shared. Copy the elements or return immutable value objects/DTOs.

**Scenario E.** Two administrators edit lesson order concurrently, each loading snapshot version 5. Will the last person's save always be right?

**Answer:** No. The later write can overwrite the earlier change. Check `expectedVersion` or use suitable concurrency control, then require conflict resolution.

**Scenario F.** Why are in-memory Entity unit tests insufficient to guarantee all persisted system data is valid?

**Answer:** Databases can be updated via multiple paths, historical data can be malformed, and race conditions occur across concurrent requests. Combine domain validation, routing writes through Use Cases, constraints/transactions, adapter tests, and migration strategies.

## 15. Key Takeaways

- **Protecting invariants** is the goal; `private` and `readonly` are merely tools.
- **Collections owned by an Entity/Aggregate** must be modified through business behaviors, never via directly returned arrays or `Map`s.
- **Defensive copies and snapshots** stop reference leaks; shallow copies do not suffice for nested mutable objects.
- **Aggregate roots** govern changes affecting internal aggregate consistency; cross-aggregate communication typically uses IDs and Use Cases.
- **TypeScript `readonly`** is primarily a compile-time check; understand the runtime guarantees of private fields, freezing, and mutable data structures.
- **Test invariants, aliasing, reordering, and partial failures** to verify no unintended mutation paths exist.
- **Optimistic locking or transactions** add protection against overwrites when multiple actors edit shared data; in-memory encapsulation cannot replace them.
- Per the **Dependency Rule**, Entities own policy and state structure; adapters handle mapping and infrastructure, and Use Cases orchestrate user goals.

Evaluate an Entity with one question: **"Is there any path for external code to mutate this state without going through a behavior that checked business rules?"** If yes, redesign ownership boundaries and mutation permissions there.
