# Designing Policies and Specifications for Pricing, Quotas, and Eligibility Rules

## 1. Lesson Goal: Turning Business Rules into Testable Policies

A course registration system may need to decide three things at once: **who is eligible to enroll**, **how many seats each course can still accept**, and **how much fee the learner must pay**. These decisions should not be scattered across HTTP controllers, SQL queries, or framework configurations.

In **Clean Architecture**, stable rules belong to the **domain** and are orchestrated by **application use cases**; data from databases, external APIs, or the system clock is supplied through appropriate boundaries/ports and adapters. The **Dependency Rule** requires that policy source code does not import outer technology implementations.

This lesson belongs to the **Domain Services** chapter in module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module goal is to apply Clean Architecture to separate business policies from UI, databases, and frameworks; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems are easier to change.

The running exercise is designing a **paid course enrollment** workflow with pricing, quota, and eligibility rules. After this lesson, you will be able to:

1. Distinguish **entity behavior**, **domain service**, **policy**, and **specification**.
2. Express conditions as composable specifications that return rejection reasons.
3. Write a pricing policy that determines price, discounts, and rounding rules without depending on HTTP/SQL.
4. Write a limit policy for course capacity and a learner's active enrollment cap.
5. Place condition checking and data persistence **within a single consistency boundary** under concurrent contention.
6. Wire pure policies into use cases, ports, adapters, and the composition root without violating the Dependency Rule.

> **Core point:** Policies/specifications should state **“what is valid and what decision is made”**; adapters answer **“which technology fetches data and executes the change”**. Putting an `if` statement inside a class named `DomainService` is not enough if that class still calls the DB, HTTP clients, or relies on inconsistent data.

## 2. Distinguishing Entity, Domain Service, Policy, and Specification

These terms are related but not identical:

| Concept | Primary responsibility | Example | Pitfall to avoid |
| --- | --- | --- | --- |
| **Entity** | Holds identity, state, and invariants of the entity itself | `Enrollment.activate()`, `Enrollment.cancel()` | Turning the entity into a DTO with only getters/setters |
| **Value Object** | Represents a value, invariants, and operations on that value | `MoneyVnd`, `Percentage`, `RegistrationWindow` | Using `number` for money without explicit units |
| **Domain Service** | Performs domain calculations/decisions **not naturally belonging to one specific entity** | Evaluating registration from course, learner, and pricing policy facts | Becoming a “god service” containing SQL, email, HTTP |
| **Policy** | Encapsulates a strategy or rule set to produce a business decision | `PricingPolicy`, `EnrollmentLimitPolicy` | Confusing technical configuration with business rules |
| **Specification** | Expresses a **condition** that a candidate must satisfy, composable with other conditions | Account verified, prerequisites completed, within registration window | Pushing SQL queries or side effects into the predicate |
| **Application Use Case** | Orchestrates actor goals, transactions, and port calls | `RegisterForCourse.execute()` | Stuffing all calculations and validation into the controller |
| **Adapter** | Fetches/writes data and translates specific formats | PostgreSQL repository, REST catalog client | Inventing new discounts or business rules on its own |
| **Composition Root** | Instantiates and wires implementations at startup | Wiring policies, ports, DB adapter, clock | Putting pricing policy into DI config files |

**Policy** is a purpose-driven name: a domain service can implement a policy. **Specification** is a pattern for modeling conditions; it can also be a value object or plain object in the domain. There is no requirement that every word must map to **a separate architectural layer or package**.

### 2.1. Which Rules Belong Directly in an Entity?

If an invariant concerns only the data and lifecycle of **the entity itself**, placing it on the entity is usually clearest:

```ts
class Enrollment {
  private status: "ACTIVE" | "CANCELLED" = "ACTIVE";

  cancel(): void {
    if (this.status !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.status = "CANCELLED";
  }
}
```

Conversely, the question “does course A have seats left **and** is learner B under their limit **and** what percentage discount applies by membership tier?” involves multiple entities and independently changing rules. A **domain policy** receiving neutral facts usually expresses the problem better than forcing `Course` to know everything about `Learner`, `Campaign`, and the database.

### 2.2. How Does a Domain Service Differ from an Application Service?

```text
Domain policy:
  evaluate(eligibilityFacts, limitFacts, pricingFacts)
    → accepted/rejected, price quote
  No network calls, no SQL reads, unaware of request/response.

Application use case:
  execute(registerCommand)
    → verify identity, load trusted snapshot via port
    → call domain policy
    → persist result, manage transaction/idempotency
    → return protocol-independent result.

Outbound adapter:
  load snapshot and write within transaction
    → specific PostgreSQL/ORM/HTTP SDK.
```

A domain service **does not have to be pure in every DDD system**; some models use domain repository interfaces. However, in this example we intentionally use **pure policies with passed-in facts** so testing is simple and inner layers stay unaware of infrastructure. If a domain service truly needs an access port, the abstraction must belong to the inside and contain no adapter DTOs or SQL queries.

## 3. Business Scenario and Stated Assumptions

The platform offers the course “Advanced Clean Architecture”. A learner registers for the course, and the system determines eligibility, remaining capacity, and fee after discounts.

**Example assumptions (not a standard applicable to every product):**

| Code | Illustrative business rule |
| --- | --- |
| **BR-01** | Only learners with a verified account may enroll. |
| **BR-02** | The course must be published and open; enrollment time falls within `[registrationOpensAt, startsAt)`. |
| **BR-03** | The learner has completed **all prerequisite courses** required by the course. |
| **BR-04** | The number of `ACTIVE` enrollments does not exceed the course's `capacity`. |
| **BR-05** | Each learner has at most **3 ACTIVE enrollments** across all courses within the scope of this illustrative policy. |
| **BR-06** | If the learner is already `ACTIVE` in the requested course, return `already_registered` and do not deduct another seat. |
| **BR-07** | List price is in whole Vietnamese dong; `PLUS` members receive a 10% discount. |
| **BR-08** | A valid promotional campaign adds a 15% discount; total combined discount is capped at **20%** of the list price. |
| **BR-09** | Discount amount is rounded down to whole dong; payable fee = list price − discount amount. |
| **BR-10** | When enrolling, quota checks and seat increments must be guaranteed **atomic** against concurrent contention. |

Campaigns apply automatically if currently active and applicable to the course; never assume the client can send a discount percentage directly. Pricing, membership tier, and campaign facts must be loaded from a **trusted source**.

