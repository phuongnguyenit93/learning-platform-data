# Modeling State and State Transitions with Explicitly Named Behaviors

In a business system, an object is not just a collection of data fields. **An order can be draft, confirmed, paid, shipped, or delivered; each state permits different actions.** If the application mutates status by directly assigning a string to a property, rules are easily bypassed or duplicated across controllers, repositories, and use cases.

In **Clean Architecture**, the entity is the right place to protect **invariants and state transitions that carry core business meaning for the object**. Instead of `order.status = "SHIPPED"`, the entity exposes behaviors like `order.dispatch(trackingCode)`, specifying preconditions, outcomes, and allowed target states. Use cases orchestrate actions, adapters persist state, and frameworks only accept and return data. This structure keeps business policies independent of interfaces and databases according to the **Dependency Rule**.

This lesson belongs to the **Entities** chapter and focuses on turning object-lifecycle requirements into a model that is readable, testable, and safe to evolve.

After this lesson, you will be able to:

- Distinguish business state, business events, behaviors, and technical attributes.
- Design state diagrams, transition tables, and invariants for an entity.
- Name methods after **business intent** and prevent arbitrary state mutation.
- Model transition errors, restore data from persistence, and handle duplicate operations.
- Define the responsibilities of entities, use cases, output ports, adapters, the composition root, and concurrency testing.

## 1. Business State Is Not Merely a Database Column

**Business state** indicates which lifecycle stage an object is currently in and what may happen next. A value like `PAID` has meaning because it reflects a business fact: payment has been confirmed through a trustworthy workflow.

A **state transition** is an action moving an object from one valid state to another valid state under specified conditions.

An **invariant** is a condition that must hold across all valid states of the object, for example:

- A `CONFIRMED` order must not be empty.
- A `PAID` order must have a verified payment reference.
- A `SHIPPED` order must have a tracking code and a valid payment.
- A `CANCELED` order must not have a succeeded payment under this lesson's simplified cancellation model.

Invariants can be described in prose, but the entity must turn them into **enforceable conditions**. If any component can assign `status` arbitrarily, maintaining invariants relies solely on individual developer discipline.

### 1.1. Comparing Two Design Approaches

**Approach that easily loses rules:**

~~~ts
// Controller A
order.status = "SHIPPED";
await repository.save(order);

// Batch job B
order.status = "CANCELED";
await repository.save(order);
~~~

Nothing guarantees an order is only shipped after payment, or that a shipped order cannot be cancelled. If checks exist only in Controller A, Batch job B can skip them.

**Approach expressing business intent:**

~~~ts
order.markPaid(verifiedPaymentReference);
order.dispatch(trackingCode);
// order.cancel() is valid only when policy permits.
~~~

Method names state **intent** clearly. Each method verifies conditions and protects the object. When policy changes, developers know where to look for the rule.

### 1.2. Not Every Flag Is Domain State

Distinguish:

| Data | Usually Is | Why |
| --- | --- | --- |
| `DRAFT`, `CONFIRMED`, `PAID`, `SHIPPED` | Business state | Determines which actions are valid for the order. |
| `isExpanded` in the UI | UI state | Affects only screen presentation. |
| `isLoading` or `retryCount` of an HTTP client | Technical state | Belongs to request control and retry mechanics. |
| `version` for optimistic locking | Consistency metadata | Guards against concurrent updates; not a business lifecycle stage. |
| `deliveryEstimate` | Business data | May be used by policies, but is not itself a lifecycle state. |

Do not invent extra states just to label every attribute. Choose states that **change permitted actions or guarantees of the object**.

## 2. Gather Rules Before Writing Enums

Suppose an online store defines these **illustrative** requirements (not a universal policy for every platform):

1. A new order starts in `DRAFT`. Products can be added with positive integer quantities.
2. An order can be confirmed only when it has at least one line item; after confirmation, the line-item list cannot be modified.
3. A `CONFIRMED` order can receive a trustworthy payment confirmation to become `PAID`.
4. Only a `PAID` order can be dispatched to a carrier, accompanied by a tracking code.
5. Only a `SHIPPED` order can be marked `DELIVERED`.
6. Unpaid orders (`DRAFT` or `CONFIRMED`) can be cancelled; paid orders cannot be cancelled directly because they require a separate refund process.
7. `DELIVERED` and `CANCELED` are terminal states of the order lifecycle within this example's scope.

Separate **business rules** from **how the program executes them**:

- "Ship only paid orders" is a domain policy.
- "Obtain verified payment results from a validly signed webhook" is an adapter and use-case responsibility.
- "Persist changes to PostgreSQL" is an adapter detail.
- "Do not overwrite another request's changes" is a consistency guarantee requiring coordination between use cases/ports and the persistence adapter.

Modeling begins with the questions "when is it allowed?" and "what must always be true?", and only then chooses enums and methods.

## 3. Draw State Diagrams and Transition Tables

A state diagram helps both business and technical stakeholders see valid paths as well as terminal states:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm()
    DRAFT --> CANCELED: cancel()
    CONFIRMED --> PAID: markPaid(paymentRef)
    CONFIRMED --> CANCELED: cancel()
    PAID --> SHIPPED: dispatch(trackingCode)
    SHIPPED --> DELIVERED: confirmDelivery()
    CANCELED --> [*]
    DELIVERED --> [*]
~~~

The diagram illustrates **valid transition paths**; it does not imply external events may call into the entity directly without authorization or verification.

### 3.1. State Transition Table

| Current State | Behavior | Required Preconditions | Next State | If Unsatisfied |
| --- | --- | --- | --- | --- |
| `DRAFT` | `addItem(sku, quantity)` | Non-blank `sku`, positive integer quantity, no duplicate `sku` per example model. | `DRAFT` (line added) | Data or invalid-operation error. |
| `DRAFT` | `confirm()` | At least one line item. | `CONFIRMED` | Cannot confirm empty order. |
| `DRAFT` | `cancel()` | Order not yet cancelled. | `CANCELED` | Not applicable in other states. |
| `CONFIRMED` | `markPaid(paymentRef)` | Non-blank, verified payment reference. | `PAID` | Reject payment confirmation in wrong context. |
| `CONFIRMED` | `cancel()` | Not yet paid. | `CANCELED` | Reject once paid. |
| `PAID` | `dispatch(trackingCode)` | Non-blank tracking code. | `SHIPPED` | Do not dispatch unpaid order. |
| `SHIPPED` | `confirmDelivery()` | Delivery information verified by workflow. | `DELIVERED` | Cannot mark delivered before shipping. |
| `CANCELED` or `DELIVERED` | Any mutating behaviors above | No forward transitions in example scope. | Unchanged | State transition error. |

Do not check only `if (status === "DRAFT")` while omitting other **guards** such as quantity, payment reference, or tracking code. A behavior can be a true state transition (`confirm`) or a data-changing behavior that **keeps the same state** (`addItem`).

### 3.2. Distinguishing State, Behavior, Event, and Command

| Concept | Example | Meaning |
| --- | --- | --- |
| **State** | `PAID` | A current fact about the entity. |
| **Command / request** | `MarkOrderPaid` | Intent to perform an action; may be rejected. |
| **Behavior** | `order.markPaid(ref)` | Behavior that checks conditions and mutates domain state. |
| **Domain event** | `OrderPaid` | Fact about what happened after a valid transition. |
| **Integration event** | `OrderPaidMessage` sent via broker | Payload/protocol published to other systems; needs adapters and delivery guarantees. |

**Receiving a command does not mean the event occurred.** An entity transitions state only when preconditions hold. If domain events are emitted, an event should represent a successful transition outcome; publishing events to a broker requires appropriate persistence/relay mechanisms.

## 4. Naming Behaviors in Business Language

A good method name explains **business meaning and what the caller aims to accomplish**:

| Vague / Data-Oriented Name | Intent-Expressing Name | Benefit |
| --- | --- | --- |
| `setStatus("CONFIRMED")` | `confirm()` | States the action clearly, easy to attach the "has items" guard. |
| `setStatus("PAID")` | `markPaid(paymentRef)` | Requires payment proof/reference. |
| `setStatus("SHIPPED")` | `dispatch(trackingCode)` | Requires tracking code and paid state. |
| `setStatus("DELIVERED")` | `confirmDelivery()` | Expresses delivery completion stage. |
| `setStatus("CANCELED")` | `cancel()` | Centralizes cancellation rules in one behavior. |
| `setQuantity(3)` | `changeItemQuantity(sku, 3)` | Can validate editable status and valid quantity. |

A generic `changeStatus(next)` API allowing callers to pick a target status while the entity checks a transition matrix can be useful for a general-purpose state machine. Yet for **entities holding specific business policies**, named methods like `confirm` and `dispatch` are usually easier to read, search, and review.

