# Naming Use Cases by Business Goal and the Outcome the Actor Needs to Achieve

In Clean Architecture, a **use case** expresses an application behavior that serves a **meaningful goal for an actor**: a customer requesting a refund, a staff member approving a record, an accountant closing a reconciliation period, or a system automatically expiring overdue orders. When designing use cases, naming is not just about making code "readable"; a name is a commitment about **business intent, responsibility boundaries, and expected outcomes**.

Compare two names: `UpdateRefundStatus` and `ApproveRefundRequest`. The first only indicates that data is modified, without telling us *who wants to do what, why, when it is allowed, and what success means*. The second expresses the action of approving a refund request; the development team can discuss it with domain experts, write acceptance criteria, and test policies based on that exact phrase.

This lesson in the **Use Cases** chapter walks through going from **actor → goal → observable outcome** to use case names, input/output boundaries, entities, ports, and tests. This is a core part of Clean Architecture: the **Dependency Rule** keeps policies independent of the UI, database, and frameworks, while **naming discipline** makes it clear which policies belong in the core and prevents refactoring that accidentally distorts meaning.

## 1. What Does a Use Case Actually Express?

A use case describes **a behavior the system provides to achieve a specific business goal**, including preconditions, main flow, exceptions, and outcomes. In Clean Architecture codebases, there is typically an **application use-case interactor** that coordinates entities and output ports to carry out that behavior.

| Perspective | Corresponding Question | Example |
| --- | --- | --- |
| **Actor** | Who or what initiates or benefits from the behavior? | Customer |
| **Goal** | What business outcome does the actor want to achieve? | Submit a refund request for an order |
| **Trigger** | What causes the use case to start? | Customer clicks confirm to submit the request |
| **Preconditions** | What must be true for the request to be valid? | Order delivered successfully, within the window, correct owner |
| **Success (postconditions)** | What business state is established? | Refund request is recorded in a pending state |
| **Meaningful failures** | Which outcomes must be distinguished? | Not eligible, duplicate active request |
| **External dependencies** | What capabilities does the system need to execute? | Read order, store request, get current time, and generate ID |

In this example, **"successfully submitting a refund request" is completely different from "money has returned to the customer's account"**. Naming the use case `RefundOrder` when it only accepts a request is misleading because the name implies the money has already been refunded. `RequestRefund` or `SubmitRefundRequest` matches the actual outcome far better.

### Not Every Callable Method Is a Use Case

- `Order.calculateTotal()` may be an **entity behavior**, not an independent use case; it does not yet express a user goal for using the system.
- `SqlOrderRepository.updateStatus()` is a **persistence mechanism**, not a business goal.
- `POST /refund-requests` is an **input adapter endpoint**, not synonymous with the use case definition (the same use case may be invoked from web, CLI, or a message consumer).
- `RefundRequestApproved` is an **event that already occurred**, not an action the user is currently requesting.
- `RequestRefund.execute()` can be the application use case entry point if it coordinates rule checks, entity creation, and persistence through ports.

**A use case name should state the expected business outcome, not the file type, framework, HTTP verb, or SQL statement used.**

## 2. The Actor – Goal – Outcome Formula

An effective way to discover a good name is to write a plain statement without technical jargon:

> "When **[actor]** wants **[goal]**, the system allows **[action]** to achieve **[defined outcome]**, provided that **[conditions]**."

Example:

> "When a **customer** wants to be considered for a refund on a delivered order, the system allows **submitting a refund request** to create a **request pending review**, provided the order belongs to the customer, is within the eligible window, and has no active request."

From that statement, we can derive:

- **Business name:** *Submit a refund request*.
- **Use case name in code:** `RequestRefund` (or `SubmitRefundRequest` if team convention prefers the verb *submit*).
- **Meaningful inputs:** `orderId`, `requestedAmountCents`, `actorCustomerId` from an authenticated context.
- **Success:** `REFUND_REQUEST_ACCEPTED` with `refundRequestId`; it does not claim the funds have been transferred.
- **Rejections:** `ORDER_NOT_ELIGIBLE`, `ACTIVE_REQUEST_EXISTS`, etc., according to the agreed contract.

Domain conversations with stakeholders may happen in a local language while code names are in English. You must standardize **each pair of domain terms and outcomes** rather than translating ad hoc differently in every place.

### 2.1. Who Is the Actor?

The **primary actor** is the party whose goal the system fulfills; it is not necessarily a person opening a browser. For example:

| Actor | Goal | Suggested Use Case Name |
| --- | --- | --- |
| Customer | Submit a refund request | `RequestRefund` |
| Support agent | Review and approve a valid refund request | `ApproveRefundRequest` |
| Warehouse manager | Confirm returned goods have been received | `ConfirmReturnedItemReceipt` |
| Accountant | Lock a completed reconciliation period | `CloseReconciliationPeriod` |
| Scheduled system job | Close requests that have passed their deadline | `ExpirePendingRefundRequests` |
| External payment system | Deliver the processing result of a refund request | `RecordRefundSettlement` (via input adapter) |