Payment processing, holds, taxes, refunds, or email sending are not handled here. This lesson only determines the **quote and enrollment**; thus `feeToPay` is the finalized amount for the registration, **not confirmation of a successful payment transaction**.

### 3.1. Concrete Worked Example

- List price: **1,200,000 VND**.
- Learner: verified account, `PLUS` tier, all prerequisite courses completed.
- Campaign: valid, additional **15%** discount.
- Total discount before cap: `10% + 15% = 25%`.
- Discount cap: **20%**, yielding a discount of `240,000 VND`.
- **Final price: 960,000 VND**.
- Course has `capacity = 40`, currently has `39` ACTIVE enrollments.
- Learner currently has **2** ACTIVE enrollments in other courses.

With these facts, all eligibility conditions and quotas are satisfied; one registration can be accepted. However, if **two learners concurrently try to register for the 40th seat**, the system must allow at most one to succeed.

### 3.2. Decisions to Confirm in a Real Project

Ask the Product Owner: do `CANCELLED` enrollments count toward limits; if membership tier changes right as the learner submits, which price applies; do discounts stack; if two campaigns are both valid, which one wins; what rules apply to refunds/rounding; if a learner re-enrolls, do they keep the old price? **Never invent rules** for unconfirmed points.

## 4. Separating Input Facts from Policy Decisions

A pure policy receives a **snapshot of business facts** it needs, never raw HTTP requests, SQL rows, or ORM entities.

```text
HTTP request
   → input adapter validates / parses
   → RegisterForCourse use case
   → output port loads verified and consistent facts
   → Domain policies / specifications:
       • Eligibility
       • Enrollment limits
       • Pricing
   → application orchestrates enrollment persistence
   → output adapter executes save transaction
   → neutral result → HTTP presenter
```

Distinguish:

- **Fact:** `memberTier = PLUS`, `activeSeats = 39`, `nowMs = ...`.
- **Rule:** `PLUS` gets 10% off; ACTIVE count must be less than `capacity` for seats to remain.
- **Decision:** accept/reject and list of reasons; quote of 960,000 VND.
- **Effect:** insert an enrollment and lock in the computed price. Effects belong to the use case + adapter, **never occurring merely by calling a specification**.

Do not confuse a **check that looks right** with a **guaranteed valid write**. When facts can change due to another request, the policy must be evaluated on a snapshot protected by a consistency mechanism.

## 5. Designing Specifications for Enrollment Conditions

### 5.1. A Specification Represents a Business Predicate

A specification answers “do these facts satisfy a condition?”. It does not connect to the DB, send emails, or mutate state.

So that the system can explain rejection outcomes, instead of returning only `boolean`, we return **business reason codes**.

```ts
// domain/specifications.ts
export type EligibilityReason =
  | "ACCOUNT_NOT_VERIFIED"
  | "COURSE_NOT_PUBLISHED"
  | "REGISTRATION_CLOSED"
  | "PREREQUISITE_MISSING";

export type Assessment = Readonly<{
  accepted: boolean;
  reasons: ReadonlyArray<EligibilityReason>;
}>;

export interface Specification<T> {
  assess(candidate: T): Assessment;
}

const pass = (): Assessment => ({ accepted: true, reasons: [] });
const fail = (reason: EligibilityReason): Assessment => ({
  accepted: false,
  reasons: [reason]
});

export class AllOf<T> implements Specification<T> {
  constructor(private readonly children: ReadonlyArray<Specification<T>>) {}

  assess(candidate: T): Assessment {
    const reasons = this.children.flatMap(
      (child) => child.assess(candidate).reasons
    );
    return reasons.length === 0
      ? pass()
      : { accepted: false, reasons };
  }
}
```

`AllOf` has **AND** semantics: every condition must pass; if multiple conditions fail, all corresponding reasons are returned. To ensure no condition carries side effects, the `Specification` instances here must be pure fact-evaluation functions.

If the business uses **OR** (e.g., permitting enrollment if prerequisites are completed **or** an approved equivalent certificate is held), you can build `AnyOf`. Do not add OR just to “reduce errors”: the policy must confirm whether an exception is allowed to substitute for another condition.

### 5.2. Defining Domain-Meaningful Eligibility Facts

```ts
// domain/eligibility.ts
import type { Assessment, Specification } from "./specifications";

export type EligibilityFacts = Readonly<{
  accountVerified: boolean;
  coursePublished: boolean;
  registrationOpen: boolean;
  registrationOpensAtMs: number;
  courseStartsAtMs: number;
  nowMs: number;
  requiredCourseIds: ReadonlyArray<string>;
  completedCourseIds: ReadonlyArray<string>;
}>;

// Each class expresses one clear condition.
export class VerifiedAccount
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    return f.accountVerified
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["ACCOUNT_NOT_VERIFIED"] };
  }
}

export class PublishedCourse
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    return f.coursePublished
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["COURSE_NOT_PUBLISHED"] };
  }
}

export class EnrollmentWindow
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    const valid =
      f.registrationOpen &&
      Number.isSafeInteger(f.nowMs) &&
      Number.isSafeInteger(f.registrationOpensAtMs) &&
      Number.isSafeInteger(f.courseStartsAtMs) &&
      f.registrationOpensAtMs < f.courseStartsAtMs &&
      f.nowMs >= f.registrationOpensAtMs &&
      f.nowMs < f.courseStartsAtMs;

    return valid
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["REGISTRATION_CLOSED"] };
  }
}

export class PrerequisitesCompleted
  implements Specification<EligibilityFacts> {
  assess(f: EligibilityFacts): Assessment {
    const passed = f.requiredCourseIds.every(
      (required) => f.completedCourseIds.includes(required)
    );

    return passed
      ? { accepted: true, reasons: [] }
      : { accepted: false, reasons: ["PREREQUISITE_MISSING"] };
  }
}
```

`registrationOpensAtMs` and `courseStartsAtMs` are **epoch millisecond timestamps** parsed/validated from a trusted source. Accepting timezone-aware inputs and normalizing them should occur at the appropriate boundary. In a full domain model, `RegistrationWindow` can be encapsulated as a Value Object so the invariant `opensAt < startsAt` always holds; this example intentionally keeps the facts type concise to illustrate the rules.

If course data is structurally invalid (such as invalid timestamps), a real system should treat it as a **data/configuration error** and alert operations, rather than silently announcing that the course is closed. The abridged code above only demonstrates how to write specifications; snapshot validation must be added and tested at the boundary.

