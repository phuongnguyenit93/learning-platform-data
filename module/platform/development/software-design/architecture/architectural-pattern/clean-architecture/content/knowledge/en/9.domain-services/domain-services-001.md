# Recognizing Business Rules That Do Not Naturally Belong to an Entity

## 1. When Is a Domain Service Needed?

A learning platform offers a refund policy: learners can request a refund of **80% of the actual amount paid** when the enrollment is still active, the request is submitted within **7 days of purchase**, and the learner has completed **less than 20%** of the course content. If any of the three conditions is violated, the request is rejected.

This decision needs to combine three groups of information:

1. **Enrollment:** status, the start date from which the policy is calculated, and learning progress.
2. **Captured Payment:** the actual amount paid; this data has its own lifecycle, ownership, and invariants.
3. **Refund Terms:** time limit, progress threshold, and refund rate.

Placing the refund calculation in `Enrollment` would put that entity at risk of knowing too much about payment money. Placing it in `Payment` would force payment to understand learning progress. Placing it in an HTTP controller or SQL repository would mix the policy with protocol and storage mechanisms.

Such a case is a **candidate for a domain service**: a behavior or rule with clear business meaning that must coordinate domain concepts, yet **no single entity or value object is the natural owner** of the entire rule.

In Clean Architecture, a domain service sits on the **business policy** side. It must be protected from direct dependencies on UI, databases, and frameworks according to the **Dependency Rule**. The application use case is responsible for fetching data, calling the domain service, and coordinating side effects; adapters implement interactions with SQL, SDKs, APIs, or message brokers.

> **Goal:** Identify precisely where a domain service should be used, while avoiding two extremes: stuffing every policy into an unsuitable entity or creating a `DomainService` for every function just to increase class count.

## 2. Responsibilities of Entity, Value Object, Domain Service, and Application Service

All of the following components can participate in the same use case, yet they do not carry the same responsibility.

| Component | Question it answers | Example in the learning system |
| --- | --- | --- |
| **Entity / aggregate root** | How are the state and invariants **of this object** protected? | `Enrollment.cancel()` disallows cancelling a completed enrollment; `Payment.markCaptured()` protects payment status |
| **Value object** | How is a valid value represented and calculated? | `Money`, `RefundRate`, `EnrollmentPeriod` |
| **Domain service** | How is a business rule **combining multiple concepts** evaluated when there is no single natural owner? | `RefundEligibilityPolicy.assess(...)` computes eligibility and refund amount |
| **Application service / use case** | Which components need to be called, and in what order, to fulfill the user's goal? | `RequestCourseRefund` reads data, invokes the policy, records the refund request |
| **Infrastructure service / adapter** | How does the system interact with a specific technology? | Adapters that query SQL, call the payment gateway, write to outbox |

**Note:** The word “service” alone does not determine which layer a class belongs to. A class named `RefundService` that both holds the refund policy and calls the database and payment SDK is mixing multiple reasons to change; renaming it to `DomainRefundService` does not make it a proper domain service.

### 2.1. The Natural Ownership Test

Ask: **“If the rule changes, which entity is responsible for enforcing that rule across all operations?”**

If the rule is *“a cancelled enrollment cannot record additional completed lessons”*, `Enrollment` has sufficient data and authority to enforce this invariant. That is natural entity behavior.

If the rule is *“the refund is calculated from the captured amount, enrollment status, learning progress, and refund terms”*, no single entity owns all of that data. A domain service is a reasonable candidate.

If the operation merely *“reads two data sources, calls the payment gateway, and saves the result”* without containing its own business decision, that is **use case orchestration**, not a reason to create a domain service.

### 2.2. A Domain Service Is Not Synonymous with All Cross-Entity Logic

A use case may gather information from multiple aggregates to serve **a decision owned by a single aggregate**. In that case, the application layer can supply the required facts or values to the aggregate's behavior, rather than turning every decision into a domain service.

For example, the `CourseSessionCapacity` entity already owns the invariant of not exceeding seat capacity. Even though the application has to read the learner, access permissions, and schedule, the seat reservation command should still be enforced at the root that owns capacity and at the commit point.

**The deciding criterion is the natural home of the invariant**, not that whenever two objects appear in a function signature there must be a domain service.

## 3. Signs That Help Identify a Domain Service

### 3.1. There Is a Rule Statement in Business Language

A good domain service can usually be expressed as a technology-independent sentence:

- “Assess eligibility and refund amount from enrollment, payment, and terms.”
- “Allocate a shared promotion across order line items and campaign limits.”
- “Verify credit transfer eligibility between academic records and program regulations.”

If the name is merely `DataManager`, `HelperService`, or `ProcessUtils`, reconsider: is it truly a policy in the domain language, or just a dumping ground for functions whose home wasn't clear?

### 3.2. The Rule Spans Multiple Objects Without Putting Them in the Same Aggregate

Enrollment and captured payment may be maintained by two different modules or two different aggregates. The existence of the refund rule **does not mean** the entire payment must be merged into the `Enrollment` aggregate. They still have separate lifecycles and invariants.

A domain service can evaluate a decision based on **facts supplied** from both, while the use case is responsible for collecting those facts and handling persistence/dispatching the request to external systems.

### 3.3. A Named Policy Needs to Be Modeled