An actor does not automatically have to be a class or a mandatory parameter named `actor`. For instance, a recurring schedule is a **trigger**; the goal "mark overdue requests as expired" belongs to policy, while the cron scheduler is merely the mechanism. A payment gateway may be a **secondary actor** supplying data that the use case needs to process, without having authority to redefine refund policy.

### 2.2. The Outcome Must Be Verifiable

A good name should let you answer: "After this use case succeeds, what is different in the system?"

| Proposed Name | Verifiable Business Outcome |
| --- | --- |
| `RequestRefund` | A valid refund request is accepted in a pending state |
| `ApproveRefundRequest` | The request has been approved according to rules and authority |
| `RejectRefundRequest` | The request is rejected with a reason from the allowed set |
| `InitiateRefundPayout` | A payout instruction has been initiated/sent per contract; **not necessarily completed** |
| `RecordRefundSettlement` | The provider's return result is recorded, reconciled, and reflected accurately in state |
| `GetRefundRequestStatus` | The user receives the current status; no policy state is changed |

Do not use `CompleteRefund` if the system only publishes a "request refund" message and waits for processing. A name that **promises a stronger outcome than the actual postcondition** causes documentation, APIs, and tests to drift apart.

## 3. A Naming Process from Business Interviews to Source Code

### Step 1 — Capture Users' Exact Words

Record phrases like "I want to change the delivery date," "I need to know when I'll get my refund," or "Am I allowed to approve this request?" Pay attention to the **verbs and objects** domain stakeholders use; ask about the actual outcome rather than blindly accepting screen titles.

An existing UI title like "Order Management Page" often contains multiple distinct goals. Do not create a giant `ManageOrders` use case just because the UI menu is named that way.

### Step 2 — Separate Goals from UI Interaction Steps

For example, a customer wants to **request a refund**. They might open the order list, select an order, enter an amount, choose a reason, and click confirm. Those screen interactions do **not necessarily** correspond to five separate use cases. They may simply be steps toward **one business goal**.

Conversely, "submit request," "approve," and "refund settled" are business milestones with different conditions, actors, and outcomes; they are typically **separate use cases**, or at least separate application behaviors within an explicit workflow.

### Step 3 — Confirm Success and Failure Conditions

Ask domain experts:

1. Who is authorized to perform this?
2. Which state changes in the system, and on which object?
3. At what point can we say the action has succeeded?
4. Which cases must be rejected, and what is the resulting state on rejection?
5. Are there side effects that must never happen twice?
6. If an external service responds slowly or fails, what must the business state be?

If two stakeholders cannot agree on the postcondition, **do not lock in a class name yet**. Clarify the concept before choosing a verb.

### Step 4 — Choose Domain Verbs and Domain Nouns

A generally clear English convention is **Verb + Business Object**, such as:

- `PlaceOrder` — place an order;
- `CancelOrder` — cancel an order;
- `ReserveInventory` — reserve inventory;
- `ConfirmEnrollment` — confirm a class enrollment;
- `ApproveRefundRequest` — approve a refund request;
- `IssueInvoice` — issue an invoice.

Not every name must be a single transitive verb. `CalculateShippingQuote` or `GetEligibleRefundAmount` is also appropriate when it accurately expresses the outcome. Avoid vague prefixes like `Do...`, `Handle...`, or `Process...` whenever a precise domain verb can replace them.

### Step 5 — Verify Channel and Technology Independence

Try replacing the web UI with a CLI, the SQL database with a document store, or the current framework with another one. If the user's goal and rules do not change, **the use case name should stay the same**.

For example, `InsertRefundRequestIntoPostgres` fails this test because it is tied to persistence; `RequestRefund` passes because it expresses a driver-independent domain behavior.

### Step 6 — Use Names Consistently Across Boundaries and Tests

The use case name in code, API descriptions, scenario titles, and tests should all talk about **the same behavior**. That does not force them to be spelled identically everywhere; what matters is never conflating the meanings of "accepting a request," "approving," "transferring funds," and "completing."

## 4. Comparing Technical-First Names vs. Business-Goal Names

| Weak Name | Problem | Goal-Oriented Alternative |
| --- | --- | --- |
| `CreateRefundRow` | Describes a SQL insert, not the business consequence | `RequestRefund` |
| `UpdateOrderStatus` | A status can change for many unrelated reasons | `CancelOrder`, `MarkOrderAsShipped` |
| `DeleteUser` | Could mean deleting an account, disabling access, or ending a contract — very different | `DeactivateUserAccount` when the goal is revoking access |
| `ManageRefund` | Too broad; mixes approving, rejecting, and paying out | `ApproveRefundRequest`, `RejectRefundRequest` |
| `PaymentService.process()` | Hides outcome and scope | `InitiateRefundPayout` or `CapturePayment` as appropriate |
| `RefundControllerHandler` | Ties the name to framework and adapter | `RequestRefund` in application |
| `ClickConfirmButton` | Ties to a UI action rather than a goal | `ConfirmEnrollment` |
| `ValidateData` | Does not state which data or rules | `CheckRefundEligibility` if it is a standalone capability |
| `SaveCustomer` | Could create a new record or update a profile under different rules | `RegisterCustomer` or `UpdateCustomerProfile` |
| `SendEmail` | Mechanism, not the primary outcome | `NotifyCustomerOfRefundDecision` if that is the actual business goal |
| `BatchJob` | Execution mechanism, not the business task | `ExpirePendingRefundRequests` |
| `GetInformation` | Does not specify what information is returned | `GetRefundRequestStatus` |

