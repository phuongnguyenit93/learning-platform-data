# Validating at Creation Time to Make Invalid States Unrepresentable

## 1. The Problem: An Invalid Value Can Propagate Across Many Layers

A learning platform typically handles data such as course IDs, progress percentages, enrollment windows, or tuition fees. When these values are represented as plain `string` and `number`, many parts of the codebase have to remember validation rules on their own:

- A course ID must not be blank and must follow a consistent format.
- A progress percentage must lie within 0–100.
- The enrollment closing time must be after the opening time.
- Tuition fees must not be negative and must be expressed in the right currency.
- Two values with the same meaning must be compared by **value**, not by object address.

If a controller forgets to check `endAt > startAt`, or an adapter loads legacy data with `progress = 150`, the invalid object can pass through the use case and entity before failing only when saving to the database. At that point, finding the origin of the bug is much more costly.

**Value Objects** centralize validation rules right at creation time: if construction succeeds, every value of the object must satisfy the published invariants. Business logic functions can accept a valid `EnrollmentWindow` instead of re-checking two separate timestamps every time.

This lesson belongs to the **Value Object** chapter of the Clean Architecture module. In this architecture, the domain contains business policies; use cases coordinate actions; boundaries and adapters connect HTTP, databases, or frameworks; and the composition root wires components together. The **Dependency Rule** allows value objects to exist independently of frameworks and storage details.

Learning objectives:

1. Explain value objects, invariants, valid values, and object immutability.
2. Turn business rules into factories or constructors that always validate data.
3. Safely handle runtime inputs from HTTP, JSON, databases, and messages.
4. Design multi-field value objects with constraints relating those fields.
5. Use value objects in entities/use cases, protect data across boundaries, and test failure cases.

## 2. What Is a Value Object and How Does It Differ from an Entity?

A **Value Object** describes a domain concept identified by **its value and semantics**. Two value objects of the same type with equivalent value components are considered equal, even if they were created as two separate instances.

An entity has its own **identity** and lifecycle: two enrollments with identical content can be two different entities if their IDs differ. Conversely, two `EnrollmentWindow` objects both starting at 08:00 and ending at 17:00 under the same time standard are the same interval in terms of value.

| Aspect | Value Object | Entity |
| --- | --- | --- |
| Identification criterion | Value and semantics | Identity across lifecycle |
| Examples | `CourseId`, `ProgressPercent`, `EnrollmentWindow`, `TuitionAmount` | `Course`, `Enrollment`, `Certificate` |
| Mutation | Typically creates a new instance | Can perform controlled state transitions |
| Equality | Compares content | Typically compares identity |
| Responsibility | Protects the rules of a value/concept | Protects invariants and behavior of a lifecycle-bearing object |
| Technical dependencies | Should be independent of HTTP, ORM, database | Should also be independent of those details |

A class named `Money` does not automatically become a value object just because of its name. If it has public setters, permits negative amounts contrary to policy, or uses reference equality, the design does not yet capture value semantics.

Not every string field needs its own class. A value object makes sense when it carries **rules**, **units**, **behavior**, **domain language**, or prevents mixing up concepts that share the same primitive type.

## 3. What Does “Validating at Creation Time” Mean?

Suppose the domain specifies that an enrollment window must satisfy `startAtMs < endAtMs`. The invariant is:

\[
\operatorname{validWindow}(s,e) \iff
s,e \text{ are valid timestamp integers and } s < e
\]

We want **no public creation path** to return an `EnrollmentWindow` that violates this condition.

~~~mermaid
flowchart TD
    I["Input from controller, adapter, database"] --> F["Value Object Factory / parser"]
    F --> V{"Valid type and satisfies invariants?"}
    V -->|"Yes"| O["Return valid, immutable Value Object"]
    V -->|"No"| E["Meaningful error or failure Result"]
    O --> U["Entity / Use case uses directly"]
~~~

A “validate-late” design might allow creating an invalid object and hope that `save()` or `execute()` will check it again. That forces intermediate code to operate on potentially invalid states.

A design following **make invalid states unrepresentable** tries to eliminate invalid states from the domain's construction surface. In a dynamically typed runtime like JavaScript, this requires both **meaningful types** and **runtime validation**: TypeScript alone does not validate data coming from JSON or a database.

### Three Requirements of a Good Factory

1. **Accept input according to the trust boundary.** When data comes from outside, the input may be `unknown`; check its type before using it.
2. **Verify all invariants before returning the object.** Never return an unvalidated instance and ask callers to “remember to call `validate()`.”
3. **Prevent callers from mutating the object into an invalid state after creation.** Use read-only properties, private fields, copying, and appropriate immutable representations.

You can choose to **throw a domain error** or **return a Result**. The two differ in how failures are reported, yet both must guarantee that no path returns an invalid value object.

## 4. Define Invariants Before Writing the Class