**Avoid database-oriented names**, such as `updateOrderStatusInDb` or `saveShippedRecord`, in the domain. The entity expresses facts about the order; adapters express how records are written to the database.

### 4.1. A Behavior Must Specify When It Fails

Concise contract for `dispatch(trackingCode)`:

| Component | Contract |
| --- | --- |
| Precondition | `status === "PAID"`; `trackingCode` is a non-blank string. |
| Postcondition on success | `status === "SHIPPED"`, tracking code stored; unrelated order fields preserved. |
| Expected errors | `InvalidTransition` when not `PAID`; `DomainRuleViolation` if tracking code is invalid. |
| Guarantee on failure | Neither status nor tracking code changes inside the entity. |
| Out-of-scope actions | Never calls carrier APIs or writes to the database itself. |

The entity should **check all conditions before modifying state** so a failing check never leaves partial state behind.

## 5. Implementing the Entity in TypeScript

The following example prioritizes clarity and consistency. It does not try to model every e-commerce requirement such as refunds, returns/exchanges, multiple packages, or partial shipments.

### 5.1. State Types, Snapshot, and Domain Errors

~~~ts
// domain/order.ts
export type OrderStatus =
  | "DRAFT"
  | "CONFIRMED"
  | "PAID"
  | "SHIPPED"
  | "DELIVERED"
  | "CANCELED";

export type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  lines: readonly OrderLine[];
  paymentReference: string | null;
  trackingCode: string | null;
}>;

export class DomainRuleViolation extends Error {}

export class InvalidTransition extends DomainRuleViolation {
  constructor(from: OrderStatus, action: string) {
    super("Cannot " + action + " when order is in state " + from);
  }
}
~~~

`DomainRuleViolation` represents a domain rule error; `InvalidTransition` is the specific subclass for calling a behavior from a disallowed state. An HTTP controller can map it to `409 Conflict` or another suitable error, while **the entity knows nothing about HTTP status codes**.

### 5.2. Using Private State and Mutating Only via Behaviors

~~~ts
// domain/order.ts (continued)
export class Order {
  private constructor(
    public readonly id: string,
    public readonly customerId: string,
    private state: OrderStatus,
    private readonly items: OrderLine[],
    private paymentReference: string | null,
    private trackingCode: string | null,
  ) {}

  static draft(id: string, customerId: string): Order {
    if (!id?.trim() || !customerId?.trim()) {
      throw new DomainRuleViolation("Order missing id or customer");
    }
    return new Order(id, customerId, "DRAFT", [], null, null);
  }

  get status(): OrderStatus {
    return this.state;
  }

  // Copy so callers cannot directly mutate the internal list of the entity.
  get lines(): readonly OrderLine[] {
    return this.items.map((line) => ({ ...line }));
  }

  addItem(sku: string, quantity: number): void {
    this.requireState("DRAFT", "add item");
    if (!sku?.trim() ||
        !Number.isSafeInteger(quantity) || quantity <= 0 ||
        this.items.some((line) => line.sku === sku)) {
      throw new DomainRuleViolation("Invalid line item or duplicate SKU");
    }
    this.items.push({ sku, quantity });
  }

  confirm(): void {
    this.requireState("DRAFT", "confirm");
    if (this.items.length === 0) {
      throw new DomainRuleViolation("Cannot confirm an empty order");
    }
    this.state = "CONFIRMED";
  }

  markPaid(verifiedPaymentReference: string): void {
    this.requireState("CONFIRMED", "record payment");
    if (!verifiedPaymentReference?.trim()) {
      throw new DomainRuleViolation("Missing payment reference");
    }
    this.paymentReference = verifiedPaymentReference;
    this.state = "PAID";
  }

  dispatch(trackingCode: string): void {
    this.requireState("PAID", "dispatch shipment");
    if (!trackingCode?.trim()) {
      throw new DomainRuleViolation("Missing tracking code");
    }
    this.trackingCode = trackingCode;
    this.state = "SHIPPED";
  }

  confirmDelivery(): void {
    this.requireState("SHIPPED", "confirm delivery");
    this.state = "DELIVERED";
  }

  cancel(): void {
    if (this.state !== "DRAFT" && this.state !== "CONFIRMED") {
      throw new InvalidTransition(this.state, "cancel");
    }
    this.state = "CANCELED";
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      customerId: this.customerId,
      status: this.state,
      lines: this.lines,
      paymentReference: this.paymentReference,
      trackingCode: this.trackingCode,
    };
  }

  private requireState(allowed: OrderStatus, action: string): void {
    if (this.state !== allowed) {
      throw new InvalidTransition(this.state, action);
    }
  }
}
~~~

