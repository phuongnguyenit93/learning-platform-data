# Designing Ports Around the Consumer's Business Needs

In Clean Architecture, a **port** is a contract describing a capability a component needs from the outside, or how a component allows the outside to ask it to perform work. A good port is designed in the **goals and language of the contract's consumer**. It expresses what the consumer needs to accomplish, without copying the API, data structures, or organization of the technology that will provide that capability.

This lesson belongs to the **Architectural Boundaries** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module aims to separate business policies from UI, databases, and frameworks under the **Dependency Rule**, while designing Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests so the system stays easy to change.

**Core principle:** the side needing a capability should own the contract describing its needs; the side providing the capability writes an adapter to fulfill that contract. As a result, inner policies control the language of the boundary, while outer technologies can change behind the adapter.

## 1. A Port Is a Contract at the Boundary

A port is not merely an interface with several methods. It defines **what is requested, what data is meaningful, what outcomes can occur, and which responsibilities belong to each side**.

Clean Architecture typically distinguishes two directions of communication:

- **Input port (primary port):** the contract an application exposes so an external actor can request fulfilling a goal. Examples: `RequestRefund.execute(command)` or `RegisterLearner.execute(command)`. Controllers, CLI handlers, or message consumers are adapters that call input ports.
- **Output port (secondary port):** the contract an application requires for an external capability. Examples: reading a payment, requesting a refund, getting current time, or sending notifications. Persistence adapters or API adapters implement output ports.

~~~mermaid
flowchart LR
    ACTOR["HTTP / CLI / Message"] --> IN["Input port<br/>RequestRefund"]
    IN --> UC["Application Use Case"]
    UC --> OUT["Output port<br/>RefundProcessor"]
    ADAPTER["Payment provider adapter"] --> OUT
    ADAPTER --> PROVIDER["Payment SDK / API"]
~~~

The diagram illustrates both types of boundaries. The input adapter calls into the application through the input port; the application calls outward through the output port. The outer adapter depends on the contract owned by the application, adhering to the **Dependency Rule**.

A port can be an interface, abstract class, function type, or message contract depending on the language. Syntax and naming matter less than three things:

1. The contract accurately reflects the consumer's needs.
2. The contract does not leak details belonging only to the provider.
3. Both sides share the same semantics regarding outcomes, errors, consistency, and operation lifecycle.

## 2. Who Is the "Consumer" and Why Should They Own the Port?

When designing an output port, the **consumer** is usually a Use Case or inner policy requiring a service. The provider is a database, payment service, file system, message broker, or external API capable of fulfilling that request.

For example, a refund Use Case needs to request a refund. The current provider is Stripe. If the interface is modeled after Stripe's API, the application must understand concepts such as `PaymentIntent`, `RefundCreateParams`, or SDK exceptions. When swapping providers, policy code can be affected.

When the application owns the port, it expresses the task's need:

~~~typescript
// application/ports/RefundProcessor.ts
export type RefundRequest = {
  paymentId: string;
  amountMinor: number;
  currency: string;
  reason: "DUPLICATE" | "CUSTOMER_REQUEST" | "OTHER";
  idempotencyKey: string;
};

export type RefundDecision =
  | { kind: "ACCEPTED"; processorReference: string }
  | { kind: "PENDING"; processorReference: string }
  | { kind: "REJECTED"; reason: "NOT_REFUNDABLE" | "DECLINED" };

export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}
~~~

The port uses the language of the refund workflow: `paymentId`, amount, reason, and an idempotency key. It does not require the Use Case to know endpoints, SDK names, or provider object types.

### Owning a Contract Does Not Mean Unilateral Changes

The consumer defines the contract based on its responsibilities. When the consumer's needs change, the port may change; adapters and implementations must then be updated to keep satisfying the contract. This is an intentional change at the boundary.

If the provider releases a new API while business needs stay unchanged, the adapter absorbs that change and keeps the port intact. This is a key benefit of consumer-owned contracts.

## 3. Start from Needs, Not from Technology

Before writing an interface, describe the task in business language:

> "The refund Use Case needs to submit a refund request for a payment, know whether the request is accepted, pending, or rejected, and be able to retry safely on timeout."

