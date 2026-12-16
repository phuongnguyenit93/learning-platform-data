# Distinguishing Value Objects from Entities Based on Value and Identity

## 1. The Core Question: Are Two Similar-Looking Objects the Same?

In a course management system, we may encounter two tuition fees both equal to `150.000 VND`, two enrollment codes both equal to `enr-100`, or two enrollments with the same learner and course. The question “are they equal?” must be answered based on **business meaning**, not just on how the programming language compares objects.

In **Clean Architecture**, the domain model must accurately represent two important kinds of concepts:

- **Value Object (VO):** distinguished by **values carrying business meaning**. Two VOs with the same relevant value components are considered equal, even if they were created at different times.
- **Entity:** distinguished by **continuous identity** over time. An entity can change its attributes or state while remaining the **same entity**; two entities with identical attributes are not necessarily the same one.

This lesson belongs to the **Value Object** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The goal of the module is to apply Clean Architecture to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**; design entities, use cases, boundaries, adapters, composition roots, and dependency tests to refactor systems for easier change.

After this lesson, learners will be able to identify which concepts should be VOs and which should be entities, implement them in TypeScript, handle value-based and identity-based comparisons, and protect domain boundaries when working with APIs/ORMs.

> **The most important classification question:** If all descriptive attributes are identical, does the business still need to say “these are two different objects”? If **yes**, it is very likely an entity. If **no**, and the value components fully define its meaning, it can be a Value Object.

## 2. Direct Comparison: Value Object vs. Entity

| Criterion | Value Object | Entity |
| --- | --- | --- |
| Basis of distinction | **Values** of meaningful components | Stable **identity** within the business context |
| Equality | Two objects are equal if their corresponding value components are equal | Two objects are the same entity if they share the same **identity**, even if attributes differ |
| Own identity | Does not need an independent identity to distinguish equivalent copies | Needs an identity within a defined scope |
| Lifecycle | Typically created, used, and replaced with a new value | Has a lifecycle; state can change over time |
| Mutation | Typically **immutable**; modified by creating a new VO | Can change state through controlled behavior |
| Examples | `Money(150000, VND)`, `DateRange`, `EmailAddress` when the domain treats email as a value | `Learner`, `Course`, `Enrollment`, `Order` |
| Data comparison | Compares all meaningful fields, including units | Compares identity; comparing state is a separate question |
| Storage | Can be columns, JSON, embedded types, or a separate table depending on technique | Usually requires a way to maintain identity and version/lifecycle |
| When reconstituted from DB | Two VOs reconstituted with the same values remain domain-equivalent | An entity reconstituted from the same identity still represents one business entity |

**Immutability is a very important design choice for VOs**, but it is not a “syntactic definition” that can be applied mechanically. The fundamental distinction remains **value equality** versus **identity continuity**. Immutability ensures that a VO does not silently change its meaning while being used elsewhere.

**An entity is not synonymous with a table that has an `id` column.** If a type is merely an amount of money or a time interval, having an ORM add an auto-increment key to store it in a table does not by itself create a meaningful identity in the domain.

### 2.1. Two Different Questions About “Equality”

With two monetary amounts:

```text
a = Money(150000, "VND")
b = Money(150000, "VND")

Do a and b have the same economic value?     Yes.
Are a and b the same object in RAM?          Not necessarily.
```

With two versions of the same enrollment:

```text
enrollment at 09:00:
  id = "enr-100", status = ACTIVE

enrollment at 10:00:
  id = "enr-100", status = CANCELLED

Is it the same enrollment?   Yes, because it has the same identity.
Is the state the same?       No.
```

Conversely, two enrollments with the same `courseId`, the same fee, and the same status, but different `enrollmentId`s, **are not the same entity**. Whether the same learner/course is allowed to appear multiple times is an **additional business rule** (e.g., prohibiting duplicate active enrollments), which does not automatically turn two different identities into the same entity.

## 3. Running Scenario: Course Enrollment

Suppose an online learning platform offers the course `course-clean-101` with a tuition fee of **150,000 VND**. Learner `learner-42` enrolls and receives enrollment code `enr-100`.

In this simple model:

- `Money` represents a monetary amount with a currency and an integer number of minor units: **Value Object**.
- `EnrollmentId` represents the identifying value of an enrollment: **Value Object**.
- `Enrollment` represents the enrollment with a lifecycle from `ACTIVE` to `CANCELLED`: **Entity**.
- `Course` (if course lifecycle management is needed) is another entity, with identity `courseId`; the course name and price may change, yet the course remains the same one.

To avoid cluttering the main topic, the code below does not implement payment, tax, seat reservation, or email sending. The TypeScript examples focus on **domain contracts and comparison behavior**, with cross-file imports explained in the architecture section.

### Relationship Diagram