**Key points to note:**

- `state` is a `private` field. Callers have no public `setStatus` method.
- Each behavior uses a name meaningful to domain experts, **validates first, then mutates**.
- `addItem` is a behavior that changes data **without changing status**.
- `snapshot()` provides plain data for adapters to persist/display without exposing a directly mutable array reference. TypeScript `readonly` is enforced only at compile time; copying is still needed to prevent aliasing.
- `markPaid` names its parameter `verifiedPaymentReference` to emphasize that **the call is valid only after payment verification**. A string alone does not prove payment succeeded: use cases and adapters must guard the data source.
- `cancel` disallows cancelling a `PAID` order under **this example's assumed business rules**; adding refunds requires intentionally modeling a new workflow and states.

### 5.3. Restoring State from Persistence While Still Enforcing Invariants

To load a saved entity, the adapter needs a **rehydration** path. Do not invoke public setters or replay behaviors sequentially from `DRAFT` up to `SHIPPED`: intermediate steps may demand historical inputs no longer present or inadvertently trigger side effects.

You can add a snapshot-validating restoration factory to `Order`:

~~~ts
// The static method below belongs inside the Order class from the example above.
static restore(snapshot: OrderSnapshot): Order {
  const statuses: readonly OrderStatus[] = [
    "DRAFT", "CONFIRMED", "PAID", "SHIPPED", "DELIVERED", "CANCELED",
  ];
  if (!snapshot ||
      typeof snapshot.id !== "string" || !snapshot.id.trim() ||
      typeof snapshot.customerId !== "string" || !snapshot.customerId.trim() ||
      !statuses.includes(snapshot.status) ||
      !Array.isArray(snapshot.lines)) {
    throw new DomainRuleViolation("Invalid persisted order data");
  }

  const lines = snapshot.lines.map((line) => ({ ...line }));
  const skuSet = new Set<string>();
  for (const line of lines) {
    if (!line || typeof line.sku !== "string" || !line.sku.trim() ||
        skuSet.has(line.sku) ||
        !Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new DomainRuleViolation("Invalid persisted order line");
    }
    skuSet.add(line.sku);
  }

  const requiresLines = snapshot.status !== "DRAFT" &&
                        snapshot.status !== "CANCELED";
  const requiresPayment = ["PAID", "SHIPPED", "DELIVERED"]
    .includes(snapshot.status);
  const requiresTracking = ["SHIPPED", "DELIVERED"]
    .includes(snapshot.status);
  const hasPayment = typeof snapshot.paymentReference === "string" &&
                     snapshot.paymentReference.trim().length > 0;
  const hasTracking = typeof snapshot.trackingCode === "string" &&
                      snapshot.trackingCode.trim().length > 0;
  const paymentValid = requiresPayment
    ? hasPayment : snapshot.paymentReference === null;
  const trackingValid = requiresTracking
    ? hasTracking : snapshot.trackingCode === null;

  if ((requiresLines && lines.length === 0) ||
      !paymentValid || !trackingValid) {
    throw new DomainRuleViolation("Snapshot violates state invariants");
  }

  return new Order(
    snapshot.id, snapshot.customerId, snapshot.status, lines,
    snapshot.paymentReference, snapshot.trackingCode,
  );
}
~~~

This is an **addition inside the class body**, not a top-level function, and cannot be placed verbatim outside `Order`. It lets adapters reconstruct the object from a saved record while still verifying that `PAID` has a payment reference, `SHIPPED` has a tracking code, and line items exist when required.

**Trust boundary note:** validating snapshot structure does not verify a payment with the payment provider. The adapter maps trustworthy stored data; the use case verifies evidence before calling `markPaid`. If payment auditability is required, add transactions, audit logs, or durable events.

In ORM-based systems, an appropriate hydration mechanism may be needed. What matters is **never turning status setters into an API any use case can call freely** merely for persistence convenience.

## 6. Entities Protect State, Use Cases Orchestrate Workflows

An entity knows **what stage the order is in** and **whether the next step is valid**. It should not know which HTTP endpoint the user called, what SQL statement executes, or how a framework injects dependencies.

Example confirm-order use case:

~~~ts
// application/confirm-order.ts
import { Order } from "../domain/order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number; // Persistence version, not business state.
}>;

export interface OrderStore {
  getById(id: string): Promise<LoadedOrder | null>;
  saveIfVersion(order: Order, expectedVersion: number):
    Promise<"SAVED" | "CONFLICT">;
}

