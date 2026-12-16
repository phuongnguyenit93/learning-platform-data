# Controlling Dependencies Between Domain Rules and Related Business Modules

## 1. Problem: A Rule Needs Information from Multiple Modules

In Clean Architecture, the **Dependency Rule** requires source code dependencies to point inward toward business policies. Entities, Value Objects, and Domain Services form the inner core describing **what is true in the domain**; controllers, databases, frameworks, and integrated systems are outer details.

As systems grow, business rules rarely need data from only one class. For example, to calculate a learner's **final tuition fee**, the system may need:

- Base price and discount eligibility of the course, owned by **Catalog**.
- Current tuition benefit of the learner, owned by **Membership**.
- Rules for applying discounts, capping discount rates, and rounding, owned by **Pricing**.
- Orchestrating data retrieval and issuing the quote, handled by **Pricing Application**; an **HTTP adapter** translates output to the protocol.

If the tuition-calculation class directly imports Catalog's repository, Membership's HTTP service, and Enrollment's ORM model, pricing rules become coupled to multiple technical modules, hard to test, and prone to **circular dependencies**. Yet if all of those modules are cut out, where does the domain service get the information to compute?

The solution is to **separate fetching information from business decisions**, establish **ownership of each rule**, and let related modules communicate through **contracts defined by the consumer or mutually agreed upon**.

After this lesson, learners will be able to:

1. Distinguish **Domain Service**, **Entity/Value Object**, and **Application Service**.
2. Determine which module owns a rule when business logic needs data from multiple modules.
3. Design domain services purely or through inner abstractions without depending on ORMs, HTTP, or other modules' implementations.
4. Use ports, adapters, and an *anti-corruption layer* to protect the domain model.
5. Test cross-module rules while evaluating consistency and contract changes when modules evolve independently.

## 2. Where Does a Domain Service Live and What Does It Do?

A **Domain Service** expresses a **business behavior or decision** that does not naturally belong to a single entity or Value Object. In Domain-Driven Design (DDD), a domain service usually **has no identity or state lifecycle of its own**, unlike an entity; it can accept multiple domain objects as inputs to apply a policy.

Not every class ending in **Service** is a domain service:

| Component | Responsibility | Example |
| --- | --- | --- |
| **Entity** | Protects invariants and state of an object with identity | Enrollment checks status before confirmation |
| **Value Object** | Protects values, equality, and semantic operations | Money adds matching currencies, CourseCode normalizes |
| **Domain Service** | Makes a business decision spanning multiple domain concepts | TuitionPricingPolicy applies member benefit to course price |
| **Application Service / Use case** | Orchestrates a task, calls ports to fetch/save data, and invokes policies | QuoteTuitionUseCase reads price, reads benefit, computes quote |
| **Interface Adapter** | Translates protocols and representations | MembershipBenefitAdapter converts API payload into facts Pricing understands |
| **Infrastructure Service** | Executes outer technical details | HTTP client, ORM repository, message publisher |

### Criteria for Placing a Rule

Ask in sequence:

1. **Does the rule involve only one entity's state and behavior?** Put it on the entity if so.
2. **Is it an invariant or operation of an identity-free value?** Consider a Value Object.
3. **Is it a business decision using multiple concepts with no natural single-entity owner?** Consider a Domain Service.
4. **Is it loading data, checking use-case permissions, opening transactions, saving, publishing events, or choosing step order?** Put it in an Application Service, via ports for infrastructure.
5. **Is it converting JSON, SQL fields, HTTP statuses, or SDK-specific errors?** Put it in an adapter.

Do not create Domain Services just to wrap every entity method into a giant “manager.” Conversely, do not force an entity to know internals of another module just to avoid adding a domain service.

## 3. Three Kinds of Dependencies to Control

### 3.1. Source Code Dependencies

The following forces **Pricing** to directly import modules and libraries it should not know about:

~~~ts
// High-coupling organization: domain policy fetches infrastructure data itself.
import { PrismaClient } from "@prisma/client";
import { MembershipHttpClient } from "../../membership/infrastructure/client";
import { CatalogRepository } from "../../catalog/infrastructure/repository";

export class PricingService {
  constructor(
    private readonly db: PrismaClient,
    private readonly memberships: MembershipHttpClient,
    private readonly catalog: CatalogRepository,
  ) {}

  // Business rules, network calls, and database queries mixed together.
}
~~~

The issue is not just import count. A change in the ORM schema, Membership endpoint, or network connection can force edits and retesting in the tuition-decision class. Unit tests are no longer truly isolated.