```mermaid
classDiagram
  class Enrollment {
    +EnrollmentId id
    +string learnerId
    +string courseId
    +Money fee
    +EnrollmentStatus status
    +cancel()
    +hasSameIdentity(other)
  }
  class EnrollmentId {
    +string value
    +equals(other)
  }
  class Money {
    +number minorUnits
    +Currency currency
    +equals(other)
    +add(other)
  }
  Enrollment --> EnrollmentId : identity represented by VO
  Enrollment --> Money : value-bearing attribute
```

**No contradiction:** `EnrollmentId` is a VO even though it holds the **value used as the entity's identity**. The `EnrollmentId("enr-100")` object itself and another copy with the same string are two equal VOs; it is the `Enrollment` entity itself that has identity and a lifecycle.

## 4. Building a Value Object: Money

### 4.1. Invariants to Model

A monetary amount is not just a number. `150000 VND` and `150000 USD` cannot be considered equal, nor can they be added directly.

For this example:

- `minorUnits` is the **integer count of minor units** of the currency: VND uses dong, USD uses cents.
- `currency` is the currency type (restricted to `VND | USD` in the example).
- The amount must lie within JavaScript's **safe integer** range.
- `add()` only allows adding the same currency; the result is a new VO.
- `equals()` compares **both the amount and the currency**.
- A VO does not need an `id` property just to compare two monetary values.

### 4.2. TypeScript: An Immutable Value Object

```ts
// domain/Money.ts
export type Currency = "VND" | "USD";

export class InvalidMoney extends Error {}

export class Money {
  private constructor(
    readonly minorUnits: number,
    readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static ofMinorUnits(amount: number, currency: Currency): Money {
    if (!Number.isSafeInteger(amount)) {
      throw new InvalidMoney("AMOUNT_MUST_BE_SAFE_INTEGER");
    }
    if (currency !== "VND" && currency !== "USD") {
      throw new InvalidMoney("UNSUPPORTED_CURRENCY");
    }
    return new Money(amount, currency);
  }

  static vnd(amountInDong: number): Money {
    return Money.ofMinorUnits(amountInDong, "VND");
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new InvalidMoney("CURRENCY_MISMATCH");
    }
    const sum = this.minorUnits + other.minorUnits;
    return Money.ofMinorUnits(sum, this.currency);
  }

  multiply(quantity: number): Money {
    if (!Number.isSafeInteger(quantity) || quantity < 0) {
      throw new InvalidMoney("INVALID_QUANTITY");
    }
    return Money.ofMinorUnits(this.minorUnits * quantity, this.currency);
  }
}
```

`Object.freeze(this)` supports runtime immutability for the two primitive fields of this class; `readonly` helps TypeScript prevent reassignment at compile time. If a VO contains nested objects/arrays/Dates, **shallow `Object.freeze` is not enough**: you must defensively copy, intentionally deep-freeze, or store only immutable data.

This example allows negative amounts because a general `Money` can represent refunds or adjustments. The rule “tuition fees must be non-negative” belongs to the tuition calculation context, not necessarily as a global invariant of every `Money`.

### 4.3. Comparing Values, Not References

```ts
const first = Money.vnd(150_000);
const second = Money.vnd(150_000);
const third = Money.vnd(200_000);
const dollars = Money.ofMinorUnits(150_000, "USD");

console.log(first === second);         // false: two objects with different references
console.log(first.equals(second));     // true: same value
console.log(first.equals(third));      // false: different amount
console.log(first.equals(dollars));    // false: different currency
```

In JavaScript/TypeScript, `===` on objects checks **references**, not calling `equals()` automatically. Therefore, writing `new Money(...) === new Money(...)` and concluding that VOs are “not equal” confuses **language mechanics** with **domain rules**.

Similarly, `new Set([Money.vnd(1), Money.vnd(1)])` can contain **two elements**, because `Set` compares objects by reference. If you need a set of unique VOs by value, use a normalized value-key, a collection library with custom equality, or an appropriate map structure; do not assume `Set` automatically calls `Money.equals()`.

### 4.4. Operations on VOs Produce New Values

```ts
const unitPrice = Money.vnd(150_000);
const feeForTwo = unitPrice.multiply(2);
const discount = Money.vnd(-20_000);
const finalFee = feeForTwo.add(discount);

console.log(unitPrice.minorUnits); // 150000: unchanged
console.log(feeForTwo.minorUnits);  // 300000
console.log(finalFee.minorUnits);   // 280000
```

If the pricing system has discounts, rules for applying discounts, discount caps, and eligibility criteria can live in an entity/domain service. `Money` is only responsible for **arithmetic and currency invariants**, not deciding valid discount amounts for a course.

> Arithmetic note: `Number.isSafeInteger` prevents values from exceeding the range of integers that can be represented accurately. For currencies with fractional parts or problems requiring very high precision, you can use a decimal library or `bigint` along with clear unit, serialization, and limit policies. Do not add two floating-point numbers in dollar units and assume the result is always exact.

## 5. An Entity's ID Can Also Be a Value Object

This is a common point of confusion: **having “ID” in its name does not mean the type itself is an Entity**.