export class OrderNotFound extends Error {}
export class StaleOrder extends Error {}

export class ConfirmOrder {
  constructor(private readonly store: OrderStore) {}

  async execute(input: { orderId: string; customerId: string }) {
    if (!input.orderId?.trim() || !input.customerId?.trim()) {
      throw new Error("Missing request data");
    }

    const loaded = await this.store.getById(input.orderId);
    // Do not leak orders belonging to other customers.
    if (!loaded || loaded.order.customerId !== input.customerId) {
      throw new OrderNotFound();
    }

    loaded.order.confirm(); // Domain checks DRAFT and non-empty lines.
    const outcome = await this.store.saveIfVersion(
      loaded.order, loaded.version,
    );
    if (outcome === "CONFLICT") throw new StaleOrder();

    return { orderId: loaded.order.id, status: loaded.order.status };
  }
}
~~~

In this example, `customerId` **must come from an authenticated identity**, never from a self-declared request field. The inbound adapter performs authentication, then passes normalized data into the use case. The use case handles object-level authorization, reads the stored version, invokes entity behavior, and asks persistence for an **atomic write**. It does not reimplement the condition "can an empty order be confirmed?"

A payment flow might look like this:

~~~mermaid
sequenceDiagram
  participant Gateway as Payment Adapter
  participant UC as VerifyPayment Use Case
  participant Repo as OrderStore Port
  participant Entity as Order Entity
  Gateway->>UC: Verified payment notification
  UC->>Repo: getById(orderId)
  Repo-->>UC: Order + version
  UC->>Entity: markPaid(verifiedPaymentRef)
  Entity-->>UC: PAID state or domain error
  UC->>Repo: saveIfVersion(order, expectedVersion)
  Repo-->>UC: SAVED or CONFLICT
~~~

**Never call `markPaid` merely because an HTTP client sent a `paymentRef` string.** A real workflow must verify the event signature, transaction ID, amount, currency, and that the payment actually matches the order; this usually spans the payment adapter, use case, and possibly an additional domain policy.

### 6.1. Deciding Where Rules Belong

| Decision | Primary Owner | Reason |
| --- | --- | --- |
| Only confirm orders with items. | `Order.confirm()` | Lifecycle invariant of an order. |
| Do not ship before payment. | `Order.dispatch()` | State transition owned by the entity. |
| Is the caller the order owner or an authorized staff member? | Use case or domain authorization policy. | Requires actor and target resource context. |
| Is the payment result trustworthy? | Use case + payment adapter/port, possibly paired with domain policy. | Requires data and proof from an external system. |
| Save changes matching version, preventing lost updates. | Requested by application port; executed by persistence adapter. | Requires atomic concurrency control. |
| Turn transition error into `409`. | Controller/presenter. | HTTP protocol rule. |
| Instantiate use case with SQL adapter. | Composition root. | Configuration and dependency wiring. |

Do not turn an entity into a hub calling external services, yet do not push every `if` up into use cases either, stripping the entity of state-protection responsibility.

## 7. Persisting State Properly and Controlling Concurrency

Clearly named methods alone are **not enough** to guarantee correctness when multiple requests run concurrently. Two processes can both read `CONFIRMED`—one cancels while the other pays. If each writes the entire record unchecked, the second write can overwrite the earlier state.

### 7.1. Optimistic Concurrency via Versioning

The use case calls output port `saveIfVersion(order, expectedVersion)`. The adapter can perform an atomic conditional update:

~~~sql
UPDATE orders
SET status = :new_status,
    payment_reference = :payment_reference,
    tracking_code = :tracking_code,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

- If **one row was updated and the transaction committed**, the adapter returns `SAVED`.
- If **no rows matched**, the adapter returns `CONFLICT`; the use case can request a reload to decide the next step.
- If **a database error occurred**, the adapter raises a semantically clear dependency failure. Never return `SAVED` without a successful commit.

Mandatory condition: **every write path for the same entity must check and increment `version`**, including both status updates and line-item edits. If a batch job skips this rule, concurrency guarantees break down. For multi-table updates, transactions or equivalent mechanisms are required so the entire snapshot persists consistently.

### 7.2. Protecting Invariants Across Multiple Entities

If a rule states "do not sell beyond available inventory," the `Order` entity cannot enforce inventory alone when two customers compete. An `Inventory` aggregate or suitable domain policy and atomic reservation mechanism may be needed. **In-memory invariants** differ from **persistence concurrency guarantees**.