When an organization has a term such as *refund policy*, *credit transfer policy*, or *discount allocation*, giving it a dedicated name helps readers locate the rule and converse with domain experts. A domain service is especially useful when there are multiple conditions, formulas, and edge cases that need independent testing.

However, a small calculation can be expressed as a **pure function** in the domain. There is no need to create an interface, dependency injection, or a class just to perform addition or check `quantity > 0`.

### 3.4. The Result Has Business Meaning, Not a Technical Response

A contract returning `ELIGIBLE`/`INELIGIBLE` and a refund amount is far more meaningful than `Promise<HttpResponse>` or `PrismaRefundRecord`. That indicates the policy is defined independently of adapters.

## 4. Responsibility Boundary Diagram in Clean Architecture

```mermaid
flowchart LR
    IN["HTTP / Event adapter"] --> APP["Application<br/>RequestCourseRefund"]
    EN["Enrollment reader adapter"] --> APP
    PAY["Payment reader adapter"] --> APP
    SAVE["Refund request / Outbox adapter"] --> APP
    APP --> POL["Domain service<br/>RefundEligibilityPolicy"]
    POL --> VALUE["Domain types<br/>Enrollment facts, Paid amount, Terms"]
    ROOT["Composition root"] --> IN
    ROOT --> EN
    ROOT --> PAY
    ROOT --> SAVE
    ROOT --> APP
```

The arrows show **source code dependencies**. Outbound adapters depend on ports defined by application; application depends on domain types and domain services. A runtime call from a use case to a SQL adapter through a port does not create a source code dependency from application to SQL.

In this example, the domain service **does not read the database, call the system clock, or issue a refund command itself**. It receives normalized facts and returns a decision. This design is convenient for isolated testing and preserves the Dependency Rule.

Domain-Driven Design does not strictly forbid a domain service from using a domain-meaningful repository contract. However, if a domain service starts knowing about transactions, ORMs, network retries, HTTP, or SDKs, that is a sign that application/infrastructure responsibilities are leaking into the domain. Prefer supplying the required facts from the use case when appropriate.

## 5. Business Analysis: Course Refund Policy

To keep the example consistent, we **assume** the following requirements have been confirmed:

1. Refund requests are only considered for an **ACTIVE** enrollment.
2. The eligibility window is **7 × 24 hours** from the moment the enrollment has a captured payment, rather than calendar-day counting.
3. Completion progress must be **strictly less than 20%**; exactly 20% is not eligible.
4. The refund amount equals **80% of the successfully captured VND amount**, rounded down to whole VND.
5. When eligible, the use case only **records a refund request for processing**; money is not refunded immediately at evaluation time.
6. Retries with the same request ID must be handled under a clear idempotency policy.

This is an illustrative policy, not a universal e-commerce rule or refund law. A real system must clarify multiple payments, vouchers, taxes, multiple currencies, partial refunds, payment disputes, and contractual refund terms.

### 5.1. Facts Needed for the Decision

| Fact | Domain meaning | Information source, not fetched directly by the domain service |
| --- | --- | --- |
| `enrollment.status` | Whether enrollment is active, completed, or cancelled | Enrollment aggregate or read port |
| `enrollment.purchasedAtEpochMs` | Starting timestamp for the eligibility window | Payment/enrollment record chosen by business as source of truth |
| `enrollment.completedPercent` | How much the learner has completed | Domain policy or computed progress result |
| `payment.capturedAmountVnd` | Successfully captured amount in VND | Payment records/adapter |
| `requestedAtEpochMs` | Evaluation timestamp from a trusted time source | Clock port used by application |
| `terms` | Window duration, progress threshold, refund rate | Policy configuration confirmed by business |

In particular, the **evaluation timestamp** should be supplied as a parameter so boundary conditions can be tested. If the domain service calls `Date.now()` directly, results depend on execution time and unit tests easily become flaky.

### 5.2. Decision Table

| Status | Time since purchase | Progress | Decision |
| --- | --- | --- | --- |
| ACTIVE | 3 days | 10% | Eligible; refund 80% of captured amount |
| ACTIVE | Exactly 7 × 24 hours | 19% | Eligible; window boundary is **inclusive** |
| ACTIVE | Over 7 × 24 hours | 10% | Rejected: window expired |
| ACTIVE | 2 days | Exactly 20% | Rejected: progress reached threshold |
| COMPLETED | 1 day | 100% | Rejected: disallowed status |
| CANCELLED | 1 day | 0% | Rejected under current policy |

This table must be confirmed with the business owner: **comparison operators** `<=`/`<`, the exact meaning of purchase time, and rounding rules can affect real money paid out. Do not let a SQL adapter or controller guess edge cases on its own.

## 6. Implementing the Domain Service in TypeScript

### 6.1. Pure Domain Data Types

We only pass facts needed for the decision into the service. These types are **not** ORM entities or SDK responses.

```ts
// refund/domain/refund-policy.ts
export type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

export type EnrollmentRefundFacts = Readonly<{
  enrollmentId: string;
  status: EnrollmentStatus;
  purchasedAtEpochMs: number;
  completedPercent: number;
}>;

export type CapturedPaymentFacts = Readonly<{
  enrollmentId: string;
  capturedAmountVnd: number;
}>;

export type RefundTerms = Readonly<{
  eligibilityWindowMs: number;
  progressLimitExclusivePercent: number;
  refundPercent: number;
}>;

export type RefundDecision =
  | Readonly<{ kind: "ELIGIBLE"; refundAmountVnd: number }>
  | Readonly<{
      kind: "INELIGIBLE";
      reason: "NOT_ACTIVE" | "WINDOW_EXPIRED" | "PROGRESS_LIMIT";
    }>;
```