### 5.3. Composing Rules Instead of Writing a Giant Conditional

```ts
// domain/registrationEligibility.ts
import { AllOf } from "./specifications";
import {
  EnrollmentWindow,
  PrerequisitesCompleted,
  PublishedCourse,
  VerifiedAccount,
  type EligibilityFacts
} from "./eligibility";

export const registrationEligibility = new AllOf<EligibilityFacts>([
  new VerifiedAccount(),
  new PublishedCourse(),
  new EnrollmentWindow(),
  new PrerequisitesCompleted()
]);
```

**Benefits:** each rule can be unit-tested individually, combined using clearly named objects, and new conditions can be added without modifying scattered `if` branches.

**Trade-off:** if a use case has only one simple condition and no need for composition, a domain function `isEligible(facts)` may be enough. Do not create a class for every boolean operator solely because of the name “Specification Pattern”.

### 5.4. Should Every Rejection Reason Always Be Returned?

Not always. `AllOf` in this example **collects every violation** to aid testing and explain outcomes to an authenticated user. If a condition involves **access permissions** or **the existence of a sensitive resource**, the application/adapter layer may need to **check authorization first** and return only a generic message. Do not let specification combinators leak information about other learners or private data.

## 6. Designing PricingPolicy Around Money Values and Rounding Rules

### 6.1. Do Not Use Arbitrary Floating-Point Numbers for Money

For this illustrative VND problem, a simple choice is whole-dong integers wrapped in a Value Object with no framework dependencies.

```ts
// domain/MoneyVnd.ts
export class InvalidMoney extends Error {}

export class MoneyVnd {
  private constructor(readonly dong: number) {
    Object.freeze(this);
  }

  static ofDong(value: number): MoneyVnd {
    // The 1 billion VND cap is an example scope, not a general currency limit.
    if (!Number.isSafeInteger(value) || value < 0 || value > 1_000_000_000) {
      throw new InvalidMoney("INVALID_VND_AMOUNT");
    }
    return new MoneyVnd(value);
  }

  equals(other: MoneyVnd): boolean {
    return this.dong === other.dong;
  }
}
```

Here `MoneyVnd` does not represent negative refund amounts; when adjustments/refunds need representation, the model can be extended separately. In systems supporting multiple currencies, fractional subunits, or large amounts, design smallest currency units and appropriate decimal/bigint types rather than assuming every currency behaves like VND.

### 6.2. Pricing Policy Does Not Read Discount Rates Directly from the Request

Confirmed rules:

\[
d_\text{tier} =
\begin{cases}
10 & \text{if PLUS}\\
0 & \text{if STANDARD}
\end{cases}
\]

\[
d_\text{effective} = \min(20, d_\text{tier}+d_\text{campaign})
\]

\[
\text{discountDong} =
\left\lfloor
\frac{\text{listPriceDong}\times d_\text{effective}}{100}
\right\rfloor
\qquad
\text{payableDong} = \text{listPriceDong}-\text{discountDong}
\]

The values `10`, `15`, and `20` are illustrative product rules, which can become versioned configuration/domain policy once approved by an authorized stakeholder. Never turn these numbers into “an arbitrary discount percentage sent by the client.”

```ts
// domain/PricingPolicy.ts
import { MoneyVnd } from "./MoneyVnd";

export type MemberTier = "STANDARD" | "PLUS";

export type PricingFacts = Readonly<{
  listPrice: MoneyVnd;
  memberTier: MemberTier;
  // Result of checking valid campaign from a trusted source.
  campaignDiscountPercent: 0 | 15;
}>;

export type PriceQuote = Readonly<{
  listPrice: MoneyVnd;
  appliedPercent: number;
  discount: MoneyVnd;
  payable: MoneyVnd;
  policyVersion: "pricing-v1";
}>;

export class PricingPolicy {
  quote(facts: PricingFacts): PriceQuote {
    if (facts.memberTier !== "STANDARD" && facts.memberTier !== "PLUS") {
      throw new Error("UNSUPPORTED_MEMBER_TIER");
    }
    if (facts.campaignDiscountPercent !== 0 &&
        facts.campaignDiscountPercent !== 15) {
      throw new Error("INVALID_CAMPAIGN_PERCENT");
    }

    const tierPercent = facts.memberTier === "PLUS" ? 10 : 0;
    const appliedPercent = Math.min(
      20,
      tierPercent + facts.campaignDiscountPercent
    );

    // listPrice <= 1 billion and percent <= 20, so the product remains a safe integer.
    const discountDong = Math.floor(
      (facts.listPrice.dong * appliedPercent) / 100
    );
    const payableDong = facts.listPrice.dong - discountDong;

    return {
      listPrice: facts.listPrice,
      appliedPercent,
      discount: MoneyVnd.ofDong(discountDong),
      payable: MoneyVnd.ofDong(payableDong),
      policyVersion: "pricing-v1"
    };
  }
}
```

For the facts established at the start of the lesson:

```ts
const quote = new PricingPolicy().quote({
  listPrice: MoneyVnd.ofDong(1_200_000),
  memberTier: "PLUS",
  campaignDiscountPercent: 15
});

console.log(quote.appliedPercent); // 20
console.log(quote.discount.dong);  // 240000
console.log(quote.payable.dong);   // 960000
```

### 6.3. Separating Discount Applicability Conditions from the Calculation

If a promotional campaign applies only from Dec 01 to Dec 15 for selected courses, we can use **CampaignSpecification** to decide **whether 15% applies**; `PricingPolicy` focuses solely on **computing the price from the approved discount rate**.

```ts
// domain/CampaignSpecification.ts
export type CampaignFacts = Readonly<{
  campaignEnabled: boolean;
  appliesToCourse: boolean;
  nowMs: number;
  startsAtMs: number;
  endsAtMs: number;
}>;

export class CampaignSpecification {
  isSatisfiedBy(f: CampaignFacts): boolean {
    return f.campaignEnabled &&
      f.appliesToCourse &&
      f.startsAtMs < f.endsAtMs &&
      f.nowMs >= f.startsAtMs &&
      f.nowMs < f.endsAtMs;
  }
}

// Campaign v1 rule: valid => 15%, otherwise => 0%.
const percent: 0 | 15 =
  new CampaignSpecification().isSatisfiedBy(campaignFacts) ? 15 : 0;
```