### 3.2. Business Semantic Dependencies

Even when passing plain DTOs, two modules remain tightly coupled if **one module guesses policies belonging to the other**. For instance, Pricing assumes Membership level **PREMIUM** always gets **15%** off, whereas Membership may change benefit rules over time.

Clarify **who owns benefit information**, **who owns the tuition formula**, and which contract guarantees stable meaning. Having interfaces with the right import direction is not enough if both sides interpret the same field differently.

### 3.3. Operational and Consistency Dependencies

A pure domain service can compute accurately from two snapshots, yet **snapshots can go stale**. If Catalog just updated the price or Membership just expired, a quote computed accurately from old numbers may not be valid for collecting payment.

Therefore separate two questions:

- **Correctness given input values:** responsibility of the domain policy.
- **When inputs are fetched, from which source, and whether guarantees allow committing:** responsibility of the use case, ports, and consistency design.

These three dependency types must be analyzed separately; swapping a concrete class for an interface does not automatically solve all three.

## 4. Example: Splitting Ownership Between Catalog, Membership, and Pricing

Suppose the platform has these **illustrative** policies:

- **Catalog** owns the base fee in VND and a flag indicating **whether the course allows member discounts**.
- **Membership** owns the learner's active tuition benefit, expressed in **basis points (bps)**: 100 bps = 1%, 1,000 bps = 10%.
- **Pricing** owns the discount application formula: apply discount only if the course allows it and the benefit is active, capped at **1,500 bps (15%)**.
- **Pricing** specifies whole VND discounts, **rounding down** when division leaves a remainder.
- **Enrollment** uses the quote result to display or continue registration; actual transaction commitment has its own consistency requirements.

The **15% cap rule** belongs to Pricing; the member benefit rate belongs to Membership; whether a course permits discounts belongs to Catalog. Avoid keeping **three copies** of the tuition discount formula across three modules.

| Fact or decision | Owning module | Consuming module accesses it via |
| --- | --- | --- |
| Course base fee and discount eligibility flag | Catalog | Contract for reading course fee facts |
| Active membership tuition benefit | Membership | Contract for reading tuition benefits |
| Applicability conditions and 15% cap | Pricing | Pricing domain service |
| VND calculation and rounding rules | Pricing | Value types and calculations inside Pricing |
| Sequence of reading data, reporting errors, returning quote | Application use case | Ports paired with domain service |
| SQL, HTTP, service auth, and timeouts | Adapters/infrastructure | Port implementations |

In a system with distinct bounded contexts, Pricing **does not need to import Membership's Entity class** or Catalog's `Course` Entity class. It only needs **the semantically appropriate facts required by the tuition policy**. Those facts are modeled as Pricing's own types and translated inside adapters.

~~~mermaid
flowchart TB
    subgraph Inner["Pricing — inner ring"]
      UseCase["QuoteTuitionUseCase<br/>Application"]
      Policy["TuitionPricingPolicy<br/>Domain Service"]
      CoursePort["CourseFeeReader<br/>Application-owned port"]
      BenefitPort["MemberBenefitReader<br/>Application-owned port"]
      Types["CourseFeeFacts / MemberBenefitFacts<br/>Pricing domain types"]
      UseCase --> CoursePort
      UseCase --> BenefitPort
      UseCase --> Policy
      Policy --> Types
    end
    subgraph Outer["Outer ring / adapters"]
      CatalogAdapter["CatalogFeeAdapter"]
      MemberAdapter["MembershipBenefitAdapter"]
      Bootstrap["Composition root"]
    end
    CatalogAdapter -.->|"implements"| CoursePort
    MemberAdapter -.->|"implements"| BenefitPort
    CatalogAdapter --> Catalog["Catalog module/API"]
    MemberAdapter --> Membership["Membership module/API"]
    Bootstrap --> UseCase
    Bootstrap --> CatalogAdapter
    Bootstrap --> MemberAdapter
~~~

At runtime the call path can be **use case → port → adapter → other module**; source code dependency direction still protects policies because adapters import the inner contracts. This combines Clean Architecture's **Dependency Rule** with DDD's **domain model ownership**.

## 5. Designing a Pure Domain Service in TypeScript

We use TypeScript to illustrate a model similar to implementations in Java/Kotlin/C#. Monetary units in this example are **whole VND**, represented as `bigint` to avoid large floating-point arithmetic errors. Adapters handle converting to JSON or database-compatible formats; `JSON.stringify()` does not serialize `bigint` directly.

