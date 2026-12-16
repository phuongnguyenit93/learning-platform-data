# Separating Business Decisions from Reads, Writes, and Side Effects

> **Chapter:** Separating Data and Processing  
> **Module:** DATA_ORIENTED_PROGRAMMING

When implementing a feature, we often put condition checks, database queries, calculations, result writes, and external service calls inside the same function. This approach can feel convenient at first, but later on a minor change in a business rule easily forces edits to data-access code, rewritten test suites, or more complicated network error handling.

In **Data-Oriented Programming (DOP)**, data and data contracts are expressed explicitly, mutable state is kept under control, and processing is organized as clear transformations. A direct application of that mindset is **separating business decisions from performing reads/writes and side effects**.

This lesson focuses on that separation. Topics like memory locality, ECS, batch processing, or SIMD fall under the broader scope of the module; they can be combined with the design taught here, but they do not replace the need to manage side effects and guarantee business correctness.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business decisions**, **I/O**, and **side effects** within a real processing flow.
2. Write decision functions that accept input data and return explicit results without accessing external resources or mutating shared state.
3. Organize a thin orchestration layer to read data, invoke decision functions, and execute permitted changes.
4. Clearly describe scenarios involving failed saves, concurrent updates, duplicate external service calls, and at-least-once event processing.
5. Evaluate when this separation is worth applying, as well as its limits and design trade-offs.

## 2. Three Kinds of Work Often Mixed in One Function

Consider a **shipping request** feature in an e-commerce system. The system needs to verify that an order is paid, has items, and has a valid address, then record the shipping request and send details to the shipping carrier.

A naive version might be written like this:

```typescript
async function requestShipping(orderId: string) {
  const order = await database.findOrder(orderId);

  if (order.paymentStatus !== "paid") {
    throw new Error("Order is not paid");
  }

  const shipment = await carrier.createShipment({
    orderId: order.id,
    address: order.address,
  });

  order.shippingStatus = "requested";
  order.carrierReference = shipment.reference;

  await database.saveOrder(order);
  return shipment;
}
```

*The snippet above illustrates a risky design, not a recommended implementation.*

That function performs three groups of responsibilities simultaneously:

| Work category | Example in shipping flow | Key property |
| --- | --- | --- |
| **Business decision** | "Is this order eligible to request shipping?" | Based on domain rules and known data. |
| **Reads/Writes (I/O)** | Reading the order from the database, saving the updated order | Has latency, can fail, depends on out-of-process resources. |
| **Other side effects** | Calling the carrier, logging, sending emails, emitting notifications | Changes observable state outside the return value. |

I/O is usually a form of interaction with observable effects; "reads/writes and side effects" in the title emphasizes **both data access and other external effects**. A protocol-level read operation does not mutate data, yet it still depends on state outside the function, can fail, and can yield results that vary over time.

### 2.1. Potential Failures of a Mixed Design

**What if the carrier accepts the request successfully, but saving to the database fails?** The system may have created a real waybill while the internal order still holds an unrequested status. The user clicks again and the program sends another request, resulting in two shipments for one order.

**What if the function runs twice concurrently?** Both calls may read `shippingStatus = "new"` before either writes the result. The initial condition check does not prevent both from calling the carrier.

**What if we need to test a new rule?** To find out "is a refunded order rejected from shipping?", a test must set up a fake database and mock the carrier service even though the rule itself depends on only a few data fields.

**What if we need to recompute a decision from a historical record?** The decision part depends on the current state of the database and external services, making it hard to reproduce the exact inputs that led to an old decision.

The common root of these issues is that **deciding "whether to do it" and actually "doing it" are tangled together**.

## 3. A Crucial Boundary: Decisions, Data, and Effects

### 3.1. A Decision Function Is a Transformation with Clear Inputs

An ideal decision function takes the form:

```text
decide(currentState, command, policyFacts)
    → Accepted(nextState, intentions)
    or
    → Rejected(reason)
```

Where:

- `currentState` is the business state at a defined point in time.
- `command` describes what the user or system **wants to do**.
- `policyFacts` (if needed) are facts or policies retrieved externally and passed explicitly into the function.
- `nextState` is the intended state **after** the decision is accepted.
- `intentions` are **descriptions of actions to perform**, such as an event to send to a shipping service; on their own, they are still just data.
- `reason` is the business rejection reason.