Every name expresses business semantics: status, captured amount, terms, and decision. There are no concepts such as `PaymentSdkResponse`, `SqlRow`, or `HttpStatus`.

### 6.2. The Domain Service Makes Decisions Without Side Effects

```ts
// refund/domain/refund-policy.ts (continued)
export class RefundEligibilityPolicy {
  constructor(private readonly terms: RefundTerms) {
    if (
      !Number.isSafeInteger(terms.eligibilityWindowMs) ||
      terms.eligibilityWindowMs < 0 ||
      !Number.isSafeInteger(terms.progressLimitExclusivePercent) ||
      terms.progressLimitExclusivePercent < 0 ||
      terms.progressLimitExclusivePercent > 100 ||
      !Number.isSafeInteger(terms.refundPercent) ||
      terms.refundPercent < 0 ||
      terms.refundPercent > 100
    ) {
      throw new Error("Invalid refund terms");
    }
  }

  assess(input: Readonly<{
    enrollment: EnrollmentRefundFacts;
    payment: CapturedPaymentFacts;
    requestedAtEpochMs: number;
  }>): RefundDecision {
    const { enrollment, payment, requestedAtEpochMs } = input;

    if (payment.enrollmentId !== enrollment.enrollmentId) {
      throw new Error("Payment and enrollment do not match");
    }
    if (
      !Number.isSafeInteger(enrollment.purchasedAtEpochMs) ||
      !Number.isSafeInteger(requestedAtEpochMs) ||
      requestedAtEpochMs < enrollment.purchasedAtEpochMs ||
      !Number.isSafeInteger(enrollment.completedPercent) ||
      enrollment.completedPercent < 0 ||
      enrollment.completedPercent > 100 ||
      !Number.isSafeInteger(payment.capturedAmountVnd) ||
      payment.capturedAmountVnd <= 0
    ) {
      throw new Error("Invalid refund assessment facts");
    }

    if (enrollment.status !== "ACTIVE") {
      return { kind: "INELIGIBLE", reason: "NOT_ACTIVE" };
    }

    const elapsedMs =
      requestedAtEpochMs - enrollment.purchasedAtEpochMs;
    if (elapsedMs > this.terms.eligibilityWindowMs) {
      return { kind: "INELIGIBLE", reason: "WINDOW_EXPIRED" };
    }

    if (
      enrollment.completedPercent >=
      this.terms.progressLimitExclusivePercent
    ) {
      return { kind: "INELIGIBLE", reason: "PROGRESS_LIMIT" };
    }

    // Use BigInt integers when multiplying by the rate to avoid precision loss.
    const refundAsBigInt =
      BigInt(payment.capturedAmountVnd) *
      BigInt(this.terms.refundPercent) / 100n;
    const refundAmountVnd = Number(refundAsBigInt);
    if (!Number.isSafeInteger(refundAmountVnd)) {
      throw new Error("Refund amount is out of range");
    }

    return { kind: "ELIGIBLE", refundAmountVnd };
  }
}

// A policy confirmed by this product version:
export const STANDARD_REFUND_TERMS: RefundTerms = {
  eligibilityWindowMs: 7 * 24 * 60 * 60 * 1000,
  progressLimitExclusivePercent: 20,
  refundPercent: 80
};
```

**Why is this a domain service?** The `RefundEligibilityPolicy` class models a named refund rule in the business domain; it combines information from `Enrollment`, `Payment`, and refund terms; no single entity naturally owns all of the data. The `assess` method performs no I/O, persists no data, creates no transactions, and calls no payment gateway. Given the same facts, the result never changes.

**Why isn't it called an application service?** It does not orchestrate loading Enrollment, payment, or saving the refund request. It only makes the decision: *is it eligible and how much is the refund?*

**Why isn't an `IRefundPolicy` interface mandatory?** Here there is only one confirmed policy. The use case can call the domain class directly; creating an interface for a pure calculation does not by itself improve the Dependency Rule. When genuinely distinct policies emerge, a strategy or layering based on capability and change lifecycle can be considered.

The example uses JavaScript/TypeScript `BigInt` syntax, so the compilation target must support ES2020 or newer. In a production product, there should be a consistent `Money` model covering currency, units, and rounding rules instead of passing arbitrary numbers for amounts.

### 6.3. Data Error Cases Differ from Business Rejections

`NOT_ACTIVE` or `WINDOW_EXPIRED` is a **business outcome** for valid data. By contrast, a payment belonging to another enrollment, reversed timestamps, or an invalid amount is a **precondition violation or anomalous data**. Returning “ineligible” for corrupted data hides bugs that may need investigation.

In practice, the layer responsible for mapping data from SQL/APIs must validate basic integrity; the domain can still guard the method's preconditions. Domain exceptions should be translated into appropriate errors by application/adapters without exposing stack traces to users.

## 7. Application Use Case Is Responsible for Fetching Data and Recording Requests

We need to distinguish two moments:

1. **Eligibility assessment:** the domain service only computes over facts.
2. **Refund request:** the use case loads data, uses the domain service, persists the refund request with its processing trace, and triggers an external workflow after commit.

To prevent application from importing a SQL SDK or payment gateway directly, it defines **minimal ports**.