In the learning platform, you can start with a requirements table confirmed with domain experts.

| Value Object | Data | Example Invariants | Cases That Must Be Rejected |
| --- | --- | --- | --- |
| `CourseId` | Course code string | Starts with `course-`, followed by 1–24 lowercase alphanumeric characters | Empty string, malformed code |
| `ProgressPercent` | Integer 0–100 | Always within closed interval [0, 100] | -1; 100.5; 120; NaN |
| `EnrollmentWindow` | Two Unix timestamps in milliseconds | Both are valid integers; `startAtMs < endAtMs` | End before or equal to start |
| `TuitionAmount` | Amount in minor units and currency code | Non-negative safe integer; supported currency code | Negative number, decimal, unsupported currency code |
| `CourseTitle` | Course title | Non-empty after normalization; length per policy | Whitespace only; too long |

These format and length bounds **are illustrative rules**. Do not arbitrarily apply these regexes or limits to every system. A display course code may allow different characters than an internal ID; a system selling courses across multiple markets will have its own currency rules.

For each invariant, specify:

- Unit of measurement and data type.
- Normalization rules, such as trimming or lowercasing.
- Accepted boundary points, such as whether 0 and 100 are valid.
- Which error to report for invalid cases.
- Whether it is compatible with previously stored data.
- Whether the rule lives in the domain or is solely an API format concern.

**Do not automatically normalize all data.** Lowercasing codes only makes sense when codes are business-wise case-insensitive. Removing spaces between words can alter the meaning of names or identifiers.

## 5. A Basic Value Object: CourseId

The TypeScript example below uses a domain error type and a `CourseId` with a factory. The factory can accept `unknown` from a data boundary, normalize per chosen rules, and return only valid instances.

~~~typescript
// domain/value-objects.ts
export type ValueErrorCode =
  | "INVALID_COURSE_ID"
  | "INVALID_ENROLLMENT_WINDOW"
  | "INVALID_TIME"
  | "INVALID_PROGRESS_PERCENT"
  | "INVALID_TUITION_AMOUNT"
  | "CURRENCY_MISMATCH";

export class DomainValueError extends Error {
  constructor(public readonly code: ValueErrorCode) {
    super(code);
    this.name = "DomainValueError";
  }
}

export class CourseId {
  private constructor(public readonly value: string) {
    // Guard the constructor as well: do not rely solely on factory calls.
    if (!/^course-[a-z0-9]{1,24}$/.test(value)) {
      throw new DomainValueError("INVALID_COURSE_ID");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): CourseId {
    if (typeof raw !== "string") {
      throw new DomainValueError("INVALID_COURSE_ID");
    }

    // Normalize only because this example defines IDs as case-insensitive.
    const normalized = raw.trim().toLowerCase();
    return new CourseId(normalized);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }

  toString(): string {
    return this.value;
  }
}
~~~

~~~typescript
const a = CourseId.from("  COURSE-101  ");
const b = CourseId.from("course-101");

console.log(a.value);       // "course-101"
console.log(a.equals(b));   // true
console.log(a === b);       // false: two distinct instances

CourseId.from("   ");       // throws INVALID_COURSE_ID
CourseId.from(101);         // throws INVALID_COURSE_ID
CourseId.from("lesson-101");// throws INVALID_COURSE_ID
~~~

### Why Have Both a Factory and Checks in the Constructor?

TypeScript's `private constructor` prevents TypeScript callers from accidentally calling `new CourseId(...)`, but the `private` keyword is mainly a compile-time restriction. In a JavaScript runtime, it should not be treated as an authentication or security boundary.

Placing critical checks inside the constructor reduces the risk of an internal creation path bypassing invariants. The factory adds **input parsing and normalization**. Never create an object first and then call a `validateLater()` method.

Here the properties hold a primitive `string`; `Object.freeze(this)` prevents property reassignment at runtime. For value objects containing arrays, nested objects, or `Date`, additional protection for mutable references is needed as shown later.

### Two Different Levels of Correctness

- **Type correctness:** `CourseId.from(123)` is rejected because it is not a string.
- **Domain correctness:** `CourseId.from("lesson-101")` is rejected even though it is a valid JavaScript string.

A simple type check like `typeof raw === "string"` cannot replace the confirmed format rules.

## 6. A Multi-Field Value Object: EnrollmentWindow

A valid time interval must satisfy **relationships across multiple fields**. Checking each timestamp individually is not enough.

In this example:

- Both endpoints are **Unix timestamps in milliseconds**.
- Each timestamp is a safe, non-negative integer representable by a JavaScript `Date`.
- The start time is **strictly less than** the end time.
- When checking whether a learner can enroll at time `nowMs`, the interval uses the **[startAtMs, endAtMs)** convention: inclusive of the start time and exclusive of the end time.

~~~typescript
// domain/enrollment-window.ts
import { DomainValueError } from "./value-objects";

export class EnrollmentWindow {
  private constructor(
    public readonly startAtMs: number,
    public readonly endAtMs: number
  ) {
    if (
      !EnrollmentWindow.isValidInstant(startAtMs) ||
      !EnrollmentWindow.isValidInstant(endAtMs) ||
      startAtMs >= endAtMs
    ) {
      throw new DomainValueError("INVALID_ENROLLMENT_WINDOW");
    }
    Object.freeze(this);
  }