When rules span multiple aggregates or external services, the use case defines the workflow and consistency commitments, while ports/adapters implement transactions, outbox, idempotency, sagas, or compensations where appropriate. Do not stuff an entire distributed workflow into a single entity.

### 7.3. Post-Commit Disconnection and Uncertain State

If the database commits yet a network timeout occurs before returning a response, the client may not know whether the operation succeeded. For non-idempotent operations, **blind retries** can cause duplicate effects.

The `markPaid` behavior in our example **rejects** orders already `PAID`. That protects the state machine, yet it does not automatically make the entire webhook workflow idempotent. You must explicitly define duplicate-event handling—such as checking the recorded `paymentReference`, deduplicating by event ID, and using atomic transactions. If the event was already processed, the use case can return "already recorded" without calling `markPaid` again; if conflicting evidence arrives, handle it according to policy.

## 8. Testing State and State Transitions

A stateful model enables concrete test suites built around the transition table, rather than merely asserting "entity created successfully."

### 8.1. Testing Valid Behavior and Invariants

~~~ts
// domain/order.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Order, DomainRuleViolation, InvalidTransition } from "./order";

const order = Order.draft("order-1", "customer-1");

assert.throws(() => order.confirm(), DomainRuleViolation);
assert.equal(order.status, "DRAFT"); // Failure leaves state unchanged

order.addItem("book", 2);
order.confirm();
assert.equal(order.status, "CONFIRMED");
assert.throws(() => order.addItem("pen", 1), InvalidTransition);

order.markPaid("verified-payment-1");
assert.equal(order.status, "PAID");
assert.throws(() => order.cancel(), InvalidTransition);

order.dispatch("tracking-42");
assert.equal(order.status, "SHIPPED");
order.confirmDelivery();
assert.equal(order.status, "DELIVERED");
~~~

This test checks one **valid path** and several forbidden transitions. In formal test suites, split into individual cases named after each rule and use the transition table for fuller coverage.

### 8.2. Rejection Matrix Tests

| Initial State | Forbidden Behavior | Expected Result |
| --- | --- | --- |
| `DRAFT` | `markPaid(...)` | `InvalidTransition`, stays `DRAFT`. |
| `DRAFT` | `confirm()` with no line items | `DomainRuleViolation`, stays `DRAFT`. |
| `CONFIRMED` | `addItem(...)` | `InvalidTransition`, preserves existing lines. |
| `CONFIRMED` | `dispatch(...)` | `InvalidTransition`, no tracking code set. |
| `PAID` | `cancel()` | `InvalidTransition`; refund requires separate workflow. |
| `SHIPPED` | `markPaid(...)` | `InvalidTransition`, payment reference not overwritten. |
| `DELIVERED` | `dispatch(...)` | `InvalidTransition`, preserves terminal state. |
| `CANCELED` | `confirm()` | `InvalidTransition`, does not resurrect cancelled order. |

For every failure case, assert **before and after snapshots are equal**, not merely that an exception was thrown. One way to write this:

~~~ts
const draft = Order.draft("order-2", "customer-2");
draft.addItem("book", 1);
const before = draft.snapshot();

assert.throws(() => draft.dispatch("tracking-1"), InvalidTransition);
assert.deepEqual(draft.snapshot(), before);
~~~

### 8.3. Testing Rehydration and Reference-Mutation Protection

~~~ts
const valid = Order.draft("order-3", "customer-3");
valid.addItem("book", 1);
valid.confirm();
const restored = Order.restore(valid.snapshot());
assert.equal(restored.status, "CONFIRMED");

const persisted = valid.snapshot();
assert.throws(
  () => Order.restore({
    ...persisted,
    status: "SHIPPED", // Missing paymentReference and trackingCode
  }),
  DomainRuleViolation,
);

const copy = restored.lines;
// Cannot mutate internal entity state by modifying the returned copy.
(copy as { sku: string; quantity: number }[])[0].quantity = 99;
assert.equal(restored.lines[0].quantity, 1);
~~~

This test assumes `restore` was added to the class as shown in Section 5.3. If an application needs deeper immutability (nested objects), deep-copy or use appropriate immutable value objects.

### 8.4. Testing Use Cases and Persistence