### 7.1. Outbound Ports Tailored to Use Case Needs

```ts
// refund/application/request-course-refund.ts
import {
  RefundEligibilityPolicy,
  type EnrollmentRefundFacts,
  type CapturedPaymentFacts,
  type RefundDecision
} from "../domain/refund-policy";

export type VersionedEnrollmentFacts = Readonly<{
  facts: EnrollmentRefundFacts;
  version: number;
}>;

export interface EnrollmentRefundReader {
  findForRefund(enrollmentId: string):
    Promise<VersionedEnrollmentFacts | null>;
}

export interface CapturedPaymentReader {
  findCapturedForEnrollment(enrollmentId: string):
    Promise<CapturedPaymentFacts | null>;
}

export interface TrustedClock {
  nowEpochMs(): number;
}

export type StoredRefundRequest = Readonly<{
  requestId: string;
  enrollmentId: string;
  refundAmountVnd: number;
}>;

export interface RefundRequestStore {
  findByRequestId(requestId: string):
    Promise<StoredRefundRequest | null>;

  // Re-check version and requestId uniqueness at commit time.
  // If RECORDED, save request + outbox event in the same transaction.
  // If ALREADY_RECORDED, return the exact stored amount for requestId
  // and accept only when enrollmentId matches the existing record.
  submitOnce(input: Readonly<{
    requestId: string;
    enrollmentId: string;
    expectedEnrollmentVersion: number;
    refundAmountVnd: number;
  }>): Promise<
    | Readonly<{ kind: "RECORDED"; refundAmountVnd: number }>
    | Readonly<{ kind: "ALREADY_RECORDED"; refundAmountVnd: number }>
    | Readonly<{ kind: "STALE_ENROLLMENT" }>
  >;
}

export type RefundRequestResult =
  | Readonly<{ kind: "NOT_FOUND" | "PAYMENT_NOT_FOUND" }>
  | Readonly<{ kind: "REJECTED"; reason:
      Extract<RefundDecision, { kind: "INELIGIBLE" }>["reason"] }>
  | Readonly<{ kind: "REQUESTED" | "ALREADY_REQUESTED";
      refundAmountVnd: number }>
  | Readonly<{ kind: "RETRY_REQUIRED" }>;
```

Readers return only the facts needed for the policy to decide; the use case knows nothing about table names or HTTP response shapes. `TrustedClock` makes time testable and avoids taking arbitrary timestamps from clients. `RefundRequestStore` defines the exact commitments of the write point, including version, idempotency, and outbox.

**Illustration limitation:** This assumes `EnrollmentRefundReader` and `RefundRequestStore` share a mechanism to verify the same enrollment version at commit time. If data resides in multiple independent stores, cross-store consistency verification must be designed separately; it cannot be guaranteed merely by passing a version number in the contract.

### 7.2. Use Case Code Does Not Repeat the Refund Formula

```ts
// refund/application/request-course-refund.ts (continued)
export class RequestCourseRefund {
  constructor(
    private readonly enrollments: EnrollmentRefundReader,
    private readonly payments: CapturedPaymentReader,
    private readonly requests: RefundRequestStore,
    private readonly clock: TrustedClock,
    private readonly policy: RefundEligibilityPolicy
  ) {}

  async execute(input: Readonly<{
    requestId: string;
    enrollmentId: string;
  }>): Promise<RefundRequestResult> {
    // Look up first so retries with the same requestId return the stored result.
    const previous = await this.requests.findByRequestId(input.requestId);
    if (previous !== null) {
      if (previous.enrollmentId !== input.enrollmentId) {
        throw new Error("Request ID reused for a different enrollment");
      }
      return {
        kind: "ALREADY_REQUESTED",
        refundAmountVnd: previous.refundAmountVnd
      };
    }

    const loaded = await this.enrollments.findForRefund(input.enrollmentId);
    if (loaded === null) return { kind: "NOT_FOUND" };

    const payment = await this.payments.findCapturedForEnrollment(
      input.enrollmentId
    );
    if (payment === null) return { kind: "PAYMENT_NOT_FOUND" };

    const decision = this.policy.assess({
      enrollment: loaded.facts,
      payment,
      requestedAtEpochMs: this.clock.nowEpochMs()
    });
    if (decision.kind === "INELIGIBLE") {
      return { kind: "REJECTED", reason: decision.reason };
    }

    const saved = await this.requests.submitOnce({
      requestId: input.requestId,
      enrollmentId: input.enrollmentId,
      expectedEnrollmentVersion: loaded.version,
      refundAmountVnd: decision.refundAmountVnd
    });

    if (saved.kind === "STALE_ENROLLMENT") {
      return { kind: "RETRY_REQUIRED" };
    }
    return {
      kind: saved.kind === "RECORDED" ? "REQUESTED" : "ALREADY_REQUESTED",
      refundAmountVnd: saved.refundAmountVnd
    };
  }
}
```

The use case decides the **execution sequence** and request lifecycle state. The domain service decides **eligibility and refund amount**. Adapters are responsible for using real transactional mechanisms and recording events so a worker can process the refund.

In a real financial system, when `ALREADY_RECORDED` occurs due to a concurrent request, the adapter must ensure the stored data matches the request ID and enrollment, and return the **recorded amount**, rather than taking a newly computed amount based on a potentially stale snapshot. Therefore, the `submitOnce` contract returns a receipt containing the stored refund amount for both `RECORDED` and `ALREADY_RECORDED`. Reusing a request ID for a different enrollment is a conflict error and must not silently return the old request's result.