A decision function **does not read databases, send emails, access the network, write logs, or mutate input objects**. Given the same inputs, it produces the same decision.

### 3.2. Why Pass Time and Random Data In?

A rule such as "allow order cancellation within 30 minutes" should not call `Date.now()` mid-decision if reproducible results are desired. Instead, the orchestration layer reads the clock once and passes that value in:

```typescript
type CancellationInput = Readonly<{
  createdAtMs: number;
  nowMs: number;
  hasShipped: boolean;
}>;

function canCancel(input: CancellationInput): boolean {
  const elapsed = input.nowMs - input.createdAtMs;
  return (
    !input.hasShipped &&
    elapsed >= 0 &&
    elapsed <= 30 * 60 * 1000
  );
}
```

Similarly, if the domain needs a unique ID or a result from a pricing engine, that ID or value should be supplied through explicit inputs. **Reading clocks, generating random numbers, and querying external services** belong to the orchestrator or replaceable dependency ports.

Note: time and monetary data must have **explicit units and contracts**; passing them into a function does not by itself prove they are accurate or trustworthy.

### 3.3. Pure Functions and "Few Side Effects" Are Not Quite the Same

A **pure function** produces no observable side effects and always returns the same output for the same input. A function that makes no network calls yet mutates a passed-in array is still impure. Conversely, a function that only reads configuration from a global variable might not mutate anything, yet its output depends on hidden data so it is not deterministic with respect to its parameters.

Business functions do not have to be strictly pure across the entire system. We aim to build a **decision core that is as deterministic and testable as possible**, surrounded by an orchestration layer responsible for real-world effects.

## 4. A Running Example: The Shipping Request Decision

We will rebuild the shipping feature in two layers: the **decision core** and the **I/O orchestration layer**.

The rules in this example are **deliberately scoped**:

1. Only orders with `paymentStatus = "paid"` may request shipping.
2. Only orders that have never requested shipping are eligible.
3. The order must have at least one line item with a positive quantity and a valid shipping address with minimum required fields.
4. When the request is accepted, the status changes from `new` to `requested` and a `ShippingRequested` event is created.
5. `requested` means **the intent to send a request** has been recorded, not that the carrier has accepted or delivered the package.

In a real system, you might also need to check inventory, cancelled orders, finalized payments, geographic restrictions, fraud policies, and many other rules. This example only illustrates how to **draw design boundaries**, not define a complete shipping workflow.

### 4.1. Data Model and Business Command

```typescript
type PaymentStatus = "pending" | "paid" | "refunded";
type ShippingStatus = "new" | "requested" | "shipped";

type Address = Readonly<{
  recipient: string;
  line1: string;
  city: string;
}>;

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  version: number;
  paymentStatus: PaymentStatus;
  shippingStatus: ShippingStatus;
  address: Address | null;
  lines: readonly OrderLine[];
}>;

type RequestShipping = Readonly<{
  orderId: string;
  requestId: string;
  requestedAt: string; // ISO 8601, validated at boundary
}>;
```

There are three notable design decisions:

- **Explicit contracts:** each status uses a finite set of values instead of arbitrary strings.
- **Inputs treated as read-only:** `Readonly` and `readonly` help catch certain mutations at type-check time.
- **Request ID and timestamp provided externally:** the decision function does not generate IDs or query the system clock.

`Readonly` in TypeScript only enforces constraints at the type level and does not freeze objects at runtime. JSON data from APIs/databases must still be **validated at runtime**, including the validity of `requestId`, `requestedAt`, `version`, and item quantities.

### 4.2. A Result Type That Explicitly Expresses Acceptance and Rejection

Instead of returning a boolean and forcing callers to guess the failure reason, the function can return a **discriminated union**:

```typescript
type RejectionReason =
  | "wrong_order"
  | "not_paid"
  | "shipping_already_started"
  | "missing_address"
  | "invalid_lines";

type ShippingRequested = Readonly<{
  type: "ShippingRequested";
  eventId: string;
  orderId: string;
  requestId: string;
  requestedAt: string;
  address: Address;
}>;

type Decision =
  | Readonly<{
      kind: "rejected";
      reason: RejectionReason;
    }>
  | Readonly<{
      kind: "accepted";
      nextOrder: Order;
      events: readonly ShippingRequested[];
    }>;
```