| Target | Appropriate Test | Level |
| --- | --- | --- |
| Entity rejects invalid transitions and preserves old state. | Test each method with valid/invalid states. | Unit/domain. |
| Missing order or wrong owner is never saved. | Fake `OrderStore` counting `saveIfVersion` calls. | Unit/use case. |
| Order is confirmed only after domain conditions hold. | Fake repository checking `confirm()` invocation and output. | Unit/use case. |
| Two requests with the same version cannot both write successfully. | Two competing updates against a real database. | Integration/persistence. |
| Adapter restores snapshots accurately. | Save `DRAFT`, `CONFIRMED`, `PAID`, `SHIPPED` and read back. | Integration/contract. |
| No imports from domain to frameworks/ORMs. | Module dependency check / lint rule. | Architecture. |
| HTTP maps domain errors to proper protocol errors. | Request/response tests. | Adapter. |

Do not use fake-repository tests to conclude that real database transactions or optimistic locking work correctly. Fakes only prove **use-case behavior when ports return assumed outcomes**.

## 9. Common Modeling Mistakes

### 9.1. An Enum Plus a Setter Is Not a State Machine

Having `OrderStatus` while still letting any caller assign status does not guarantee valid transitions. Put guards inside behaviors, close off direct status editing, and test both allowed and forbidden paths.

### 9.2. "Every State Must Be a Subclass"

The **State pattern** with separate classes per state is useful when behavior differs sharply, branching is complex, or new states are added frequently. For a small lifecycle with readable guards, an enum paired with clearly named behaviors is usually simpler.

Choose patterns based on actual complexity, not dogmatic templates. Both approaches must uphold invariants and proper dependency direction.

### 9.3. Validating Only in the Controller

If a controller checks "order must have items before confirmation" and then sets `order.status = "CONFIRMED"`, a CLI or message consumer can bypass that check. The domain must protect core invariants itself; adapters can still validate early for friendly messages.

### 9.4. Confusing Business State with Technical State

`PROCESSING_REQUEST` or `HTTP_RETRYING` may be strictly application/infrastructure state. Conversely, `PAYMENT_PENDING` may be a business state if users, refund policies, or fulfillment workflows depend on it. Ask **"which business behaviors change based on this state?"** before adding it to the entity.

### 9.5. State Transition and Event Publishing Are Not the Same I/O Operation

An entity can record domain events upon transitioning, yet it should never import Kafka, SMTP, or a webhook SDK. Use cases/adapters must ensure entity persistence and message publishing per requirements, such as a transactional outbox. Simply calling `events.push(...)` inside an entity does not guarantee messages reach recipients.

### 9.6. Checking State Without Checking Accompanying Data

A `SHIPPED` order without a tracking code, or a `PAID` order without a payment reference, violates invariants. A useful state machine protects **the combination of state and associated data**, including during rehydration from the database.

### 9.7. Silently Making Every Repeated Event a No-Op

Turning `markPaid` into a silent no-op when already `PAID` can mask a different payment reference or erroneous event. Define **semantic idempotency**: identical processed events return a consistent result; conflicting events receive explicit handling. This decision typically belongs in the use case/port and requires concurrency testing, not just an ignoring `if` inside the entity.

### 9.8. Interdependent States Without Defined Aggregate Boundaries

If order, payment, and shipping live in different systems, a single entity cannot replace cross-service transactions. Decide what is protected **within an aggregate**, what uses eventual consistency, and which use case/workflow coordinates long-running processes.

## 10. Process for Designing an Entity Lifecycle from Requirements

You can follow this sequence:

1. **Choose the entity/aggregate root:** determine identity, lifecycle, and data that must stay consistent together.
2. **Collect requirements using verbs:** "create", "confirm", "pay", "dispatch", "cancel", "complete".
3. **List meaningful states:** keep only states affecting permissions or behavior; name them consistently.
4. **Draw the transition diagram:** identify starting points, terminal states, and forbidden branches.
5. **Build the transition table:** source state, behavior, guards, target state, errors, and guarantees.
6. **List invariants:** what must hold in every possible snapshot, including state-associated metadata.
7. **Design the behavioral API:** omit free setters; validate before mutating; name methods after business intent.
8. **Design rehydration:** restore from persistence without re-firing side effects; validate the snapshot.
9. **Place boundaries:** use cases govern authorization and step sequence, ports describe read/write needs, adapters implement protocols and transactions.
10. **Matrix-test everything:** valid paths, forbidden paths, boundary guards, unchanged state on error, concurrency, and idempotency when required.

When a behavior demands rules outside the entity, re-classify: what is an object invariant, what is a multi-object policy needing a domain service, and what is data fetching / I/O orchestration belonging to the use case.