`campaignFacts` comes from a trusted source provided by application/ports; this snippet illustrates **how specifications and pricing collaborate**, not a function that calls an API to look up promotions itself. Failures to retrieve campaign facts must be handled according to error policy, **not silently treated as expired** if accuracy requirements forbid it.

If a course has multiple campaigns, the rule for **pick-one / stack / priority / mutual exclusion** must be confirmed. `PricingPolicy` must not invent how multiple campaigns interact just because a loop is easy to write.

### 6.4. Why Does a Pricing Policy Need Versioning?

If a learner enrolls today with a 20% discount and next month the discount drops to 5%, the system should not recompute the finalized price using **only the current policy**. Store a snapshot of the necessary data: list price, applied discount rate, discount amount, payable amount, and `policyVersion`.

The policy version and promotion source info help explain past decisions; this auditing/reconciliation requirement can matter more than an extra line of mapping code. However, a policy version **does not replace** payment transaction evidence; if real money is collected, separate payment flows and invariants are required.

## 7. Designing EnrollmentLimitPolicy for Two Quotas

The example has **two independent constraints**:

1. Total `ACTIVE` enrollments of a course **must not exceed capacity**.
2. A learner's `ACTIVE` enrollments **must not exceed 3** across the platform.

A domain policy can evaluate a snapshot of both counts and return clear rejection reasons:

```ts
// domain/EnrollmentLimitPolicy.ts
export type LimitReason = "COURSE_FULL" | "LEARNER_LIMIT_REACHED";

export type LimitFacts = Readonly<{
  courseCapacity: number;
  courseActiveCount: number;
  learnerActiveCount: number;
  learnerMaxActive: number;
}>;

export type LimitAssessment = Readonly<{
  accepted: boolean;
  reasons: ReadonlyArray<LimitReason>;
}>;

export class EnrollmentLimitPolicy {
  assess(f: LimitFacts): LimitAssessment {
    const values = [
      f.courseCapacity,
      f.courseActiveCount,
      f.learnerActiveCount,
      f.learnerMaxActive
    ];

    if (!values.every((n) => Number.isSafeInteger(n) && n >= 0) ||
        f.courseActiveCount > f.courseCapacity ||
        f.learnerActiveCount > f.learnerMaxActive) {
      // An invalid snapshot is a data error, not "course full".
      throw new Error("INVALID_LIMIT_SNAPSHOT");
    }

    const reasons: LimitReason[] = [];
    if (f.courseActiveCount >= f.courseCapacity) {
      reasons.push("COURSE_FULL");
    }
    if (f.learnerActiveCount >= f.learnerMaxActive) {
      reasons.push("LEARNER_LIMIT_REACHED");
    }

    return {
      accepted: reasons.length === 0,
      reasons
    };
  }
}
```

The fact `learnerMaxActive = 3` should come from a **controlled domain policy**, not an arbitrary field in an HTTP request. If there are multiple membership plans with different quotas, a `MembershipLimitPolicy` can return the valid limit and pass it into `EnrollmentLimitPolicy`.

### 7.1. Evaluation Examples

| `capacity` | `courseActiveCount` | `learnerActiveCount` | Result |
| ---: | ---: | ---: | --- |
| 40 | 39 | 2 | Accepted; one seat left and one personal quota slot left |
| 40 | 40 | 2 | `COURSE_FULL` |
| 40 | 39 | 3 | `LEARNER_LIMIT_REACHED` |
| 40 | 40 | 3 | Both reasons |
| 40 | 41 | 2 | **Data/invariant error**, do not simply return “course full” |

This policy **does not reserve a seat itself**. It only returns a decision given a snapshot. If the counts change after checking, the decision may no longer apply—that is a consistency problem to handle in the use case and adapter.

### 7.2. Duplicate Registration Must Be Handled Before Quotas

Suppose the learner is already enrolled in the course and currently occupies all 3 quota slots. If the client retries the exact request, the system should return `already_registered` per BR-06, rather than reporting “limit reached” or incrementing the seat count again. This is a **business ordering rule** that the use case must make explicit.

However, checking duplicates with a separate `findExisting()` followed by a separate `insert()` can race without a transaction/unique constraint. Determining “already registered” must still read from a consistent source.

## 8. Composing into a DomainRegistrationPolicy

Eligibility, limits, and pricing have different reasons to change, yet application needs a single consistent **registration decision**. A domain service/policy can compose them without accessing infrastructure itself.

```ts
// domain/DomainRegistrationPolicy.ts
import type { Specification } from "./specifications";
import type { EligibilityFacts, EligibilityReason } from "./eligibility";
import {
  EnrollmentLimitPolicy,
  type LimitFacts,
  type LimitReason
} from "./EnrollmentLimitPolicy";
import {
  PricingPolicy,
  type PricingFacts,
  type PriceQuote
} from "./PricingPolicy";

export type RegistrationFacts = Readonly<{
  eligibility: EligibilityFacts;
  limits: LimitFacts;
  pricing: PricingFacts;
}>;

export type RegistrationRejection = EligibilityReason | LimitReason;

export type RegistrationDecision =
  | Readonly<{ allowed: true; quote: PriceQuote }>
  | Readonly<{
      allowed: false;
      reasons: ReadonlyArray<RegistrationRejection>;
    }>;

export class DomainRegistrationPolicy {
  constructor(
    private readonly eligibility: Specification<EligibilityFacts>,
    private readonly limitPolicy: EnrollmentLimitPolicy,
    private readonly pricingPolicy: PricingPolicy
  ) {}

  decide(f: RegistrationFacts): RegistrationDecision {
    const conditions = this.eligibility.assess(f.eligibility);
    const limits = this.limitPolicy.assess(f.limits);
    const reasons = [...conditions.reasons, ...limits.reasons];

    if (reasons.length !== 0) {
      return { allowed: false, reasons };
    }

    return {
      allowed: true,
      quote: this.pricingPolicy.quote(f.pricing)
    };
  }
}
```

This is a **pure domain service**: given the same input facts and rule version, it produces the same decision; it does not write data, send emails, call HTTP, or create transactions.

**Trade-off:** Separating each policy makes testing easy and allows strategies to evolve independently. Still, creating a `DomainRegistrationPolicy` class is unnecessary if the use case only calls two simple functions and the composite class adds no clarity to the business decision. What matters is that policies **have clear owners and contracts**, not class count.