An accepted result has two distinct parts: the **intended next state** and the **intended events**. No network request occurs merely because a `ShippingRequested` object was constructed.

### 4.3. A Decision Function Without External System Access

```typescript
function decideRequestShipping(
  order: Order,
  command: RequestShipping
): Decision {
  if (order.id !== command.orderId) {
    return { kind: "rejected", reason: "wrong_order" };
  }

  if (order.paymentStatus !== "paid") {
    return { kind: "rejected", reason: "not_paid" };
  }

  if (order.shippingStatus !== "new") {
    return {
      kind: "rejected",
      reason: "shipping_already_started",
    };
  }

  const address = order.address;
  if (
    address === null ||
    address.recipient.trim() === "" ||
    address.line1.trim() === "" ||
    address.city.trim() === ""
  ) {
    return { kind: "rejected", reason: "missing_address" };
  }

  if (
    order.lines.length === 0 ||
    order.lines.some(
      (line) => line.sku.trim() === "" ||
                !Number.isInteger(line.quantity) ||
                line.quantity <= 0
    )
  ) {
    return { kind: "rejected", reason: "invalid_lines" };
  }

  const nextOrder: Order = {
    ...order,
    shippingStatus: "requested",
    version: order.version + 1,
  };

  const event: ShippingRequested = {
    type: "ShippingRequested",
    eventId: "ship:" + command.requestId,
    orderId: order.id,
    requestId: command.requestId,
    requestedAt: command.requestedAt,
    address,
  };

  return {
    kind: "accepted",
    nextOrder,
    events: [event],
  };
}
```

The decision logic has these properties:

- Does not use `await`, `fetch`, `Date.now()`, databases, or gateways.
- Does not assign `order.shippingStatus = ...` on the original object; the next state is a new object.
- Uses a result type so callers distinguish every case without relying on exception messages.
- Creates an **event description** from inputs, allowing tests to verify both the next state and intended events.
- Given the same `order` and `command`, the result stays the same. This assumes input data is not concurrently mutated by other parties.

`eventId` in the example is derived from `requestId`. To use it safely, the ingestion boundary must ensure `requestId` is valid and **unique within the agreed scope**, while reusing that same ID on retries of the same request. String ID stability alone **is not enough** to enforce idempotency; deduplication must also be guaranteed at the storage layer and effect consumers.

## 5. Orchestration Layer: Load State, Request Decision, Persist Result

The orchestration part is often called an **application service**, **use-case handler**, or **imperative shell**. It is responsible for connecting external systems with the decision core.

### 5.1. Defining the Data Access Port

```typescript
interface OrderStore {
  load(orderId: string): Promise<Order | null>;

  saveAndEnqueue(
    expectedVersion: number,
    nextOrder: Order,
    events: readonly ShippingRequested[]
  ): Promise<"saved" | "conflict">;
}

type HandleResult =
  | { kind: "accepted"; version: number }
  | { kind: "rejected"; reason: RejectionReason }
  | { kind: "not_found" }
  | { kind: "conflict" };
```

`OrderStore` is a **contract**, not a specific database. An implementation might use PostgreSQL, another database engine, or an in-memory fake in tests. Here, `saveAndEnqueue` must guarantee a critical condition: **persist the order state and append the event to the outbox within the same atomic transaction**, conditioned on the current order version matching `expectedVersion`.

If `saveAndEnqueue` is implemented as two independent operations, the system once again risks saving the order while losing the event or vice versa. A method name cannot create atomicity on its own; this is a mandatory clause of the implementation contract.

### 5.2. Orchestrating a Request

```typescript
async function handleShippingRequest(
  command: RequestShipping,
  store: OrderStore
): Promise<HandleResult> {
  const order = await store.load(command.orderId);
  if (order === null) {
    return { kind: "not_found" };
  }

  const decision = decideRequestShipping(order, command);

  if (decision.kind === "rejected") {
    return {
      kind: "rejected",
      reason: decision.reason,
    };
  }

  const saved = await store.saveAndEnqueue(
    order.version,
    decision.nextOrder,
    decision.events
  );

  if (saved === "conflict") {
    return { kind: "conflict" };
  }

  return {
    kind: "accepted",
    version: decision.nextOrder.version,
  };
}
```