  private static isValidInstant(value: unknown): value is number {
    return typeof value === "number" &&
      Number.isSafeInteger(value) &&
      value >= 0 &&
      value <= 8_640_000_000_000_000; // JavaScript Date range limit.
  }

  static create(startAtMs: unknown, endAtMs: unknown): EnrollmentWindow {
    if (
      !this.isValidInstant(startAtMs) ||
      !this.isValidInstant(endAtMs)
    ) {
      throw new DomainValueError("INVALID_ENROLLMENT_WINDOW");
    }
    return new EnrollmentWindow(startAtMs, endAtMs);
  }

  contains(nowMs: number): boolean {
    if (!EnrollmentWindow.isValidInstant(nowMs)) {
      throw new DomainValueError("INVALID_TIME");
    }
    return this.startAtMs <= nowMs && nowMs < this.endAtMs;
  }

  equals(other: EnrollmentWindow): boolean {
    return this.startAtMs === other.startAtMs &&
      this.endAtMs === other.endAtMs;
  }
}
~~~

Usage example:

~~~typescript
const window = EnrollmentWindow.create(1_000, 2_000);

window.contains(999);   // false
window.contains(1_000); // true
window.contains(1_999); // true
window.contains(2_000); // false

EnrollmentWindow.create(2_000, 2_000); // Error: empty window
EnrollmentWindow.create(3_000, 2_000); // Error: invalid order
EnrollmentWindow.create(NaN, 2_000);   // Error: invalid instant
~~~

Defining a half-open interval is a **business decision that must be stated explicitly**. If the product specifies “enrollment is still allowed exactly at the deadline,” use a closed interval at the end or express the deadline with a different rule. Do not switch `<` to `<=` on a whim while coding.

### Where Are Time Zones Handled?

The value object uses **absolute instants**. If an administrator enters “17:00 on Dec 10 in Vietnam,” an adapter or time conversion service must interpret it using an explicitly identified time zone, then pass the timestamp into the domain. Do not secretly call `Date.parse()` on an ambiguous local string inside the constructor.

If the domain needs to represent *recurring daily local hours*, such as “open from 08:00 to 17:00 every day in Asia/Ho_Chi_Minh,” that is a **different concept** from an absolute timestamp interval; design a corresponding value object instead of misusing `EnrollmentWindow`.

### Why Not Call Date.now() in the Constructor?

Checking “is the current time within the window?” is **a point-in-time decision**, not an invariant of the window. The interval `[1000,2000)` remains a valid window after the clock has passed 2000.

A use case can obtain the time from a `Clock` port and call `window.contains(clock.nowMs())`. That way boundary tests do not depend on real wall-clock time.

## 7. A Value Object with a Bounded Number: ProgressPercent

Some domains have natural bounds. If learning progress is measured as an integer percentage, every instance must fall within [0, 100].

~~~typescript
// domain/progress-percent.ts
import { DomainValueError } from "./value-objects";

export class ProgressPercent {
  private constructor(public readonly value: number) {
    if (
      !Number.isInteger(value) ||
      value < 0 ||
      value > 100
    ) {
      throw new DomainValueError("INVALID_PROGRESS_PERCENT");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): ProgressPercent {
    if (typeof raw !== "number" || !Number.isFinite(raw)) {
      throw new DomainValueError("INVALID_PROGRESS_PERCENT");
    }
    return new ProgressPercent(raw);
  }

  increaseBy(points: number): ProgressPercent {
    if (!Number.isInteger(points) || points < 0) {
      throw new DomainValueError("INVALID_PROGRESS_PERCENT");
    }
    return ProgressPercent.from(this.value + points);
  }

  equals(other: ProgressPercent): boolean {
    return this.value === other.value;
  }
}
~~~

~~~typescript
const initial = ProgressPercent.from(40);
const next = initial.increaseBy(20);

initial.value; // 40: old instance unchanged
next.value;    // 60: new instance

ProgressPercent.from(100.5); // Error: not an integer
initial.increaseBy(90);      // Error: result exceeds 100
~~~

The **return a new instance** approach ensures a transformation never transitions the current object through an invalid state. If the domain supports fractional progress, define **rounding and precision rules** instead of forcing integers for convenience.

One case to distinguish: “progress recomputed from completed lessons” may allow the value to decrease when course content changes. Therefore, do not invent an invariant “progress can only increase” unless confirmed. `ProgressPercent` itself only guards the value range, while increment/decrement policies belong to the appropriate business behavior.

## 8. Values with Units: TuitionAmount

The number `100` does not tell you whether it is **100 dong**, **100 cents**, **100%**, or **100 minutes**. Value objects bring units into the contract and prevent mix-ups.

Tuition example: the system supports `VND` and `USD`; amounts are represented in **minor units**: dong for VND and cents for USD. Tuition in this model is non-negative. This is a rule of **TuitionAmount**, not a rule that every `Money` type must be non-negative (balances or adjustment entries can be negative per business rules).

~~~typescript
// domain/tuition-amount.ts
import { DomainValueError } from "./value-objects";

export type Currency = "VND" | "USD";

export class TuitionAmount {
  private constructor(
    public readonly minorUnits: number,
    public readonly currency: Currency
  ) {
    if (
      !Number.isSafeInteger(minorUnits) ||
      minorUnits < 0 ||
      (currency !== "VND" && currency !== "USD")
    ) {
      throw new DomainValueError("INVALID_TUITION_AMOUNT");
    }
    Object.freeze(this);
  }

