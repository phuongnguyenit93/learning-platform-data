# Choosing the Right Level of Value Object Usage for Actual Business Complexity

A **Value Object (VO)** represents a domain concept identified by **its value**, rather than by identity and lifecycle like an Entity. It is typically designed to be immutable, created with validity checks, and equipped with operations or comparisons reflecting business semantics.

However, **not every `string`, `number`, or group of attributes needs to become a Value Object class**. Wrapping every field into a new type can inflate file counts, mapping layers, and reading overhead without reducing bugs. Conversely, concepts like tuition fees, time intervals, or identifiers are easily swapped by mistake and can cause bugs if left as raw primitives.

This lesson belongs to the **Value Object** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Its overall goal is to apply the **Dependency Rule** to separate business policies from UI, databases, and frameworks; design Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests to make systems easier to change.

**Specific objective of this lesson:** learn how to choose just the right modeling depth based on real risk and complexity; do not assume “more Value Objects automatically means cleaner.”

## 1. When Does a Value Need More Than a Primitive Type?

Consider an enrollment signature in a training system:

~~~typescript
function enroll(
  learnerId: string,
  courseId: string,
  tuition: number,
  currency: string
): void {
  // ...
}
~~~

These primitives cannot by themselves prevent bugs such as:

- Passing a course code in place of a learner ID, since both are `string`.
- Passing a negative tuition, `NaN`, or a non-integer when the business forbids it.
- Adding VND tuition and USD tuition as if both currencies shared the same unit.
- Unclear whether `tuition = 1000` means 1,000 major currency units or 1,000 **minor units**.
- Duplicating amount and course-code checks across multiple Use Cases with inconsistent rules.

Value Objects gather **always-true rules**, **data semantics**, and **valid behaviors** into one place. Even so, if a piece of data is solely for display and carries no domain rules, using `string` or `number` remains appropriate.

## 2. Primitive, Alias, Branded Type, Value Object, and Entity

| Modeling Level | Example | Primary Guarantee | Cost |
| --- | --- | --- | --- |
| **Primitive** | `string`, `number` | Basic types, easy to use | Lowest |
| **Type alias / union** | `type Level = "BASIC" \| "ADVANCED"` | Domain vocabulary, value set at compile time | Very low |
| **Branded type** | `LearnerId` distinct from `CourseId` | Reduces mixing primitives of the same underlying type during type-checking | Low to moderate |
| **Value Object** | `Money`, `CourseTitle`, `DateRange` | Invariant checks, behavior, value equality | Moderate, requires mapping/tests |
| **Entity / Aggregate** | `Course`, `Enrollment` | Identity, lifecycle, and controlled state transitions | Proportional to domain complexity |

A VO does not have to be a class: an immutable record paired with pure functions can also represent a VO. Conversely, a class with one field and a getter brings no automatic benefit if it enforces no rules or prevents no mix-ups.

**Value-based comparison**: two `Money(1000, "VND")` instances created at different times can be domain-equal even though they are two distinct object references. In JavaScript:

~~~typescript
const a = { amount: 1000, currency: "VND" };
const b = { amount: 1000, currency: "VND" };
console.log(a === b); // false, because object references differ
~~~

Entities are distinguished by identity; two enrollments with identical data are not automatically the same Entity.

## 3. Four Levels of Choice Based on Need

~~~mermaid
flowchart TD
    A["Value to model"] --> B{"Are there rules or risk of<br/>semantic mix-up?"}
    B -- "Almost none" --> P["Primitive"]
    B -- "Only need a name or value set" --> T["Alias / Union"]
    B -- "Easy to mix up two values of same type" --> BR["Branded type + factory"]
    B -- "Has runtime invariants, behavior,<br/>or equality to protect" --> VO["Value Object"]
    BR --> C{"Do rules grow complex?"}
    C -- "Yes" --> VO
    C -- "Not yet" --> BR
~~~

This is a **decision framework**, not a mandatory pipeline. You can jump straight to a VO for money, or keep a union type long-term for simple statuses.

### Level 1: Primitives for Simple Data

~~~typescript
type CourseCard = {
  title: string;
  viewCount: number;
};
~~~

If these two fields exist mainly for display and have no significant domain invariants, primitives may be enough. Input validation at boundaries is still required when data arrives from HTTP, databases, or untrusted sources.

### Level 2: Aliases and Literal Unions

~~~typescript
type EnrollmentStatus = "PENDING" | "ACTIVE" | "CANCELLED";