The orchestrator function has bounded responsibilities:

1. Load current data from the store.
2. Call the decision function with the data and command.
3. Return clearly if business rules reject it.
4. When the decision is accepted, write the new state together with intended events **in a version-checked transaction**.
5. Return the save result or conflict, letting the API layer decide HTTP status codes and retry policies.

The code intentionally contains no direct call to the shipping carrier. That call is performed by another component reading events persisted to the outbox, following the reliability rules described next.

**Input boundary:** `handleShippingRequest` assumes `command` has been validated by the HTTP adapter or message consumer. Casting JSON to a TypeScript type via type assertions is not data validation; parsing, length checks, `requestId` validation, and timestamp format checks must happen before calling the function.

### 5.3. Processing Flow Diagram

```mermaid
flowchart TD
    A["HTTP or queue: receive request"] --> B["Parse and validate input contract"]
    B --> C["OrderStore.load (I/O)"]
    C --> D{"Order exists?"}
    D -->|No| R["Return not_found"]
    D -->|Yes| E["decideRequestShipping (pure decision)"]
    E --> F{"Decision?"}
    F -->|Rejected| X["Return reason"]
    F -->|Accepted| G["saveAndEnqueue: conditional order + outbox write"]
    G --> H{"Transaction succeeded?"}
    H -->|No| K["Return conflict / handle by policy"]
    H -->|Yes| I["Return accepted"]
    G -. "Outbox persisted in transaction" .-> J["Outbox worker"]
    J --> L["Call carrier API (I/O)"]
    L --> M["Save result / update status"]
```

The boundary worth remembering sits between **the "decide" block** and the external access blocks. Testing the logic for "when shipping can be requested" does not require starting a database or creating real shipments.

## 6. Separating Decisions Improves Error Handling, But Isn't Enough for Distributed Systems

Separation brings clarity and active control over each effect. However, it **does not automatically eliminate** network failures, data races, or external services receiving duplicate requests.

### 6.1. When Data Writes Contend

Suppose two requests simultaneously read an order at `version = 12` and both receive the decision "allowed to ship." If both write unconditionally, both could trigger outgoing requests.

One safeguard is **optimistic concurrency control**:

```text
Call A reads order version = 12
Call B reads order version = 12

A decides → nextOrder.version = 13
B decides → nextOrder.version = 13

A: UPDATE ... WHERE id = ? AND version = 12
   → updates 1 row, writes outbox, COMMIT

B: UPDATE ... WHERE id = ? AND version = 12
   → updates 0 rows, ROLLBACK, reports conflict
```

All order and outbox writes described here must occur **inside the same transaction**. On conflict, the application may re-read and re-run the decision function, but only after defining the business policy for retries. **Never** proceed to dispatch effects based on a decision computed from a stale version.

Incrementing `version` inside the pure function remains safe because it is an **intended value**; authority to accept that value belongs to the version-checked write operation.

### 6.2. When the Database Succeeds but the Application Misses the Response

A transaction may COMMIT, yet the network connection drops before the application receives the result. The caller does not know for sure whether the operation succeeded and may resend the same command.

A system that wants **proper retry handling** needs to store an idempotency key—such as `requestId`—alongside the status or outcome of the processed request under an appropriate unique constraint. When receiving the same key and same request payload again, the system can return the stored result instead of creating a new shipping request.

The handler example in section 5 does not yet implement lookup by that key: if retried after the first attempt saved, it may return `shipping_already_started`. That behavior is testable, yet **it is not a complete idempotent API contract**. A production system must explicitly define how to respond and how to handle **same key with a different payload**.

### 6.3. What Does Transactional Outbox Solve?

A **transactional outbox** stores the "intent to publish an event" in the same transaction that updates business data. After COMMIT, a worker reads unsent events and delivers them to the target system.

It protects against this failure mode:

```text
Order saved successfully
→ application crashes before sending message
→ message is lost completely
```

However, an outbox typically provides **at-least-once** delivery, not exactly-once:

```text
Worker sends event successfully
→ worker crashes before marking as sent
→ worker restarts and sends the event again
```

Therefore, **the receiver must handle duplicates** using a stable key, such as `eventId` or an idempotency key accepted by the carrier. If the external service does not support idempotency, you may need status lookup, reconciliation, or manual recovery procedures to avoid creating duplicate shipments.

Do not set `shippingStatus = "shipped"` as soon as the event is added to the outbox. Carrier acknowledgment, waybill creation, and final delivery are **distinct business events** and should have corresponding statuses and update rules.

### 6.4. Not Every Effect Can Be Rolled Back

A payment gateway call can transfer money, an email can reach a recipient, and a webhook can trigger external actions. A database rollback **cannot undo** those effects.

For multi-step workflows, systems often need intermediate states, controlled retries, *compensating actions*, or sagas. The goal of separating decisions and effects is to make these risks **explicit in the orchestration layer** so they are handled according to defined policies.

## 7. Testing the Decision Core Independently of I/O

The most immediate benefit of this separation is **testing rules with concrete data**. With `decideRequestShipping`, we can verify many cases without mocking a database or gateway.

### 7.1. An Accepted Test Case

```typescript
import { strict as assert } from "node:assert";

const paidOrder: Order = {
  id: "O-42",
  version: 7,
  paymentStatus: "paid",
  shippingStatus: "new",
  address: {
    recipient: "Lan",
    line1: "12 Street No. 1",
    city: "Da Nang",
  },
  lines: [{ sku: "BOOK-1", quantity: 2 }],
};

const command: RequestShipping = {
  orderId: "O-42",
  requestId: "request-0001",
  requestedAt: "2026-12-01T08:00:00.000Z",
};

const first = decideRequestShipping(paidOrder, command);
const second = decideRequestShipping(paidOrder, command);

assert.deepEqual(first, second); // same input → same output
assert.equal(paidOrder.shippingStatus, "new"); // not mutated

assert.equal(first.kind, "accepted");
if (first.kind === "accepted") {
  assert.equal(first.nextOrder.shippingStatus, "requested");
  assert.equal(first.nextOrder.version, 8);
  assert.equal(first.events[0].eventId, "ship:request-0001");
}
```

This test demonstrates **determinism**, **non-mutation of inputs**, and **output correctness**. For a real system, you should also test missing addresses, invalid quantities, refunded status, and already-existing shipping requests.

### 7.2. A Rejected Test Case

```typescript
const unpaidOrder: Order = {
  ...paidOrder,
  paymentStatus: "pending",
};

const result = decideRequestShipping(unpaidOrder, command);

assert.deepEqual(result, {
  kind: "rejected",
  reason: "not_paid",
});
```

No shipment is created because the decision function **has no capability** to call the shipping service. This is a structural advantage: dependencies on external systems remain in the layer responsible for them.

### 7.3. How Is Testing the Orchestration Layer Different?

The orchestration layer still needs integration or contract tests at critical points:

- Does `load` return the right record when missing, when connection errors occur, or when stale versions exist?
- Does `saveAndEnqueue` actually check `expectedVersion` and persist order + outbox **atomically**?
- When the transaction fails, is it true that no shipping event is handed to the worker?
- When a message is delivered twice, does the consumer deduplicate or handle duplicates according to policy?
- When the application restarts, does the outbox continue processing remaining events?

Fake ports can be used in handler unit tests to verify orchestration flow; however, **mocks do not prove atomicity or locking mechanisms of a real database**. Those guarantees must be tested at an appropriate integration level.

## 8. Distinguishing Commands, Events, and Effects

Three concepts look similar but carry different meanings:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Command** | `RequestShipping` | A party **requests** the system to consider performing an action. Commands can be rejected. |
| **Domain event** | `ShippingRequested` | Records a **business fact** accepted/recorded by the system. |
| **Side effect** | Sending a request to the carrier | An **actual action** that modifies or depends on the world outside the function. |

This lesson's example treats `ShippingRequested` solely as the fact **"the system accepted the request and recorded shipping intent"** after the transaction COMMITs. It does **not** assert that the carrier has created a waybill. Event names and meanings must be interpreted consistently by consuming systems.