From this statement, we can derive the port's requirements:

- Accept an **internal payment ID**, without forcing the Use Case to know provider-specific IDs.
- Accept an amount and currency in the application/domain model.
- Accept a refund reason expressed in business language.
- Include an idempotency key so retries do not create duplicate refunds.
- Return stable statuses that the Use Case can handle.
- Avoid leaking exceptions, responses, or SDK objects.

A practical design process:

1. Identify the **consumer**: which Use Case, domain service, or adapter needs the capability?
2. Write down the clear **goal** the consumer needs to accomplish.
3. List the **minimum input data** and the outcomes the consumer must distinguish.
4. Choose method names in **business language**.
5. Specify contract guarantees: atomicity, idempotency, timeouts, retries, ordering, and consistency.
6. Check whether signatures leak provider types or errors.
7. Write a fake implementation to verify the Use Case can be tested independently.
8. Only at the end write the adapter mapping the contract to concrete technology.

Do not design a port by opening SDK docs first and copying signatures verbatim into the application. Define the need first, then see how a provider can satisfy it.

## 4. Ports Should Speak Business Language Rather Than Generic CRUD

A port designed around needs typically has operations with Use Case-specific meaning.

| Consumer-oriented design | Mechanism/provider-oriented design |
| --- | --- |
| `requestRefund(paymentId, amount, reason)` | `post("/v1/refunds", payload)` |
| `reserveSeatForEnrollment(courseId, learnerId)` | `updateCourseRow(id, fields)` |
| `findEligibleCoursesForLearner(learnerId)` | `select(table, where, joins)` |
| `sendEnrollmentConfirmation(learner, course)` | `send(templateId, variables, providerOptions)` |
| `recordSuccessfulPayment(orderId, receipt)` | `insert("payments", row)` |

CRUD operations are not wrong in every situation. They fit when the consumer genuinely needs a generic storage abstraction and CRUD semantics suffice. However, if a Use Case must chain several generic commands to express one business goal, the port may be at the wrong abstraction level.

For example, `PaymentRepository.updateStatus("REFUNDED")` only alters one field; it does not clarify whether the provider accepted the refund, whether the operation is idempotent, or which refund is being processed. A `requestRefund(...)` port expresses the goal and contract much more clearly.

### Avoid Turning a Port into a Mirror of an External API

~~~typescript
// Avoid: application is forced to know the provider's API
export interface StripeRefundClient {
  refunds: {
    create(
      params: Stripe.RefundCreateParams,
      options?: Stripe.RequestOptions
    ): Promise<Stripe.Response<Stripe.Refund>>;
  };
}
~~~

The Use Case now has to know Stripe SDK types and Stripe's request/response structures. Changing providers or SDK versions can ripple into the application.

Designing the port around needs:

~~~typescript
// Prefer: contract owned by the application
export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}
~~~

The adapter translates this request to the concrete SDK. The provider can change endpoints or response payloads without the Use Case needing to know.

## 5. Walkthrough Example: Refund Request Use Case

Suppose the learning platform needs to support refunding course enrollment fees. The `RequestRefund` Use Case must:

1. Receive a refund request from authorized staff or an authorized process.
2. Locate the payment and verify its refundable status.
3. Confirm the requested amount does not exceed the remaining refundable balance.
4. Submit the request to the payment system.
5. Record the refund result.
6. Return the outcome to the presenting adapter.

The example demonstrates how **the Use Case defines the ports it needs**, while adapters handle communication with storage and the payment provider.

### 5.1. Domain Holds Refund Rules

~~~typescript
// domain/Payment.ts
export type Money = {
  minorUnits: number;
  currency: string;
};

export class RefundNotAllowed extends Error {
  constructor(readonly code: "PAYMENT_NOT_CAPTURED" | "INVALID_AMOUNT" | "CURRENCY_MISMATCH" | "EXCEEDS_REMAINING") {
    super(code);
  }
}

export class Payment {
  constructor(
    readonly id: string,
    readonly amount: Money,
    readonly refundedMinorUnits: number,
    readonly captured: boolean
  ) {}