The code `enr-100` is a value. Two objects both wrapping the string `enr-100` are two equivalent values; they have no independent lifecycle. **The `Enrollment` is identified by that ID**, rather than the `EnrollmentId` VO becoming a standalone entity.

```ts
// domain/EnrollmentId.ts
export class InvalidEnrollmentId extends Error {}

export class EnrollmentId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static of(raw: string): EnrollmentId {
    const normalized = raw.trim();

    if (!/^enr-[a-z0-9-]+$/.test(normalized)) {
      throw new InvalidEnrollmentId("INVALID_ENROLLMENT_ID");
    }
    return new EnrollmentId(normalized);
  }

  equals(other: EnrollmentId): boolean {
    return this.value === other.value;
  }
}
```

`EnrollmentId.of()` centralizes normalization and format validation in one place. When data flows through HTTP, DB, or use cases, regex checks do not have to be scattered across adapters. The `enr-...` rule is just an **example convention**, not a format mandated by Clean Architecture.

```ts
const idA = EnrollmentId.of(" enr-100 ");
const idB = EnrollmentId.of("enr-100");
const idC = EnrollmentId.of("enr-101");

console.log(idA.equals(idB)); // true
console.log(idA.equals(idC)); // false
console.log(idA === idB);     // false: different references
```

If identity is unique only within the scope of a **tenant**, **organization**, or **aggregate**, the identity comparison method must reflect that scope. For example, `EnrollmentId("enr-100")` in two different tenants may belong to two different entities if IDs are only unique per tenant; in that case, you must compare the `(tenantId, enrollmentId)` pair or use a global identity. Do not pick comparison criteria arbitrarily just because the database currently has an `id` column.

## 6. Building an Entity: Enrollment Preserves Identity Across State Changes

An enrollment starts as `ACTIVE`, and later the learner may cancel it to `CANCELLED`. When the status changes, the system still needs to know it is the **same `enr-100` enrollment**, in order to trace history, check authorization, process refunds, or reconcile records.

### 6.1. Entity with Identity and Business Behavior

```ts
// domain/Enrollment.ts
import { EnrollmentId } from "./EnrollmentId";
import { Money } from "./Money";

export type EnrollmentStatus = "ACTIVE" | "CANCELLED";

export class EnrollmentViolation extends Error {}

export class Enrollment {
  private constructor(
    readonly id: EnrollmentId,
    readonly learnerId: string,
    readonly courseId: string,
    readonly fee: Money,
    private currentStatus: EnrollmentStatus
  ) {}

  static register(
    id: EnrollmentId,
    learnerId: string,
    courseId: string,
    fee: Money
  ): Enrollment {
    Enrollment.validateFields(learnerId, courseId, fee);
    return new Enrollment(id, learnerId.trim(), courseId.trim(), fee, "ACTIVE");
  }

  // Used when mapping persisted data; invariants must still be validated.
  static reconstitute(
    id: EnrollmentId,
    learnerId: string,
    courseId: string,
    fee: Money,
    status: EnrollmentStatus
  ): Enrollment {
    Enrollment.validateFields(learnerId, courseId, fee);
    if (status !== "ACTIVE" && status !== "CANCELLED") {
      throw new EnrollmentViolation("INVALID_STATUS");
    }
    return new Enrollment(id, learnerId.trim(), courseId.trim(), fee, status);
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new EnrollmentViolation("ENROLLMENT_NOT_ACTIVE");
    }
    this.currentStatus = "CANCELLED";
  }

  hasSameIdentity(other: Enrollment): boolean {
    return this.id.equals(other.id);
  }

  private static validateFields(
    learnerId: string,
    courseId: string,
    fee: Money
  ): void {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new EnrollmentViolation("MISSING_OWNER_OR_COURSE");
    }
    if (fee.currency !== "VND" || fee.minorUnits < 0) {
      throw new EnrollmentViolation("INVALID_COURSE_FEE");
    }
  }
}
```

Here:

- `id` is the **unchanging** identity of the entity, of type `EnrollmentId` (VO).
- `fee` is an attribute of type `Money` (VO) with invariants suitable for a tuition fee.
- `currentStatus` changes via the `cancel()` behavior with precondition checks.
- `hasSameIdentity()` compares the entity's identity, **not all fields**.
- `reconstitute()` is used when recreating the entity from persistence; it validates data so nonsensical states cannot enter the domain.

The simplified example does not yet include a “cancel only before the start date” policy, because that requires time data or an additional policy; do not assume an entity can know the current time without an appropriate input.

### 6.2. Two Different States Are Still the Same Entity

```ts
const id = EnrollmentId.of("enr-100");

const now = Enrollment.register(
  id,
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);
now.cancel();

const snapshotBeforeCancellation = Enrollment.reconstitute(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000),
  "ACTIVE"
);

console.log(now.status);                    // CANCELLED
console.log(snapshotBeforeCancellation.status); // ACTIVE
console.log(now.hasSameIdentity(snapshotBeforeCancellation)); // true
console.log(now === snapshotBeforeCancellation);             // false
```