Illustrative file **src/pricing/domain/tuition-pricing.ts**:

~~~ts
export type CourseFeeFacts = Readonly<{
  courseId: string;
  baseFeeVnd: bigint;
  allowsMemberDiscount: boolean;
}>;

export type MemberBenefitFacts = Readonly<{
  isActive: boolean;
  tuitionDiscountBps: number;
}>;

export type TuitionQuote = Readonly<{
  courseId: string;
  baseFeeVnd: bigint;
  appliedDiscountBps: number;
  discountVnd: bigint;
  payableVnd: bigint;
}>;

export class PricingRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// 10,000 basis points = 100%; Pricing policy cap is 15%.
const MAX_MEMBER_DISCOUNT_BPS = 1_500;
const FULL_PERCENT_BPS = 10_000n;

export class TuitionPricingPolicy {
  quote(
    course: CourseFeeFacts,
    benefit: MemberBenefitFacts,
  ): TuitionQuote {
    if (!course.courseId.trim()) {
      throw new PricingRuleError("INVALID_COURSE_ID");
    }
    if (course.baseFeeVnd < 0n) {
      throw new PricingRuleError("NEGATIVE_BASE_FEE");
    }
    if (
      !Number.isInteger(benefit.tuitionDiscountBps) ||
      benefit.tuitionDiscountBps < 0 ||
      benefit.tuitionDiscountBps > 10_000
    ) {
      throw new PricingRuleError("INVALID_MEMBER_BENEFIT");
    }

    const allowed = course.allowsMemberDiscount && benefit.isActive;
    const appliedDiscountBps = allowed
      ? Math.min(benefit.tuitionDiscountBps, MAX_MEMBER_DISCOUNT_BPS)
      : 0;

    // Integer division on non-negative bigint rounds down.
    const discountVnd =
      (course.baseFeeVnd * BigInt(appliedDiscountBps)) /
      FULL_PERCENT_BPS;

    return {
      courseId: course.courseId,
      baseFeeVnd: course.baseFeeVnd,
      appliedDiscountBps,
      discountVnd,
      payableVnd: course.baseFeeVnd - discountVnd,
    };
  }
}
~~~

Here the **domain service solely makes the business decision**:

1. Validates required facts and discount benefit bounds.
2. Determines whether the discount applies and the effective rate under Pricing's cap.
3. Calculates the discount and payable tuition following domain rounding rules.

There is no HTTP client, repository, DI framework, database credentials, or Catalog/Membership models inside this domain file. `CourseFeeFacts` and `MemberBenefitFacts` represent the **input language Pricing needs**, not types imported from external systems.

**Limitation of the example:** TypeScript's `Readonly` guards against property reassignment at compile time, not runtime freezing. The domain service does not mutate input objects; if runtime immutability across components is needed, use immutable structures, defensive copies, or equivalent mechanisms.

### 5.1. Why Doesn't the Domain Service Fetch Data Itself?

An alternative design lets the domain service depend on a **domain-level abstraction** to read data. That can fit if lookup is intrinsic to the domain operation and the interface remains in the inner layer. However, in this example pure calculation brings clear benefits:

- No I/O or latency inside pricing decisions.
- Formulas can be tested with simple facts.
- Pricing rules do not know whether another module is called in-process or over the network.
- The use case is the natural place to decide when to read prices and benefits.

**There is no rule that every Domain Service must be a pure function**, yet letting a domain service call HTTP/ORMs directly usually destroys desired boundaries. When dependencies are needed, examine carefully where the interface is owned and what semantics it conveys.

## 6. Application Service Coordinates Modules Through Ports

Illustrative file **src/pricing/application/quote-tuition.ts**:

~~~ts
import {
  TuitionPricingPolicy,
  type CourseFeeFacts,
  type MemberBenefitFacts,
  type TuitionQuote,
} from "../domain/tuition-pricing";

// Outbound ports owned by the consumer module (Pricing).
export interface CourseFeeReader {
  findCourseFee(courseId: string): Promise<CourseFeeFacts | null>;
}

export interface MemberBenefitReader {
  getTuitionBenefit(learnerId: string): Promise<MemberBenefitFacts>;
}

export class QuoteTuitionError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export type QuoteTuitionCommand = Readonly<{
  courseId: string;
  learnerId: string;
}>;

export class QuoteTuitionUseCase {
  constructor(
    private readonly courses: CourseFeeReader,
    private readonly memberships: MemberBenefitReader,
    private readonly pricing: TuitionPricingPolicy,
  ) {}