  assertCanRefund(request: Money): void {
    if (!this.captured) {
      throw new RefundNotAllowed("PAYMENT_NOT_CAPTURED");
    }
    if (request.currency !== this.amount.currency) {
      throw new RefundNotAllowed("CURRENCY_MISMATCH");
    }
    if (!Number.isInteger(request.minorUnits) || request.minorUnits <= 0) {
      throw new RefundNotAllowed("INVALID_AMOUNT");
    }

    const remaining = this.amount.minorUnits - this.refundedMinorUnits;
    if (request.minorUnits > remaining) {
      throw new RefundNotAllowed("EXCEEDS_REMAINING");
    }
  }
}
~~~

The Entity knows whether the payment has been captured, the total amount, and the refunded amount. It does not know whether the provider is Stripe, Adyen, or an internal system. Rules such as positive amounts, matching currencies, and not exceeding the remaining balance belong to domain policy.

### 5.2. Application Defines Ports Around Use Case Goals

~~~typescript
// application/RequestRefund.ts
import { Money, Payment } from "../domain/Payment";

export type RefundReason =
  | "DUPLICATE"
  | "CUSTOMER_REQUEST"
  | "OTHER";

export type RefundRequest = {
  paymentId: string;
  amount: Money;
  reason: RefundReason;
  idempotencyKey: string;
};

export type RefundDecision =
  | { kind: "ACCEPTED"; processorReference: string }
  | { kind: "PENDING"; processorReference: string }
  | { kind: "REJECTED"; reason: "NOT_REFUNDABLE" | "DECLINED" };

export interface RefundablePaymentReader {
  findById(paymentId: string): Promise<Payment | null>;
}

export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}

export type RefundRecord = {
  id: string;
  paymentId: string;
  amount: Money;
  reason: RefundReason;
  status: "ACCEPTED" | "PENDING";
  processorReference: string;
};

export interface RefundRecordWriter {
  record(refund: RefundRecord): Promise<void>;
}

export type RequestRefundInput = {
  // Keep the same requestId when retrying the same refund operation.
  requestId: string;
  paymentId: string;
  amount: Money;
  reason: RefundReason;
};

export type RequestRefundOutput = {
  refundId: string;
  status: "ACCEPTED" | "PENDING";
};

export class RequestRefund {
  constructor(
    private readonly payments: RefundablePaymentReader,
    private readonly processor: RefundProcessor,
    private readonly refunds: RefundRecordWriter
  ) {}

  async execute(input: RequestRefundInput): Promise<RequestRefundOutput> {
    if (!input.requestId.trim()) {
      throw new Error("INVALID_REQUEST_ID");
    }

    const payment = await this.payments.findById(input.paymentId);
    if (!payment) {
      throw new Error("PAYMENT_NOT_FOUND");
    }

    payment.assertCanRefund(input.amount);

    const refundId = input.requestId;
    const decision = await this.processor.requestRefund({
      paymentId: payment.id,
      amount: input.amount,
      reason: input.reason,
      idempotencyKey: refundId
    });

    if (decision.kind === "REJECTED") {
      throw new Error(decision.reason);
    }

    await this.refunds.record({
      id: refundId,
      paymentId: payment.id,
      amount: input.amount,
      reason: input.reason,
      status: decision.kind,
      processorReference: decision.processorReference
    });

    return { refundId, status: decision.kind };
  }
}
~~~

Looking at the interfaces, each port expresses a distinct need:

- `RefundablePaymentReader`: the Use Case needs to know whether the payment exists and its domain state.
- `RefundProcessor`: the Use Case needs to request a refund and distinguish accepted, pending, or rejected outcomes.
- `RefundRecordWriter`: the Use Case needs to save the business outcome of the request.
- `requestId`: the input boundary provides a stable identifier for the same operation; the consumer must preserve this value across retries.

None of the ports require the application to know SQL, HTTP, payment SDKs, or table schemas. DTOs and result types are defined in application semantics.