The two objects at two points in time both represent enrollment `enr-100`, yet **their states are not identical**. The fact that `hasSameIdentity()` returns `true` does not mean they can be substituted for each other when writing to the DB. In a system with concurrent updates, version/optimistic locking or an appropriate consistency mechanism is needed to prevent an older snapshot from overwriting a newer state.

### 6.3. Two Entities with Identical Attributes Can Still Have Different Identities

```ts
const firstEnrollment = Enrollment.register(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

const secondEnrollment = Enrollment.register(
  EnrollmentId.of("enr-101"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

console.log(firstEnrollment.hasSameIdentity(secondEnrollment)); // false
console.log(firstEnrollment.fee.equals(secondEnrollment.fee));   // true
```

These two enrollments have the **same tuition fee value** but not the same identity. If system policy prohibits two active enrollments for the same learner in the same course, the repository/use case must enforce that constraint. **The uniqueness rule of a relationship must not be confused with how entity identity is compared.**

## 7. Entity Continuity Differs from Value Object Immutability

### 7.1. An Entity Changes State Without Changing Identity

```mermaid
stateDiagram-v2
  [*] --> ACTIVE : register
  ACTIVE --> CANCELLED : cancel
  CANCELLED --> ACTIVE : re-register if policy allows
```

Here `Enrollment` keeps the same `EnrollmentId` across state transitions; the **re-register** behavior needs to be explicitly designed if the business allows it. If the product wants “after cancelling, create a new enrollment with a new ID,” that is **a different modeling choice**, not something to be inferred solely from status names.

### 7.2. A Value Object Is Replaced When Its Value Changes

Suppose after a pricing policy change, a course has a new tuition fee:

```ts
const oldFee = Money.vnd(150_000);
const newFee = Money.vnd(180_000);

console.log(oldFee.equals(newFee)); // false
console.log(oldFee.minorUnits);      // 150000, not modified
```

We can replace the `fee` attribute of a `Course` entity with **a new VO** via a valid business behavior, while keeping the `Course`'s identity unchanged. Having two entities reference the same immutable VO does not cause the “changing one place changes another” bug of shared mutable state.

For example, a `Course` entity can define a `changeFee(newFee: Money)` method and validate pricing rules there. There is no need to call `oldFee.setAmount(180000)` because such a setter defeats the meaning of **value immutability**.

### 7.3. Invariants Exist at Multiple Levels

| Invariant | Meaning | Example |
| --- | --- | --- |
| **VO invariant** | The value itself is always valid after creation | `Money` has a safe integer and a supported currency |
| **Entity invariant** | Entity state and state transitions must be valid | Can only cancel when `ACTIVE` |
| **Aggregate invariant** | Conditions that must hold across multiple components within a consistency boundary | A course cannot have more `ACTIVE` enrollments than its capacity |
| **Persistence constraint** | DB supports technical integrity | Unique/index/foreign key/transaction |
| **Communication boundary** | DTO converts and validates untrusted data | HTTP payload cannot construct `Money` arbitrarily |

A valid VO **does not automatically guarantee all aggregate rules**. For instance, `Money.vnd(-5000)` may be valid for an adjustment, whereas the `Course` entity can reject negative tuition fees. Placing rules on the right owner prevents a VO from becoming a “dumping ground” for unrelated policies.

## 8. Choosing Between Entity and Value Object in Practice

### 8.1. Decision Question Flow

```mermaid
flowchart TD
  Start["Identify a business concept"]
  Question1{"Need to track the same object over time?"}
  Entity["Lean toward Entity"]
  Question2{"Can two copies with the same value be swapped?"}
  Value["Lean toward Value Object"]
  Examine["Explore more rules: ownership, lifecycle, uniqueness"]
  Start --> Question1
  Question1 -->|"Yes"| Entity
  Question1 -->|"No"| Question2
  Question2 -->|"Yes"| Value
  Question2 -->|"Unclear"| Examine
  Examine --> Question1
```

This is a **questioning tool**, not an automated algorithm. A concept can be modeled differently depending on the **bounded context** or business rules:

- **EmailAddress** is a VO in a learner profile if only a normalized contact email address is needed. If the system manages multiple addresses with verification status, change history, and individual ownership, the “email address record in an address book” may be an entity, while the email content itself remains a VO.
- **PostalAddress** is typically a VO for a shipping address on an order; however, a “saved address in an address book” may have its own identity, label, priority order, and lifecycle.
- **OrderLine** is sometimes a VO owned by `Order` if it only describes product/quantity/unit price and is replaced as a whole; sometimes it is a child entity when each line has its own ID and adjustment/return history.
- **SeatNumber** is a VO describing a position; **Reservation** is an entity recording who holds which seat. Two tickets with the same seat number in different screenings do not necessarily conflict: **scope** always matters.

### 8.2. Signs You Should Use a Value Object