**Important:** the refund-requested event does not mean money has reached the user's account. A post-commit payment worker calls the payment gateway, records succeeded/pending/failed outcomes, and reconciles timeouts under its own policy. Never let the domain service call a payment SDK.

### 7.3. Adapters and Composition Root

```ts
// refund/bootstrap/main.ts — illustrative wiring snippet
const policy = new RefundEligibilityPolicy(STANDARD_REFUND_TERMS);
const useCase = new RequestCourseRefund(
  new SqlEnrollmentRefundReader(enrollmentDb),
  new SqlCapturedPaymentReader(paymentDb),
  new SqlRefundRequestStore(refundDb),
  new SystemClock(),
  policy
);
const controller = new RefundHttpController(useCase);
```

Classes `Sql...`, `SystemClock`, `RefundHttpController`, and DB connection variables are defined in the adapter/bootstrap area of a real system, not in the domain. The `new` statements illustrate where dependencies are wired; this is not a complete runnable program without the implementations.

An outbound adapter can extract information from multiple tables while returning `EnrollmentRefundFacts` or `CapturedPaymentFacts` per the inner contract. When replacing storage technology, the domain service and refund formula do not have to change just because the SQL driver changed.

## 8. Transactions, Concurrency, and Aggregate Boundaries

A domain service operates on provided facts. Those facts may be **stale** by the time the use case is ready to write.

For example: at T1, learning progress is 19%, so the policy returns `ELIGIBLE`. At T2, another request records another completed lesson, raising progress to 25%. At T3, the refund use case acts on the snapshot from T1. If the business requires evaluating against the state **at commit time**, failing to re-check can violate the policy.

```mermaid
sequenceDiagram
    participant U as RequestCourseRefund
    participant R as Enrollment Reader
    participant P as RefundEligibilityPolicy
    participant S as RefundRequestStore
    participant L as Progress Update Request
    U->>R: findForRefund(E1)
    R-->>U: 19%, version 5
    U->>P: assess(facts)
    P-->>U: ELIGIBLE
    L->>R: update E1 progress to 25%, version 6
    U->>S: submitOnce(expectedVersion=5)
    S-->>U: STALE_ENROLLMENT
    Note over U,S: Reload and re-evaluate if retry is permitted
```

**Lesson:** A domain service cannot replace aggregate and persistence consistency mechanisms. You must combine:

- **Domain rules:** evaluate over valid, meaningful facts.
- **Data ownership:** enrollment owns its progress and version.
- **Write point:** version checks or appropriate locking, idempotency constraints, and transactions.
- **External workflow:** use an outbox or mechanism that guarantees publishing the refund request after commit, without assuming a SQL transaction spans the payment gateway.

If business policy permits evaluating at the **time the user submitted the request** rather than at commit time, snapshot selection, timestamping, and late-arriving data handling will differ. That is a decision to clarify before implementation; there is no one-size-fits-all lock/version solution for every kind of rule.

### 8.1. A Domain Service Is Not an Aggregate Root

A domain service does not own the long-lived state of enrollment or payment; it does not permit bypassing the invariant-protecting methods of each aggregate. If a command needs to update the state of `Enrollment`, use valid methods on that root and persist via repository. If a `RefundRequest` needs to be issued with its own lifecycle, the refund request object can be its own aggregate.

Combining multiple pieces of data in a domain service **does not require** merging them into a single aggregate. Aggregate boundaries are determined by **invariants that must remain consistent within a single unit of update**, not by the signature of a calculation.

## 9. Testing a Domain Service Isolated from I/O

A clear advantage of a pure domain service is that testing business conditions requires no ORM, HTTP server, payment gateway, or fake network.

### 9.1. Unit Testing Decision Paths and Boundary Conditions

```ts
// refund/domain/refund-policy.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  RefundEligibilityPolicy,
  STANDARD_REFUND_TERMS,
  type EnrollmentRefundFacts,
  type CapturedPaymentFacts
} from "./refund-policy";

const policy = new RefundEligibilityPolicy(STANDARD_REFUND_TERMS);
const dayMs = 24 * 60 * 60 * 1000;

const enrollment: EnrollmentRefundFacts = {
  enrollmentId: "enr-1",
  status: "ACTIVE",
  purchasedAtEpochMs: 0,
  completedPercent: 19
};
const payment: CapturedPaymentFacts = {
  enrollmentId: "enr-1",
  capturedAmountVnd: 250_001
};

test("exactly on day 7 with 19% progress still refunds 80%", () => {
  const decision = policy.assess({
    enrollment,
    payment,
    requestedAtEpochMs: 7 * dayMs
  });
  assert.deepEqual(decision, {
    kind: "ELIGIBLE",
    refundAmountVnd: 200_000
  });
});

test("exceeding the window by 1 millisecond is rejected", () => {
  assert.deepEqual(policy.assess({
    enrollment,
    payment,
    requestedAtEpochMs: 7 * dayMs + 1
  }), { kind: "INELIGIBLE", reason: "WINDOW_EXPIRED" });
});

test("exactly 20% progress is not eligible", () => {
  assert.deepEqual(policy.assess({
    enrollment: { ...enrollment, completedPercent: 20 },
    payment,
    requestedAtEpochMs: 2 * dayMs
  }), { kind: "INELIGIBLE", reason: "PROGRESS_LIMIT" });
});

test("completed enrollment is not eligible", () => {
  assert.deepEqual(policy.assess({
    enrollment: { ...enrollment, status: "COMPLETED" },
    payment,
    requestedAtEpochMs: dayMs
  }), { kind: "INELIGIBLE", reason: "NOT_ACTIVE" });
});

test("does not use amount from another enrollment", () => {
  assert.throws(() => policy.assess({
    enrollment,
    payment: { ...payment, enrollmentId: "enr-other" },
    requestedAtEpochMs: dayMs
  }), /do not match/);
});
```