  async execute(command: QuoteTuitionCommand): Promise<TuitionQuote> {
    if (!command.courseId.trim() || !command.learnerId.trim()) {
      throw new QuoteTuitionError("INVALID_QUOTE_COMMAND");
    }

    const course = await this.courses.findCourseFee(command.courseId);
    if (!course) {
      throw new QuoteTuitionError("COURSE_NOT_FOUND");
    }
    const benefit = await this.memberships.getTuitionBenefit(
      command.learnerId,
    );
    return this.pricing.quote(course, benefit);
  }
}
~~~

The use case only **fetches facts via ports and asks the domain service to compute**; it does not contain the 15% cap formula, does not decide what benefit Membership grants, and knows no Catalog endpoint names.

Key considerations when using ports:

- **The party needing the behavior owns the contract:** `CourseFeeReader` and `MemberBenefitReader` live in Pricing application. Outer implementing modules must fulfill those contracts.
- **Keep implementations out of signatures:** avoid `Prisma.Course`, `AxiosResponse`, `GrpcMembershipReply`, or DTO classes from another module in port signatures.
- **Specify missing-data cases:** in this example, a missing course is an error; membership benefits are assumed to always return valid facts, including non-members: `{isActive: false, tuitionDiscountBps: 0}`. This must be an explicit adapter implementation contract, never silently treating timeouts as “no benefit.”
- **Not just swapping import types:** if Membership changes its benefit policy, boundary translation and contract tests may need updates, yet Pricing's Domain Service changes only when **Pricing rules** genuinely change.

### Illustrative Directory Structure

~~~text
src/
  pricing/
    domain/
      tuition-pricing.ts           # Domain Service and Pricing facts
    application/
      quote-tuition.ts             # Use case and outbound ports
  adapters/
    catalog/
      catalog-fee-adapter.ts       # Translates Catalog contract to Pricing
    membership/
      membership-benefit-adapter.ts
    http/
      quote-tuition-controller.ts  # Translates command/output from HTTP
  bootstrap/
    main.ts                        # Wires implementations
test/
  tuition-pricing.test.ts
  quote-tuition.test.ts
~~~

Folder names are not the architectural rule itself. What must be enforced via import checks is that **Pricing domain/application never depend on adapters or other modules' implementations**.

## 7. Anti-Corruption Layer Translates Models Between Modules

In DDD, an **anti-corruption layer (ACL)** lets one bounded context use external capabilities without pulling the other context's entire model, terminology, or SDK straight into its own domain.

An adapter can perform simple mapping; in larger systems, an ACL also handles **semantic mismatches**, data versions, unsupported states, and communication failures. Never copy Membership or Catalog entities wholesale into Pricing and let Pricing read fields it does not own.

### 7.1. Adapter for Catalog

Suppose Catalog exposes an API returning:

~~~json
{
  "course_id": "CLEAN-101",
  "fee_vnd": "500000",
  "allow_member_discount": true
}
~~~

Prices are transmitted as **integer strings** to avoid precision loss across runtimes using different number types.

Illustrative file **src/adapters/catalog/catalog-fee-adapter.ts**:

~~~ts
import type { CourseFeeReader } from
  "../../pricing/application/quote-tuition";
import type { CourseFeeFacts } from
  "../../pricing/domain/tuition-pricing";

// Response type belongs to the integration adapter, not Pricing domain.
type CatalogPayload = Readonly<{
  course_id: string;
  fee_vnd: string;
  allow_member_discount: boolean;
}>;

export interface CatalogClient {
  loadCourse(courseId: string): Promise<CatalogPayload | null>;
}

export class CatalogFeeAdapter implements CourseFeeReader {
  constructor(private readonly catalog: CatalogClient) {}

  async findCourseFee(courseId: string): Promise<CourseFeeFacts | null> {
    const value = await this.catalog.loadCourse(courseId);
    if (!value) return null;
    if (
      value.course_id !== courseId ||
      typeof value.fee_vnd !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value.fee_vnd) ||
      typeof value.allow_member_discount !== "boolean"
    ) {
      throw new Error("INVALID_CATALOG_CONTRACT");
    }

    return {
      courseId: value.course_id,
      baseFeeVnd: BigInt(value.fee_vnd),
      allowsMemberDiscount: value.allow_member_discount,
    };
  }
}
~~~

The adapter translates field names and monetary representations; the Domain Service receives `bigint` per contract. When Catalog changes databases or endpoints, **CatalogFeeAdapter** (or its client) changes; Pricing formulas stay untouched.