- The value is completely described by its attributes.
- Two equivalent copies can be swapped without changing business meaning.
- There is no need to track independent history for each copy.
- It has its own invariants/operations: adding money, comparing time ranges, validating identifier codes, converting units.
- Immutability and creating new instances is simpler than mutating in place.
- It can be created in many places without needing a dedicated repository just to “fetch this object by ID.”

### 8.3. Signs You Should Use an Entity

- The business cares about “the same object” even when descriptive fields change.
- It has state and a lifecycle: created, activated, locked, cancelled, restored.
- There are actions tied to identity: cancelling the right enrollment, updating the right course, enforcing authorization on the object.
- History, events, versions, or links to a stable object need to be traced.
- Two objects with identical data can still exist independently and be intentionally distinguished.

### 8.4. Natural Identity vs. Assigned Identity

An entity can use:

- **Natural identity:** an inherently meaningful business code, such as a learner code within an organization's scope.
- **Surrogate identity:** a UUID/ULID/sequence assigned when creating the entity.
- **Composite identity:** a pair `(tenantId, enrollmentId)` or `(courseId, seatNumber)` when the domain requires that scope.

**Choose identity based on domain semantics and uniqueness rules**, then decide how to store it. Whether the ID is generated by the DB is an infrastructure detail; the domain does not need to import an SQL driver. If the ID is generated before saving, the use case can accept an `IdGenerator` port. If the ID is only available after insert, the application needs a suitable ID-returning contract, still without exposing the driver.

## 9. Equality Is Not the Same as Checking “State Equality”

Several bugs happen because the wrong kind of comparison is used.

| Question | Required Comparison Type | Example |
| --- | --- | --- |
| Do two monetary amounts have the same value? | **VO value equality** | `Money.vnd(100).equals(Money.vnd(100))` |
| Are two entities the same enrollment? | **Entity identity equality** | Compare `EnrollmentId` |
| Do two records of the same entity have the same data? | Separate **state/snapshot comparison** | Compare `status`, fee, version, updatedAt |
| Is there a duplicate ACTIVE record for learner/course? | **Business uniqueness constraint** | Business rule and transaction/unique index |
| Are two objects the same RAM reference? | Language **reference identity** | `a === b` in JS |
| Do two events have the same ID for duplicate handling? | **Event identity/idempotency key** | Event or command identifier, not VO equality of payload |

An entity can have a `hasSameIdentity()` method, a separate snapshot comparison method, and uniqueness-checking logic in the repository. **Do not use a single `equals()` function for every meaning of “equal.”**

For example, in an ordering application, two requests with the same product data and quantities are **not necessarily** the same `Order`; conversely, an `Order` changing status from `PENDING` to `SHIPPED` is still the same entity if its identity is preserved. To handle retries, design **idempotency** separately rather than arbitrarily using value equality of the entire payload as identity.

## 10. Passing Entities and Value Objects Across Clean Architecture Boundaries

### 10.1. The Domain Owns Meaning, Adapters Own Format

```mermaid
flowchart TB
    Domain["Domain: Enrollment Entity, EnrollmentId VO, Money VO"]
    Application["Application: CancelEnrollment, EnrollmentRepository port"]
    Http["HTTP Adapter: parse command / present result"]
    Sql["SQL Adapter: map rows / call database"]
    Root["Composition Root: inject implementations"]

    Application -->|"import"| Domain
    Http -->|"import"| Application
    Sql -->|"import"| Application
    Sql -->|"import"| Domain
    Root --> Application
    Root --> Http
    Root --> Sql
```

Arrows indicate **source code dependencies**. The domain does not import HTTP requests, ORM models, SQL rows, or DI frameworks. An `EnrollmentId` VO is created from a string, yet the VO itself contains the validation/normalization; `Money` is reconstituted from storage columns without carrying ORM state.

### 10.2. Use Cases Work with Entities and VOs Without Knowing SQL Classes

```ts
// application/CancelEnrollment.ts
import { Enrollment } from "../domain/Enrollment";
import { EnrollmentId } from "../domain/EnrollmentId";

export interface EnrollmentRepository {
  findById(id: EnrollmentId): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export type CancelEnrollmentCommand = Readonly<{
  enrollmentId: string;
  authenticatedLearnerId: string;
}>;

export class CancelEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(command: CancelEnrollmentCommand): Promise<void> {
    const id = EnrollmentId.of(command.enrollmentId);
    const enrollment = await this.enrollments.findById(id);

    if (!enrollment) throw new Error("ENROLLMENT_NOT_FOUND");
    if (enrollment.learnerId !== command.authenticatedLearnerId) {
      throw new Error("ENROLLMENT_FORBIDDEN");
    }

    enrollment.cancel();
    await this.enrollments.save(enrollment);
  }
}
```

**Identity from the request must be validated** before lookup. The name `authenticatedLearnerId` represents information authenticated at the inbound adapter; the use case still must check whether that learner owns the enrollment.