These are **guidelines**, not rigid mechanical rules. In a pure CRUD app, `UpdateCustomerProfile` may be specific enough; there is no need to invent pretentious names if the business has no distinct behavior. However, when cases differ in **rules, permissions, and consequences**, generic CRUD names obscure those differences.

### Verbs That Look Synonymous but Mean Different Things

- **Request / Submit:** introduces a proposal into the system; it may await review.
- **Approve / Authorize:** makes a decision granting permission; external work may not have happened yet.
- **Initiate / Schedule:** starts or schedules a process; it may still be in progress.
- **Confirm:** confirms a state or fact against agreed criteria.
- **Complete / Settle:** describes a finished outcome; must be backed by corresponding evidence/postconditions.
- **Cancel / Revoke / Delete:** terminates an entitlement or request, withdraws validity, or removes data; do not swap them arbitrarily.

Distinctions must be defined in the **domain language**. Using the prefix `Approve` just because it "sounds more professional" will not make the system more accurate if there are no approval rules.

## 5. Sizing a Use Case

There is no rule that "one SQL operation = one use case," nor "one screen = one use case." Good boundaries usually align with **one verifiable business outcome** and an orchestration scope compact enough to test cleanly.

### When to Split

A refund workflow might look like:

```mermaid
flowchart LR
    A["RequestRefund: Accept request"] --> P["PENDING"]
    P --> B["ApproveRefundRequest: Approve"]
    B --> C["APPROVED"]
    C --> D["InitiateRefundPayout: Start payout"]
    D --> E["PROCESSING"]
    E --> F["RecordRefundSettlement: Record result"]
    F --> G["COMPLETED / FAILED"]
```

Rejection, cancellation, and retry branches are omitted to focus on names and outcomes; not every request passes through every step above. This flow is an **illustrative assumption**, not a mandatory workflow for every business.

Splitting is helpful when:

- **Actors or permissions differ:** customer requests, staff approves.
- **Business milestones differ:** accepting, approving, and completing payout have non-overlapping postconditions.
- **Consistency guarantees differ:** writing a request in the DB can be atomic, whereas transferring money through an external gateway is typically asynchronous.
- **Side effects and idempotency differ:** prevent two payout commands, while allowing status queries to run repeatedly.
- **Evolution or testing rates differ:** refund eligibility policy does not necessarily change alongside provider API changes.

### When Not to Split Further

To execute `RequestRefund`, the use case may read the order, check eligibility, construct `RefundRequest`, persist it, and return a result. These are **internal steps of a single goal**. There is no need to create `ReadOrderUseCase`, `ValidateOrderUseCase`, and `GenerateRefundIdUseCase` and chain them together just to achieve "one class per step."

A use case should call **entities, domain policies, and output ports** as appropriate. Another use case that needs the same rule can reuse the **domain policy or domain service**, instead of depending on another use case's entire interactor and mixing outcomes or transactions.

### When Is a Query Also a Use Case?

A query such as `GetRefundRequestStatus` can still be an **observable goal**: the customer needs to know how far their request has progressed. Query use cases typically only read data and return results; there is no need to instantiate rich behavioral entities if a simple read model/port suffices. **Clean Architecture does not require all queries to go through mutable entities or generic repositories.**

## 6. Running Example: "Submitting a Refund Request" Does Not Mean "Refunded"

Let's establish illustrative business assumptions:

- **R1:** A customer may only submit a request for an **order they own**; identity comes from a trusted authentication context.
- **R2:** The order must be in the **DELIVERED** state.
- **R3:** The request must be submitted within **14 × 24 hours** from the delivery timestamp; this duration is an assumption of this lesson, not a universal rule.
- **R4:** The requested amount must be a positive integer in the smallest currency unit and must not exceed the remaining refundable amount provided by a trusted data source.
- **R5:** Each order may have **at most one active refund request** at a time in this illustrative system.
- **R6:** Upon successful acceptance, the system creates a `RefundRequest` in the **PENDING** state; **it does not call the payment gateway to transfer money immediately**.

From this, we define:

| Attribute | Design Decision |
| --- | --- |
| Actor | Customer owning the order |
| Use case name | `RequestRefund` |
| Trigger | Refund request submission from HTTP/CLI/app |
| Success outcome | A new `RefundRequest` in the `PENDING` state |
| Failure outcomes | Permitted order not found, not delivered, expired window, invalid amount, active request already exists |
| Domain inputs | `orderId`, `customerId`, `amountCents` |
| Dependencies | Read order context, persist request, clock, ID generator |
| Out of scope for this use case | Approval, calling payment gateway, confirming funds arrived |

### Acceptance Scenarios

**Success scenario:**