These tests verify both boundary conditions and data consistency preconditions. For example `250_001 × 80% = 200_000.8` VND, rounded down to 200,000 VND. No SQL or SDK is initialized.

### 9.2. Unit Testing the Use Case with Fake Ports

```ts
// refund/application/request-course-refund.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  RefundEligibilityPolicy,
  STANDARD_REFUND_TERMS
} from "../domain/refund-policy";
import {
  RequestCourseRefund,
  type EnrollmentRefundReader,
  type CapturedPaymentReader,
  type RefundRequestStore,
  type TrustedClock
} from "./request-course-refund";

test("when eligible, only records the refund request", async () => {
  const enrollments: EnrollmentRefundReader = {
    findForRefund: async (enrollmentId) => ({
      facts: {
        enrollmentId,
        status: "ACTIVE",
        purchasedAtEpochMs: 0,
        completedPercent: 10
      },
      version: 4
    })
  };
  const payments: CapturedPaymentReader = {
    findCapturedForEnrollment: async (enrollmentId) => ({
      enrollmentId,
      capturedAmountVnd: 100_000
    })
  };
  const clock: TrustedClock = {
    nowEpochMs: () => 2 * 24 * 60 * 60 * 1000
  };
  let stored = 0;
  const requests: RefundRequestStore = {
    findByRequestId: async () => null,
    submitOnce: async (input) => {
      stored++;
      assert.equal(input.expectedEnrollmentVersion, 4);
      assert.equal(input.refundAmountVnd, 80_000);
      return { kind: "RECORDED", refundAmountVnd: input.refundAmountVnd };
    }
  };

  const useCase = new RequestCourseRefund(
    enrollments,
    payments,
    requests,
    clock,
    new RefundEligibilityPolicy(STANDARD_REFUND_TERMS)
  );
  const result = await useCase.execute({
    requestId: "refund-1",
    enrollmentId: "enr-1"
  });

  assert.deepEqual(result, {
    kind: "REQUESTED",
    refundAmountVnd: 80_000
  });
  assert.equal(stored, 1);
});
```

This test verifies how the use case **uses** the policy and ports. It does not prove that `SqlRefundRequestStore` runs proper transactions, checks versions accurately, or writes outbox events atomically. Those guarantees require integration tests with the persistence adapter.

### 9.3. Important Integration Tests

- Two refund requests with the same `requestId` arrive concurrently: only one request is recorded, without creating two refund commands.
- Enrollment version changes between read and commit: the adapter rejects the stale snapshot according to the chosen contract.
- The outbox event and refund request record are persisted in the same transaction; when the transaction rolls back, no phantom event exists.
- When the payment gateway times out after receiving a command, the worker uses an idempotency key/reconciliation instead of blindly issuing a second command.
- The payment adapter returns the exact **captured** amount and currency unit; it does not confuse list price, loyalty points, or pending payment states.

These checks belong at the technology boundary. They complement domain unit tests; neither replaces the other.

## 10. Other Examples of Rules That May Belong in a Domain Service

Domain services are not limited to monetary calculations. The identification criterion remains **a rule with business meaning + no single natural owning entity + separable from external mechanisms**.

| Scenario | Candidate domain service | Why not place it on a single entity by default? |
| --- | --- | --- |
| Assessing credit equivalence when switching programs | `CreditTransferPolicy` | Needs to compare academic transcripts, learning outcomes, and program rules |
| Allocating a shared promotion across multiple order items | `PromotionAllocationPolicy` | Rule combines promotion amount, line items, and campaign limits |
| Determining booking cancellation fee across multiple terms | `CancellationFeePolicy` | Depends on appointment schedule, contract, cancellation time, and policy |
| Assessing membership tier upgrade eligibility | `MembershipQualificationPolicy` | May require accumulated data from multiple sources with independent lifecycles |
| Contract-based and customer-segment pricing | `ContractPricingPolicy` | Combines quotes, contract terms, and customer classification |

This list is only suggestive. If in a specific system `Order` already owns the entire promotion allocation rule and all required values, placing that method on `Order` may be better than creating a separate `PromotionAllocationPolicy`. Place logic on its **natural owner**, rather than mechanically copying example names.

### 10.1. Credit Transfer Rule

Suppose we need to check whether a completed course is equivalent to a mandatory course in a new program. The data includes verified academic results, course competency standards, and an equivalence table approved by the academic board.

If determining equivalence is an **independent academic rule**, a `CreditTransferPolicy` domain service can accept the corresponding value objects and return a result such as `ACCEPTED`, `NEEDS_REVIEW`, or `REJECTED`. Application fetches the transcript, loads the equivalence table, calls the policy, and persists the decision; adapters interact with the learning management system.