The use case depends on the `EnrollmentRepository` **port**; the SQL adapter provides the implementation in an outer layer. At the composition root, the application instantiates `new SqlEnrollmentRepository(db)` and injects it into `CancelEnrollment`. Changing the database does not change the equality definition of `Money` or the identity of `Enrollment`.

### 10.3. Mapping from an SQL Row

A simple storage schema:

```text
enrollments
-----------
id          TEXT
learner_id  TEXT
course_id   TEXT
fee_vnd     BIGINT
status      TEXT
version     INTEGER
```

In the outbound SQL adapter, a method to reconstitute the entity might look like:

```ts
// adapters/persistence/mapEnrollmentRow.ts
type EnrollmentRow = {
  id: string;
  learner_id: string;
  course_id: string;
  fee_vnd: string; // driver may return BIGINT as string
  status: "ACTIVE" | "CANCELLED";
  version: number;
};

function mapEnrollmentRow(row: EnrollmentRow): Enrollment {
  const feeVnd = Number(row.fee_vnd);

  if (!Number.isSafeInteger(feeVnd)) {
    throw new Error("FEE_OUT_OF_SAFE_INTEGER_RANGE");
  }

  return Enrollment.reconstitute(
    EnrollmentId.of(row.id),
    row.learner_id,
    row.course_id,
    Money.vnd(feeVnd),
    row.status
  );
}
```

This is **illustrative code**, not the API of a specific SQL driver. `BIGINT` amounts larger than the safe integer range require a different representation (`bigint`/decimal) and a proper conversion contract, rather than coercing to `number` and silently losing precision.

The adapter must also enforce **version/concurrency** when persisting modified entities, because two snapshots with the same ID can hold different states. Comparing IDs only confirms the same entity; it **does not prevent** lost updates.

### 10.4. HTTP DTOs and Domain Models Do Not Share the Same Lifecycle

A request might carry only:

```json
{
  "enrollment_id": "enr-100"
}
```

The HTTP controller extracts the string, validates the payload, and retrieves the learner ID from the authenticated session. The application creates `EnrollmentId`, and the repository loads the entity containing `Money` from storage. The response might be:

```json
{
  "enrollment_id": "enr-100",
  "status": "CANCELLED",
  "fee_vnd": 150000
}
```

The JSON response is only a **public representation**, not a live entity or a VO with behavior. The controller/presenter is responsible for formatting; the domain knows nothing about `enrollment_id`, HTTP status codes, or serialization.

## 11. Common Technical and Modeling Pitfalls

### 11.1. Using Object Reference Equality Instead of Value Equality

```ts
const feeA = Money.vnd(150_000);
const feeB = Money.vnd(150_000);

// Wrong if you want to compare business values:
if (feeA === feeB) {
  // Does not execute when the two are different instances.
}

// Correct per Money's contract:
if (feeA.equals(feeB)) {
  // Both values have the same minorUnits and currency.
}
```

Similarly, avoid using `JSON.stringify(a) === JSON.stringify(b)` as a general equality mechanism: property order, `Date` types, arithmetic nuances, technical fields, or canonicalization can cause results not to reflect the domain.

### 11.2. A VO Mutating Silently Through Nested References

```ts
// Example of a VO lacking immutability:
class BadTimeWindow {
  constructor(readonly from: Date) {}
}

const date = new Date("2026-12-01T00:00:00.000Z");
const window = new BadTimeWindow(date);
date.setUTCFullYear(2030); // window.from also changes!
```

For mutable data such as `Date` or arrays/objects, **defensively copy** in the constructor and getter, or store an immutable primitive value such as an ISO string/timestamp validated with proper semantics. `readonly from: Date` only prevents reassigning the property, not calling `from.setUTCFullYear(...)`.

### 11.3. Using Entities for Every Noun

Creating `MoneyEntity`, `PhoneNumberEntity`, or `EmailEntity` solely because those values are stored in a table easily pollutes the domain with artificial identities and repositories. Ask: does the business need to track **an independent instance** of that value, or does it only need to know its **content**?

A `phone_numbers` table with an auto-increment ID does not prove “phone number” is an entity. However, **a phone number directory entry with verification history** can be an entity in its own context. Model according to the business, not according to an existing schema.

### 11.4. Using a VO Without Enforcing Invariants

A class that merely wraps `string` adds no value if any string is accepted and regex checks remain scattered across the system. A VO should encapsulate normalization, validation, or meaningful behavior: `EnrollmentId.of()`, `Money.add()`, `Money.equals()`.

However, avoid stuffing rules from multiple bounded contexts into a single VO: normalization rules for emails, phone numbers, or user names can differ across domains. Do not automatically lowercase all email addresses or strip diacritics without understanding domain requirements.

### 11.5. Relying on ORM IDs to Create Wrong Semantics