### 8.1. Why Not Simply Call Each Policy from the HTTP Controller?

If pricing is calculated in the HTTP controller while limits are checked in a SQL trigger and prerequisites live in the frontend, multiple interpretations of the same rule will emerge. Another API or message consumer can bypass logic, making testing and changes very difficult.

Domain policies centralize the meaning of **conditions and decisions**, and application use cases provide the same flow to all inbound adapters. Adapters only translate, fetch, and persist changes.

## 9. Consistency Boundary: From a Correct Decision to a Correct Write

### 9.1. Why Read → Check → Write Is Not Enough

Suppose the course has **one seat left**:

```mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant DB as Database
    participant B as Request B

    A->>DB: Read activeCount = 39
    B->>DB: Read activeCount = 39
    A->>A: 39 < 40, allowed
    B->>B: 39 < 40, allowed
    A->>DB: INSERT enrollment
    B->>DB: INSERT enrollment
    Note over DB: Without synchronization: activeCount = 41, VIOLATION
```

Both calls to `EnrollmentLimitPolicy.assess()` were correct for their own snapshots. The mistake was **failing to protect the gap between reading and writing**. Adding more unit tests for the policy cannot fix this race condition.

Another example: a learner already has 2 ACTIVE enrollments and sends concurrent requests for **two different courses**. Locking only by course ID will not protect the learner's **3-course quota**. You must protect the entire data scope that both constraints depend on.

### 9.2. Choosing an Explicit Consistency Strategy

With a single PostgreSQL database, you can use **a transaction + appropriate locks + data constraints**:

1. Begin transaction.
2. Lock the course row and learner row in a **consistent order** across all write paths.
3. Read status and ACTIVE enrollment counts inside the transaction after acquiring locks.
4. Check duplicate registration, eligibility, limits, and pricing on the protected snapshot.
5. Insert or transition the enrollment state and store the quote/version.
6. Commit. On error, roll back and never report success.

An alternative is an **atomic conditional update** on a capacity counter combined with a unique constraint, though the learner's quota still needs protection. Design appropriately for the storage engine's isolation levels and actual write paths; never assume every transaction automatically prevents races.

**Sufficiency condition for locking to work:** all paths that mutate `capacity`, `registrationOpen`, or relevant enrollments must obey the same synchronization mechanism; if a background job bypasses the lock, invariants can still be broken.

### 9.3. Output Port for a Consistent Scope of Work

Application can own a port describing **transactional capability**, instead of importing `Prisma.TransactionClient` or `pg.PoolClient` into the use case:

```ts
// application/ports.ts
import type { RegistrationFacts } from "../domain/DomainRegistrationPolicy";

export type EnrollmentDraft = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  listPriceVnd: number;
  appliedDiscountPercent: number;
  discountVnd: number;
  feeToPayVnd: number;
  pricingPolicyVersion: string;
}>;

export interface RegistrationSession {
  findActive(
    learnerId: string,
    courseId: string
  ): Promise<{ enrollmentId: string } | null>;

  loadFacts(
    learnerId: string,
    courseId: string,
    nowMs: number
  ): Promise<RegistrationFacts | null>;

  insert(enrollment: EnrollmentDraft): Promise<void>;
}

export interface RegistrationUnitOfWork {
  withConsistentScope<T>(
    learnerId: string,
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMilliseconds(): number;
}

export interface EnrollmentIdSource {
  newId(): string;
}
```

`withConsistentScope` is a **meaningful contract**, not just a wrapper around a generic transaction. The adapter must protect the necessary rows/scopes so that:

- `capacity` is not exceeded when two learners compete for a seat.
- The learner's quota is not exceeded when one learner registers for multiple courses simultaneously.
- Duplicate ACTIVE enrollments for the same learner/course are not created.
- Course state and pricing policy are observed with consistency appropriate to product requirements.

`loadFacts()` must supply trust-verified facts, including `campaignDiscountPercent` determined by valid campaigns; never trust a percentage supplied by the client.

**Limitation of the example:** If verification/campaign data lives in another service, a single PostgreSQL transaction **cannot atomically lock the external service**. You need snapshot/version contracts, reservations, or compensating/idempotent workflows; never assume calling an external API inside a DB transaction yields distributed consistency.

## 10. Use Case Orchestrating Policies and Adapters

With the ports above, the use case can apply policies over a consistent snapshot inside a transaction:

```ts
// application/RegisterForCourse.ts
import type {
  Clock, EnrollmentIdSource, RegistrationUnitOfWork
} from "./ports";
import type {
  DomainRegistrationPolicy, RegistrationRejection
} from "../domain/DomainRegistrationPolicy";

export type RegisterCommand = Readonly<{
  learnerId: string; // source: authenticated principal
  courseId: string;
}>;

export type RegisterResult =
  | { kind: "created"; enrollmentId: string; feeToPayVnd: number }
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "rejected"; reasons: ReadonlyArray<RegistrationRejection> };

export class RegisterForCourse {
  constructor(
    private readonly uow: RegistrationUnitOfWork,
    private readonly policy: DomainRegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(command: RegisterCommand): Promise<RegisterResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    return this.uow.withConsistentScope(
      command.learnerId,
      command.courseId,
      async (session): Promise<RegisterResult> => {
        const existing = await session.findActive(
          command.learnerId,
          command.courseId
        );
        if (existing) {
          return {
            kind: "already_registered",
            enrollmentId: existing.enrollmentId
          };
        }

        const nowMs = this.clock.nowEpochMilliseconds();
        const facts = await session.loadFacts(
          command.learnerId, command.courseId, nowMs
        );
        if (!facts) return { kind: "course_not_found" };

        const decision = this.policy.decide(facts);
        if (!decision.allowed) {
          return { kind: "rejected", reasons: decision.reasons };
        }

        const id = this.ids.newId();
        await session.insert({
          id,
          learnerId: command.learnerId,
          courseId: command.courseId,
          listPriceVnd: decision.quote.listPrice.dong,
          appliedDiscountPercent: decision.quote.appliedPercent,
          discountVnd: decision.quote.discount.dong,
          feeToPayVnd: decision.quote.payable.dong,
          pricingPolicyVersion: decision.quote.policyVersion
        });

        return {
          kind: "created",
          enrollmentId: id,
          feeToPayVnd: decision.quote.payable.dong
        };
      }
    );
  }
}
```