function statusLabel(status: EnrollmentStatus): string {
  switch (status) {
    case "PENDING": return "Pending confirmation";
    case "ACTIVE": return "Active";
    case "CANCELLED": return "Cancelled";
  }
}
~~~

Union types express a valid set of states during type-checking, yet runtime JSON still must be parsed/validated. `as EnrollmentStatus` is not data validation.

Type aliases only rename types without creating distinct ones:

~~~typescript
type LearnerId = string;
type CourseId = string;

const learnerId: LearnerId = "learner-1";
const courseId: CourseId = learnerId; // Valid in TypeScript.
~~~

If IDs are frequently swapped by mistake, consider the next level.

### Level 3: Branded IDs to Reduce Argument Swapping

~~~typescript
// domain/ids.ts
declare const learnerBrand: unique symbol;
declare const courseBrand: unique symbol;

export type LearnerId = string & {
  readonly [learnerBrand]: "LearnerId";
};

export type CourseId = string & {
  readonly [courseBrand]: "CourseId";
};

export function learnerIdFrom(raw: string): LearnerId {
  if (!/^learner-[a-z0-9-]+$/.test(raw)) {
    throw new Error("INVALID_LEARNER_ID");
  }
  return raw as LearnerId;
}

export function courseIdFrom(raw: string): CourseId {
  if (!/^course-[a-z0-9-]+$/.test(raw)) {
    throw new Error("INVALID_COURSE_ID");
  }
  return raw as CourseId;
}

export function enroll(learnerId: LearnerId, courseId: CourseId): void {
  // ...
}

const learner = learnerIdFrom("learner-1");
const course = courseIdFrom("course-1");
enroll(learner, course);
// enroll(course, learner); // TypeScript reports a type error.
~~~

Branding affects type-checking only: at runtime the IDs remain strings. Factories perform necessary checks; arbitrary type assertions can bypass the type system. Only upgrade to a full VO if the ID acquires substantial domain behavior.

### Level 4: Value Objects with Invariants and Behavior

When you need to uphold rules such as non-negative money, addition restricted to matching currencies, or time intervals requiring start before end, a VO is a better fit than an alias. Implement only the methods genuinely needed; not every VO requires inheritance hierarchies or generic frameworks.

## 4. Money Example: When a Value Object Truly Pays Off

In tuition business logic, the amount and currency must stay together. A value of 500,000 VND is not equivalent to 500,000 USD. A VO lets you centralize validation and operations.

The illustrative example stores **minor units** as safe integers, disallows negative values, and supports only two currencies. Real systems must clarify currency conversion rules, rounding, and decimal places per currency.

~~~typescript
// domain/Money.ts
export type Currency = "VND" | "USD";

export class Money {
  private constructor(
    readonly minorUnits: number,
    readonly currency: Currency
  ) {
    Object.freeze(this);
  }

  static ofMinorUnits(amount: number, currency: Currency): Money {
    if (!Number.isSafeInteger(amount) || amount < 0) {
      throw new Error("INVALID_MONEY_AMOUNT");
    }
    if (currency !== "VND" && currency !== "USD") {
      throw new Error("UNSUPPORTED_CURRENCY");
    }
    return new Money(amount, currency);
  }