- A `Money` object stored in an auxiliary table with a `money_id` key does not therefore need to be queried as a domain entity.
- A newly created `Enrollment` without a DB-generated ID yet is still conceptually an entity if it requires a long-lived identity; the ID assignment strategy must be explicitly designed.
- Do not use an ORM proxy's memory reference as business identity. An entity loaded from a different session may be a different object yet still have the same ID.
- Do not compare entities by all ORM-generated properties (timestamps, lazy collections, cache metadata), because a status change does not change identity.

### 11.6. Mixing Up Uniqueness and Identity

For example, the system specifies that a learner may have only one `ACTIVE` enrollment per course. When two concurrent creation commands arrive, performing a separate `findByLearnerAndCourse()` check followed by `save()` can cause a race condition. The system needs appropriate transactions/locking/unique constraints.

**Uniqueness of the learner/course pair** is a business constraint; **enrollment identity** is a separate concept. If a model chooses `(learnerId, courseId)` as a composite identity, it must be consistent with decisions about cancellation/re-enrollment. Do not arbitrarily choose a code like `enr-100` or a composite ID without considering the lifecycle.

## 12. How Testing Value Objects Differs from Testing Entities

### 12.1. Unit Tests for Money: Equality, Invariants, Operations

```ts
import { strict as assert } from "node:assert";
import { Money, InvalidMoney } from "../domain/Money";

const fee = Money.vnd(150_000);
const equivalent = Money.vnd(150_000);
const different = Money.vnd(180_000);

assert.equal(fee.equals(equivalent), true);
assert.equal(fee.equals(different), false);
assert.equal(fee.equals(Money.ofMinorUnits(150_000, "USD")), false);

const total = fee.multiply(2).add(Money.vnd(-20_000));
assert.equal(total.minorUnits, 280_000);
assert.equal(fee.minorUnits, 150_000); // Does not mutate the old value.

assert.throws(() => Money.vnd(Number.MAX_SAFE_INTEGER + 1), InvalidMoney);
assert.throws(() => fee.add(Money.ofMinorUnits(1, "USD")), InvalidMoney);
```

These tests do not require an HTTP server, database, or ORM; VO logic can be tested independently.

### 12.2. Unit Tests for Enrollment: Identity and State Transitions

```ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../domain/Enrollment";
import { EnrollmentId } from "../domain/EnrollmentId";
import { Money } from "../domain/Money";

const current = Enrollment.register(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

const sameIdentity = Enrollment.reconstitute(
  EnrollmentId.of("enr-100"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000),
  "CANCELLED"
);

const another = Enrollment.register(
  EnrollmentId.of("enr-101"),
  "learner-42",
  "course-clean-101",
  Money.vnd(150_000)
);

assert.equal(current.hasSameIdentity(sameIdentity), true);
assert.equal(current.hasSameIdentity(another), false);
assert.equal(current.status, "ACTIVE");

current.cancel();
assert.equal(current.status, "CANCELLED");
assert.throws(() => current.cancel());
```

These tests prove that **identity does not change when state changes**, and two entities with different IDs do not become the same entity merely by having identical other data.

### 12.3. Integration/Contract Tests with Adapters

| Test | Purpose |
| --- | --- |
| Save and reload an entity by the same ID | Reconstitute identity accurately without relying on ORM references |
| Reconstitute `Money` from minor units/currency | No loss of unit, no loss of precision |
| Persist `ACTIVE → CANCELLED` transition | Preserve ID and ensure correct state transition |
| Concurrent updates from two snapshots with the same ID | Detect lost updates via version/concurrency policy |
| Stored row has an invalid amount | Mapper/domain rejects it without producing an invariant-violating VO |
| Learner/course uniqueness violation | Separate constraint protected by DB/use case |

**Note:** VO equality tests do not verify DB mapping, and entity tests do not prove storage concurrency constraints. Each test category should guard a different obligation.

## 13. Some Advanced Design Decisions

### 13.1. Do VOs Need to Be “Global” Across Multiple Bounded Contexts?

Not necessarily. `Money` in billing and in catalog may both represent an amount and currency, yet **rounding policies, taxes, sign rules, and conversions** differ. You can share a primitive VO when the semantics completely overlap and are stable; otherwise, keep separate domain types or explicit adapter conversions.

### 13.2. Should You Use Language Records/Data Classes?

C# records, Kotlin data classes, Java records, or frozen object literals can help build VOs because they support or facilitate equality and immutability. However, **syntax does not replace modeling**: you must properly define which value components affect equality, normalization, invariants, and how nested data is handled.

TypeScript classes do not automatically have value equality; you must implement `equals()` (or use an appropriate structural value/library mechanism). Do not rely solely on `interface` or `type` and assume runtime objects are automatically immutable.

### 13.3. When Should an Entity Not Mutate Its State in Place?

Some domains use immutable entity snapshots or event sourcing. An entity may return a new object/state instead of mutating in place, **yet it remains an Entity if its identity is preserved** and the business tracks the same object over time. Immutability of implementation does not automatically turn an entity into a VO.

### 13.4. Entity, Aggregate, and Domain Event