## 11. Practice Exercises

### Exercise A — Book Loan Contract

A library has loan statuses `REQUESTED`, `APPROVED`, `BORROWED`, `RETURNED`, `REJECTED`. Staff approve requests; once a book copy is handed out, the loan becomes borrowed; returning a book is valid only when currently borrowed.

**Task:** draw the diagram, name the methods, and write at least three invariants.

**Hint:** `approve()` from `REQUESTED` to `APPROVED`; `reject(reason)` from `REQUESTED` to `REJECTED`; `checkOut(copyId)` from `APPROVED` to `BORROWED`; `returnCopy(returnedAt)` from `BORROWED` to `RETURNED`. A `BORROWED` loan must have `copyId`; a `RETURNED` loan must have a valid return timestamp. The use case checks staff permissions and coordinates with inventory.

### Exercise B — Error When Calling a State Transition

An order in `SHIPPED` receives a `cancel()` command from a controller. The controller plans to overwrite status directly to `CANCELED` because the customer has cancellation permissions.

**Task:** explain why both authorization checks and state invariants are needed.

**Hint:** A customer having permission to submit a request does not mean an order may be cancelled in every state. The use case checks access rights; `Order.cancel()` protects state. Once shipped, the system may need a separate return/refund request use case instead of overwriting status.

### Exercise C — Payment Webhook Delivered Twice

A payment provider delivers the same confirmation webhook twice. The first call moves the order from `CONFIRMED` to `PAID`; the second finds it already `PAID`.

**Task:** propose where duplication should be handled.

**Hint:** The adapter verifies signatures and normalizes the event; the use case/port checks processed payment IDs and applies transactions/idempotency; the entity does not blindly ignore every repeated `markPaid` regardless of payment reference. Integration tests confirm two concurrent events do not create duplicate records or post-processing triggers.

### Exercise D — Pending Review and Expired Approval

A loan has statuses `PENDING_REVIEW`, `APPROVED`, `REJECTED`, `EXPIRED`. A new rule requires approval before a deadline.

**Task:** decide which responsibilities belong to the entity, use case, and clock port.

**Hint:** The entity/domain policy can enforce "approve only if before deadline"; the use case reads a trustworthy timestamp from a `Clock` port, verifies reviewer authority, and calls `approve(now)`; the clock adapter provides time. Avoid having the entity read the system clock directly, which makes unit tests depend on wall-clock time.

### Exercise E — Concurrent Dispatch and Cancellation

Two workers both load an order in `CONFIRMED`. Worker A processes cancellation; Worker B processes payment and moves on to dispatch. Both save without checking version.

**Task:** propose required guarantees and how to test them.

**Hint:** The application requests conditional state writes; the adapter uses optimistic locking or suitable transactions. Two competing actions must not both commit based on the same stale state. Integration tests simulate two requests with the same version, then reload state to decide subsequent workflow steps.

## 12. Checklist for Reviewing a Stateful Entity Design

- [ ] States describe business lifecycle and behavior, not mere technical flags.
- [ ] A state diagram and transition table exist with complete guards and terminal states.
- [ ] Every transition has a method named after business intent.
- [ ] The entity exposes no public setters that break invariants.
- [ ] Behaviors check preconditions before mutating; failures leave no partial state.
- [ ] State-associated metadata is validated together (payment, tracking, deadlines...).
- [ ] Snapshot/rehydration creates no shortcuts to alter status against policy.
- [ ] Use cases own authorization, trusted data sources, and execution ordering.
- [ ] Entities/domain do not depend on controllers, ORMs, frameworks, or external SDKs.
- [ ] Write ports express concurrency requirements; adapters satisfy them atomically.
- [ ] Duplicate events, timeouts, and retries have defined semantics where the business requires them.
- [ ] Unit tests cover valid paths, invalid paths, guards, and unchanged state on error; integration tests protect real concurrency.

## Conclusion

Good state modeling starts with **the language of the business**: where is the object in its lifecycle, what action does the user want to perform, which conditions must hold, and what must remain true afterward? Behaviors such as `confirm()`, `markPaid()`, `dispatch()`, or `cancel()` make those rules far clearer than a generic status setter.

In Clean Architecture, entities own **their own invariants and state transitions**, use cases own **context and action sequencing**, ports/adapters own **contracts and I/O mechanisms**, and the composition root wires them together. This division keeps business rules protected across every entry channel, testable without frameworks, and resilient to technology changes without rewriting object lifecycles.