### 7.2. Adapter for Membership

Suppose the Membership API returns **tuition benefits computed by Membership itself**, sparing Pricing from knowing membership tier names:

~~~json
{
  "active": true,
  "tuition_discount_bps": 1000
}
~~~

Illustrative file **src/adapters/membership/membership-benefit-adapter.ts**:

~~~ts
import type { MemberBenefitReader } from
  "../../pricing/application/quote-tuition";
import type { MemberBenefitFacts } from
  "../../pricing/domain/tuition-pricing";

type MembershipPayload = Readonly<{
  active: boolean;
  tuition_discount_bps: number;
}>;

export interface MembershipClient {
  fetchTuitionBenefit(learnerId: string): Promise<MembershipPayload>;
}

export class MembershipBenefitAdapter implements MemberBenefitReader {
  constructor(private readonly membership: MembershipClient) {}

  async getTuitionBenefit(learnerId: string): Promise<MemberBenefitFacts> {
    const payload = await this.membership.fetchTuitionBenefit(learnerId);
    if (
      typeof payload.active !== "boolean" ||
      !Number.isInteger(payload.tuition_discount_bps)
    ) {
      throw new Error("INVALID_MEMBERSHIP_CONTRACT");
    }
    return {
      isActive: payload.active,
      tuitionDiscountBps: payload.tuition_discount_bps,
    };
  }
}
~~~

Membership determines the member's 10% benefit under its own policy; Pricing sees only **1,000 bps** and applies Pricing's cap. If Membership renames tier labels, Pricing needs no edits. If Membership changes how benefits are calculated, inspect the output contract; if Pricing lowers its cap from 15% to 12%, only Pricing's domain policy changes.

If Membership is unreachable, the adapter **must report an infrastructure error or indeterminate outcome**, instead of silently returning 0 benefit to “keep the system running,” unless the product explicitly approved such a fallback. Distinguishing **no benefit** from **unable to verify benefit** is essential to business correctness.

### 7.3. Wiring at the Composition Root

~~~ts
// Bootstrap pseudocode; both clients have already been constructed by infrastructure.
const catalogPort = new CatalogFeeAdapter(catalogClient);
const membershipPort = new MembershipBenefitAdapter(membershipClient);
const pricingPolicy = new TuitionPricingPolicy();
const quoteUseCase = new QuoteTuitionUseCase(
  catalogPort,
  membershipPort,
  pricingPolicy,
);
~~~

The composition root knows the implementations; the domain service knows only domain facts. If Catalog or Membership run in the same process, clients can be local function calls. If split into networked services, adapters switch to HTTP/gRPC **without leaking transport into Pricing domain**. Even so, runtime timeouts, versioning, and consistency guarantees must be evaluated separately.

## 8. Testing Domain Policies Independently from Related Modules

Because `TuitionPricingPolicy` does not fetch data itself, policy tests just pass facts. The following uses **Vitest** with TypeScript.

Illustrative file **test/tuition-pricing.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  TuitionPricingPolicy,
  type CourseFeeFacts,
  type MemberBenefitFacts,
} from "../src/pricing/domain/tuition-pricing";

const course: CourseFeeFacts = {
  courseId: "CLEAN-101",
  baseFeeVnd: 500_000n,
  allowsMemberDiscount: true,
};
const gold: MemberBenefitFacts = {
  isActive: true,
  tuitionDiscountBps: 1_000, // 10%
};
const pricing = new TuitionPricingPolicy();