Entities have their own identity but are often managed within an **aggregate boundary**. A child entity may have an ID unique only within the aggregate; external callers should access it through the aggregate root to preserve invariants.

When an entity changes state, a domain event such as `EnrollmentCancelled` can carry `EnrollmentId` and related data. An event is a **fact that has happened**, which can be represented with immutable data; however, event identity, idempotency, and timing must still be designed with proper semantics. These elements do not change the criteria distinguishing VOs and Entities.

## 14. Practice Exercises

### Exercise 1 — Classify by Domain Meaning

Classify the following concepts and briefly explain the criteria:

1. `Price(150000, VND)` on an invoice line.
2. A learner with an account code, name, and locked status.
3. A study period from date A to date B.
4. A multi-use coupon code with a total usage count and expiration date.
5. An address entry in an “address book” labeled “Home” with edit history.
6. The code `EnrollmentId("enr-100")`.

Hint: 1 and 3 are usually VOs; 2 is an entity; 4 depends on whether the business tracks each coupon individually or only the discount code; 5 is usually an entity in an address book; 6 is a VO representing an **identity value**.

### Exercise 2 — Implement Value Equality

Write a `Percentage` VO with values from 0 to 100 (depending on rules allowing decimals), immutability, and `equals()`. Explain why comparing `Percentage.of(10) === Percentage.of(10)` does not represent value equality in JavaScript.

### Exercise 3 — Examine Lifecycle

An enrollment `enr-100` is cancelled and then its cancellation is undone. Which pieces of information can change, and which still identify “the same enrollment”? If the system instead decides that each registration after cancellation is **a new enrollment**, how should the identity and state machine be adjusted?

### Exercise 4 — Protect Immutability of a VO Containing Mutable Data

Design `DateRange` from two `Date` objects. Show why `readonly start: Date` does not prevent value mutation and propose a defensive copying mechanism / normalized UTC representation. Write a test that mutates the input `Date` after creating the VO while the VO remains unchanged.

### Exercise 5 — Convert Across Boundaries

HTTP receives `fee_vnd` as a number, and the database stores `fee_vnd BIGINT`. State which layer validates the request shape, which layer creates `Money`, which layer maps to SQL columns, and how to handle amounts exceeding `Number.isSafeInteger`. Why should an ORM entity not be passed directly into a use case?

### Exercise 6 — Check Uniqueness Separately from Identity

A system prevents two `ACTIVE` enrollments for the same learner on the same course. Design a way to prevent race conditions when two concurrent requests arrive. Explain why adding an `equals()` method comparing `learnerId`/`courseId` on the entity **is not enough** to guarantee database uniqueness.

### Self-Check Questions

- **Are two VOs with the same value but different references domain-equal?** Yes, if they share all relevant value components according to the equality rule.
- **Does an entity changing state become a different entity?** No, if its business identity is preserved.
- **Can an entity contain VOs?** Yes; that is the standard way to express rich attributes and invariants.
- **Is an entity's ID being a Value Object a contradiction?** No; the object wrapping the ID value has value equality, while the entity is tracked by that identity.
- **Must an entity be mutable?** No; an entity can be modeled with immutable snapshots while still maintaining continuous identity.
- **Does a table having an `id` prove the model is an entity?** No; a technical key does not automatically create business-meaningful identity.
- **Is `Object.freeze` sufficient for a VO containing arrays/`Date`?** No; you must guard against mutation of nested data.
- **Does comparing the same ID guarantee no lost updates during concurrent writes?** No; you still need a versioning/concurrency strategy.

## 15. Domain Model Review Checklist

1. **Is the concept distinguished by content or identity?** Ask whether two copies with the same value can replace each other.
2. **Is the identity scope defined?** Global, tenant, or aggregate? Across which state transitions does the ID remain unchanged?
3. **Does the Value Object have semantically correct equality?** Includes all meaningful fields such as amount and currency.
4. **Does the Value Object have real invariants and immutability?** Constructor/factory validates and does not leak mutable references.
5. **Does the Entity have behavior protecting its state?** Avoid turning entities into DTOs with arbitrary setters.
6. **Is identity being confused with uniqueness?** Check business uniqueness constraints on attributes and atomicity separately.
7. **Is object reference distinguished from domain equality?** Do not use `===` in place of a VO's `equals()`.
8. **Do adapters keep the domain framework-independent?** HTTP/SQL/ORM mapping stays outside; use cases depend on ports.
9. **Are there tests for value equality, identity continuity, and persistence concurrency?** Each test group guards a separate responsibility.
10. **Does the model reflect the true lifecycle?** A concept can be a VO in one context and an entity in another.

**Conclusion:** **Value Objects are identified by value**: identical value components mean equivalence, so they are typically designed as immutable and replaced with new values. **Entities are identified by identity**: attributes, state, and even storage format may change, yet the business still tracks the same object. In Clean Architecture, clearly modeling these two concepts lets the domain hold the core rules, while adapters handle format conversions and infrastructure details in accordance with the Dependency Rule.