**Limitations of the example:** calling a provider and then writing a refund record is a workflow susceptible to partial failure. In a real system, durable idempotency, request state tracking, reconciliation, and recovery mechanisms are needed if the provider accepts the refund but local persistence fails. This snippet focuses on port design; it is not a complete financial workflow.

## 6. Adapters Translate Between Ports and Technology

An adapter knows both the inner contract and the provider's API. It translates data, invokes concrete technology, and maps results back to types the application understands.

~~~mermaid
flowchart TB
    U["RequestRefund<br/>Use Case"]
    P["RefundProcessor<br/>Application-owned port"]
    A["StripeRefundAdapter<br/>Adapter"]
    SDK["Stripe SDK / API"]
    U -->|"calls via port"| P
    A -->|"implements"| P
    A --> SDK
~~~

Abbreviated adapter example:

~~~typescript
// adapters/payment/StripeRefundAdapter.ts
import {
  RefundProcessor,
  RefundRequest,
  RefundDecision
} from "../../application/RequestRefund";

type StripeRefund = {
  id: string;
  status: "succeeded" | "pending" | "failed";
};

interface StripeClient {
  refunds: {
    create(
      input: {
        payment_intent: string;
        amount: number;
        reason?: "duplicate" | "requested_by_customer";
      },
      options: { idempotencyKey: string }
    ): Promise<StripeRefund>;
  };
}

interface ProviderPaymentReferenceLookup {
  findReference(paymentId: string): Promise<string>;
}

export class StripeRefundAdapter implements RefundProcessor {
  constructor(
    private readonly stripe: StripeClient,
    private readonly references: ProviderPaymentReferenceLookup
  ) {}

  async requestRefund(request: RefundRequest): Promise<RefundDecision> {
    const paymentReference = await this.references.findReference(request.paymentId);
    const providerReason =
      request.reason === "DUPLICATE" ? "duplicate" :
      request.reason === "CUSTOMER_REQUEST" ? "requested_by_customer" :
      undefined;

    const result = await this.stripe.refunds.create(
      {
        payment_intent: paymentReference,
        amount: request.amount.minorUnits,
        reason: providerReason
      },
      { idempotencyKey: request.idempotencyKey }
    );

    if (result.status === "succeeded") {
      return { kind: "ACCEPTED", processorReference: result.id };
    }

    if (result.status === "pending") {
      return { kind: "PENDING", processorReference: result.id };
    }

    return { kind: "REJECTED", reason: "DECLINED" };
  }
}
~~~

`StripeClient` here is a simplified type for illustration, not the official SDK definition. A real adapter might also map currencies, reasons, network errors, timeouts, unknown statuses, and actual error codes. `ProviderPaymentReferenceLookup` is an internal adapter dependency for finding the provider reference; the Use Case does not need to know it exists.

If switching to another provider, we write a new adapter implementing the same `RefundProcessor`. The application stays unchanged if the refund semantics it needs remain the same.

### An Adapter Can Combine Multiple APIs to Satisfy One Port

A port can be implemented with one call, multiple calls, or multiple coordinated systems. Conversely, a single adapter can implement multiple ports. Boundaries are designed around consumer needs, not around the provider's endpoint count.

For example, one payment adapter can implement two ports:

~~~typescript
export interface PaymentAuthorizer {
  authorize(input: AuthorizePaymentInput): Promise<AuthorizationResult>;
}

export interface RefundProcessor {
  requestRefund(input: RefundRequest): Promise<RefundDecision>;
}

export class PaymentProviderAdapter
  implements PaymentAuthorizer, RefundProcessor {
  // Two groups of methods map to the same SDK,
  // while each port preserves its consumer's own contract.
}
~~~

This is an abbreviated structural example. Do not merge two ports into one large interface simply because they share an SDK.

## 7. Designing Narrow Ports via the Interface Segregation Principle

The **Interface Segregation Principle (ISP)** advises that clients should not be forced to depend on methods they do not use. In port design, this means each consumer should receive only the capabilities needed for its role.

An overly broad repository:

~~~typescript
// Interface too broad for multiple use cases
export interface PaymentRepository {
  findById(id: string): Promise<Payment | null>;
  save(payment: Payment): Promise<void>;
  delete(id: string): Promise<void>;
  listAll(): Promise<Payment[]>;
  exportCsv(): Promise<string>;
  requestRefund(id: string, amount: number): Promise<void>;
  reconcile(): Promise<void>;
}
~~~