> **Given** a customer owns an order delivered three days ago, with 500,000 VND remaining eligible and no active request. **When** the customer submits a request for 100,000 VND, **then** the system accepts a request in the `PENDING` state, returns the request ID, and **does not record that funds have been transferred**.

**Duplicate rejection scenario:**

> **Given** the same order already has an active request. **When** the customer submits another request, **then** the system returns `ACTIVE_REQUEST_EXISTS` and does not create a second record.

**External failure scenario:**

> **Given** the storage adapter encounters a network error. **When** `RequestRefund` persists the data, **then** it must not return a success result unless acceptance has been confirmed as recorded. Retries require an idempotency contract or an appropriate reconciliation mechanism.

These three scenarios already show how **tests should be named**, in contrast to testing "called INSERT query once."

## 7. Using Goal Names in Entities, Use Cases, and Ports

Clean Architecture can separate the components as follows:

```mermaid
flowchart TB
    Actor["Customer"] --> Http["HTTP input adapter"]
    Http --> UC["RequestRefund use case"]
    UC --> Policy["RefundEligibilityPolicy (domain)"]
    UC --> Entity["RefundRequest (domain)"]
    UC --> Reader["RefundOrderReader (output port)"]
    UC --> Store["RefundRequestStore (output port)"]
    UC --> Clock["Clock / IdGenerator ports"]
    SqlRead["SQL order adapter"] --> Reader
    SqlWrite["SQL refund adapter"] --> Store
    Time["SystemClock / UUID generator"] --> Clock
    Root["Composition root"] --> UC
    Root --> SqlRead
    Root --> SqlWrite
    Root --> Time
```

Arrows **between source code components** denote dependency direction; the arrow from Customer to HTTP denotes interaction, not a source import. The use case calls the adapters through ports at runtime while its source code still **imports no SQL, ORM, HTTP, or framework**.

### 7.1. The Domain Defines Meaningful Outcomes and Rules

Because this only illustrates accepting a request, the entity does not pretend a refund has already been paid:

```typescript
// domain/refunds/RefundRequest.ts
export type RefundStatus = "PENDING" | "APPROVED" | "REJECTED" | "COMPLETED";

export class RefundRequest {
  private constructor(
    public readonly id: string,
    public readonly orderId: string,
    public readonly customerId: string,
    public readonly amountCents: number,
    public readonly status: RefundStatus,
    public readonly requestedAt: Date
  ) {}

  static submit(input: {
    id: string;
    orderId: string;
    customerId: string;
    amountCents: number;
    requestedAt: Date;
  }): RefundRequest {
    if (!input.id.trim() || !input.orderId.trim() ||
        !input.customerId.trim()) {
      throw new Error("REFUND_IDENTIFIERS_REQUIRED");
    }
    if (!Number.isSafeInteger(input.amountCents) ||
        input.amountCents <= 0) {
      throw new Error("INVALID_REFUND_AMOUNT");
    }
    if (!Number.isFinite(input.requestedAt.getTime())) {
      throw new Error("INVALID_REQUEST_TIME");
    }
    return new RefundRequest(
      input.id,
      input.orderId,
      input.customerId,
      input.amountCents,
      "PENDING",
      new Date(input.requestedAt.getTime())
    );
  }
}
```

`submit()` expresses the meaning of a new request. In a real application, date values may be wrapped in value objects or defensively copied when exposed to protect deep invariants; this example focuses only on **behavior and state names**. A mutable public `Date` should not be treated as a complete immutable entity pattern.

The eligibility policy lives in the domain, with **confirmed semantics** and no repository imports:

```typescript
// domain/refunds/RefundEligibilityPolicy.ts
export type RefundOrderContext = Readonly<{
  id: string;
  customerId: string;
  status: "DELIVERED" | "OTHER";
  deliveredAt: Date | null;
  refundableCents: number;
}>;

export type EligibilityResult =
  | "ELIGIBLE"
  | "ORDER_NOT_DELIVERED"
  | "WINDOW_EXPIRED"
  | "INVALID_AMOUNT";

const REFUND_WINDOW_MS = 14 * 24 * 60 * 60 * 1000;

export function checkRefundEligibility(
  order: RefundOrderContext,
  amountCents: number,
  at: Date
): EligibilityResult {
  if (!Number.isSafeInteger(amountCents) || amountCents <= 0 ||
      amountCents > order.refundableCents) {
    return "INVALID_AMOUNT";
  }

  if (order.status !== "DELIVERED" || !order.deliveredAt) {
    return "ORDER_NOT_DELIVERED";
  }

  const elapsed = at.getTime() - order.deliveredAt.getTime();
  if (!Number.isFinite(elapsed) || elapsed < 0 ||
      elapsed > REFUND_WINDOW_MS) {
    return "WINDOW_EXPIRED";
  }

  return "ELIGIBLE";
}
```

In this example, 14 days is interpreted as **336 hours**; many businesses use "14 calendar days" or have specific timezones and holidays. If the rule differs, the team needs to change the wording and calculation, not just tweak a technical constant.

### 7.2. Application Owns the Contracts for Required Capabilities