In this illustrative code, `RegistrationSession.insert()` must **wait until the transaction commits successfully** per the contract of `withConsistentScope`; if commit fails, the port's Promise must reject and the use case **must not** return success.

Key points:

- **Application orchestrates**; it does not import SQL, HTTP clients, or a DI framework.
- **DomainRegistrationPolicy** decides eligibility and quotes; it does not create enrollments in the DB itself.
- **RegistrationUnitOfWork** is the output port protecting consistency conditions; the adapter implements the details.
- **Clock** is a port for testing timestamps; do not hard-code `Date.now()` inside every specification.
- **IdSource** is injected for deterministic identifier testing.
- The already-ACTIVE case is handled **before** evaluating limits, matching BR-06.

In a real system, if `insert()` can encounter duplicates due to request/idempotency keys or ID collisions, the adapter must classify the error and the use case needs an appropriate retry/failure strategy. Never catch every exception and return `already_registered`.

### 10.1. Quota Allocation and Pricing Must Be Consistent with Confirmation Time

If “viewing a quote” happens before the user clicks confirm, prices may change between the two moments. Two common strategies exist:

- **Reprice on enrollment:** the earlier quote is indicative; upon confirmation, recalculate and ask the user to accept if the price changed.
- **Time-limited price lock:** issue a quote with an ID, version, expiration time, and reservation policy; confirm within the validity window.

This lesson's example chooses **calculating and locking the price at enrollment time**, without implicitly promising that previously displayed prices remain valid. If the product involves payment, add use case/payment boundaries and handle payment states separately.

## 11. Composition Root and Dependency Direction

One way to organize source files:

```text
src/
├── domain/
│   ├── MoneyVnd.ts
│   ├── PricingPolicy.ts
│   ├── EnrollmentLimitPolicy.ts
│   ├── specifications.ts
│   ├── eligibility.ts
│   ├── registrationEligibility.ts
│   └── DomainRegistrationPolicy.ts
├── application/
│   ├── ports.ts
│   └── RegisterForCourse.ts
├── adapters/
│   ├── inbound/RegisterController.ts
│   ├── persistence/PostgresRegistrationUnitOfWork.ts
│   └── clock/SystemClock.ts
└── bootstrap/main.ts
```

The import graph should point **from outside to inside**:

```mermaid
flowchart TB
    Domain["Domain: policies + specifications"]
    App["Application: RegisterForCourse + ports"]
    Http["HTTP adapter"]
    Db["Postgres UoW adapter"]
    Clock["SystemClock adapter"]
    Root["Composition root"]

    App -->|"import"| Domain
    Http -->|"import"| App
    Db -->|"implements port"| App
    Db -->|"uses domain types"| Domain
    Clock -->|"implements port"| App
    Root -->|"wiring"| Domain
    Root -->|"wiring"| App
    Root -->|"wiring"| Http
    Root -->|"wiring"| Db
    Root -->|"wiring"| Clock
```

Arrows here represent **source code dependencies**. Running the use case and invoking `PostgresRegistrationUnitOfWork` through an interface creates no direct import from application to the adapter.

Illustrative wiring:

```ts
// bootstrap/main.ts — wiring snippet, not a complete application
const policy = new DomainRegistrationPolicy(
  registrationEligibility,
  new EnrollmentLimitPolicy(),
  new PricingPolicy()
);

const uow: RegistrationUnitOfWork =
  new PostgresRegistrationUnitOfWork(pgPool);

const clock: Clock = new SystemClock();
const idSource: EnrollmentIdSource = new UuidEnrollmentIdSource();

const registerForCourse = new RegisterForCourse(
  uow, policy, clock, idSource
);

httpServer.post(
  "/courses/:courseId/enrollments",
  makeRegisterController(registerForCourse)
);
```

`pgPool`, `httpServer`, the adapters, and `makeRegisterController` represent outer-layer components to be implemented/configured in the real application. This code focuses on the **wiring principle**: domain policies are passed into application, and port implementations are decided at the composition root.

### 11.1. Does a Domain Policy Need Its Own Interface?

Not necessarily. If there is only one finalized pricing strategy, application can depend on the domain class `PricingPolicy` without violating the Dependency Rule. An interface like `PriceCalculationPolicy` is useful when:

- There are genuinely multiple pricing strategies selected by domain/version.
- The policy needs to be swapped flexibly behind a stable contract.
- Implementations differ while sharing input/output semantics.

Do not create `IPricingPolicy`, `IPricingPolicyFactory`, `IPolicyResolver` just to turn a ten-line calculation into a chain of layers.

## 12. Testing Specifications, Policies, and Transactions at Different Levels

### 12.1. Unit Tests for Eligibility Conditions

```ts
// Illustrative test; assumes classes are imported from domain.
const facts: EligibilityFacts = {
  accountVerified: true,
  coursePublished: true,
  registrationOpen: true,
  registrationOpensAtMs: Date.parse("2026-11-01T00:00:00Z"),
  courseStartsAtMs: Date.parse("2027-01-01T00:00:00Z"),
  nowMs: Date.parse("2026-12-10T00:00:00Z"),
  requiredCourseIds: ["intro"],
  completedCourseIds: ["intro", "testing"]
};

const accepted = registrationEligibility.assess(facts);
console.assert(accepted.accepted === true);

const missing = registrationEligibility.assess({
  ...facts, completedCourseIds: []
});
console.assert(missing.reasons.includes("PREREQUISITE_MISSING"));

const atStart = registrationEligibility.assess({
  ...facts, nowMs: facts.courseStartsAtMs
});
console.assert(atStart.reasons.includes("REGISTRATION_CLOSED"));
```

Specifically test the exact boundaries: `now = registrationOpensAt` is **allowed**; `now = startsAt` is **rejected**. Use fixed UTC timestamps and avoid tests relying on “today” that become flaky.

### 12.2. Unit Tests for Pricing and Quotas

```ts
const price = new PricingPolicy();
const fullDiscount = price.quote({
  listPrice: MoneyVnd.ofDong(1_200_000),
  memberTier: "PLUS",
  campaignDiscountPercent: 15
});
console.assert(fullDiscount.appliedPercent === 20);
console.assert(fullDiscount.payable.dong === 960_000);

const standard = price.quote({
  listPrice: MoneyVnd.ofDong(1_200_000),
  memberTier: "STANDARD",
  campaignDiscountPercent: 0
});
console.assert(standard.payable.dong === 1_200_000);

const limit = new EnrollmentLimitPolicy();
console.assert(limit.assess({
  courseCapacity: 40,
  courseActiveCount: 39,
  learnerActiveCount: 2,
  learnerMaxActive: 3
}).accepted === true);

const full = limit.assess({
  courseCapacity: 40,
  courseActiveCount: 40,
  learnerActiveCount: 3,
  learnerMaxActive: 3
});
console.assert(full.reasons.includes("COURSE_FULL"));
console.assert(full.reasons.includes("LEARNER_LIMIT_REACHED"));
```