describe("TuitionPricingPolicy", () => {
  it("applies 10% when both course and benefit are valid", () => {
    expect(pricing.quote(course, gold)).toEqual({
      courseId: "CLEAN-101",
      baseFeeVnd: 500_000n,
      appliedDiscountBps: 1_000,
      discountVnd: 50_000n,
      payableVnd: 450_000n,
    });
  });

  it("does not discount when Catalog disallows it", () => {
    const quote = pricing.quote(
      { ...course, allowsMemberDiscount: false },
      gold,
    );
    expect(quote.discountVnd).toBe(0n);
    expect(quote.payableVnd).toBe(500_000n);
  });

  it("does not discount when Membership benefit is inactive", () => {
    const quote = pricing.quote(course, { ...gold, isActive: false });
    expect(quote.appliedDiscountBps).toBe(0);
  });

  it("caps discount at Pricing 15% even when benefit is higher", () => {
    const quote = pricing.quote(course, {
      isActive: true,
      tuitionDiscountBps: 2_500,
    });
    expect(quote.appliedDiscountBps).toBe(1_500);
    expect(quote.discountVnd).toBe(75_000n);
  });

  it("rounds down to whole VND", () => {
    const quote = pricing.quote(
      { ...course, baseFeeVnd: 101n },
      { isActive: true, tuitionDiscountBps: 1_500 },
    );
    expect(quote.discountVnd).toBe(15n); // 15.15 -> 15 VND
    expect(quote.payableVnd).toBe(86n);
  });

  it("rejects invalid benefit facts", () => {
    expect(() => pricing.quote(course, {
      isActive: true,
      tuitionDiscountBps: -1,
    })).toThrow("INVALID_MEMBER_BENEFIT");
    expect(() => pricing.quote(course, {
      isActive: true,
      tuitionDiscountBps: 10_001,
    })).toThrow("INVALID_MEMBER_BENEFIT");
  });

  it("rejects negative tuition fees", () => {
    expect(() => pricing.quote(
      { ...course, baseFeeVnd: -1n },
      gold,
    )).toThrow("NEGATIVE_BASE_FEE");
  });
});
~~~

These tests prove the **Pricing rules**: exact formulas, caps, rejecting invalid benefits, and consistent rounding. They run without starting Catalog API, Membership API, databases, or servers.

### 8.1. Testing the Application Service with Fake Ports

Illustrative file **test/quote-tuition.test.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import { TuitionPricingPolicy } from
  "../src/pricing/domain/tuition-pricing";
import {
  QuoteTuitionUseCase,
  type CourseFeeReader,
  type MemberBenefitReader,
} from "../src/pricing/application/quote-tuition";

const courses: CourseFeeReader = {
  async findCourseFee(id) {
    return id === "CLEAN-101"
      ? {
          courseId: id,
          baseFeeVnd: 500_000n,
          allowsMemberDiscount: true,
        }
      : null;
  },
};
const benefits: MemberBenefitReader = {
  async getTuitionBenefit(_learnerId) {
    return { isActive: true, tuitionDiscountBps: 1_000 };
  },
};

describe("QuoteTuitionUseCase", () => {
  it("orchestrates both ports then applies Domain Service", async () => {
    const useCase = new QuoteTuitionUseCase(
      courses,
      benefits,
      new TuitionPricingPolicy(),
    );
    const result = await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    });
    expect(result.payableVnd).toBe(450_000n);
  });

  it("does not query Membership when course does not exist", async () => {
    const useCase = new QuoteTuitionUseCase(
      courses,
      {
        async getTuitionBenefit() {
          throw new Error("BENEFIT_PORT_MUST_NOT_BE_CALLED");
        },
      },
      new TuitionPricingPolicy(),
    );
    await expect(useCase.execute({
      courseId: "UNKNOWN-000",
      learnerId: "learner-7",
    })).rejects.toThrow("COURSE_NOT_FOUND");
  });

  it("does not treat Membership failure as no discount", async () => {
    const useCase = new QuoteTuitionUseCase(
      courses,
      {
        async getTuitionBenefit() {
          throw new Error("MEMBERSHIP_UNAVAILABLE");
        },
      },
      new TuitionPricingPolicy(),
    );
    await expect(useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    })).rejects.toThrow("MEMBERSHIP_UNAVAILABLE");
  });
});
~~~

The example runs with `npx vitest run` in a project with Vitest and TypeScript configured. Fakes test only use case orchestration. Dedicated **adapter contract tests** and **integration tests** are needed to verify that Catalog/Membership APIs return expected fields, versions, benefits, and handle timeouts as agreed.

### 8.2. Essential Contract Tests

| Contract to test | Normal cases | Error/boundary cases |
| --- | --- | --- |
| Catalog → Pricing | `fee_vnd` parses accurately; matching `course_id` | Invalid money strings, missing discount flag, course not found |
| Membership → Pricing | `tuition_discount_bps` matches semantics, explicit active flag | Negative bps or >100%, auth errors, timeouts, unverifiable entitlement |
| Pricing → HTTP | `payableVnd` serializes accurately | JSON cannot take `bigint` directly; avoid casting to `number` and losing precision |
| Module → module | Matching version and field interpretation | Renamed fields, unit changes, status changes, skewed version rollouts |

## 9. Avoiding Circular Dependencies Between Business Modules

A system might end up with this diagram:

~~~text
Catalog  ──imports──> Membership
Membership ──imports──> Pricing
Pricing ──imports──> Catalog

Result: module-level circular dependency.
~~~