```typescript
// application/refunds/ports.ts
import type {
  RefundOrderContext
} from "../../domain/refunds/RefundEligibilityPolicy";
import type {
  RefundRequest
} from "../../domain/refunds/RefundRequest";

export interface RefundOrderReader {
  findRefundContext(orderId: string): Promise<RefundOrderContext | null>;
}

export interface RefundRequestStore {
  // Ensures at most one active request exists per order.
  createPendingOnce(
    request: RefundRequest
  ): Promise<"CREATED" | "ACTIVE_REQUEST_EXISTS">;
}

export interface Clock {
  now(): Date;
}

export interface RefundRequestIdGenerator {
  nextId(): string;
}
```

Names like `findRefundContext` and `createPendingOnce` express **the capability the use case needs**, without leaking driver methods. In particular, `createPendingOnce()` requires the adapter to enforce rule R5 **atomically**, not just run an unlocked `SELECT` followed by `INSERT`.

### 7.3. The Interactor Carries the Business Goal Name

```typescript
// application/refunds/RequestRefund.ts
import { RefundRequest } from "../../domain/refunds/RefundRequest";
import {
  checkRefundEligibility,
  type EligibilityResult
} from "../../domain/refunds/RefundEligibilityPolicy";
import type {
  RefundOrderReader,
  RefundRequestStore,
  Clock,
  RefundRequestIdGenerator
} from "./ports";

export type RequestRefundResult =
  | { kind: "REFUND_REQUEST_ACCEPTED"; refundRequestId: string }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ACTIVE_REQUEST_EXISTS" }
  | { kind: Exclude<EligibilityResult, "ELIGIBLE"> };

export class RequestRefund {
  constructor(
    private readonly orders: RefundOrderReader,
    private readonly requests: RefundRequestStore,
    private readonly clock: Clock,
    private readonly ids: RefundRequestIdGenerator
  ) {}

  async execute(command: {
    orderId: string;
    customerId: string; // obtained from authenticated principal
    amountCents: number;
  }): Promise<RequestRefundResult> {
    const order = await this.orders.findRefundContext(command.orderId);

    // Do not leak the existence of an order the user does not own.
    if (!order || order.customerId !== command.customerId) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    const now = this.clock.now();
    const eligibility = checkRefundEligibility(
      order,
      command.amountCents,
      now
    );
    if (eligibility !== "ELIGIBLE") {
      return { kind: eligibility };
    }

    const request = RefundRequest.submit({
      id: this.ids.nextId(),
      orderId: order.id,
      customerId: command.customerId,
      amountCents: command.amountCents,
      requestedAt: now
    });

    const result = await this.requests.createPendingOnce(request);
    if (result === "ACTIVE_REQUEST_EXISTS") {
      return { kind: result };
    }

    return {
      kind: "REFUND_REQUEST_ACCEPTED",
      refundRequestId: request.id
    };
  }
}
```

From its name down to its outcome, this use case **only accepts a request**—it neither approves nor transfers money. Changes in storage technology or HTTP framework do not change the goal name `RequestRefund`.

**Intentional limitations of the illustrative code:** for real transactions, the adapter must synchronize rule R5, control concurrent mutations to order data during processing, prevent double-spending of the eligible refundable amount, and handle request idempotency. Reading `refundableCents` before writing can suffer from a *race condition* if concurrent requests modify state in between. Do not use this snippet as-is for a real-money refund system.

### 7.4. Composition Root and Input Adapter Do Not Usurp Goal Definition

```typescript
// bootstrap/buildRequestRefund.ts (wiring illustration)
import { RequestRefund } from "../application/refunds/RequestRefund";
import type {
  RefundOrderReader,
  RefundRequestStore,
  Clock,
  RefundRequestIdGenerator
} from "../application/refunds/ports";

export function buildRequestRefund(deps: {
  orders: RefundOrderReader;
  requests: RefundRequestStore;
  clock: Clock;
  ids: RefundRequestIdGenerator;
}): RequestRefund {
  return new RequestRefund(
    deps.orders,
    deps.requests,
    deps.clock,
    deps.ids
  );
}
```

A real composition root instantiates `SqlRefundOrderReader`, `SqlRefundRequestStore`, `SystemClock`, and the ID generator, then passes them to the factory. The input adapter translates the request into the use case command, resolves `customerId` via trusted authentication, and maps `RequestRefundResult` to the corresponding HTTP status/JSON or UI state.

Do not pass `Express.Request`, `EntityManager`, or payment provider objects directly into the use case. This independence enables **the same use case name** to serve multiple entry channels.

## 8. Use Case Names Must Match Input/Output Contracts

An interactor named `RequestRefund` whose input includes `paymentProviderTransactionId` and `bankTransferCode` and returns `paymentSettledAt` in all cases is probably taking on extra responsibilities. It is not that any particular field is inherently wrong; the question is: **are they truly needed to achieve the named goal?**

A well-aligned contract might look like:

```typescript
// Example types at the application boundary
type RequestRefundCommand = {
  orderId: string;
  customerId: string;   // provided by the authenticated adapter
  amountCents: number;
};

type RequestRefundOutput =
  | { kind: "REFUND_REQUEST_ACCEPTED"; refundRequestId: string }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ORDER_NOT_DELIVERED" }
  | { kind: "WINDOW_EXPIRED" }
  | { kind: "INVALID_AMOUNT" }
  | { kind: "ACTIVE_REQUEST_EXISTS" };
```