An object describing "send an email" or "send a webhook" is merely **data** while inside the result of a pure function. It becomes a side effect when the outer layer actually invokes the email or webhook service.

This is a useful design principle: **decisions produce data describing what must be done; the I/O layer decides how to execute, track, and recover that work**.

## 9. Practical Boundaries and Architectural Choices

### 9.1. Functional Core, Imperative Shell

This organization is commonly called **functional core, imperative shell**:

- **Functional core:** calculation functions, policy evaluation, state transitions, and producing intended results.
- **Imperative shell:** reads/writes, clocks, network, logs, transactions, retries, observability, and orchestration.

This separation pairs well with **ports and adapters (hexagonal architecture)**: the core depends on data contracts or interfaces; adapters provide concrete implementations. Still, these are **complementary ideas**, not synonyms. A system with ports/adapters can still mix business logic and side effects inside the same service if boundaries are not kept clear.

### 9.2. When Should Separating Decisions Be Prioritized?

This design is especially valuable when:

- Business rules have many branches, change often, and require testing numerous cases.
- A decision can trigger external effects such as transferring money, sending notifications, or creating shipments.
- The system requires retries, consistency, auditing, and the ability to replay a decision from stored data.
- The same decision logic must serve HTTP, scheduled jobs, event handlers, or simulations.
- You want to swap databases or gateways without rewriting business rules.

For a small app that just reads a record and displays it, introducing many layers and interfaces upfront can raise code-reading overhead. In that case, simply keep calculation functions separate and place I/O access in easily recognizable locations. **Architectural complexity should be proportional to the actual complexity and risk of the feature.**

### 9.3. Must Data Mutation Be Eliminated Completely?

No. In a job processing millions of elements, updating a `TypedArray` in place within memory owned by a single task can be more efficient than creating copies for every element. Techniques like **SoA, batch processing, and SIMD** can be used inside a tightly managed computation step.

The boundary worth protecting is **ownership and the scope of side effects**. An optimization loop with internal mutation can still sit behind a clean interface without mutating other components' data outside the contract. When the same memory region is shared concurrently, synchronization or proper ownership-transfer design is still required.

### 9.4. Should Every Small Change Emit an Event?

No. If a change stays within a single transaction of one database and no event publication is needed, a decision function returning `nextState` may suffice. If the feature needs to trigger external services or multiple systems must react, the **event/outbox** pattern is worth considering.

Do not turn every ordinary function call into a queue or message bus just to be "data-oriented." Every added mechanism brings operational, observability, and error-handling overhead.

## 10. Common Design Mistakes

### 10.1. Hiding I/O Inside a Function Named Like a Calculation

```typescript
async function calculateShippingPrice(order: Order) {
  const zone = await shippingApi.lookupZone(order.address);
  return zone.price;
}
```

The name `calculateShippingPrice` suggests a local calculation, yet the function depends on an external API. If reproducible shipping-rate rules are needed, separate **fetching the tariff or shipping zone** into an I/O step, then pass those facts into `calculatePrice(orderFacts, tariff)`. However, rate facts can change over time and must be tied to the applicable version/policy so historical results remain meaningful.

### 10.2. Producing New State but Ignoring the Result

```typescript
const decision = decideRequestShipping(order, command);

// Broken flow: state and outbox have not been persisted yet.
// Calling the carrier right here still risks creating duplicates.
await carrier.createShipment({ orderId: order.id });
```

An accepted decision **does not mean** effects are ready to fire directly. You must finalize the persistence step, ensure consistency, and manage external service call risks.

### 10.3. Confusing Determinism with Correctness

A function that always returns the same output for the same input can still be **wrong for the domain** if facts are missing, inputs are fake, or outdated rules are applied. Therefore, validate input contracts, policy facts, scenario tests, and rule effective dates.

### 10.4. Assuming Static Types Validate JSON

```typescript
const order = JSON.parse(rawText) as Order;
```

The `as Order` cast only tells the TypeScript checker about the author's assumption. It **does not verify** `paymentStatus`, `version`, `address`, or `lines` at runtime. Adapters must use parse/validate functions or a suitable schema library to catch malformed data.

### 10.5. Using a Database Transaction to "Protect" External APIs