When modules directly import each other's domain classes bidirectionally, a change in one module ripples around the entire cycle. Testing and ownership boundaries also become muddy.

A cleaner organization for this example:

~~~text
Pricing domain
    └── owns TuitionPricingPolicy and facts needed to compute price

Pricing application
    ├── defines CourseFeeReader
    └── defines MemberBenefitReader

Catalog adapter ───implements───> CourseFeeReader
Membership adapter ─implements──> MemberBenefitReader

Composition root ──> creates adapters and injects them into the use case
~~~

Two coordination options when contracts span bounded contexts:

1. **Consumer-owned port + adapter:** Pricing defines the facts it needs; adapters consume Catalog/Membership APIs and translate. This keeps the Pricing domain independent in source code.
2. **Intentional published language / shared contract:** modules agree on a shared, versioned schema with clear ownership. Useful when many consumers need one stable integration language; avoid turning a shared kernel into an “everything shared” package pulling uncontrolled dependencies.

Not every cross-module dependency is bad. A one-way dependency toward a **stable contract** or a small, deliberate shared kernel can be acceptable. The goal is preventing **core policies from being dictated by details of less stable modules**, preventing cycles, and retaining adapter replaceability.

### 9.1. Rule Ownership Map

Whenever a requirement to “combine data from A and B” appears, write down:

| Question | Sample answer |
| --- | --- |
| Who decides base price? | Catalog |
| Who decides what benefits a member has? | Membership |
| Who decides how they combine to calculate tuition? | Pricing |
| Who defines input/output for the quoting operation? | Pricing application / use case |
| Who turns Membership payloads into Pricing facts? | MembershipBenefitAdapter / ACL |
| Who wires the objects together? | Composition root |
| Who decides whether the result can immediately collect payment? | Transaction-committing use case and corresponding consistency policy |

The last item is critical: **a formula-accurate quote is not automatically a guaranteed transaction**.

## 10. Time, Version, and Consistency Boundary Dependencies

When Catalog and Membership reside in two modules with independent data stores, a Domain Service may receive two snapshots taken at slightly different times:

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant U as QuoteTuitionUseCase
    participant C as Catalog port
    participant M as Membership port
    participant P as TuitionPricingPolicy
    Client->>U: Request quote
    U->>C: Read course fee
    C-->>U: 500,000 VND, discountable
    Note over C,M: Catalog or Membership may change<br/>between the two reads
    U->>M: Read tuition benefit
    M-->>U: 10%, active
    U->>P: quote(courseFacts, benefitFacts)
    P-->>U: 450,000 VND
    U-->>Client: Quote 450,000 VND
~~~

If the product only needs an **indicative quote** for display, slight staleness may be acceptable under clear conventions. If it is the **final amount to charge**, specify:

- At **what point in time** are prices and benefits effective? Is there a price-lock duration?
- If the benefit expires after reading facts but before collecting payment, what must the policy do?
- Must the finalized quote store **pricing policy version**, course price version, benefit version, or timestamps?
- Does the payment flow use a **time-limited frozen quote** or recalculate before commit?
- If data lives in two separate databases, what consistency level is acceptable? Is there a confirmation workflow or reservation?

For example, the Application Service result can include `quotedAt`, `validUntil`, and source versions; yet do not assume adding timestamps alone guarantees data stays frozen. Honoring a quoted price requires data sources and payment workflows to uphold the contract together.

### 10.1. Do Not Abuse Events to Replace Every Query

Some modules sync data via **domain events/integration events** to avoid synchronous calls. That reduces runtime coupling, yet Pricing's replica can lag (**staleness**). If finalized tuition rules demand the freshest benefit status, an asynchronous read model cannot casually replace the authoritative source.

Conversely, if the business specifies applying benefits per a snapshot at order-placement time, using events and storing snapshots can be wiser than remote synchronous calls. The choice depends on consistency needs, latency, and error handling—not architectural preference alone.

### 10.2. Domain Services Do Not Open Distributed Transactions

A Domain Service takes facts and decides; an Application Service selects ordering, transaction boundaries, and ports. If the business must update seats, tuition, and payment state across services, that may require **local transactions, outbox, sagas, idempotency, or compensation**. Never solve it by stuffing HTTP calls and SQL transaction managers inside `quote()`.

## 11. Signs That Domain Boundaries Are Eroding