The refund Use Case only needs to read a payment; it does not need deletion, CSV export, full listing, or reconciliation. A large interface forces consumers to depend on unrelated capabilities and makes fake test implementations implement redundant methods.

It can be split by need:

~~~typescript
export interface RefundablePaymentReader {
  findById(id: string): Promise<Payment | null>;
}

export interface RefundRecordWriter {
  record(refund: RefundRecord): Promise<void>;
}

export interface PaymentReportReader {
  listForReport(range: DateRange): Promise<PaymentReportRow[]>;
}
~~~

One database adapter can implement all three interfaces if that is a clean way to organize it. What matters is that **each consumer depends on its own small port**, rather than one composite contract just because the operations touch the same table.

### Do Not Create an Interface for Every Single Method Unnecessarily

Splitting ports excessively also carries costs: more files, more abstractions, and unnecessary translations. A port may contain several operations if they serve the same goal and share the same reason to change.

Useful criteria:

- Do the methods share the same consumer and purpose?
- Could one consumer need one method without needing the other?
- Do the methods share the same semantics regarding authorization, lifecycle, transactions, and errors?
- When changing one method, which consumers are forced to change?
- Does a fake implementation stay simple and focused on the behavior under test?

If two groups of operations serve two distinct Use Cases and change independently, splitting ports generally makes boundaries clearer.

## 8. One Provider, Many Consumers: Do Not Force Everyone onto One Port

Suppose the same payment system is used by two Use Cases:

- `CheckoutOrder` needs to **authorize a payment** and know whether it was approved or declined.
- `RequestRefund` needs to **request a refund** and know whether it was accepted, pending, or rejected.

The two consumers have different needs. Do not create one interface mirroring the provider's entire API and force both to depend on it.

~~~mermaid
flowchart TB
    C["CheckoutOrder Use Case"] --> PA["PaymentAuthorizer port"]
    R["RequestRefund Use Case"] --> PR["RefundProcessor port"]
    AD["PaymentProviderAdapter"] --> PA
    AD --> PR
    AD --> SDK["Payment SDK"]
~~~

The adapter can implement both `PaymentAuthorizer` and `RefundProcessor`. Each port remains tailored to its consumer's goal. If the refund Use Case later switches to a different service, only the adapter wired to that port needs to change.

### When Multiple Consumers Appear to Need the Same Interface

Verify that they genuinely share the same semantics. Two Use Cases both calling `findById` does not automatically mean they need a shared interface:

- One Use Case needs a **refundable payment**, which may require specialized data or state.
- One Use Case needs **reporting data**, which may require a lightweight projection and different query scope.
- One Use Case needs **transaction verification**, which may require results from multiple sources.

If sharing a port causes a consumer to receive extra data or methods it does not need, split ports by role. If the needs, semantics, and reasons to change are genuinely identical, sharing an abstraction is reasonable.

## 9. Clearly Define Data, Outcomes, and Errors of a Port

A good port goes beyond method names. The contract should answer these questions:

| Component | Question to answer | Example |
| --- | --- | --- |
| **Input** | What data does the consumer provide, and in what language? | `paymentId`, amount, currency, reason |
| **Output** | Which outcomes must the consumer distinguish? | `ACCEPTED`, `PENDING`, `REJECTED` |
| **Errors** | Which errors are business outcomes and which are technical failures? | `NOT_REFUNDABLE` vs. timeout |
| **Idempotency** | Does repeating the same request cause duplicate side effects? | Use a stable key for the same refund |
| **Consistency** | At what point is the outcome durably recorded? | Provider accepted does not mean the local record is saved |
| **Concurrency** | How are two concurrent requests handled? | Prevent refunding beyond remaining balance |
| **Time/Retry** | Who is responsible for timeouts and retries? | Adapter manages timeouts; Use Case coordinates bounded retries |

### Use Meaningful Outcomes Instead of Ambiguous Booleans