Conversely, calling an external academic affairs API to retrieve a decision already approved by that other system is simply **interacting through a port**. That adapter should not be called a domain service merely because the API's result relates to the business.

## 11. When **Not** to Create a Domain Service

### 11.1. The Rule Depends Only on the State of One Entity

If `Enrollment` knows its current status and `cancel()` must reject when already completed, a method on the entity is the natural home:

```ts
// enrollment/domain/enrollment.ts
export class Enrollment {
  constructor(
    readonly id: string,
    private status: "ACTIVE" | "COMPLETED" | "CANCELLED"
  ) {}

  cancel(): void {
    if (this.status === "COMPLETED") {
      throw new Error("Completed enrollment cannot be cancelled");
    }
    this.status = "CANCELLED";
  }

  getStatus() {
    return this.status;
  }
}
```

Moving this logic into `EnrollmentDomainService.cancel(enrollment)` while only mutating a status field on the entity can turn the entity into an **anemic model**: data and invariants are separated from their owner. Domain services must not be used to bypass aggregate root encapsulation.

### 11.2. Only CRUD Operations or I/O Orchestration

A class that executes `repository.findById()` followed by `repository.save()` with no business rule of its own is usually an application service or part of a use case. If it merely wraps `PrismaClient`, it is probably an adapter. Placing it inside `domain/` does not change its nature.

### 11.3. A Small, Stateless Calculation Function

A function `isPassingScore(score, threshold)` can live in a value object or a pure domain module. You do not need a service class just to hold a single function without an independent policy. For domain services, a **clearly named pure function** is also a valid representation; there is no rule saying “it must be a class.”

### 11.4. Creating a Service Just Because Multiple Entities Appear in One Use Case

A course registration use case having to read learner, course, and subscription package does not mean it needs a `RegistrationDomainService` doing the entire flow. If the entities protect their own invariants, application can orchestrate the steps, and a domain service is created only for a **specific cross-domain rule** lacking a clear owner.

### 11.5. Putting Every Policy Into a “God Service”

A `BusinessRulesService` containing refunds, discounts, enrollment, authorization, and notifications has low cohesion. Split by **capability and reason to change**, avoiding a catch-all place for hard-to-categorize behaviors. Small contracts and clear business names make code easier to find and test.

## 12. Process for Finding the Right Home for a Rule

### Step 1. Write the Rule as a Testable Statement

For example: “An ACTIVE enrollment requested within 7 days with progress under 20% receives an 80% refund of the captured amount.” Avoid starting from a class name like `RefundManager`. The business statement reveals the required facts, outcomes, and thresholds to test.

### Step 2. List the Participating Entities and Value Objects

Specify who owns the status, who owns the monetary amount, and who issues the terms. Distinguish **data needed for evaluation** from **operations needed to fetch the data**.

### Step 3. Try Placing the Rule on Each Natural Candidate

Ask whether `Enrollment` should understand captured payment amounts, or whether `Payment` should understand course progress. If placing the rule on one candidate forces it to depend on information from multiple independent lifecycles, consider a domain service.

### Step 4. Separate Decisions from Workflows

The refund policy belongs in the domain. Fetching data, checking caller permissions, starting a transaction, saving the request, and publishing to the outbox belong in the use case/adapters according to ownership. Do not mix the two just because both serve a single “Request refund” button.

### Step 5. Define the Domain Contract with Meaningful Types and Outcomes

Favor essential facts and domain types such as `RefundTerms`, `CapturedPaymentFacts`, and `RefundDecision`. Do not pass `HttpRequest`, ORM entities, or provider responses into the domain.

### Step 6. Test Boundary Cases Before Wiring Infrastructure

Specifically test exact and just-past time limits, progress thresholds, money rounding, and contradictory data. When tests need to boot SQL or a network just to verify a refund calculation, the boundary is probably wrong.

### Step 7. Enforce Invariants at the Write Point

When a decision leads to a state change, define transactions, versioning, idempotency, and concurrent request handling. The domain service computes over a snapshot; it does not itself guarantee that the snapshot is still fresh at commit time.

### Step 8. Review the Dependency Rule

Verify that domain does not import application/adapters/SDKs; application calls domain and inner-owned ports; outbound adapters implement ports and map data; and the composition root wires concrete implementations.

## 13. Practice Exercise: Course Credit Transfer Eligibility Policy

A training platform allows learners to **transfer course credits** from program A to program B. Confirmed rules:

- The source course must have a passing result.
- Source credits must be **no fewer than** target credits.
- The learning outcome codes of the two courses must appear in an equivalence list approved by the academic board.
- The result only indicates whether the credit transfer is eligible and the reason; recording the credit happens in a separate step.
- Academic records, course catalog, and the equivalence table have different data owners.

**Tasks:**

1. Identify which entity or value object owns each fact.
2. Is there any single entity that is the natural owner of this entire rule?
3. Propose a domain service name along with its inputs/outputs, without using database types.
4. Distinguish **evaluating eligibility** from **reading data sources and saving the decision**.
5. List at least four unit tests and two integration tests that should be written.

### 13.1. Suggested Solution

We can define `CreditTransferPolicy` accepting:

```ts
type CompletedCourse = Readonly<{
  passed: boolean;
  credits: number;
  outcomeCode: string;
}>;

type TargetCourse = Readonly<{
  requiredCredits: number;
  outcomeCode: string;
}>;

type ApprovedEquivalence = Readonly<{
  sourceOutcomeCode: string;
  targetOutcomeCode: string;
}>;

type TransferDecision =
  | Readonly<{ kind: "ACCEPTED" }>
  | Readonly<{
      kind: "REJECTED";
      reason: "NOT_PASSED" | "NOT_ENOUGH_CREDITS" | "NO_EQUIVALENCE";
    }>;

function assessCreditTransfer(
  completed: CompletedCourse,
  target: TargetCourse,
  equivalences: readonly ApprovedEquivalence[]
): TransferDecision {
  if (!completed.passed) {
    return { kind: "REJECTED", reason: "NOT_PASSED" };
  }
  if (completed.credits < target.requiredCredits) {
    return { kind: "REJECTED", reason: "NOT_ENOUGH_CREDITS" };
  }
  const matched = equivalences.some(
    (item) =>
      item.sourceOutcomeCode === completed.outcomeCode &&
      item.targetOutcomeCode === target.outcomeCode
  );
  return matched
    ? { kind: "ACCEPTED" }
    : { kind: "REJECTED", reason: "NO_EQUIVALENCE" };
}
```

This is a **domain service function**, not an SDK interface. In a real system, inputs must be normalized/validated (positive credit counts, valid outcome codes, equivalence table version). Application reads the transcript, catalog, and equivalence table via reader ports, invokes the function, and saves the decision or credit transfer request via a repository; adapters perform the I/O.

Unit tests should cover: failed course, insufficient credits, sufficient credits without equivalence, exact matching credits with equivalence accepted. Integration tests should verify that the adapter loads the **approved regulation version**, and that saving the decision and handling duplicates follow the chosen contract.

Another condition to clarify is the **effective time** of the equivalence table. If the table changes between lookup and recording, the use case may need to store the policy version used in the decision for auditing. This problem belongs to the consistency/storage boundary and does not alter the pure domain nature of the assessment function.

## 14. Common Mistakes When Implementing a Domain Service

| Mistake | Consequence | How to address |
| --- | --- | --- |
| `RefundDomainService` calls the payment SDK directly | Policy depends on provider, hard to test and swap vendors | Domain service computes; application/adapter executes the refund |
| Moving every entity method into an `EntityService` | Entity loses invariant protection, producing an anemic model | Return single-entity behavior to the entity/aggregate root |
| Domain service imports `HttpRequest` or ORM models | Outward dependencies violate the Dependency Rule | Map facts to domain types at the adapter |
| Domain service queries DB, computes amount, and writes outbox | Multiple reasons to change, transaction boundary obscured | Separate decision and workflow; define I/O ports in application |
| Domain service relies on `Date.now()` or global state | Tests hard to reproduce, results depend on environment | Pass evaluation timestamp and policy config explicitly |
| Returning only `boolean` despite multiple rejection reasons | Application must guess the error; poor UX and auditing | Use a decision type with clear status and reasons |
| Merging multiple aggregates into one giant aggregate | Coupling, lock contention, and higher loading costs | Use necessary facts and coordinate via use case |
| Evaluating once and writing without concurrency control | Decision based on stale snapshot may be invalid at commit | Appropriate versioning/locking/transaction and retry policy |
| Creating `IDomainPolicy` for every pure function | Adds indirection without reducing coupling | Use domain functions/classes directly when clear enough |
| Confusing `APPROVED` with “already refunded” | Reports wrong outcome and misses post-commit failures | Separate decision, refund request, processing, and reconciliation |

## 15. Checklist for Reviewing a Domain Service

1. **Is the rule expressed as a clear business statement?** Can inputs, outputs, and boundary conditions be stated without mentioning ORM, HTTP, or SDK?
2. **Have you tried placing the rule on a natural owning entity/value object?** If it only updates one entity's state, why not use a method on that entity?
3. **Does the domain service make a real decision?** Or does it merely read/write data and forward calls?
4. **Do the facts come from multiple independent subjects?** Is there a clear reason not to merge them into one aggregate?
5. **Is the contract small, semantic, and expressive of error outcomes?** Are too many technical DTOs leaking into the domain?
6. **Can the computation be tested in isolation?** Do tests require a database, network, or real clock?
7. **Is I/O ownership clear?** Use case fetches data and persists results; adapters implement persistence/external APIs; composition root wires them.
8. **Are consistency conditions defined?** Which snapshot is the decision based on, and how is it checked if data changes before commit?
9. **Is speculative abstraction avoided?** Do new classes/strategies/interfaces address a real reason to change?
10. **Is the Dependency Rule upheld?** Domain does not import outer mechanisms; only application and adapters coordinate concrete dependencies.

## 16. Conclusion

A **domain service** is a tool for placing a business rule in the right location when the rule has clear meaning yet **does not naturally belong to a single entity or value object**. It lets policies be expressed and tested independently, avoids forcing entities to know data owned by other aggregates, and keeps business formulas out of controllers, repositories, or SDK adapters.

Put single-entity behavior in **entities**; put cross-concept decisions without a natural owner in **domain services**; put fetching data, invoking policies, and persisting results in **application use cases**; put concrete I/O in **adapters**; and wire everything in the **composition root**. This division preserves the spirit of Clean Architecture: business policies remain independent of UI, databases, and frameworks according to the Dependency Rule.

When in doubt, ask yourself: **“Who truly owns this invariant? If no single entity owns it, is this a business decision that can be evaluated over domain facts, independently of I/O?”**