At this boundary, `refundRequestId` indicates **which request was accepted**, without guaranteeing that "funds have arrived in the account." The adapter can translate the result into appropriate HTTP codes; the use case does not need to know about `201 Created`, `409 Conflict`, or routes.

### "Accepted Early" vs. "Eventually Completed"

For an asynchronous workflow, distinguish clearly:

- **Request accepted:** a request has been accepted for processing.
- **Processing started:** external processing has been initiated; no completion evidence yet.
- **Completed/settled:** a trusted source system has confirmed completion postconditions.
- **Failed/rejected:** a defined failure outcome branch with specific meaning.

Do not return `kind: "REFUNDED"` immediately after publishing a message to a broker if no money has been transferred yet. The use case name, result name, and **timestamp when the business event is recorded** must share the same semantics.

## 9. Distinguishing Use Case, Domain Method, Command, Event, and Port Names

| Component | Example | Meaning |
| --- | --- | --- |
| **Use case / interactor** | `ApproveRefundRequest` | Application executes the actor's approval goal per workflow |
| **Command** | `ApproveRefundRequestCommand` | Data requesting an action be performed; outcome not yet confirmed |
| **Entity method** | `refundRequest.approve(decision)` | Protects state transitions and internal invariants |
| **Domain event** | `RefundRequestApproved` | Business fact established after the operation succeeds |
| **Output port** | `RefundRequestStore` | Storage/lookup capability required by application |
| **Infrastructure adapter** | `PostgresRefundRequestStore` | Implements the port using concrete storage technology |
| **Input adapter** | `ApproveRefundHttpController` | Translates an HTTP request into a use case command |
| **Query use case** | `GetRefundRequestStatus` | Fulfills the goal of inspecting current status |

For example, `refundRequest.approve()` can be called by `ApproveRefundRequest.execute()` after the use case verifies the approver and relevant conditions. The entity does not need to know about HTTP requests, database sessions, or role tokens; the use case does not need to write SQL directly.

**Events always speak in the past tense about what happened**, not an unachieved goal. Naming an event `RefundIssued` when only a payout instruction was sent misleads consumers about the actual state. Use names like `RefundPayoutInitiated` or `RefundSettlementRecorded` so they match the evidence the application actually possesses.

## 10. Testing by Business Outcomes Instead of Implementation Details

Good names let you write tests at the level of business statements. The unit test below uses fake ports to verify **that the request is accepted**, without a real database.

```typescript
// tests/RequestRefund.test.ts (Vitest illustration)
import { expect, it } from "vitest";
import { RequestRefund } from "../application/refunds/RequestRefund";
import type {
  RefundOrderReader,
  RefundRequestStore,
  Clock,
  RefundRequestIdGenerator
} from "../application/refunds/ports";
import type {
  RefundOrderContext
} from "../domain/refunds/RefundEligibilityPolicy";
import type { RefundRequest }
  from "../domain/refunds/RefundRequest";

class FakeOrders implements RefundOrderReader {
  constructor(private readonly order: RefundOrderContext | null) {}
  async findRefundContext(): Promise<RefundOrderContext | null> {
    return this.order;
  }
}

class FakeRequests implements RefundRequestStore {
  readonly saved: RefundRequest[] = [];

  async createPendingOnce(
    request: RefundRequest
  ): Promise<"CREATED" | "ACTIVE_REQUEST_EXISTS"> {
    if (this.saved.some(x => x.orderId === request.orderId &&
                            x.status === "PENDING")) {
      return "ACTIVE_REQUEST_EXISTS";
    }
    this.saved.push(request);
    return "CREATED";
  }
}

class FixedClock implements Clock {
  now(): Date {
    return new Date("2026-12-10T00:00:00.000Z");
  }
}

class FixedRefundIds implements RefundRequestIdGenerator {
  nextId(): string { return "RF-001"; }
}

it("accepts an eligible request without paying out yet", async () => {
  const store = new FakeRequests();
  const order: RefundOrderContext = {
    id: "O-01",
    customerId: "C-01",
    status: "DELIVERED",
    deliveredAt: new Date("2026-12-08T00:00:00.000Z"),
    refundableCents: 50000
  };

  const useCase = new RequestRefund(
    new FakeOrders(order),
    store,
    new FixedClock(),
    new FixedRefundIds()
  );

  const result = await useCase.execute({
    orderId: "O-01", customerId: "C-01", amountCents: 10000
  });

  expect(result).toEqual({
    kind: "REFUND_REQUEST_ACCEPTED",
    refundRequestId: "RF-001"
  });
  expect(store.saved).toHaveLength(1);
  expect(store.saved[0].status).toBe("PENDING");
});

it("does not accept a request for another customer's order", async () => {
  const store = new FakeRequests();
  const useCase = new RequestRefund(
    new FakeOrders({
      id: "O-01",
      customerId: "C-OTHER",
      status: "DELIVERED",
      deliveredAt: new Date("2026-12-08T00:00:00.000Z"),
      refundableCents: 50000
    }),
    store,
    new FixedClock(),
    new FixedRefundIds()
  );

  expect(await useCase.execute({
    orderId: "O-01", customerId: "C-01", amountCents: 10000
  })).toEqual({ kind: "ORDER_NOT_FOUND" });
  expect(store.saved).toHaveLength(0);
});
```