A port like `refund(...): Promise<boolean>` rarely carries enough information. `false` could mean declined, processing, timed out, or transaction not found. The consumer does not know what outcome to return or whether to retry.

A union type expresses outcomes more clearly:

~~~typescript
type RefundDecision =
  | { kind: "ACCEPTED"; processorReference: string }
  | { kind: "PENDING"; processorReference: string }
  | { kind: "REJECTED"; reason: "NOT_REFUNDABLE" | "DECLINED" };
~~~

Not every technical failure needs to become a branch in the result type. Timeouts or connection failures can be represented via exceptions/typed errors at the application boundary, provided the contract clearly defines how the consumer handles them and the adapter does not leak SDK-specific exceptions.

### Do Not Put Provider Transaction Objects into Ports

A coupling-prone design:

~~~typescript
// Avoid
export interface RefundRecordWriter {
  record(refund: RefundRecord, tx: Prisma.TransactionClient): Promise<void>;
}
~~~

Application now knows about Prisma. If a Use Case requires an atomic operation, define the semantics on the inside—such as `recordRefundAndUpdatePayment(...)` or an application-owned Unit of Work abstraction. The adapter is responsible for implementing the transaction using the specific ORM/database.

## 10. Ports for Queries vs. Ports for State Changes

Not all ports must have the same shape. They can be distinguished by need:

- **Query port:** returns information for decision-making or presentation without causing business state changes.
- **Command port:** requests an action or a state change with business significance.

Example:

~~~typescript
export interface RefundablePaymentReader {
  findById(paymentId: string): Promise<Payment | null>;
}

export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}

export interface RefundRecordWriter {
  record(refund: RefundRecord): Promise<void>;
}
~~~

Separating queries and commands clarifies testing, access permissions, and transactions. However, this is a design choice, not a mandatory rule to create three interfaces for every Use Case. If a small contract shares the same consumer and semantics, grouping them is fine.

### CQRS Is Related but Not Synonymous with Ports

**Command Query Responsibility Segregation (CQRS)** separates read models from state-changing models. Designing query ports and command ports can support CQRS, yet you do not need full CQRS to follow the Dependency Rule. Use the level of separation suited to your system's needs and complexity.

## 11. Testing Ports and Adapters

Since a port is a contract, both sides should be verified:

1. **Use Case tests with fake ports:** confirm the consumer calls the right operations, passes the right data, and handles defined outcomes.
2. **Adapter tests:** confirm the adapter converts inputs/outputs properly and maps provider errors to port outcomes.
3. **Contract tests:** run the same behavioral suite across different implementations to confirm they uphold contract semantics.
4. **Integration tests:** verify guarantees that depend on real systems, such as transactions, idempotency, timeouts, or unique constraints.

Example fake for the refund port:

~~~typescript
class FakeRefundProcessor implements RefundProcessor {
  readonly requests: RefundRequest[] = [];

  constructor(private readonly decision: RefundDecision) {}

  async requestRefund(request: RefundRequest): Promise<RefundDecision> {
    this.requests.push(request);
    return this.decision;
  }
}
~~~

A Use Case test can verify:

~~~typescript
import test from "node:test";
import assert from "node:assert/strict";

test("Use Case sends refund request with exact amount and idempotency key", async () => {
  const processor = new FakeRefundProcessor({
    kind: "ACCEPTED",
    processorReference: "processor-ref-1"
  });

  // payments, refunds, and keys are fakes matching their respective ports.
  const useCase = new RequestRefund(
    fakeRefundablePaymentReader,
    processor,
    fakeRefundRecordWriter
  );

  const output = await useCase.execute({
    requestId: "refund-key-1",
    paymentId: "payment-1",
    amount: { minorUnits: 2500, currency: "VND" },
    reason: "CUSTOMER_REQUEST"
  });

  assert.equal(output.status, "ACCEPTED");
  assert.equal(processor.requests.length, 1);
  assert.equal(processor.requests[0].paymentId, "payment-1");
  assert.equal(processor.requests[0].idempotencyKey, "refund-key-1");
});
~~~

The fake variables in the example represent fixtures that must be declared in real tests; the snippet illustrates how to observe the contract used by the consumer.