  add(other: Money): Money {
    this.requireSameCurrency(other);
    return Money.ofMinorUnits(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }

  subtract(other: Money): Money {
    this.requireSameCurrency(other);
    if (other.minorUnits > this.minorUnits) {
      throw new Error("INSUFFICIENT_MONEY");
    }
    return Money.ofMinorUnits(
      this.minorUnits - other.minorUnits,
      this.currency
    );
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }

  private requireSameCurrency(other: Money): void {
    if (other.currency !== this.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
  }
}
~~~

Usage:

~~~typescript
const tuition = Money.ofMinorUnits(400_000, "VND");
const materials = Money.ofMinorUnits(50_000, "VND");
const total = tuition.add(materials);

console.log(total.minorUnits);   // 450000
console.log(tuition.minorUnits); // 400000: unchanged

const same = Money.ofMinorUnits(450_000, "VND");
console.log(total.equals(same)); // true
console.log(total === same);     // false: two distinct objects

// tuition.add(Money.ofMinorUnits(500, "USD"));
// -> CURRENCY_MISMATCH
~~~

**Concrete benefits**: Use Cases do not have to check currencies before every addition; negative numbers and `NaN` are rejected; returning new values leaves objects used elsewhere unmodified.

**Limitations of the example**:

- `number` accurately represents integers only within the safe integer range. The factory checks `Number.isSafeInteger()` both at creation and after addition; very large numbers require `bigint` or a dedicated decimal type.
- The “non-negative” rule fits tuition fees, not necessarily accounting adjustments that carry negative values. Do not force different contexts to share one VO when semantics diverge.
- Do not assume `100` is the conversion factor for every currency. Converting minor units to major units requires explicit rules.
- Rounding, exchange rates, taxes, and amount allocation are separate behaviors. Add them to a VO only when specific requirements and rules exist.

## 5. Value Equality and Immutability

For VOs, **two values are equal when the components defining their meaning are equal**. For `Money`, that is the amount together with the currency. Never use `===` to compare two objects with distinct references.

~~~typescript
const a = Money.ofMinorUnits(1000, "VND");
const b = Money.ofMinorUnits(1000, "VND");
const c = Money.ofMinorUnits(1000, "USD");

console.log(a.equals(b));           // true
console.log(a.equals(c));           // false
console.log(new Set([a, b]).size);  // 2: Set compares objects by reference
~~~

Even when a VO defines `equals()`, JavaScript's `Map` and `Set` do not automatically call it. If value-based keys are needed, derive a canonical key or use a structure supporting custom equality.

### Immutability Is More Than `readonly`

In TypeScript, `readonly` is checked primarily at compile time. It does not make an array, `Date`, or `Map` immutable at runtime.

~~~typescript
type Schedule = Readonly<{
  startsAt: Date;
  tags: ReadonlyArray<string>;
}>;

const date = new Date("2026-01-01T00:00:00.000Z");
const tags = ["live"];
const schedule: Schedule = { startsAt: date, tags };

date.setUTCFullYear(2030);
tags.push("recorded");

// Both properties of schedule changed through aliases.
~~~

Safe options include storing immutable primitives (epoch milliseconds), defensively copying on input and output, using immutable collections, or applying `Object.freeze()` appropriately. `Object.freeze()` on ordinary objects is only **shallow**; it does not freeze the entire object graph and does not protect the internal state of `Date`, `Map`, or `Set`.

~~~typescript
class InstantValue {
  readonly #epochMs: number;

  private constructor(epochMs: number) {
    this.#epochMs = epochMs;
    Object.freeze(this);
  }

  static fromDate(date: Date): InstantValue {
    const epochMs = date.getTime();
    if (!Number.isFinite(epochMs)) {
      throw new Error("INVALID_INSTANT");
    }
    return new InstantValue(epochMs);
  }

  toDate(): Date {
    return new Date(this.#epochMs); // Returns a copy, never exposing state.
  }

  equals(other: InstantValue): boolean {
    return this.#epochMs === other.#epochMs;
  }
}
~~~

## 6. Applying VOs in Entities and Use Cases

Value Objects describe valid values; Entities and Use Cases decide **when and why** a value is used or replaced.

~~~typescript
// domain/CourseOffering.ts
import { Money } from "./Money";

export class CourseOffering {
  #tuition: Money;
  #published = false;

  constructor(
    readonly id: string,
    tuition: Money
  ) {
    this.#tuition = tuition;
  }

  publish(): void {
    this.#published = true;
  }

  changeTuition(next: Money): void {
    if (this.#published) {
      throw new Error("PUBLISHED_PRICE_LOCKED");
    }
    if (this.#tuition.currency !== next.currency) {
      throw new Error("PRICE_CURRENCY_CANNOT_CHANGE");
    }
    this.#tuition = next;
  }

  get tuition(): Money {
    return this.#tuition;
  }
}
~~~

`Money` owns “which amounts are valid and how to compare/add/subtract them”; `CourseOffering` owns “can a published course change its tuition?”. Putting publication-status rules inside `Money` would couple the VO to an Entity lifecycle that does not belong to money itself.

A `ChangeCourseTuition` Use Case can load the course through a repository port, construct `Money` from valid input, invoke `changeTuition()`, and save the result. UI, ORM, and SQL must never appear in domain code.

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Parse input"] --> UC["ChangeCourseTuition<br/>Use Case"]
    UC --> E["CourseOffering<br/>Entity"]
    E --> VO["Money<br/>Value Object"]
    UC --> P["CourseRepository<br/>Port"]
    SQL["SQL Adapter"] --> P
    MAIN["Composition Root"] --> UC
    MAIN --> SQL
~~~

Arrows indicate source code dependencies. Adapters point inward toward application/domain, while the core follows the **Dependency Rule** and remains framework-agnostic.

## 7. Weighing Costs and Benefits Before Creating a VO

| Criterion | Keep Primitive or Alias When | Consider a Value Object When |
| --- | --- | --- |
| **Validity rules** | No significant domain invariants | Invariants are enforced across multiple flows |
| **Behavior** | Only passed along or displayed | Has addition, subtraction, comparison, normalization, range checks |
| **Mix-up risk** | Low chance of confusion, low impact | Multiple parameters share the same primitive and mix-ups have occurred |
| **Risk level** | Mistakes are easy to catch and low-impact | Mistakes affect money, time, permissions, data correctness |
| **Reuse** | Just one simple DTO | Multiple Entities/Use Cases share the same rules |
| **Mapping** | Converting across boundaries only adds overhead | Error-prevention value outweighs mapper overhead |
| **Readability** | Wrapper just adds another file to jump through | Type/method names express domain language well |

There is no fixed scoring threshold. A single high-risk money calculation may justify a VO even if used in one task; a text description shown on many screens may still only need `string`.

### Practical Choices

| Data | Where to Start? | When to Upgrade? |
| --- | --- | --- |
| Course view count | `number` | When increment rules, non-negative bounds, or critical analytics appear |
| Enrollment status | Union type | When transition behaviors are needed, usually inside an Entity |
| Easily confused `LearnerId`/`CourseId` | Branded types + factory | When parsing/formatting/domain behavior becomes significant |
| Course title | `string` or small VO | When invariants apply across many places and risk drifting |
| Tuition fee | `Money` | Involves currency, arithmetic, refunds, discounts |
| Enrollment window | `DateRange` | Involves start/end order, overlap, containment, time zones |
| Free-form JSON metadata | Plain DTO/map | When it becomes a structured domain concept with rules |

## 8. Boundary Validation Differs from VO Invariants

Controllers check **data shape**: the body is an object, `amountMinor` is a number, `currency` is a string. VOs check **domain semantics**: safe integer, non-negative, and supported currency.

~~~typescript
// adapters/http/parseMoney.ts
import { Money } from "../../domain/Money";

export function parseMoneyPayload(raw: unknown): Money {
  if (raw === null || typeof raw !== "object") {
    throw new Error("INVALID_REQUEST_BODY");
  }
  const body = raw as Record<string, unknown>;

  if (typeof body.minorUnits !== "number" ||
      typeof body.currency !== "string") {
    throw new Error("INVALID_REQUEST_BODY");
  }

  if (body.currency !== "VND" && body.currency !== "USD") {
    throw new Error("INVALID_CURRENCY");
  }

  return Money.ofMinorUnits(body.minorUnits, body.currency);
}
~~~

If invariants are only checked in the controller, another entry point like a message consumer can bypass them. If the VO knows about `Request` or HTTP status codes, it becomes tied to a framework. The right boundary is for the adapter to parse input into domain values while the VO factory enforces invariants regardless of who calls it.

### Do Not Put Every Rule Inside a VO

“Has this email already been registered by someone else?” requires querying system state; that is not an intrinsic property of an email string. “Can a published course change its price?” requires knowing Entity state. Place those policies in the appropriate Entity, domain service, or Use Case; avoid making VOs accept repositories.

Normalization rules must also be domain-driven. For example, trimming whitespace may suit course titles, whereas lowercasing every string is not automatically right for all identifiers or emails.

## 9. Mapping Value Objects Across Databases and APIs

VOs belong to domain policy, while SQL columns and JSON are outer-ring formats. Adapters map in both directions without pulling ORM models into Entities.

~~~typescript
// adapters/persistence/moneyMapper.ts
import { Money } from "../../domain/Money";

type MoneyColumns = {
  amount_minor: number;
  currency_code: string;
};

export function toColumns(value: Money): MoneyColumns {
  return {
    amount_minor: value.minorUnits,
    currency_code: value.currency
  };
}

export function fromColumns(row: MoneyColumns): Money {
  if (row.currency_code !== "VND" &&
      row.currency_code !== "USD") {
    throw new Error("INVALID_PERSISTED_CURRENCY");
  }
  return Money.ofMinorUnits(row.amount_minor, row.currency_code);
}
~~~

Do not expect `JSON.stringify(money)` to produce your desired output contract automatically: private fields, getters, and class layout may not match the API's JSON. Map explicitly:

~~~typescript
type MoneyOutput = Readonly<{
  amountMinor: number;
  currency: "VND" | "USD";
}>;

function toMoneyOutput(value: Money): MoneyOutput {
  return {
    amountMinor: value.minorUnits,
    currency: value.currency
  };
}
~~~

Mapping is a worthwhile cost when VOs protect policy. If every class simply wraps and unwraps `.value` with no invariants, behavior, or confusion risk, that is a sign to revisit the modeling decision.

## 10. Signs of Overusing or Underusing Value Objects

**Overuse** commonly shows these signs:

- A VO class for every field containing only a constructor and getter, adding no meaningful checks or semantics.
- Every DTO passes through multiple equivalent wrapper layers before being used.
- `.value` and `fromValue()` are repeated everywhere while none of the VO's behavior is used.
- Complex inheritance hierarchies/generic frameworks built for a few simple data types with minimal rules.

**Underuse** commonly shows these signs:

- Multiple places manually check `amount >= 0`, `Number.isSafeInteger()`, or `currency === otherCurrency`.
- Bugs from swapping `learnerId` and `courseId` recur repeatedly.
- Each Use Case calculates money or time differently; results become inconsistent.
- Invalid states can be constructed freely and are only caught late when writing to the database.

Do not judge by VO count. Judge by **which bugs are prevented, which rules are centralized, and which code becomes clearer**.

## 11. Refactoring Incrementally from Primitives to Value Objects

You do not need to change the whole codebase at once. A practical roadmap:

1. **Find bugs and duplicated rules**: multiple Use Cases check amounts and currencies; bugs happen from adding mismatched currencies.
2. **Lock down semantics**: tuition is stored in minor units, uses safe integers, is non-negative, and only adds matching currencies.
3. **Build a small VO**: `Money.ofMinorUnits()`, `add()`, `subtract()`, `equals()` with tests.
4. **Adopt in one Entity/Use Case**: replace `amount/currency` pairs with `Money` in tuition handling.
5. **Add boundary mappings**: HTTP inputs and database rows are parsed through factories; output DTOs preserve the API contract.
6. **Audit historical data**: persisted values may violate new rules and need migrations or explicit policies.
7. **Expand as needed**: refunds or discounts may share a VO if semantics align; never force reuse across bounded contexts with different rules.

~~~mermaid
flowchart LR
    P["Primitives + scattered validation"] --> INV["Identify invariants"]
    INV --> VO["Small domain VO"]
    VO --> MAP["Adapter mapping"]
    MAP --> USE["Apply per Use Case"]
    USE --> TEST["Unit + integration tests"]
~~~

During transition, adapters can temporarily convert legacy structures into VOs. Avoid abusing `as Money` or adding factory bypasses just for quick compatibility.

## 12. Testing by Value and Immutability

Value Objects can usually be tested purely, without databases or HTTP. Test **boundary values**, **behavior**, **equality**, and **non-mutation of original values**.

~~~typescript
// tests/Money.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Money } from "../domain/Money";

test("Money rejects invalid values", () => {
  assert.throws(
    () => Money.ofMinorUnits(-1, "VND"),
    /INVALID_MONEY_AMOUNT/
  );
  assert.throws(
    () => Money.ofMinorUnits(Number.NaN, "VND"),
    /INVALID_MONEY_AMOUNT/
  );
  assert.throws(
    () => Money.ofMinorUnits(Number.MAX_SAFE_INTEGER + 1, "VND"),
    /INVALID_MONEY_AMOUNT/
  );
});

test("adding same-currency money creates a new value", () => {
  const first = Money.ofMinorUnits(1000, "VND");
  const second = Money.ofMinorUnits(250, "VND");
  const result = first.add(second);

  assert.equal(result.minorUnits, 1250);
  assert.equal(first.minorUnits, 1000);
  assert.equal(result.equals(Money.ofMinorUnits(1250, "VND")), true);
});

test("forbids adding different currencies and over-subtracting", () => {
  const amount = Money.ofMinorUnits(1000, "VND");

  assert.throws(
    () => amount.add(Money.ofMinorUnits(100, "USD")),
    /CURRENCY_MISMATCH/
  );
  assert.throws(
    () => amount.subtract(Money.ofMinorUnits(1001, "VND")),
    /INSUFFICIENT_MONEY/
  );
});

test("equality is based on value, not reference", () => {
  const x = Money.ofMinorUnits(100, "VND");
  const y = Money.ofMinorUnits(100, "VND");
  const z = Money.ofMinorUnits(100, "USD");

  assert.notStrictEqual(x, y);
  assert.equal(x.equals(y), true);
  assert.equal(x.equals(z), false);
});
~~~

In addition to unit tests, **integration tests** are needed for real database reads/writes when a VO maps to storage, and boundary tests are needed to confirm error parsing and accurate serialization. VO unit tests do not automatically prove that every adapter honors its semantics.

For an alias with no runtime behavior, tests merely asserting a string equals itself add little value. Focus on rules and boundaries where real failure risks exist.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Wrapping every primitive in a class | Useless abstraction and mapping overhead | Start with primitives/aliases; upgrade only with reason |
| VO constructor does not enforce invariants | Nice type names yet invalid states remain possible | Factory/constructor guards input data |
| `equals()` compares references | Equivalent domain values are treated as unequal | Compare meaningful attributes |
| VO stores and returns internal `Date`/arrays | Mutated unintentionally via aliases | Defensively copy or store immutable values |
| VO imports ORM/HTTP | Breaks the Dependency Rule | Keep mapping in adapters |
| VO needs a repository to query system state | Mixes values with workflows/Entities | Extract policy to the proper layer |
| Omitting units or time zones | Hard-to-spot money and time bugs | Define units, scale, and time zones explicitly in contracts |
| Using `as CourseId` everywhere | Bypasses validation and branding | Restrict creation to factories |
| Forcing bounded contexts with different semantics to share one VO | Rule changes leak across contexts | Separate types by context |
| Migrating the entire API/DB to VOs in one commit | High migration and compatibility risk | Refactor one Use Case at a time, keep mappers |

Sharing a VO across multiple bounded contexts makes sense only when **semantics genuinely match**, not simply because values happen to share field shapes.

## 14. Practice Scenarios

**A.** Course status only has `DRAFT`, `PUBLISHED`, `ARCHIVED` and is mainly used for display. Do you need a `CourseStatus` class?

*Hint:* A union type may already suffice. If transition rules exist, those behaviors usually belong in the Entity or an appropriate state model.

**B.** Many functions take `learnerId: string` and `courseId: string`, and argument-swapping bugs have happened. What modeling level makes sense initially?

*Hint:* Branded IDs with validating factories separate them at compile time without needing two classes full of methods.

**C.** Tuition fees need to add same-currency amounts, reject negatives, check equality, and compute discounts. Should you create a VO?

*Answer:* Strongly consider it. These are meaningful, high-risk invariants and behaviors; a `Money` VO unifies them.

**D.** A `readonly Schedule` has `Date` and `string[]`; is it deeply immutable at runtime?

*Answer:* No. `Date` and arrays remain mutable and can be changed via aliases. Copying or immutable storage is required.

**E.** `EmailAddress.create()` needs to query the database to check if an account already uses the email. Should it do so?

*Answer:* Do not couple VOs to repositories. Uniqueness checks depend on system state and belong in policies/Use Cases backed by ports.

**F.** Two `Money` objects equal by `equals()` are added to `Set<Money>`. Does the Set have one element or two?

*Answer:* Two, if they are distinct object references. JavaScript `Map`/`Set` do not automatically call `equals()`.

**G.** After adding a VO for `title`, all code merely accesses `title.value` with zero invariants or behavior. What should you do?

*Hint:* Re-evaluate the benefit; a simple alias may suffice. Do not keep an abstraction solely because you already created it.

## 15. Takeaways When Choosing

- **Primitives** suit simple data with few rules.
- **Unions/aliases** are useful for domain naming and constraining value sets during type-checking.
- **Branded types** prevent mixing up same-primitive values at low cost.
- **Value Objects** fit when runtime invariants, behavior, immutability, and value equality are needed.
- **Entities/Aggregates** hold identity, lifecycle, and state; VOs help represent valid values inside Entities.
- **The Dependency Rule** requires domain VOs to stay independent of HTTP, ORMs, and frameworks; adapters convert data across boundaries.
- **Testing** focuses on rules and edge cases; mappings and legacy data require separate verification.
- Decide based on **preventable bugs and real maintenance cost**, not on class count.

The most important design question is: **“If I do not create a Value Object, what concrete business bug can occur; and if I do create it, does the bug-prevention value outweigh the abstraction, mapping, and testing cost?”**