You cannot assume a database transaction synchronizes with a carrier, email provider, or payment gateway. Holding a transaction open while making network calls increases lock duration and still fails to provide atomicity across two systems. Choose outbox, idempotency, reconciliation, and recovery designs tailored to the type of side effect.

## 11. Workflow for Applying This to an Existing Feature

When refactoring a business flow that mixes I/O and decisions, you can follow these steps:

1. **Trace the current data path:** where inputs arrive from, which tables are read, which conditions are checked, which APIs are called, and what is written.
2. **State the invariants:** for example, "a valid shipping request is accepted only if the order is paid," "never create the same shipment twice for one intent."
3. **Select inputs needed for the decision:** current state, command, policy facts, time, and pre-fetched lookup values.
4. **Create an explicit result type:** accepted/rejected, rejection reasons, next state, and events or intentions to persist.
5. **Move rules into a no-I/O function:** test business scenarios without depending on external resources.
6. **Place I/O in the orchestration layer:** read first, evaluate decision, write transactionally with conflict checks, then handle external effects appropriately.
7. **Test real boundaries:** concurrent conflicts, failures before/after COMMIT, duplicate messages, worker restarts, stale data.
8. **Measure costs and observe:** query counts, end-to-end latency, retry frequency, outbox backlog size, external error rates, and traceability.

You do not have to rewrite the whole application at once. Pick **one decision that frequently causes bugs or is hard to test**, extract it, and keep calling contracts clear. Expand only after boundaries and costs are verified.

## 12. Practice Exercises

### Exercise 1: Grouping Responsibilities

Given a function that sequentially executes: read customer limit, fetch today's exchange rate, check balance, decide whether to allow a money transfer, record the transaction, and send an SMS.

**Task:** Divide the steps into **gathering facts**, **making a decision**, and **executing side effects**. Identify which facts must be passed explicitly into the decision function.

**Hint:** The limit, chosen exchange rate, and account state are decision inputs; fetching those facts is I/O. Recording the transaction and sending the SMS are effects. Money transfers also require atomicity mechanisms, concurrency control, and financial safety policies, and cannot rely solely on a pure function's output.

### Exercise 2: Designing a Pure Function's Output

Write the signature for `decideCancelOrder(order, command, nowMs)`. Assume cancellation is only allowed for unshipped, unrefunded orders within 30 minutes of creation.

**Task:** The result must clearly describe rejection reasons or the next state along with an `OrderCancelled` event; do not call the database, clock, or shipping service inside the decision function.

**Hint:** Pass `nowMs` from outside; validate timestamp inputs; return one of two branches `{ kind: "rejected", reason }` or `{ kind: "accepted", nextOrder, events }`. Determine explicitly whether cancelling an order should emit a refund command based on payment status and specific business policy.

### Exercise 3: Evaluating Retry Safety

A worker reads the `ShippingRequested` event, calls the shipment creation API, and then marks the event "sent." The worker crashes **after** the carrier API returns success but **before** marking the event.

**Task:** Predict what happens when the worker restarts and propose ways to reduce risk.

**Hint:** The event may be re-sent, leading to duplicate shipments if the receiver lacks idempotency. You need a stable request key, duplicate-handling contracts on the receiver, storing results, status lookups, or reconciliation when the external outcome is uncertain.

### Exercise 4: Finding the Right Boundary

An internal app has only 20 configuration records, a toggle switch, and a single write operation. Should you immediately add a message bus, transactional outbox, and three layers of interfaces?

**Hint:** Analyze real needs: are there multiple concurrent update sources, external effects needing retries, and high auditing requirements? A function computing the new state, one checked write operation, and a clear test may be all you need. Contract clarity matters more than the number of architectural layers.

## 13. Key Takeaways

**Business decisions** answer the question *"given the current data and rules, what should the system accept and what is the intended state?"*. The **orchestration layer** answers *"which data must be fetched, how should changes be persisted, which effects should run, and how are errors handled?"*.

This separation makes logic easier to test, easier to reproduce, and independent of how databases or external services are wired. It also exposes exactly where transactions, optimistic concurrency, idempotency, outboxes, and recovery mechanisms belong. No pure function alone guarantees safety for an entire distributed system; correctness emerges when **explicit decisions** are paired with **contracted execution and proper control mechanisms**.