Naming a test `shouldCallInsertOnce` couples the test to the adapter. A name like `shouldAcceptEligibleRefundRequestWithoutPayingOut` or "accepts an eligible request without paying out yet" asserts the **actor's postcondition** directly.

### What Else Still Needs to Be Tested?

- **Domain policy tests:** undelivered orders, expired windows, negative/non-integer amounts, amounts exceeding the eligible balance; time boundaries matching the 336-hour rule in the example.
- **Use-case tests:** no writes on rejection; no leaking another customer's order; correct result when the port reports an existing active request.
- **Integration tests:** `createPendingOnce` guarantees one active request per order under concurrency; SQL mapping, uniqueness constraints, transactions, and connection errors.
- **E2E/contract tests:** HTTP adapter passes authenticated identity accurately; results match API specification; emitted events do not use `RefundCompleted` before completion actually occurs.
- **Architecture checks:** `domain` and `application` do not import infrastructure implementations; only adapters and composition root reference SQL/ORM and frameworks.

**Fake ports do not prove atomicity.** Therefore, never conclude that R5 is guaranteed solely from the unit tests above.

## 11. From Use Case Naming to Refactoring a CRUD System

Suppose an existing system has a `RefundService` class with these methods:

```typescript
class RefundService {
  async create(data: unknown) { /* ... */ }
  async update(id: string, data: unknown) { /* ... */ }
  async delete(id: string) { /* ... */ }
  async process(id: string) { /* ... */ }
}
```

During analysis, do not mechanically rename `create` to `CreateRefund` and `update` to `UpdateRefund`. Instead:

1. **Observe the goal:** does `create` save a draft, or accept a valid request from a customer?
2. **Distinguish actors:** `update` could be a staff approval, a user editing a reason, or the system recording a payment settlement result.
3. **Identify postconditions:** which operations merely update data, and which commit a meaningful state transition?
4. **Split distinct behaviors:** `RequestRefund`, `ApproveRefundRequest`, `RejectRefundRequest`, `RecordRefundSettlement`.
5. **Place invariants in entities/domain policies:** disallow approving a rejected request; avoid arbitrary setters that jump states.
6. **Define output ports:** read and save business state through database-independent contracts.
7. **Keep legacy adapters during transition:** map legacy table/field names to domain models without forcing an immediate schema rewrite.
8. **Switch controllers to call use cases:** each route can invoke an interactor, while multiple routes or channels can still serve a single goal.
9. **Write behavioral and dependency tests:** ensure new names reflect real rules, not just reshuffled files.

A small, pure-CRUD system with few rules can keep `UpdateCustomerProfile`; there is no need to invent many classes just to reach a "high use case count." **The goal is clarity of meaning and ease of change, not maximizing the number of interactors.**

### Measuring Good Boundaries by Change Impact

Consider two hypothetical changes:

- Switching from PostgreSQL to another data store: if you have to rename `RequestRefund` or domain entities, your boundaries have likely been polluted by technical details.
- The business changes from "submit a request pending approval" to "refund eligible orders immediately": this is a **change in business meaning and postconditions**; you may need to revise models and split/rename use cases rather than hiding the change behind an old name for convenience.

Semantically accurate names help **identify real business changes** instead of confusing them with infrastructure refactoring.

## 12. Naming Cases That Require Care

### 12.1. High-Level Use Cases and Multi-Step Workflows

"Complete the refund process" can be a **high-level goal** spanning multiple use cases, departments, and systems. If you need a long-running orchestrator, describe it explicitly in workflow terms such as `OrchestrateRefundProcess` or `AdvanceRefundWorkflow`, while letting steps like `ApproveRefundRequest` retain their distinct responsibilities.

Do not call both an asynchronous orchestrator and an individual step `RefundOrder`. Distinguish **starting a workflow**, **an individual business step**, and **the final state**.

### 12.2. Side-Effect Names vs. Goal Names

`SendRefundEmail` may be a **technical behavior of a notification adapter**. When a request is approved, `ApproveRefundRequest` can emit `RefundRequestApproved`; a listener or output port handles notifications. Do not name the main use case after sending an email if the **user's goal** is getting the request approved.

However, if an actor intentionally chooses "Resend the decision notification to the customer," `ResendRefundDecisionNotification` can be a valid use case because **sending the notification is the goal itself**. Distinguish by context rather than banning a category of actions with a rigid rule.

### 12.3. Permissions and Role Names

`AdminApproveRefund` can be appropriate if "admin approval" is genuinely a **different workflow** with distinct authority, postconditions, and rules. But if it is just a shared use case with a permission check, you can usually keep `ApproveRefundRequest` and place authorization checks in the appropriate policy, use case, or input boundary.

Technical role names like `ROLE_ADMIN` do not need to become part of domain names unless they represent a stable business concept.