| Code symptom | Why it is dangerous | How to improve |
| --- | --- | --- |
| Domain Service imports another module's repository/SDK | Core suffers infrastructure changes and risks cycles | Application reads facts via ports; adapters convert representations |
| Pricing looks up member tiers and computes all benefits itself | Duplicates policy owned by Membership | Membership publishes contracted benefits; Pricing applies its own rules |
| Catalog must import the entire Pricing engine to return a base fee | Authoritative data owner becomes coupled to consumer | Catalog exposes stable base fees; Pricing computes quotes |
| Core DTOs hold `AxiosResponse`, ORM entities, or GraphQL results | Technology-specific types leak into policies | ACL translates to neutral facts |
| A giant `BusinessService` calls every module | Blurred ownership boundaries; hard to test and change | Split by domain decisions and focused use cases |
| Membership timeout defaults to 0% discount | Can misprice and hide outages | Distinguish “no benefit” from “unable to verify” |
| Two modules hardcode the same discount cap | Policy changes drift out of sync | Designate the cap owner and contract version |
| Domain Service tests must boot a database or HTTP server | Policies entangled with infrastructure orchestration | Separate domain decisions from adapters/I/O |
| Two modules cannot build or deploy separately due to circular imports | Tight coupling and unprotected boundaries | Establish dependency direction and contract ownership |

### Should Domain Services Live in a “Shared” Module?

Share only when a rule is truly a **shared concept with clear ownership and scope**. A `shared/domain-services` package holding pricing, membership, course, payment, and notifications quickly becomes a central dependency magnet: every module imports it and changes ripple everywhere.

Usually `TuitionPricingPolicy` belongs in **Pricing domain**. If multiple product types use a specific monetary calculation rule, analyze whether they belong to **one genuinely shared bounded context** or merely share similar formulas today. A few duplicated lines of code are not automatically proof that a shared abstraction is needed.

## 12. Process for Refactoring a Service Coupled to Multiple Modules

1. **List the business decisions** in the current service: base prices, benefits, applicability conditions, caps, rounding.
2. **Assign each decision to an owner:** Catalog, Membership, Pricing, or Application flow. Confirm with business stakeholders if ownership is disputed.
3. **Extract domain decisions into methods with explicit inputs:** prefer immutable domain facts free of HTTP/ORM.
4. **Declare ports on the side needing facts:** describe results, missing-data handling, and errors; do not copy implementation APIs verbatim.
5. **Write adapters/ACL:** translate types, map field names, validate schemas, handle unit differences, technical errors, and versions.
6. **Wire at the composition root:** only infrastructure constructs clients, repositories, and port implementations.
7. **Test along boundaries:** domain unit tests, application fake-port tests, adapter contract tests, integration tests, and concurrency tests when consistency is promised.
8. **Enforce static dependency rules in CI:** Pricing domain must not import Catalog/Membership infrastructure, HTTP frameworks, or database SDKs; forbid package/module cycles.
9. **Monitor and manage contract changes:** versions, approved fallbacks, timeouts, stale data, and differences between quote and commit.

### Self-Check Questions

1. If Membership renames tier labels while still outputting the same tuition benefit, which component **should not need changes**?
2. If the discount cap drops from 15% to 12%, which module owns the change? Why isn't the Catalog repository modified?
3. Why doesn't an interface returning `PrismaPromise<Course>` protect the Pricing domain?
4. If two snapshots are each valid yet read a few seconds apart, why isn't a formula-accurate quote sufficient to finalize payment?
5. If the Membership API times out, should we always return `tuitionDiscountBps = 0`?
6. When should a rule live inside an entity rather than a domain service?

**Hints:** (1) `TuitionPricingPolicy`, since Pricing facts did not change; (2) Pricing domain owns the cap; (3) SDK types still leak across the boundary; (4) formula correctness differs from data guarantees at commit; (5) only if there is an explicit fallback contract, never by default; (6) when the entity owns all relevant facts and invariants itself.

## 13. Conclusion

**Controlling dependencies between domain rules and related business modules** begins by identifying **who owns each decision**, not by multiplying interfaces. Domain Services should express inner policies; Application Services orchestrate fetching facts and executing use cases; adapters translate contracts from Catalog, Membership, or other systems into the language Pricing requires.

When dependency direction follows the **Dependency Rule** and cross-module contracts remain clear, frameworks, databases, communication protocols, or implementations can change without dragging those details into tuition rules. At the same time, test contracts and consider data freshness, consistency rules, and communication failures: **source code independence does not automatically guarantee semantic independence or transactional safety**. That is the foundation for building systems with entities, use cases, boundaries, adapters, and composition roots that are easy to test, refactor, and evolve safely.