  static fromMinorUnits(
    rawAmount: unknown,
    rawCurrency: unknown
  ): TuitionAmount {
    if (
      typeof rawAmount !== "number" ||
      !Number.isSafeInteger(rawAmount) ||
      rawAmount < 0 ||
      (rawCurrency !== "VND" && rawCurrency !== "USD")
    ) {
      throw new DomainValueError("INVALID_TUITION_AMOUNT");
    }
    return new TuitionAmount(rawAmount, rawCurrency);
  }

  add(other: TuitionAmount): TuitionAmount {
    if (this.currency !== other.currency) {
      throw new DomainValueError("CURRENCY_MISMATCH");
    }

    // The factory also checks when addition exceeds safe integer range.
    return TuitionAmount.fromMinorUnits(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }

  equals(other: TuitionAmount): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
~~~

~~~typescript
const fee = TuitionAmount.fromMinorUnits(150_000, "VND");
const supplement = TuitionAmount.fromMinorUnits(50_000, "VND");

const total = fee.add(supplement);
total.minorUnits; // 200000
fee.minorUnits;   // 150000: original object unchanged

fee.add(TuitionAmount.fromMinorUnits(1_000, "USD"));
// Error CURRENCY_MISMATCH, does not auto-add two currencies.
~~~

Do not use floating-point multiplication/division without rounding rules to represent money directly as `number`. If discounts, taxes, or currency conversions are needed, the domain must specify **the rounding method, units, exchange rate, and effective timestamp**. Value objects clarify the inputs and outputs of those calculations.

## 9. Immutability Protects Invariants After Creation

Validating at construction time is only half the job. If callers can mutate internal values afterward, invariants can still be broken.

### 9.1. Pitfalls with Arrays and Nested Objects

~~~typescript
class UnsafePrerequisites {
  constructor(public readonly courseIds: string[]) {}
}

const original = ["course-1"];
const prerequisites = new UnsafePrerequisites(original);

original.push("invalid-value");
prerequisites.courseIds.push("another-invalid-value");
// readonly only prevents property reassignment, not pushing into the array.
~~~

Furthermore, even `Object.freeze(this)` only freezes the **direct properties** of the object. An array held inside can still be modified if it is not copied and protected.

### 9.2. Copy, Normalize, and Freeze Internal Data

~~~typescript
// domain/prerequisite-course-ids.ts
import { CourseId } from "./value-objects";

export class PrerequisiteCourseIds {
  readonly #values: readonly string[];

  private constructor(values: readonly string[]) {
    this.#values = Object.freeze([...values]);
    Object.freeze(this);
  }

  static from(raw: unknown): PrerequisiteCourseIds {
    if (!Array.isArray(raw)) {
      throw new Error("INVALID_PREREQUISITES");
    }

    const normalized = raw.map(item => CourseId.from(item).value);
    const unique = [...new Set(normalized)].sort();

    // The limit on prerequisite count is an illustrative policy.
    if (unique.length > 20) {
      throw new Error("TOO_MANY_PREREQUISITES");
    }

    return new PrerequisiteCourseIds(unique);
  }

  toArray(): string[] {
    return [...this.#values];
  }

  equals(other: PrerequisiteCourseIds): boolean {
    const a = this.#values;
    const b = other.#values;
    return a.length === b.length &&
      a.every((value, index) => value === b[index]);
  }
}
~~~

This example assumes the prerequisite set **is order-independent** and duplicate codes are collapsed into one value. Therefore, the factory normalizes, deduplicates, and sorts. If prerequisite order has business meaning, do not sort like this automatically.

Even if the caller passes a mutable array or calls `toArray()` and modifies the returned array, the internal array remains copied and frozen. This class stores **primitive strings**, avoiding deeply nested object risks; if it stores potentially mutable value objects, evaluate reference leakage risks.

## 10. Value-Based Equality and Intentional Normalization

A hallmark of value objects is that **two objects with the same meaning are considered equal**. This differs from `===` comparison on two JavaScript class instances.

~~~typescript
const x = CourseId.from(" COURSE-17 ");
const y = CourseId.from("course-17");

x === y;      // false: two different references
x.equals(y); // true: same normalized value
~~~

### Three Things to Clarify

1. **Canonical form:** if the value is case-insensitive, normalize at creation time. If case-sensitive, do not lowercase automatically.
2. **Components participating in comparison:** `TuitionAmount` must compare both the amount **and** the currency code; `EnrollmentWindow` compares both timestamps.
3. **Ordering semantics:** a prerequisite list may be treated as an unordered set; an ordered learning path is not.

Do not use `JSON.stringify(a) === JSON.stringify(b)` as a general equality rule: field order, unrelated data, `Date` types, or nested structures can cause comparisons to diverge from domain meaning.

When using value objects as `Map` keys, remember that `Map` compares objects by identity by default. You can use a **canonical key** derived from verified primitive values, or a structure supporting value equality. Do not assume two different `CourseId` instances will hit the same entry in `Map<CourseId, ...>`.

## 11. Where Do Value Objects Live in Clean Architecture?

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Inbound adapter"]
    UC["EnrollStudent<br/>Use case"]
    C["Course<br/>Entity"]
    CID["CourseId<br/>Value Object"]
    W["EnrollmentWindow<br/>Value Object"]
    PORT["CourseCatalog<br/>Application port"]
    PG["PostgresCourseCatalog<br/>Outbound adapter"]
    DB[("Database")]

    HTTP --> UC
    UC --> C
    C --> CID
    C --> W
    UC --> PORT
    PG -.->|"implements"| PORT
    PG --> DB
~~~

Value objects typically belong to the **domain**, alongside entities and business rules. They do not need to import controllers, database schemas, ORMs, or frameworks. Adapters are allowed to know domain types in order to construct, reconstitute, or convert data across boundaries.

The **Dependency Rule** governs source-code dependency direction: controllers/application can import `CourseId`; adapters can call `CourseId.from(...)`; however, `CourseId` must not import `PostgresCourseRepository` to validate formats.

### Example of an Entity Using Multiple Value Objects

~~~typescript
// domain/course.ts
import { CourseId } from "./value-objects";
import { EnrollmentWindow } from "./enrollment-window";
import { TuitionAmount } from "./tuition-amount";

export class Course {
  constructor(
    public readonly id: CourseId,
    public readonly enrollmentWindow: EnrollmentWindow,
    public readonly tuition: TuitionAmount
  ) {}

  ensureAcceptingEnrollmentAt(nowMs: number): void {
    if (!this.enrollmentWindow.contains(nowMs)) {
      throw new Error("COURSE_ENROLLMENT_CLOSED");
    }
  }
}
~~~

Here:

- `CourseId` prevents malformed IDs.
- `EnrollmentWindow` prevents invalid time intervals.
- `TuitionAmount` prevents invalid tuition amounts or unit mix-ups.
- `Course` adds the policy “enrollment is allowed at this time.”

**Not every rule of `Course` lives in value objects.** For instance, `PUBLISHED` status, seat capacity limits, or approval conditions may be entity/domain policies. Value objects protect the values they own, rather than replacing all business logic.

## 12. Crossing Adapter Boundaries: From Raw Data to Valid Values

HTTP, JSON, databases, and messages can all contain invalid data. TypeScript interfaces only check what the compiler sees; runtime JSON does not magically become a `CourseId` via type casting.

### 12.1. Do Not Use Type Assertions to Bypass Validation

~~~typescript
// Unsafe:
const fromApi = JSON.parse('{"courseId":123}');
const id = fromApi.courseId as CourseId;
// Still a number at runtime; factory never ran.
~~~

The solution is to call the real factory:

~~~typescript
// At inbound adapter or application boundary:
const parsed: unknown = JSON.parse('{"courseId":"COURSE-17"}');

if (typeof parsed !== "object" || parsed === null) {
  throw new Error("INVALID_REQUEST");
}

const courseId = CourseId.from(
  (parsed as Record<string, unknown>).courseId
);
~~~

This shows how an incoming string/JSON is converted into a valid value object. In real applications, adapters often use a schema validator to verify request structure first; **the domain factory still retains responsibility for enforcing `CourseId`'s own invariants**.

### 12.2. Repositories Reconstitute Through Factories

~~~typescript
// adapters/persistence/course-mapper.ts (sketch)
type CourseRow = {
  course_id: unknown;
  starts_at_ms: unknown;
  ends_at_ms: unknown;
  fee_minor_units: unknown;
  fee_currency: unknown;
};

function toDomainCourse(row: CourseRow): Course {
  return new Course(
    CourseId.from(row.course_id),
    EnrollmentWindow.create(row.starts_at_ms, row.ends_at_ms),
    TuitionAmount.fromMinorUnits(
      row.fee_minor_units,
      row.fee_currency
    )
  );
}
~~~

If a record is corrupted, the mapper will receive a domain error. Never silently fill in `0` or fake strings to “resurrect” invalid data. Log/flag records needing attention, fix migrations, or decide a remediation workflow based on policy.

### 12.3. Convert Back to Primitives at the Right Time When Exiting

An HTTP adapter can convert `CourseId` back to `id.value` when building JSON; a persistence adapter can map `TuitionAmount.minorUnits` and `currency` to appropriate columns. This is **boundary representation**, not a reason for the use case to turn every domain type into `string` end-to-end.

Integration messages should have explicit schemas/versions; do not send raw class instances or ORM objects directly. When receiving messages, consumers must likewise parse and validate value objects against the active contract.

## 13. Use Cases Orchestrate, Value Objects Guard Values

Suppose the course enrollment use case needs to look up `Course` and apply domain policy at the current instant:

~~~typescript
// application/enroll-student.ts (illustrative)
import { CourseId } from "../domain/value-objects";
import { Course } from "../domain/course";

export interface CourseCatalog {
  findById(id: CourseId): Promise<Course | null>;
}

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentWriter {
  createOnce(input: {
    studentId: string;
    courseId: CourseId;
  }): Promise<"created" | "exists">;
}

export class EnrollStudent {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly writer: EnrollmentWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    courseId: string;
    studentId: string;
  }): Promise<"created" | "exists"> {
    if (!input.studentId.trim()) {
      throw new Error("INVALID_STUDENT_ID");
    }

    // Only accept a valid CourseId for the rest of the workflow.
    const courseId = CourseId.from(input.courseId);
    const course = await this.courses.findById(courseId);

    if (!course) throw new Error("COURSE_NOT_FOUND");
    course.ensureAcceptingEnrollmentAt(this.clock.nowMs());

    return this.writer.createOnce({
      studentId: input.studentId,
      courseId
    });
  }
}
~~~

The `CourseCatalog` and `EnrollmentWriter` ports live in the application layer and are implemented by outer adapters. `Clock` enables deterministic time testing. The use case does not import SQL, HTTP requests, or an ORM library.

Here `studentId` remains a string with minimal validation; if learner codes have independent domain rules, create a corresponding `StudentId` value object rather than having multiple use cases validate it themselves. The example focuses solely on `CourseId`.

**Note on concurrency:** Even with a valid `CourseId`, two concurrent requests can still create duplicate enrollments if persistence merely checks existence then inserts. If the business requires uniqueness, `EnrollmentWriter.createOnce` must be implemented atomically by the adapter using appropriate transactions/unique constraints. Value objects guarantee **valid single values**, not cross-record invariants.

## 14. Reporting Creation Errors: Exceptions vs. Result

Both approaches to signaling value rejection are valid if applied consistently across the system.

### 14.1. Throwing Domain Errors

For example, `CourseId.from(raw)` throws `DomainValueError("INVALID_COURSE_ID")`. Advantage: callers receive a `CourseId` directly on the happy path; disadvantage: errors must be caught and translated at the appropriate boundary.

### 14.2. Returning a Result

A factory can explicitly return a success/failure outcome:

~~~typescript
import {
  CourseId,
  DomainValueError,
  ValueErrorCode
} from "./value-objects";

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: ValueErrorCode };

function parseCourseId(raw: unknown): Result<CourseId> {
  try {
    return { ok: true, value: CourseId.from(raw) };
  } catch (error) {
    if (error instanceof DomainValueError) {
      return { ok: false, code: error.code };
    }
    throw error; // Do not swallow unexpected errors.
  }
}
~~~

At the call site:

~~~typescript
const result = parseCourseId("wrong-format");

if (!result.ok) {
  // Map error code to HTTP 400 at the adapter,
  // or report the corresponding error via CLI.
  console.log(result.code);
} else {
  // In this branch value is guaranteed to be a valid CourseId.
  console.log(result.value.value);
}
~~~

Choosing exceptions or `Result` matters less than **never returning an invalid value** or an object with an `isValid = false` flag that keeps circulating in the domain.

The domain only needs to emit meaningful error codes. Presenters/controllers are responsible for picking HTTP statuses and message wording. Do not put `HttpException` or framework response objects inside value objects.

## 15. Testing Creation-Time Validation

Value object tests should focus on **boundary values**, **external inputs**, **field relationships**, **equality**, and **resistance to post-creation mutation**.

### 15.1. Testing CourseId and Normalization

~~~typescript
import { strict as assert } from "node:assert";
import {
  CourseId,
  DomainValueError
} from "../domain/value-objects";

const first = CourseId.from(" COURSE-17 ");
const second = CourseId.from("course-17");

assert.equal(first.value, "course-17");
assert.equal(first.equals(second), true);
assert.equal(first === second, false);

for (const raw of ["", " ", "lesson-17", 17, null, {}]) {
  assert.throws(
    () => CourseId.from(raw),
    (error: unknown) =>
      error instanceof DomainValueError &&
      error.code === "INVALID_COURSE_ID"
  );
}
~~~

### 15.2. Testing Time Boundaries

~~~typescript
import { EnrollmentWindow } from "../domain/enrollment-window";

const window = EnrollmentWindow.create(1_000, 2_000);
assert.equal(window.contains(999), false);
assert.equal(window.contains(1_000), true);
assert.equal(window.contains(1_999), true);
assert.equal(window.contains(2_000), false);

for (const pair of [
  [2_000, 2_000],
  [3_000, 2_000],
  [Number.NaN, 2_000],
  [-1, 2_000],
  [1_000, "2000"]
] as const) {
  assert.throws(
    () => EnrollmentWindow.create(pair[0], pair[1]),
    (error: unknown) =>
      error instanceof DomainValueError &&
      error.code === "INVALID_ENROLLMENT_WINDOW"
  );
}
~~~

### 15.3. Testing Immutability and Transformations

~~~typescript
import { ProgressPercent } from "../domain/progress-percent";
import { TuitionAmount } from "../domain/tuition-amount";

const progress = ProgressPercent.from(70);
const increased = progress.increaseBy(20);

assert.equal(progress.value, 70);
assert.equal(increased.value, 90);

assert.throws(() => progress.increaseBy(40)); // exceeds 100

const feeA = TuitionAmount.fromMinorUnits(100_000, "VND");
const feeB = TuitionAmount.fromMinorUnits(20_000, "VND");
const sum = feeA.add(feeB);

assert.equal(sum.minorUnits, 120_000);
assert.equal(feeA.minorUnits, 100_000);

assert.throws(() => feeA.add(
  TuitionAmount.fromMinorUnits(100, "USD")
));
~~~

### 15.4. Testing Against Reference Leakage

~~~typescript
const input = ["course-2", "course-1"];
const prerequisites = PrerequisiteCourseIds.from(input);

input.push("course-3");
const exported = prerequisites.toArray();
exported.push("course-4");

assert.deepEqual(
  prerequisites.toArray(),
  ["course-1", "course-2"]
);
~~~

The test above proves that mutating both the input and the result of `toArray()` does not alter the value object. Remember to import `PrerequisiteCourseIds` from the corresponding module when adding this test to a project.

**Most important test:** the factory cannot produce an invalid instance, even when given `unknown` input. The tests above only verify the in-memory classes; integration tests for adapters and the database are still needed whenever there are cross-record rules or schema conversions.

## 16. Common Mistakes

| Mistake | Why It Fails to Protect Invariants | How to Improve |
| --- | --- | --- |
| Public constructor taking any primitive | Callers can create invalid values directly | Factory/constructor verifies invariants |
| Creating the object then calling `validate()` later | Invalid object exists before validation | Validate before returning the object |
| Using `as CourseId` on JSON | Type assertion runs no runtime validation | Parse `unknown` input through factory |
| Relying only on `readonly` for mutable arrays | Array can still have `push()` called | Copy, freeze, and avoid leaking references |
| Having `Object.freeze(this)` and assuming nested objects are immutable | Shallow freeze does not lock nested contents | Use immutable primitives/values or clone/freeze appropriately |
| Accepting any string and trimming in use cases | Some places trim, others do not; equality diverges | Normalize consistently in factory if domain allows |
| Calling `Date.now()` in a time-window constructor | A valid window today could become “invalid” tomorrow | Value object models the interval; policy/use case checks current time |
| Using floats for tuition and adding without rules | Precision and unit drift | Minor units + checked operations |
| Comparing two value objects with `===` | Different class instances despite equal value | Semantic `equals` method |
| Using `Map<CourseId, ...>` with newly created instances | `Map` compares by identity, so lookups can fail | Canonical primitive key or value-aware map |
| Automatically lowercasing codes when codes are case-sensitive | Alters business identifier | Confirm normalization policy |
| Passing a database client into a factory | Domain becomes tied to infrastructure | Adapter fetches data; factory only validates values |
| Hiding malformed data with fake default values | Corrupted data continues flowing through the system | Report errors or handle migrations with control |
| Creating classes for every string without rules | Excessive abstraction harms readability | Only use VOs when carrying clear semantics, rules, or units |
| Having a value object verify uniqueness via a query | Couples it to the database, hard to test | Enforce uniqueness via port/adapter and constraints |
| Changing VO schema without considering legacy data | Reconstituting old records may fail | Versioning/migration, backward compatibility per domain decision |

## 17. Value Object Design Checklist

When adding a value object, check these questions:

1. **Is the domain concept clear?** Are the name and rules confirmed from business needs?
2. **Can invariants be written as concrete conditions?** For example, `0 <= progress <= 100` or `start < end`.
3. **Do all creation paths validate?** Including factories, deserializers, reconstitution, and persistence mappers.
4. **Can runtime input be `unknown`?** Are types checked before reading fields and performing operations?
5. **Are there normalization rules?** Does normalization preserve meaning and get applied consistently?
6. **Are units and time bases clear?** Distinguish cents/dong, milliseconds/seconds, absolute timestamps/local times.
7. **Is the object immutable after creation?** Can callers mutate properties, arrays, `Date`, or internal objects?
8. **Do operations return valid results?** Does adding money, increasing progress, or shifting intervals re-verify invariants?
9. **Is equality value-based?** Which fields participate, and is a canonical key needed?
10. **Does the domain remain framework-independent?** No imports of ORMs, HTTP requests, database clients, or message brokers.
11. **Do errors have domain meaning?** Distinguish value-creation errors from behavioral business errors and infrastructure failures.
12. **Do tests cover boundaries and bad data?** Including empty inputs, wrong types, limits, `NaN`, `Infinity`, and mutable references?

A good value object lets use case and entity code speak in **trustworthy business concepts**, instead of passing ambiguous primitives and repeating `if` checks across layers.

## 18. Practice Exercises

### Exercise 1 — Certificate Code

Design `CertificateCode` from a string of the form `CERT-YYYY-NNNNN`. State normalization rules, rejected cases, and how two instances are compared.

**Hint:** Separate format issues, valid year/sequence ranges, and case-sensitivity policy. The factory accepts `unknown` and validates before returning the object. If the code must be unique in the database, that is an additional constraint outside a single value object.

### Exercise 2 — Daily Online Study Window

A course opens enrollment from 08:00 to 17:00 **every day** in local time. Should you use `EnrollmentWindow(startTimestamp, endTimestamp)` for this daily recurring policy?

**Hint:** Not quite. An absolute time interval differs from a recurring time-zone schedule. Design a value containing start/end clock times and time zone, then define how to evaluate a specific instant against it.

### Exercise 3 — Learning Progress

An API sends `progress = "75"` as a string. Should `ProgressPercent.from(raw)` automatically coerce strings into numbers?

**Hint:** That is a data contract decision. The domain factory can reject mismatched types; the API adapter performs controlled conversion if the protocol specifies numeric strings. Do not silently coerce arbitrary unknown values into numbers.

### Exercise 4 — Course Prerequisites

A `PrerequisiteCourseIds` object holds an array of validated course codes. Is a getter returning `[...values]` always safe enough?

**Hint:** If elements are primitive strings, it suffices for elements. If they are mutable objects containing arrays/`Date` inside, a shallow copy can leak references. Choose immutable structures or appropriate cloning.

### Exercise 5 — Adding Tuition Fees

Why shouldn't `TuitionAmount(100, "USD")` be added directly to `TuitionAmount(100, "VND")`?

**Hint:** Both are numbers, yet they have different units; addition requires explicit currency conversion rules, exchange rates, and effective timestamps. Do not mix display formatting with currency policies.

### Exercise 6 — Two CourseIds in a Map

~~~typescript
const map = new Map<CourseId, string>();
map.set(CourseId.from("course-17"), "Course A");

map.get(CourseId.from("course-17")); // What is the result?
~~~

**Hint:** `undefined`, because the two objects differ by reference. You can use `map.set(courseId.value, ...)` with a canonical key or a lookup structure with value equality.

### Exercise 7 — Domain and Database

The application permits only one enrollment per learner–course pair. Should an SQL uniqueness check be added inside `CourseId.from(...)` or `EnrollmentId.from(...)`?

**Hint:** No. Each value object only guards the value semantics of its ID. Cross-record uniqueness rules must be expressed in the domain/ports and enforced via transactions/unique constraints in the adapter.

## 19. Key Takeaways

**A Value Object should only exist if its value is valid from the moment of creation**, and must be designed so it cannot be turned into an invalid value afterward. Factories, invariant-checking constructors, runtime validation, immutable representations, operations returning new instances, and value-based equality all serve this goal.

In Clean Architecture, value objects belong to the domain language: they know nothing of HTTP, ORMs, or databases. Use cases consume verified values, adapters convert data across boundaries, and constraints requiring cross-record consistency must be enforced by infrastructure through explicit contracts. **Placing validation right at creation stops invalid states at the root and eliminates duplicated checks throughout the system.**