### 12.4. Idempotency and Retries

When a command is sent repeatedly due to network issues, the same goal may require **idempotency**. The name `RequestRefund` does not guarantee idempotency by itself; the contract must specify how duplicate requests are identified and how results may be replayed. Infrastructure implements deduplication/unique constraints or idempotency keys according to application semantics.

A name like `RetryRequestRefund` usually expresses a **re-invocation mechanism**, not a new customer goal. Only create a dedicated retry use case if there is a distinct business action, such as a customer intentionally resubmitting a previously rejected request under different conditions.

## 13. Pre-Implementation Naming Checklist

| Question | Sign of Passing |
| --- | --- |
| Can you describe the actor and goal in one plain sentence? | "A customer submits a refund request for review" |
| Does the name start with a meaningful business verb? | `Request`, `Approve`, `Close`, `Record` instead of vague `Handle` |
| Are nouns from the agreed domain language? | `RefundRequest` is distinct from `RefundPayout` |
| Is the postcondition verifiable? | Returns `PENDING`, does not falsely claim funds were transferred |
| Is the name free from UI/HTTP/SQL/ORM coupling? | No mention of endpoints, clicks, inserts, or frameworks |
| Does the name bundle unrelated roles or states? | Responsibility boundaries are clearly separated |
| Do failure branches have clear names/outcomes? | `WINDOW_EXPIRED`, `ACTIVE_REQUEST_EXISTS` |
| Do commands and events use the right tense? | `ApproveRefundRequest` vs. `RefundRequestApproved` |
| Do inputs carry trusted, role-appropriate data? | Customer ID from principal, not arbitrary client input |
| Do use cases and entities follow the Dependency Rule? | Application depends only on domain and inner ports |
| Do test names assert business behavior? | Reading a test reveals rules, not just SQL call counts |
| Does the name survive infrastructure replacement? | No use case rename needed when changing databases |
| When postconditions change, does the team notice the name needs review? | Do not keep `Complete` for an action that only does `Initiate` |

A strong test is to hand **only the use case name + postcondition** to a domain expert who does not read code. If they interpret a different outcome than what the system actually does, rename it or clarify the contract.

## 14. Practice Exercises

**Exercise A — From Screen to Goals:** An "Order Management" screen lets customers cancel orders, staff confirm shipments, and accountants issue invoices. Propose three use case names with their respective actors, preconditions, and postconditions. Explain why `ManageOrders` is insufficient.

**Exercise B — Fixing an Overpromising Name:** An API currently uses `RefundCustomer`, but at runtime it only creates a `PENDING` request. Rename the use case, command/result, and business event. If the legacy endpoint must remain for compatibility, how should the adapter handle the naming?

**Exercise C — Command or Event:** Classify `ApproveRefundRequest`, `RefundRequestApproved`, `InitiateRefundPayout`, `RefundPayoutCompleted`, and `GetRefundRequestStatus`. Identify when a "completed" event must not be emitted.

**Exercise D — Rules and Concurrency:** Given that an order may have only one active refund request, two `RequestRefund` commands arrive almost simultaneously. Which port name expresses the atomic requirement? Which scenario must the SQL adapter test? Why are two unprotected SELECT/INSERT steps insufficient?

**Exercise E — Technology Independence:** Given `ProcessStripeRefund` and a use case that directly imports a payment SDK, separate the business goal, output port, adapter, and composition root; decide which names belong in application and which belong in infrastructure.

**Exercise F — Boundaries:** A method `updateStatus()` approves a record, calls a payment API, sends an email, generates a report, and writes logs. Identify which outcomes are distinct business goals, which steps are mechanisms, which conditions require transactions/idempotency, and where each responsibility belongs.

### Self-Check Questions

1. When is `CreateOrder` accurate enough, and when does `PlaceOrder` carry better business meaning?
2. Why are `ApproveRefundRequest` and `RefundRequestApproved` not interchangeable?
3. Must a use case correspond one-to-one with a screen or an HTTP endpoint?
4. Why is `CompletePayout` wrong if the adapter has only sent an instruction to a payment provider?
5. When is a scheduler considered the triggering actor of a use case? Why should cron jobs not live in the domain?
6. How can a well-named use case still violate the Dependency Rule?
7. How do clear names and postconditions shape unit tests, integration tests, and contract tests differently?

## 15. Conclusion

**Naming use cases by business goal and the outcome the actor needs to achieve** turns domain understanding into a contract that can be designed, tested, and maintained. Start from **actor → goal → conditions → postconditions**, then pick **business verb + domain object**. A good name states clearly what the system *commits to*; a poor name bundles unrelated actions or promises an outcome that has not actually occurred.

In Clean Architecture, names like `RequestRefund`, `ApproveRefundRequest`, and `RecordRefundSettlement` belong to **application policy**, while HTTP controllers, SQL adapters, notifications, and payment SDKs are merely ways to deliver or execute that behavior. Combining **clear domain language, need-driven output ports, a composition root, and the Dependency Rule** keeps use cases independent of interfaces and databases, while making it obvious when to split, rename, or extend behaviors as business requirements evolve.