### Contract Tests Protect Meaning, Not Just Signatures

Two classes may both `implements RefundProcessor` in TypeScript yet behave differently. One implementation might create two refunds on retry; another might turn `PENDING` into `REJECTED`. Therefore, contract tests must verify semantics:

- Repeating the same idempotency key does not produce multiple side effects.
- Amounts and currencies are preserved when passing through the adapter.
- Provider pending maps to `PENDING`.
- Provider rejection maps to `REJECTED` with the agreed reason.
- Connection/timeout errors are not disguised as success.

Contract tests can run against a fake provider or the vendor's sandbox depending on the guarantee being verified.

## 12. Signs of a Poorly Designed Port

| Sign | Problem | Adjustment |
| --- | --- | --- |
| Interface name has a technology prefix like `StripeRefundClient` in application | Application knows the provider | Rename around the need, e.g., `RefundProcessor` |
| Port accepts `Request`, `Response`, or ORM models | Framework/persistence leakage | Use DTOs and domain/application types |
| One interface has dozens of methods across many Use Cases | Consumers take on unnecessary dependencies | Split ports by role and goal |
| Methods are only `get/save/delete` while the Use Case pieces together multiple steps for business intent | Mechanism-level abstraction | Name after business actions and outcomes |
| Result is just a boolean despite multiple states | Consumer cannot decide accurately | Use a meaningful result type |
| Port requires passing an SDK transaction/session | External detail leaks inward | Define neutral transaction semantics |
| An adapter must return dummy data for unused methods | Interface is too wide | Split into smaller contracts |
| Every single operation gets its own interface with no boundary to protect | Over-abstraction | Group methods sharing a consumer and reason to change |

### Beware of "Premature Generalization" in Ports

Avoid creating an `IRepository<T>` with all CRUD operations simply because several modules persist data. Different entities have different lifecycle rules, permissions, and consistency requirements. A generic repository can obscure those differences and force Use Cases to depend on abstractions that fail to express intent.

On the other hand, a general-purpose interface can still make sense if consumers genuinely need the same stable contract—such as an abstraction that reads a file by path and returns bytes. Base the decision on **semantics and real needs**, not on generics looking cleaner.

## 13. The Composition Root Connects Ports to Adapters

The application defines ports, yet does not choose implementations itself. The outer **Composition root** instantiates adapters and injects them into Use Cases.

~~~typescript
// main/bootstrap.ts — wiring pseudocode
const paymentProvider = createStripeClient(configuration.payment);
const paymentReferences = new SqlPaymentReferenceLookup(database);

const refundProcessor = new StripeRefundAdapter(
  paymentProvider,
  paymentReferences
);

const paymentReader = new SqlRefundablePaymentReader(database);
const refundWriter = new SqlRefundRecordWriter(database);

const requestRefund = new RequestRefund(
  paymentReader,
  refundProcessor,
  refundWriter
);

registerRefundRoute(new RefundController(requestRefund));
~~~

Undefined functions and classes in the snippet above are illustrative placeholders. The composition root is allowed to know providers, databases, adapters, and Use Cases because wiring is its responsibility. The Use Case only receives the ports it requires.

When replacing Stripe with another provider:

1. Write a new adapter implementing `RefundProcessor`.
2. Update the composition root to inject the new adapter.
3. Re-run contract/integration tests to verify refund semantics.
4. Keep the Use Case unchanged if the contract and business requirements did not change.

If the new provider lacks an important guarantee of the port, such as idempotency or pending status, the difference must be resolved in the adapter/workflow or the business requirements must be revisited. Do not pretend two providers are equivalent merely because their method names match.

## 14. Process for Designing Ports in a Project

When adding an integration or refactoring an existing dependency, apply this checklist:

- [ ] Identify the specific consumer and the goal it is carrying out.
- [ ] State the need in business language without endpoint or SDK names.
- [ ] Include only the input data the consumer genuinely needs.
- [ ] Define meaningful success, pending, rejection, and error outcomes.
- [ ] Specify idempotency, transactions, timeouts, retries, and concurrency where relevant.
- [ ] Place the port on the side owning the need—typically application for Use Case output ports.
- [ ] Segregate interfaces by consumer role; do not force consumers to depend on unused methods.
- [ ] Write a fake to test the Use Case without a real provider.
- [ ] Write an adapter mapping to the concrete API/database.
- [ ] Verify imports to ensure application has no reverse dependency on adapters/providers.
- [ ] Add contract/integration tests for guarantees that fakes cannot verify.

### Quick Port Evaluation Example

Suppose we have this interface:

~~~typescript
export interface PaymentGateway {
  createPaymentIntent(input: Stripe.PaymentIntentCreateParams):
    Promise<Stripe.PaymentIntent>;
}
~~~

Evaluation:

- Which Use Case is the consumer? If it is Checkout, the contract should express the need to **authorize or initiate payment for an order**.
- Why do Stripe types appear in application? That signals provider leakage.
- What outcomes are actually needed? Likely `AUTHORIZED`, `REQUIRES_ACTION`, or `DECLINED` along with a stable reference.
- How are the idempotency key and amount/currency specified?
- Which adapter converts the application contract into a `PaymentIntent` and maps results back?

A consumer-oriented contract could be:

~~~typescript
export type AuthorizePaymentInput = {
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
};

export type AuthorizationResult =
  | { kind: "AUTHORIZED"; authorizationId: string }
  | { kind: "REQUIRES_ACTION"; actionToken: string }
  | { kind: "DECLINED"; reason: "INSUFFICIENT_FUNDS" | "NOT_ALLOWED" };

export interface PaymentAuthorizer {
  authorize(input: AuthorizePaymentInput): Promise<AuthorizationResult>;
}
~~~

Here `actionToken` is a stable value the application must pass to the next verification step; if the token carries an SDK-specific structure, the adapter should translate it into a boundary-appropriate type/value and protect sensitive information.

## 15. Application Questions

**Scenario A.** A reporting Use Case needs a list of transactions within a time range; a refund Use Case only needs one transaction by ID. Should both share a `PaymentRepository` port containing `findById`, `listByRange`, `delete`, and `save`?

**Hint:** Identify each consumer's needs. A report-reading port and a refundable-payment-reading port may have different projections, permissions, and reasons to change. Do not put `delete` in the refund contract if the consumer does not need it.

**Scenario B.** The provider renames a field from `payment_intent` to `payment_reference`, while the Use Case still needs to request refunds as before. Where does the change occur?

**Answer:** The adapter translates requests to the new API. The port and Use Case stay unchanged if semantics do not change.

**Scenario C.** A refund port returns `false` when the provider times out. What should the Use Case do?

**Answer:** The contract is not clear enough. A timeout does not mean declined; the provider may have received the request while the response was lost. An unknown/pending state must be represented, using idempotency or status lookup to determine the outcome before retrying.

**Scenario D.** Two Use Cases—checkout and refund—share one SDK. Should a single interface with every SDK method be created?

**Answer:** There is no reason to do so. Each Use Case defines ports around its needs; one adapter can implement multiple ports.

**Scenario E.** If an interface has exactly one method, is it guaranteed to be a good port?

**Answer:** Not necessarily. A single method can still accept SDK types, mirror an endpoint name, or throw provider exceptions. Being small does not replace proper semantics.

## 16. Key Takeaways

- **A port is a contract at the boundary**, designed in the consumer's goals and language.
- **The consumer owns the needed contract**; adapters/providers depend on that contract to implement it.
- **Input ports** allow external actors to invoke Use Cases; **output ports** describe capabilities Use Cases need from outside.
- Method names, DTOs, outcomes, and errors should express **business meaning**, not copy CRUD or provider APIs.
- **Interface Segregation Principle** ensures each consumer depends only on the capabilities it uses.
- Adapters translate between ports and technology; the composition root wires implementations.
- Fake-port tests verify consumer behavior; contract/integration tests verify that adapters preserve semantics, idempotency, and consistency.

When designing a port, ask: **"What does the consumer want to accomplish, what outcomes must it distinguish, and will this contract remain valid if the provider or framework changes?"**