Add tests with fractional percentages when dividing, such as `101 VND × 15%`, to assert **floor rounding** is applied consistently; test that `MoneyVnd` rejects negative and out-of-range values; test that an expired campaign is not applied (with the appropriate configuration facts).

### 12.3. Unit Tests for the Use Case with Fake Ports

A fake `RegistrationUnitOfWork` can supply a fixed snapshot and record `EnrollmentDraft`:

```ts
// Example using a fake; the fake's transaction logic only simulates calls.
const inserted: EnrollmentDraft[] = [];

const session: RegistrationSession = {
  findActive: async () => null,
  loadFacts: async () => ({
    eligibility: facts,
    limits: {
      courseCapacity: 40,
      courseActiveCount: 39,
      learnerActiveCount: 2,
      learnerMaxActive: 3
    },
    pricing: {
      listPrice: MoneyVnd.ofDong(1_200_000),
      memberTier: "PLUS",
      campaignDiscountPercent: 15
    }
  }),
  insert: async (enrollment) => { inserted.push(enrollment); }
};

const fakeUow: RegistrationUnitOfWork = {
  withConsistentScope: async (_learner, _course, work) => work(session)
};

const useCase = new RegisterForCourse(
  fakeUow,
  policy,
  { nowEpochMilliseconds: () => facts.nowMs },
  { newId: () => "enr-100" }
);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "course-clean-101"
});

console.assert(result.kind === "created");
console.assert(inserted.length === 1);
console.assert(inserted[0].listPriceVnd === 1_200_000);
console.assert(inserted[0].appliedDiscountPercent === 20);
console.assert(inserted[0].discountVnd === 240_000);
console.assert(inserted[0].feeToPayVnd === 960_000);
```

In this snippet, `policy` is the `DomainRegistrationPolicy` object wired in Section 11. Tests can also instantiate that policy directly.

**Test scope warning:** Fakes have no DB locks, create no contention, and do not guarantee transactions. Unit tests only verify orchestration under fabricated facts; they **do not** prove BR-10.

### 12.4. Integration/Contract Tests with a Real Database

| Scenario | What must be proven |
| --- | --- |
| One learner enrolls with seats available | Exactly one ACTIVE enrollment exists and the quote is finalized accurately |
| Retrying same learner/course | Returns `already_registered`, does not create a second enrollment |
| Two learners compete for **the last seat** | Does not exceed `capacity`; at most one creation succeeds |
| One learner concurrently enrolls in **two courses** with only one personal quota slot left | Does not exceed `learnerMaxActive` |
| Admin closes the course right during registration | Outcome matches commit order and data remains consistent |
| A write step or commit fails | Transaction rolls back; no false `created` returned |
| Campaign/membership tier changes mid-transaction | Agreed snapshot/version policy is enforced |
| Testing the use case without a database | Domain/application remain testable with fake ports |

When implemented across multiple storage engines or services, test retries, idempotency, compensation, and partial failures. Do not label a distributed workflow “transactional” without real guarantees in place.

### 12.5. Architecture Tests

Import graph constraints:

```text
domain/**       → must not import application/**, adapters/**, bootstrap/**
application/**  → may import domain/** and its own ports;
                  must not import PostgreSQL, ORM, HTTP framework
adapters/**     → may import application/**, domain/** per contracts
bootstrap/**    → allowed to know concrete implementations for wiring
```

ESLint import restrictions or dependency-graph tools can run in CI. Check path aliases, barrel re-exports, and `import type` as well. Successful TypeScript compilation does not automatically guarantee the Dependency Rule.

## 13. Pitfalls When Designing Policies and Specifications

| Symptom | Why is it a problem? | How to fix |
| --- | --- | --- |
| `PricingPolicy` calls an HTTP pricing API itself | Domain depends on infrastructure, hard to test and prone to timeouts | Port loads trusted facts; policy computes from snapshot |
| Controller calculates 10%/15%/20% | Rule tied to protocol, easily bypassed by CLI/queue | Move calculation into domain policy |
| Specification both checks and calls `save()` | Predicate has side effects; combining AND/OR causes unpredictable behavior | Specifications only assess; effects belong to use case/ports |
| Checking seats solely with `COUNT(*)` before `INSERT` | Race conditions under concurrent requests | Transaction/lock/atomic reservation + integration tests |
| Protecting course quota without locking learner quota | Two requests to two courses can exceed personal limit | Synchronize across both learner and course scopes |
| `activeCount > capacity` returned as `COURSE_FULL` | Hides corrupt data/broken invariant | Report data error, add remediation/monitoring |
| Frontend sends `discountPercent` and backend trusts it | Client can arbitrarily discount itself | Obtain campaign and price from trusted sources |
| Using floating-point `number` for money without rounding rules | Price drift and reconciliation errors | Money VO, smallest unit, and explicit rounding |
| Policy reads `Date.now()` inside every specification | Flaky tests; steps observe different timestamps | Clock port; pass a single timestamp at the boundary |
| A thousand-line `BusinessRuleManager` class | Mixes policies, hard to own and test clearly | Split pricing, eligibility, limits by reason to change |
| OR specification accidentally “bypasses” access checks | Can leak data or allow unauthorized actions | Check authorization explicitly; use OR only where business permits |
| Finalized price recomputed from new policy when rendering invoice | Loses historical consistency | Store price/discount/version at registration decision time |
| Every tiny condition gets its own interface, factory, and adapter | Overengineering, boilerplate forwarding | Split only when semantics or change drivers are independent |

## 14. Design Process from Requirements to Policies

A practical eight-step process:

1. **Gather business scenarios:** learner enrolls, campaigns run, seat caps, concurrent requests.
2. **Lock down business rules and exceptions:** write out BR-01…BR-10, duplicate registration priority, start boundaries, discount stacking.
3. **Identify rule owners:** entities for intrinsic invariants; specifications for conditions; policies for pricing/limits; application for orchestration.
4. **Define required facts:** use domain types, Money VO, verified snapshots; keep SQL/HTTP DTOs out of policy signatures.
5. **Write pure policies and unit tests:** Given–When–Then for happy paths, failures, time boundaries, and pricing.
6. **Design the consistency boundary:** identify which facts must share a snapshot/transaction and which writers must obey locks or optimistic concurrency.
7. **Implement ports and adapters:** DB transactions, external campaign adapter, clock, ID generator; organize DI in the composition root.
8. **Run integration tests and import checks:** concurrency, rollback, invalid data, Dependency Rule compliance, and API contracts.

### A Hand-off-Ready Rule Specification

```text
POLICY: Paid course enrollment (registration-v1)
ACTOR: Authenticated learner
INPUT FACTS:
  verified, published, registrationOpen, opensAt, startsAt,
  completedPrerequisites, requiredPrerequisites,
  capacity, activeSeats, activeEnrollmentsOfLearner,
  learnerMaxActive, listPriceVnd, membershipTier,
  approvedCampaignDiscountPercent
OUTPUT:
  allowed / rejected(reason codes)
  when allowed: PriceQuote(payable, discount, policyVersion)
INVARIANTS:
  activeSeats <= capacity
  activeEnrollmentsOfLearner <= learnerMaxActive
  at most one ACTIVE per learner/course pair
BOUNDARY:
  atomic check and write scoped to course + learner
ERRORS:
  invalid data differs from business rejection
  infrastructure failure differs from course full
ACCEPTANCE:
  happy path, missing prerequisites, closed course, full capacity,
  personal limit, campaign expiry, retry, concurrency,
  rollback, and exact finalized price
```

A specification like this helps developers, QA, and operations see **what must be protected**, while SQL, ORM, APIs, and transaction mechanisms are chosen afterward.

## 15. Exercises and Self-Check Questions

### Exercise 1 — Split a Class by Responsibility

An `EnrollmentService` class currently calls the catalog REST API, queries the database, checks prerequisites, calculates pricing, and sends emails. Split it into domain policies/specifications, an application use case, output ports, outbound adapters, and a composition root. Draw import arrows obeying the Dependency Rule.

### Exercise 2 — Write an Intentional OR Specification

A course allows enrollment when the learner **has completed Intro** **or** holds a school-recognized equivalent certificate. Describe an appropriate `AnyOf`, keeping account verification, published status, and registration window outside the OR. Explain why `verified OR certificate` would be a security bug.

### Exercise 3 — Changing Discount Policy

The business changes to “PLUS gets 12% off, campaign gets 8% off, total cap 18%.” Identify which policy and tests must be updated; why must old quotes retain `policyVersion` and the finalized price instead of recalculating under the new rule?

### Exercise 4 — Concurrency Test

A course has `capacity = 100` and currently 99 ACTIVE enrollments. Two concurrent requests arrive from two learners. Design an integration test running against a real DB, describing the synchronization point and the invariants to assert after both transactions finish.

Extension: a learner already has two ACTIVE enrollments and concurrently registers for two different courses. Why is locking only on `courseId` insufficient?

### Exercise 5 — Distinguishing Business Errors from Data Errors

If `courseActiveCount = 41` while `capacity = 40`, should we return `COURSE_FULL` to all requests and consider it done? Specify the appropriate behavior for the policy, adapter, and monitoring system.

### Exercise 6 — Time Conditions

A campaign is valid from 08:00 until before 12:00 UTC. Write tests at exact `08:00:00`, exact `12:00:00`, immediately before, and immediately after. Explain why `nowMs` should be passed into facts instead of calling `Date.now()` in multiple places.

### Quick Check Questions

1. **Must a Specification be a class?** No; a clearly named pure function can also express a condition.
2. **May a Domain service depend on an ORM?** Not in the illustrated Clean Architecture structure; use ports/adapters to keep policies infrastructure-independent.
3. **Should every rule go into a domain service?** No; invariants belonging to one entity should stay on that entity where appropriate.
4. **Does a pricing policy need to know HTTP status codes?** No; presenters/controllers map outcomes to HTTP.
5. **Does a passing limit policy guarantee writes will not exceed capacity?** No, if the snapshot is not protected by a transaction/atomic mechanism.
6. **If an already-enrolled learner retries, should they receive “course full”?** In this example, no; return `already_registered` before checking capacity.
7. **Why does a quote need a version?** To explain and preserve finalized decisions when rules change.
8. **Can the same policy be used via HTTP and a queue consumer?** Yes, if both supply facts and use the application boundary per contract.
9. **For multi-scope limits, can we lock only a single course row?** Insufficient when there is also a learner-level limit across multiple courses.
10. **When should you create a policy interface?** When there are genuinely multiple swappable strategies with a stable contract; not merely to add layers.

## 16. Review Checklist Before Taking a Policy to Production

- **Are the rules confirmed by stakeholders?** With BR codes and explicit priority/exception handling.
- **Are specifications pure?** Same facts → same result, no I/O and no side effects.
- **Is pricing accurate?** Currency units, discount cap, rounding, non-negative prices, and version defined.
- **Is the snapshot trustworthy?** Membership tier, campaign, quota, and identity are not arbitrarily chosen by clients.
- **Are timestamps clear?** Timezones, open/close intervals, and a testable clock.
- **Is invalid data separated from business rejections?** Never mask corrupt data with `COURSE_FULL` or `REGISTRATION_CLOSED`.
- **Is concurrency protected?** Course quota, learner quota, uniqueness, and all writers obey the protection mechanism.
- **Are responsibilities separated?** Domain decides, use case orchestrates, adapters execute, bootstrap wires.
- **Are tests at the right levels?** Unit policy, integration transaction, end-to-end, and architecture import checks.
- **Is the decision trail stored?** Price, discount, version, and outcome sufficient for explanation.
- **Are distributed system concerns handled if needed?** Never assume a local transaction spans external APIs/services.

**Conclusion:** Policies and specifications turn **pricing, quota, and eligibility** rules into clear, reusable, and testable domain contracts. **Specifications** answer whether facts satisfy conditions; **policies/domain services** make decisions and calculations; **application use cases** coordinate them with transactions; and **adapters** handle HTTP/SQL/framework details. Designing along the Dependency Rule still requires verifying **atomicity and consistency** at the data write boundary: a correct pure check does not by itself prevent race conditions.
