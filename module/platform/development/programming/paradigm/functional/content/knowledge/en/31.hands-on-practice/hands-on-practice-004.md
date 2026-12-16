# Modeling Order Workflows with Sum Types and State Transitions

An order is not just a record with an ID, a total amount, and a string status field. It moves through **rule-governed stages**: newly created, placed, payment recorded, handed over to shipping, delivered successfully, or cancelled. At each stage, the valid actions, required data, and side effects to execute **differ**.

If everything is stored in one object with multiple booleans such as **isPaid, isShipped, isCancelled**, the system can accidentally construct states like "shipped but never placed," "cancelled yet still shipped," or "paid with no transaction reference." Such combinations are very hard to prevent with scattered `if` statements.

This hands-on exercise models the workflow using **sum types** (*tagged unions*) and a **pure state transition function**. Sum types explicitly enumerate the possible stages; the state transition function centralizes precondition checks and returns either a **new state** or a **typed error**, instead of mutating an old object and sneaking in calls to a database or payment gateway.

This is a practical exercise in the **Hands-on Practice** chapter of the **FUNCTIONAL_PROGRAMMING** module: applying **pure functions, immutability, higher-order functions, composition, data modeling, and side-effect control** to a domain problem. Main examples use **TypeScript with discriminated unions** and **Java 17+ with sealed interfaces and records**. A closing section explains how to apply the same thinking in Java 8, along with trade-offs around exhaustiveness checking.

**Example scope:** this is a training model for **one order, one payment, and one shipment**. Production systems may require split orders, multiple payments, refunds, re-delivery, returns, partial fulfillment, inventory holds, and richer policies. Those capabilities are not assumed to exist automatically in this model.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **sum types** from **product types** and explain why combining them restricts representation to valid states.
2. Enumerate stages and design a **state transition table** for an order workflow.
3. Separate **Command**, **State**, **Domain Event**, and **Transition Result** into types with clear responsibilities.
4. Implement a **reducer** taking current state, command, and fixed contextual data, returning a new state or error without I/O.
5. Use **discriminated unions** and **exhaustiveness checks** in TypeScript, and sealed interfaces and records in Java 17+.
6. Test invariants, timestamps, ordering, duplicates, and invalid actions without waiting on networks or mutating system clocks.
7. Separate **functional core / imperative shell**: the core decides; the shell verifies event sources, persists data, handles concurrency, calls payment gateways, and manages an outbox.
8. Distinguish business transition rejections from network, timeout, and transaction-conflict failures.
9. Recognize the limits of type systems: types reduce illegal states, but do not replace runtime validation, authentication, and transaction design.
10. Extend a state machine safely when refunds, partial shipments, or multi-step cancellations appear.

## 1. Business Specification and Exact Scope

Suppose a store has the workflow:

~~~text
Create draft order
  -> Place order
  -> Record payment
  -> Hand over to carrier
  -> Confirm delivery

Cancellation is permitted before payment is recorded:
  Draft  -> Cancelled
  Placed -> Cancelled
~~~

We intentionally **disallow direct cancellation** once an order is Paid. If money must be returned after payment, that is a **separate refund workflow**, not simply assigning a Cancelled status and pretending the refund happened.

### 1.1. States to Distinguish

| State | Business Meaning | Required Additional Data |
| --- | --- | --- |
| **Draft** | Order is being prepared | Valid line items |
| **Placed** | Order placement confirmed | Placed timestamp |
| **Paid** | Payment event verified | Transaction reference, payment timestamp, prior Placed data |
| **Shipped** | Handed over to carrier | Tracking code, dispatch timestamp, prior Paid data |
| **Delivered** | Delivery confirmed | Delivery timestamp, prior Shipped data |
| **Cancelled** | Cancelled prior to payment | Reason, cancellation timestamp, prior stage before cancellation |

**Delivered** and **Cancelled** are terminal states in this simplified version. That does not mean a delivered real-world order cannot be refunded or returned; it simply means post-delivery workflows are not placed inside this same state machine.

### 1.2. Business Rules Fixed for This Exercise

- An order has a **non-blank orderId**, at least one line item, non-blank SKU, positive integer quantity, and non-negative unit price.
- All prices use the **minor units** of a single unified currency. Calculations use sufficiently wide integers and detect overflow.
- **Draft → Placed** upon receiving a placement command.
- **Placed → Paid** only after the I/O layer has verified the payment transaction notice and matching amount; the core never calls a payment gateway directly.
- **Paid → Shipped** when a trusted tracking code is present.
- **Shipped → Delivered** upon valid delivery confirmation.
- **Draft/Placed → Cancelled** with a valid reason.
- A subsequent step's timestamp cannot be earlier than the immediately preceding step's timestamp.
- Each successful transition increments **version** by exactly one.
- Invalid commands or wrong stages return **Rejected** without mutating the prior Order.

These rules are **intentional assumptions**. In real business applications, a product owner must confirm them; never treat them as universal e-commerce law.

### 1.3. State Machine Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Placed: PlaceOrder
    Draft --> Cancelled: CancelOrder
    Placed --> Paid: RecordPayment
    Placed --> Cancelled: CancelOrder
    Paid --> Shipped: DispatchOrder
    Shipped --> Delivered: ConfirmDelivery
    Delivered --> [*]
    Cancelled --> [*]
~~~

Read this diagram as a **state specification**, not an executable program. It does not yet specify which data is validated, who writes to the database, what calls go to the payment gateway, or how concurrent updates are prevented. Those details live in the types and functions that follow.

## 2. Sum Types and Product Types: Eliminating Nonsense Combinations

### 2.1. Product Type: "Has All Fields Simultaneously"

A record containing product code, quantity, and unit price:

~~~typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;
~~~

An OrderLine holds **sku AND quantity AND unitPriceMinor**. If each field has a, b, and c valid possibilities respectively, the theoretical combinations of the product type are approximately **a × b × c** (assuming finite, independent domains).

Key point: product types clarify which data **must coexist simultaneously**, while dynamic rules like quantity > 0 and safe integer bounds still need validation.

### 2.2. Sum Type: "Exactly One of the Variants"

~~~typescript
type Stage =
  | Readonly<{ kind: "Draft" }>
  | Readonly<{
      kind: "Placed";
      placedAt: string;
    }>
  | Readonly<{
      kind: "Paid";
      placedAt: string;
      paidAt: string;
      paymentRef: string;
    }>;
~~~

A Stage is **Draft OR Placed OR Paid**. The **kind** field is a *discriminant/tag* telling both the compiler and human reader which variant is active.

If the variants carry a, b, and c valid values respectively, the total cases of the sum type are roughly **a + b + c**, rather than multiplying them like independent fields.

**Sum types usually contain product types**: each branch of Stage has its own set of fields. This combines **OR across stages** with **AND across required data within a stage**.

### 2.3. Why Multiple Booleans Are Dangerous

~~~typescript
type FragileStatus = {
  isPlaced: boolean;
  isPaid: boolean;
  isShipped: boolean;
  isCancelled: boolean;
};
~~~

Four booleans create **2^4 = 16** theoretical combinations. Yet the business wants only a handful of meaningful stages. Combinations like:

~~~typescript
const impossible: FragileStatus = {
  isPlaced: false,
  isPaid: false,
  isShipped: true,
  isCancelled: true
};
~~~

remain completely type-valid. Every function must then defensively ask "what if shipped and cancelled are both true?". Converting to **a union of variants** eliminates many nonsensical combinations at the data-structure level.

### 2.4. Conditional Optional Fields Signal a Sum Type Candidate

~~~typescript
type FragileOrder = {
  status: string;
  paymentRef?: string;
  trackingId?: string;
  cancellationReason?: string;
};
~~~

Here there is no guarantee that Paid carries paymentRef, or that Shipped carries trackingId. A sum type where the Paid variant requires paymentRef and the Shipped variant requires trackingId narrows the state space.

### 2.5. "Make Illegal States Unrepresentable" Is a Goal, Not Magic

A type system can forbid constructing a Paid variant missing paymentRef **in properly type-checked code**. Yet it cannot automatically verify:

- Whether paymentRef is blank or forged.
- Whether JSON from the network actually conforms to the TypeScript type.
- Whether paidAt precedes placedAt.
- Whether a paymentRef was already used for another order.
- Whether two requests updating the same version overwrite each other.
- Whether the transaction was confirmed by a trusted source.

Hence you still need **runtime validation**, transition rules, and transaction boundaries alongside the type model.

## 3. Separating State, Command, Event, and Result

An understandable state machine typically separates four concepts:

| Concept | Question Answered | Examples |
| --- | --- | --- |
| **State** | Where is the order right now? | Placed, Paid |
| **Command** | What is someone requesting? | RecordPayment, DispatchOrder |
| **Domain Event** | Once accepted, what happened? | PaymentRecorded, OrderDispatched |
| **Transition Result** | Was the command accepted? What is the new state? | Applied(next, event) or Rejected(error) |

**Commands and Events are not the same**. A Command can be rejected; an Event describes a fact **already accepted under the domain contract**. Never emit PaymentRecorded merely because someone sent a command saying "mark this paid."

### 3.1. State Transition Signature

~~~text
transition:
  OrderState × Command × Context
    -> Result<TransitionError, (NewOrderState, DomainEvent)>
~~~

Context may carry **a fixed timestamp, policy, or verified payment facts**. If only an Instant is needed, pass Instant directly. Avoid passing a massive ApplicationContext capable of calling the entire database inside the core.

### 3.2. What Does Pure Transition Mean?

The transition function:

1. **Does not mutate** the input Order object.
2. **Does not call** payment gateways, databases, email senders, or system clocks.
3. Receives every value needed for the decision as an **explicit parameter**.
4. Returns **Applied** with the new Order and Event data, or **Rejected** with a reason.
5. Given identical immutable inputs, returns equivalent results.

Creating an **immutable Event object** is not publishing an event to a message broker. Publishing via an outbox/broker is a **side-effecting step** belonging to the shell.

### 3.3. Business Errors Are Data

Examples:

~~~text
RecordPayment sent when Stage = Draft
  -> Rejected(INVALID_TRANSITION)

DispatchOrder sent when Stage = Placed
  -> Rejected(INVALID_TRANSITION)

ConfirmDelivery with timestamp before shippedAt
  -> Rejected(TIME_ORDER)
~~~

Not every rejection should throw an exception. A Result type forces callers to handle expected errors explicitly; exceptions remain suited for programmer bugs or broken invariants at object construction boundaries.

## 4. The State Transition Table Is a Testable Specification

| Current State | Command | Additional Condition | New State | Event |
| --- | --- | --- | --- | --- |
| Draft | PlaceOrder | Valid order data | Placed | OrderPlaced |
| Draft | CancelOrder | Valid reason | Cancelled | OrderCancelled |
| Placed | RecordPayment | Payment verified, valid timestamp | Paid | PaymentRecorded |
| Placed | CancelOrder | Payment not yet recorded, valid timestamp | Cancelled | OrderCancelled |
| Paid | DispatchOrder | Valid tracking, valid timestamp | Shipped | OrderDispatched |
| Shipped | ConfirmDelivery | Valid timestamp | Delivered | OrderDelivered |
| Paid | CancelOrder | Disallowed within lesson scope | Rejected | None |
| Delivered | Any new Command | Terminal in this lesson | Rejected | None |
| Cancelled | Any new Command | Terminal in this lesson | Rejected | None |
| Any unlisted pair | Any Command | No valid edge | Rejected | None |

**This table itself** is the source for writing tests: each accepted row needs a success test, and unlisted pairs need at least one rejection test. It also exposes a common bug: **if a handler processes a new command without checking the current stage, it can allow illegal transitions**.

### 4.1. Version Invariant

On every **successful** transition, the new Order's version equals **old version + 1**. On Rejected, version and the entire old Order **remain unchanged**.

Version is useful domain/persistence metadata for preventing *lost updates*, yet incrementing a version in memory **does not lock concurrency**. The shell must use **optimistic compare-and-swap** or an equivalent transaction so two requests do not overwrite each other from the same stale read.

### 4.2. Time Invariant

Suppose placed at t1, paid at t2, shipped at t3, delivered at t4:

\[
t_1 \le t_2 \le t_3 \le t_4
\]

A pure reducer only compares the passed-in Instants; it never queries a clock per branch. Still, the system must define **whether event timestamps are trustworthy**: client-supplied timestamps are not automatically authoritative for payments or shipments.

### 4.3. Retaining Prior Stage Data

In the example, Paid **carries Placed**, Shipped carries Paid, and Delivered carries Shipped. This represents minimal history via nested immutable objects so payment references are not lost once an order ships.

In real systems, you can separate **current state** from **event log/audit history** to optimize storage and querying. Nesting full history is not a mandatory rule of sum types.

## 5. TypeScript: Designing a Discriminated Union for Order

TypeScript represents sum types via a **union** of types sharing a literal tag field, such as kind. The compiler uses kind to **narrow types**, allowing safe access to branch-specific fields.

### 5.1. Modeling Stage with Required Data

~~~typescript
type Draft = Readonly<{ kind: "Draft" }>;

type Placed = Readonly<{
  kind: "Placed";
  placedAtMs: number;
}>;

type Paid = Readonly<{
  kind: "Paid";
  placed: Placed;
  paidAtMs: number;
  paymentRef: string;
}>;

type Shipped = Readonly<{
  kind: "Shipped";
  paid: Paid;
  shippedAtMs: number;
  trackingCode: string;
}>;

type Delivered = Readonly<{
  kind: "Delivered";
  shipped: Shipped;
  deliveredAtMs: number;
}>;

type Cancelled = Readonly<{
  kind: "Cancelled";
  from: Draft | Placed;
  reason: string;
  cancelledAtMs: number;
}>;

type Stage =
  | Draft | Placed | Paid
  | Shipped | Delivered | Cancelled;
~~~

In this design, **Shipped always carries a Paid**, and Paid always carries Placed. It is type-impossible to construct a valid Shipped value missing payment details unless someone intentionally bypasses the type checker with `any` or unsafe assertions.

### 5.2. Commands and Events Are Sum Types Too

~~~typescript
type Command =
  | Readonly<{ kind: "PlaceOrder" }>
  | Readonly<{
      kind: "RecordPayment"; paymentRef: string;
    }>
  | Readonly<{
      kind: "DispatchOrder"; trackingCode: string;
    }>
  | Readonly<{ kind: "ConfirmDelivery" }>
  | Readonly<{ kind: "CancelOrder"; reason: string }>;

type EventKind =
  | "OrderPlaced"
  | "PaymentRecorded"
  | "OrderDispatched"
  | "OrderDelivered"
  | "OrderCancelled";

type DomainEvent = Readonly<{
  kind: EventKind;
  orderId: string;
  version: number;
  occurredAtMs: number;
}>;
~~~

In this example, the minimal event carries **event kind, order ID, version, timestamp**. In a real system, events may also carry **payment reference, tracking code, or domain payload**, and must have schema versioning. Never trust a payment solely from a string kind.

### 5.3. Success/Failure Result Type

~~~typescript
type TransitionError = Readonly<{
  code:
    | "INVALID_TRANSITION"
    | "INVALID_INPUT"
    | "TIME_ORDER"
    | "VERSION_OVERFLOW";
  message: string;
}>;

type TransitionResult =
  | Readonly<{
      ok: true;
      next: Order;
      event: DomainEvent;
    }>
  | Readonly<{
      ok: false;
      error: TransitionError;
    }>;
~~~

When **ok: false**, fields `next` and `event` **do not exist**. Callers must handle the error branch instead of accidentally reading an invalid Order.

### 5.4. Order Is a Product Type Containing the Stage Sum Type

~~~typescript
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type Order = Readonly<{
  id: string;
  lines: ReadonlyArray<Line>;
  totalMinor: number;
  stage: Stage;
  version: number;
}>;
~~~

**Order** holds data common to all orders; **Stage** dictates which fields exist at each phase. Avoid putting optional paymentRef, trackingCode, and cancellationReason directly on Order.

### 5.5. Constructing Valid Drafts at the Boundary

~~~typescript
function createDraft(
  id: string,
  source: ReadonlyArray<Line>
): Order {
  if (!id.trim() || source.length === 0) {
    throw new Error("Missing ID or order lines");
  }
  let total = 0;
  const lines = source.map(line => {
    if (!line.sku.trim() ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0) {
      throw new Error("Invalid order line");
    }
    const amount = line.quantity * line.unitPriceMinor;
    total += amount;
    if (!Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(total)) {
      throw new Error("Value exceeds safe integer range");
    }
    return Object.freeze({ ...line });
  });
  return Object.freeze({
    id,
    lines: Object.freeze(lines),
    totalMinor: total,
    version: 0,
    stage: Object.freeze({ kind: "Draft" } as const)
  });
}
~~~

Here TypeScript `number` represents **exact integers only up to Number.MAX_SAFE_INTEGER**. If an application handles larger values or multiple currencies, choose a proper Money type (e.g., `bigint` in a compatible domain) and arithmetic policy.

`createDraft` uses a **local mutable accumulator** for the sum, yet leaves `source` untouched and returns a newly built object. That implementation is **observably pure** over stably owned inputs. `Object.freeze` protects the structures built here at runtime; it does not make arbitrary nested objects deeply immutable.

## 6. TypeScript: Implementing the Pure Transition Function

The code below **continues the type declarations from section 5** within the same TypeScript module. The function takes only **Order, Command, and fixed timestamp atMs**. Every valid branch returns **a new Order** and a result event; every invalid branch returns Rejected without mutating inputs.

### 6.1. Result Helpers

~~~typescript
function reject(
  code: TransitionError["code"],
  message: string
): TransitionResult {
  return {
    ok: false,
    error: Object.freeze({ code, message })
  };
}

function apply(
  order: Order,
  stage: Stage,
  eventKind: EventKind,
  atMs: number
): TransitionResult {
  const nextVersion = order.version + 1;
  if (!Number.isSafeInteger(nextVersion)) {
    return reject("VERSION_OVERFLOW", "Version too large");
  }
  const next = Object.freeze({
    ...order,
    stage: Object.freeze(stage),
    version: nextVersion
  });
  const event = Object.freeze({
    kind: eventKind,
    orderId: order.id,
    version: nextVersion,
    occurredAtMs: atMs
  });
  return { ok: true, next, event };
}
~~~

Helper `apply` does not emit messages outside the process; it only **constructs data**. Version increments on a new object while the old Order retains its original values.

### 6.2. Complete Pure Reducer

~~~typescript
function transition(
  order: Order,
  command: Command,
  atMs: number
): TransitionResult {
  if (!Number.isSafeInteger(atMs) || atMs < 0) {
    return reject("INVALID_INPUT", "Invalid timestamp");
  }

  const stage = order.stage;
  if (stage.kind === "Draft" &&
      command.kind === "PlaceOrder") {
    const next: Placed = {
      kind: "Placed",
      placedAtMs: atMs
    };
    return apply(order, next, "OrderPlaced", atMs);
  }

  if (stage.kind === "Placed" &&
      command.kind === "RecordPayment") {
    if (!command.paymentRef.trim()) {
      return reject("INVALID_INPUT", "Missing paymentRef");
    }
    if (atMs < stage.placedAtMs) {
      return reject("TIME_ORDER", "Payment before placement");
    }
    const next: Paid = {
      kind: "Paid",
      placed: stage,
      paidAtMs: atMs,
      paymentRef: command.paymentRef
    };
    return apply(order, next, "PaymentRecorded", atMs);
  }

  if (stage.kind === "Paid" &&
      command.kind === "DispatchOrder") {
    if (!command.trackingCode.trim()) {
      return reject("INVALID_INPUT", "Missing trackingCode");
    }
    if (atMs < stage.paidAtMs) {
      return reject("TIME_ORDER", "Dispatch before payment");
    }
    const next: Shipped = {
      kind: "Shipped",
      paid: stage,
      shippedAtMs: atMs,
      trackingCode: command.trackingCode
    };
    return apply(order, next, "OrderDispatched", atMs);
  }

  if (stage.kind === "Shipped" &&
      command.kind === "ConfirmDelivery") {
    if (atMs < stage.shippedAtMs) {
      return reject("TIME_ORDER", "Delivery before dispatch");
    }
    const next: Delivered = {
      kind: "Delivered",
      shipped: stage,
      deliveredAtMs: atMs
    };
    return apply(order, next, "OrderDelivered", atMs);
  }

  if ((stage.kind === "Draft" ||
       stage.kind === "Placed") &&
      command.kind === "CancelOrder") {
    if (!command.reason.trim()) {
      return reject("INVALID_INPUT", "Blank cancellation reason");
    }
    if (stage.kind === "Placed" &&
        atMs < stage.placedAtMs) {
      return reject("TIME_ORDER", "Cancel before placement");
    }
    const next: Cancelled = {
      kind: "Cancelled",
      from: stage,
      reason: command.reason,
      cancelledAtMs: atMs
    };
    return apply(order, next, "OrderCancelled", atMs);
  }

  return reject(
    "INVALID_TRANSITION",
    stage.kind + " does not accept " + command.kind
  );
}
~~~

**Trust boundary note:** the reducer does not verify paymentRef or trackingCode against external systems. The application layer may invoke **RecordPayment/DispatchOrder** only after verifying the corresponding authoritative message. Passing commands straight from untrusted clients into the reducer lets attackers forge payments regardless of sum types.

### 6.3. Running a Successful Flow

~~~typescript
let order = createDraft("O-42", [
  { sku: "BOOK", quantity: 2, unitPriceMinor: 1500 }
]);

const placed = transition(
  order, { kind: "PlaceOrder" }, 1000
);
if (!placed.ok) throw new Error(placed.error.message);
order = placed.next;

const paid = transition(
  order,
  { kind: "RecordPayment", paymentRef: "PAY-1" },
  2000
);
if (!paid.ok) throw new Error(paid.error.message);
order = paid.next;

const shipped = transition(
  order,
  { kind: "DispatchOrder", trackingCode: "TRK-9" },
  3000
);
if (!shipped.ok) throw new Error(shipped.error.message);
order = shipped.next;

const delivered = transition(
  order, { kind: "ConfirmDelivery" }, 4000
);
if (!delivered.ok) throw new Error(delivered.error.message);

console.log(delivered.next.stage.kind); // Delivered
console.log(delivered.next.version);    // 4
console.log(order.stage.kind);          // Shipped (old copy)
~~~

At each step, **the local `order` variable is reassigned** to point to a new Order. This **does not mutate previous Orders**; immutability governs observable objects and data, not forbidding local variable reassignment in orchestration code.

### 6.4. Testing Rejected Actions

~~~typescript
const fresh = createDraft("O-43", [
  { sku: "PEN", quantity: 1, unitPriceMinor: 200 }
]);

const invalid = transition(
  fresh,
  { kind: "DispatchOrder", trackingCode: "T-1" },
  1234
);
console.log(invalid.ok);     // false
console.log(fresh.version);  // 0
console.log(fresh.stage.kind); // Draft
~~~

No rollback is needed inside the core because the function **never mutates the initial state**. In the shell, if an I/O action occurred before a rejected transition, the system still needs its own rollback/compensation policy.

### 6.5. Exhaustiveness Check When Adding a State

~~~typescript
function assertNever(x: never): never {
  throw new Error("Unhandled variant: " + String(x));
}

function stageLabel(stage: Stage): string {
  switch (stage.kind) {
    case "Draft":     return "Draft";
    case "Placed":    return "Placed";
    case "Paid":      return "Paid";
    case "Shipped":   return "Shipped";
    case "Delivered": return "Delivered";
    case "Cancelled": return "Cancelled";
    default:          return assertNever(stage);
  }
}
~~~

If you add a **RefundPending** variant to Stage but forget its case in `stageLabel`, TypeScript (under proper type-checking configuration) detects that `stage` is no longer `never` in `default`. This is **compile-time union exhaustiveness checking**, distinct from runtime validation of untrusted network JSON.

### 6.6. Two TypeScript Caveats to State Clearly

1. `Readonly` is primarily a **compile-time** constraint. The example adds `Object.freeze` for objects we create; you must still understand **deep immutability** and runtime data ownership.
2. TypeScript uses **structural typing**; `any`, unsafe type assertions, or unvalidated `JSON.parse` can create an object typed as Paid yet missing paymentRef. At API boundaries, use a **runtime decoder/validator** before passing data into the domain.

## 7. Step-by-Step Guide to Implementing in TypeScript Yourself

If rebuilding without looking at the code, follow this order:

1. Write the **Stage** union, ensuring required fields live only in the proper variants.
2. Write the **Command** union representing action intents.
3. Write **DomainEvent** separated from Command.
4. Write **TransitionResult** with explicit Applied/Rejected variants.
5. Write `createDraft` to enforce order invariants from the start.
6. Write `transition` following the agreed **transition table**, without calling `Date.now` or `Math.random`.
7. Test the happy path and every rejected branch.
8. Add immutability tests: old order unchanged, version incremented properly, timestamps never go backward.
9. Only then write the shell for database persistence, payment gateway calls, and event publishing.

This order clarifies the boundary between **domain specification**, **pure reducer implementation**, and **I/O infrastructure**, preventing controllers or brokers from scattering state rules across handlers.

## 8. Java 17+: Sum Types with Sealed Interfaces and Records

Java lacks TypeScript's union syntax, yet since **Java 17** you can use a **sealed interface** to restrict permitted implementations. A **record** concisely represents a product type with data components and value equality. Together they fit state machines with a finite set of variants.

### 8.1. Minimal Example

~~~java
sealed interface Stage permits Draft, Placed, Paid { }

record Draft() implements Stage { }
record Placed(java.time.Instant at) implements Stage { }
record Paid(
    Placed previous,
    java.time.Instant at,
    String paymentRef
) implements Stage { }
~~~

These types must be placed inside a valid Java file/scope layout. The Java compiler knows all permitted variants of Stage via **permits**, yet preventing blank strings or paidAt before placedAt still requires checks in constructors or domain transitions.

**Version note:** `record` was finalized in Java 16; sealed types were finalized in **Java 17**. Avoid preview pattern-matching switch syntax from intermediate JDKs in the program below; stick to **instanceof pattern matching** finalized in Java 17.

### 8.2. Complete Java Program

Save the code in **`OrderWorkflowDemo.java`** and compile/run with **JDK 17+**. The program demonstrates **an in-memory state machine**; it does not send payments, write to a database, or publish events over a network.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class OrderWorkflowDemo {

    // Product type: every line requires SKU, quantity, and price.
    record Line(String sku, int quantity, long unitPriceMinor) {
        Line {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Blank SKU");
            }
            if (quantity <= 0 || unitPriceMinor < 0) {
                throw new IllegalArgumentException(
                    "Invalid quantity/price"
                );
            }
        }
    }

    record OrderData(String id, List<Line> lines) {
        OrderData {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Blank ID");
            }
            lines = List.copyOf(lines); // Snapshot, non-null.
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("Empty order");
            }
            total(lines); // Verify no overflow at creation.
        }

        static long total(List<Line> values) {
            long sum = 0L;
            for (Line line : values) {
                long amount = Math.multiplyExact(
                    line.quantity(), line.unitPriceMinor()
                );
                sum = Math.addExact(sum, amount);
            }
            return sum;
        }

        long totalMinor() {
            return total(lines);
        }
    }

    // Sum type: only these variants may implement Stage.
    sealed interface Stage permits
        Draft, Placed, Paid, Shipped, Delivered, Cancelled { }

    record Draft() implements Stage { }

    record Placed(Instant at) implements Stage {
        Placed { Objects.requireNonNull(at); }
    }

    record Paid(
        Placed placed,
        Instant paidAt,
        String paymentRef
    ) implements Stage {
        Paid {
            Objects.requireNonNull(placed);
            Objects.requireNonNull(paidAt);
            requireText(paymentRef, "paymentRef");
            if (paidAt.isBefore(placed.at())) {
                throw new IllegalArgumentException(
                    "Payment before placement"
                );
            }
        }
    }

    record Shipped(
        Paid paid,
        Instant shippedAt,
        String trackingCode
    ) implements Stage {
        Shipped {
            Objects.requireNonNull(paid);
            Objects.requireNonNull(shippedAt);
            requireText(trackingCode, "trackingCode");
            if (shippedAt.isBefore(paid.paidAt())) {
                throw new IllegalArgumentException(
                    "Dispatch before payment"
                );
            }
        }
    }

    record Delivered(
        Shipped shipped,
        Instant deliveredAt
    ) implements Stage {
        Delivered {
            Objects.requireNonNull(shipped);
            Objects.requireNonNull(deliveredAt);
            if (deliveredAt.isBefore(shipped.shippedAt())) {
                throw new IllegalArgumentException(
                    "Delivery before dispatch"
                );
            }
        }
    }

    record Cancelled(
        Stage from,
        Instant cancelledAt,
        String reason
    ) implements Stage {
        Cancelled {
            Objects.requireNonNull(from);
            Objects.requireNonNull(cancelledAt);
            requireText(reason, "reason");
            if (!(from instanceof Draft ||
                  from instanceof Placed)) {
                throw new IllegalArgumentException(
                    "Only Draft or Placed can be cancelled"
                );
            }
            if (from instanceof Placed placed &&
                cancelledAt.isBefore(placed.at())) {
                throw new IllegalArgumentException(
                    "Cancel before placement"
                );
            }
        }
    }

    // Order data + stage + version, all values.
    record Order(OrderData data, Stage stage, long version) {
        Order {
            Objects.requireNonNull(data);
            Objects.requireNonNull(stage);
            if (version < 0) {
                throw new IllegalArgumentException("Negative version");
            }
        }

        static Order createDraft(OrderData data) {
            return new Order(data, new Draft(), 0L);
        }
    }

    // Action intents form the Command sum type.
    sealed interface Command permits
        PlaceOrder, RecordPayment, DispatchOrder,
        ConfirmDelivery, CancelOrder { }

    record PlaceOrder() implements Command { }
    record RecordPayment(String reference) implements Command { }
    record DispatchOrder(String trackingCode) implements Command { }
    record ConfirmDelivery() implements Command { }
    record CancelOrder(String reason) implements Command { }

    // Accepted events, not yet published to a broker.
    sealed interface Event permits
        OrderPlaced, PaymentRecorded, OrderDispatched,
        OrderDelivered, OrderCancelled { }

    record OrderPlaced(
        String orderId, long version, Instant at
    ) implements Event { }

    record PaymentRecorded(
        String orderId, long version, Instant at,
        String paymentRef
    ) implements Event { }

    record OrderDispatched(
        String orderId, long version, Instant at,
        String trackingCode
    ) implements Event { }

    record OrderDelivered(
        String orderId, long version, Instant at
    ) implements Event { }

    record OrderCancelled(
        String orderId, long version, Instant at,
        String reason
    ) implements Event { }

    // Result sum type: applied or rejected.
    sealed interface Outcome permits Applied, Rejected { }

    record Applied(Order next, Event event)
        implements Outcome { }

    record Rejected(String code, String message)
        implements Outcome { }

    static String requireText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(field + " is blank");
        }
        return text;
    }

    // Pure core: no Date.now, no I/O, no mutation.
    static Outcome transition(
        Order current,
        Command command,
        Instant at
    ) {
        Objects.requireNonNull(current);
        Objects.requireNonNull(command);
        Objects.requireNonNull(at);

        if (current.version() == Long.MAX_VALUE) {
            return new Rejected(
                "VERSION_OVERFLOW", "Version reached maximum"
            );
        }
        long version = current.version() + 1L;
        String id = current.data().id();
        Stage stage = current.stage();

        if (stage instanceof Draft &&
            command instanceof PlaceOrder) {
            Stage nextStage = new Placed(at);
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderPlaced(id, version, at)
            );
        }

        if (stage instanceof Placed placed &&
            command instanceof RecordPayment payment) {
            if (payment.reference() == null ||
                payment.reference().isBlank()) {
                return new Rejected(
                    "INVALID_INPUT", "Blank payment reference"
                );
            }
            if (at.isBefore(placed.at())) {
                return new Rejected(
                    "TIME_ORDER", "Payment before placement"
                );
            }
            Stage nextStage = new Paid(
                placed, at, payment.reference()
            );
            return new Applied(
                new Order(current.data(), nextStage, version),
                new PaymentRecorded(
                    id, version, at, payment.reference()
                )
            );
        }

        if (stage instanceof Paid paid &&
            command instanceof DispatchOrder dispatch) {
            if (dispatch.trackingCode() == null ||
                dispatch.trackingCode().isBlank()) {
                return new Rejected(
                    "INVALID_INPUT", "Blank tracking code"
                );
            }
            if (at.isBefore(paid.paidAt())) {
                return new Rejected(
                    "TIME_ORDER", "Dispatch before payment"
                );
            }
            Stage nextStage = new Shipped(
                paid, at, dispatch.trackingCode()
            );
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderDispatched(
                    id, version, at, dispatch.trackingCode()
                )
            );
        }

        if (stage instanceof Shipped shipped &&
            command instanceof ConfirmDelivery) {
            if (at.isBefore(shipped.shippedAt())) {
                return new Rejected(
                    "TIME_ORDER", "Delivery before dispatch"
                );
            }
            Stage nextStage = new Delivered(shipped, at);
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderDelivered(id, version, at)
            );
        }

        if ((stage instanceof Draft ||
             stage instanceof Placed) &&
            command instanceof CancelOrder cancel) {
            if (cancel.reason() == null ||
                cancel.reason().isBlank()) {
                return new Rejected(
                    "INVALID_INPUT", "Blank cancellation reason"
                );
            }
            if (stage instanceof Placed placed &&
                at.isBefore(placed.at())) {
                return new Rejected(
                    "TIME_ORDER", "Cancel before placement"
                );
            }
            Stage nextStage =
                new Cancelled(stage, at, cancel.reason());
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderCancelled(
                    id, version, at, cancel.reason()
                )
            );
        }

        return new Rejected(
            "INVALID_TRANSITION",
            stage.getClass().getSimpleName() +
                " does not accept " +
                command.getClass().getSimpleName()
        );
    }

    // Helper for demo; does not call external systems.
    static Order nextOrThrow(Outcome outcome) {
        if (outcome instanceof Applied applied) {
            return applied.next();
        }
        Rejected error = (Rejected) outcome;
        throw new AssertionError(
            error.code() + ": " + error.message()
        );
    }

    public static void main(String[] args) {
        OrderData data = new OrderData(
            "ORD-42",
            List.of(new Line("BOOK", 2, 1500L))
        );
        Order draft = Order.createDraft(data);
        Instant t1 = Instant.parse("2026-12-07T08:00:00Z");
        Instant t2 = Instant.parse("2026-12-07T09:00:00Z");
        Instant t3 = Instant.parse("2026-12-07T10:00:00Z");
        Instant t4 = Instant.parse("2026-12-07T11:00:00Z");

        // Cannot dispatch while order is still Draft.
        Outcome invalid = transition(
            draft, new DispatchOrder("TRK-0"), t1
        );
        if (!(invalid instanceof Rejected) ||
            draft.version() != 0L) {
            throw new AssertionError("Wrong rejection");
        }

        Order placed = nextOrThrow(
            transition(draft, new PlaceOrder(), t1)
        );
        Order paid = nextOrThrow(
            transition(
                placed, new RecordPayment("PAY-1"), t2
            )
        );
        Order shipped = nextOrThrow(
            transition(
                paid, new DispatchOrder("TRK-1"), t3
            )
        );
        Order delivered = nextOrThrow(
            transition(shipped, new ConfirmDelivery(), t4)
        );

        if (!(delivered.stage() instanceof Delivered) ||
            delivered.version() != 4L ||
            draft.version() != 0L ||
            data.totalMinor() != 3000L) {
            throw new AssertionError("Happy path failed");
        }

        Outcome terminal = transition(
            delivered, new CancelOrder("Changed mind"), t4
        );
        if (!(terminal instanceof Rejected)) {
            throw new AssertionError("Delivered order cannot be cancelled");
        }

        Order cancelled = nextOrThrow(
            transition(
                draft, new CancelOrder("No longer needed"), t1
            )
        );
        if (!(cancelled.stage() instanceof Cancelled) ||
            cancelled.version() != 1L) {
            throw new AssertionError("Draft cancellation failed");
        }

        System.out.println("PASS: state transitions");
        System.out.println(delivered.stage());
    }
}
~~~

### 8.3. Why Are Sum Types Helpful in Java?

- Stage is a **sealed interface**, so Java knows the exact permitted subtypes within the sealed scope.
- Each subtype carries its required components: **Paid always contains Placed**, Shipped contains Paid, Delivered contains Shipped.
- Records hold **data**, constructors enforce invariants, and Java generates component-based equals/hashCode.
- Command and Event are **two distinct sum-type hierarchies**, preventing confusion between intents and confirmed facts.
- Outcome uses **Applied/Rejected** instead of a nullable Order or ambiguous `isValid` flag.
- The transition accepts Instant **as a parameter** rather than reading a clock.
- Returned structures are **new values**; old Orders remain untouched.

### 8.4. Limitations of the Java Example

1. Records guarantee structurally final fields, yet **do not automatically guarantee deep immutability**. In the example, `List.copyOf` takes a snapshot and `Line` is also an immutable record.
2. The `Order` constructor allows building an object with an inconsistent Stage and version if callers in the accessible scope intentionally bypass factories/transitions. In real apps, restrict constructors, use controlled factories/decoders, and verify invariants when loading from persistence.
3. Timestamps are checked against the prior step; this does not prove an external timestamp is **trustworthy**.
4. `Rejected` models **expected business rejections**. Constructor validation errors, nulls, or overflow during object creation may throw exceptions; boundary layers must translate errors per the API contract.
5. Using **Long for minor units** works for a single currency within defined limits. Multi-currency domains, exchange rates, or complex rounding require a dedicated Money model.
6. `Event` records are only **created**, not durably persisted or published. Transactions and outboxes still belong in the shell.

### 8.5. Can This Be Done in Java 8?

Yes, though without built-in sealed interfaces or records. You can use:

- A `Stage` interface and separate **final classes** for Draft, Placed, Paid, etc.
- Private or package-private constructors paired with **factory methods**.
- A **visitor** with one method per subtype to encourage handling every branch.
- A custom `Result` type (Success/Failure) or an appropriate library.

Key difference: the Java 8 compiler **does not know the closed set of implementations** of an open interface, making exhaustiveness checking harder. Even on Java 8, the principles of **valid state modeling, immutability, and pure transitions** remain unchanged.

## 9. Functional Core and Imperative Shell in Order Workflows

**An in-memory state machine is not the entire payment or shipping workflow.** The core computes whether a transition is valid, whereas the shell handles **reading/writing data, verifying event sources, handling resource errors, and integrating with external systems**.

### 9.1. Architecture Diagram

~~~mermaid
flowchart TD
    A["HTTP / message / admin action"] --> B["Authentication + validation"]
    B --> C["Application service / shell"]
    C --> D["Repository loads Order + version"]
    C --> E["Clock / trusted payment or shipment adapter"]
    D --> F["Pure transition(Order, Command, Time)"]
    E --> F
    F --> G{"Outcome"}
    G -->|"Rejected"| H["Return business error, Order unchanged"]
    G -->|"Applied"| I["Persist next + outbox with version guard"]
    I --> J["Commit transaction"]
    J --> K["Outbox relay / broker"]
    K --> L["Idempotent consumer"]
~~~

Decision point: **the core only creates Events as data**; the message broker sees events only after the shell finishes its required steps. If the shell publishes a message before saving the Order, a consumer can receive an event while the database still lacks the corresponding state.

### 9.2. User Commands and External Facts Have Different Trust Levels

- **PlaceOrder** may come from an authenticated request; the shell must check ownership, inventory/capacity, and ordering policies.
- **RecordPayment** must never be trusted merely because a client sends a `paymentRef` string. The shell must **verify webhook signatures or query the payment gateway** checking protocol, amount, currency, and correlation to `orderId`.
- **DispatchOrder** requires data from a trusted warehouse/carrier system; an arbitrary `trackingCode` input does not prove a parcel was handed over.
- **ConfirmDelivery** needs confirmation from a trusted source, not a boolean from a browser.
- **CancelOrder** may require checking ownership, cancellation permissions, and inventory reservations before execution.

A type model only describes **structurally valid inputs**. It does not replace authentication, authorization, and external transaction verification.

### 9.3. Illustrative Service Flow

~~~text
handle(command, orderId, authenticatedActor):
  verifyPermission(authenticatedActor, orderId, command)
  snapshot = repository.load(orderId)        # Performs I/O
  trusted = verifyExternalFactIfNeeded(...)  # Performs I/O
  now = clock.instant()                       # Read clock once

  outcome = transition(snapshot, trusted, now)
  if outcome is Rejected:
      return businessError(outcome.error)

  transaction:
      update Order
        WHERE id = orderId AND version = snapshot.version
      require exactly one row affected
      insert Outbox(event, eventId, orderId, newVersion)
  commit
  return acceptedOutcome
~~~

This is an **architectural sketch**, not complete SQL or Java. If the version-guarded update affects zero rows, the shell must treat it as **CONFLICT/RETRYABLE_CONFLICT** per policy, never blindly overwrite with the new state.

### 9.4. The Core Can Emit Multiple Events or Requested Effects

For instance, after Placed, the system may need to **request an inventory reservation** or **start a payment intent**, without making network calls inside the reducer. You can return:

~~~text
Applied {
  nextOrder,
  domainEvents: [OrderPlaced],
  requestedEffects: [ReserveInventory(orderId)]
}
~~~

The shell decides how to execute effects, write the outbox, and handle failures. **A command describing an action to attempt** differs from an event asserting the action succeeded; never emit **InventoryReserved** before the inventory system confirms it.

### 9.5. Why Not Write to the Database Inside `transition`?

If `transition` called `repository.save` directly:

- Testing every transition edge would require a database or fake repository.
- A retry could trigger side effects multiple times.
- Keeping the old state intact on write failure becomes harder.
- You could not reason about `transition` purely from its three input values.
- Calling it in a batch or simulation could trigger real external commands.

Separating effects does not automatically solve transaction problems, but it **makes clear where they must be solved**: application services, transaction boundaries, and adapters.

## 10. Concurrency: Two Individually Valid Commands Can Still Conflict

Suppose two requests read the same Order at version 3 in stage Placed:

~~~text
             Order v3, Placed
                /         \
      Request A            Request B
      RecordPayment        CancelOrder
          |                    |
     Paid v4                 Cancelled v4
                \         /
         Both try to write the same Order
~~~

The pure transition evaluates **both commands as valid** on that same v3 input. Yet in the database, **both v4 states cannot become the final state**.

### 10.1. Optimistic Locking

One approach is a **version column**:

~~~sql
UPDATE orders
SET state_payload = :new_state,
    version = :new_version
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If **updated rows = 1**, one request won the update from the expected version. If **updated rows = 0**, a concurrent change occurred or the row is gone; reload to decide whether to **retry, return conflict, or handle idempotently**.

Note: this SQL illustrates version checking only. You still need proper transactions, constraints, missing-row handling, isolation levels, and real schema design. A pure function does not lock rows on its own.

### 10.2. Never Blindly Retry Payment Charges

For `RecordPayment`, if saving the Order hits a conflict, the shell **must not call the gateway to charge again** just to retry updating state. The payment may already have succeeded at the gateway.

Separate **sending a charge request** from **recording a settled payment event**, using a payment idempotency key, reference, and reconciliation rules. Retrying a state transition is safe **only after underlying facts are verified and side effects are controlled**.

### 10.3. Duplicate Webhooks and Idempotency

A payment webhook can be redelivered if the sender missed an acknowledgment, even though the earlier handler already succeeded.

~~~text
Webhook PAY-1 attempt 1:
  Placed v1 -> Paid v2 (success)

Webhook PAY-1 attempt 2:
  Paid v2 + RecordPayment(PAY-1)
  -> reducer rejects INVALID_TRANSITION
~~~

At the pure reducer level, rejecting is right because there is no edge Paid → Paid. Yet at the **webhook receiver protocol** level, an already-processed duplicate may need an **idempotent acknowledgment** instead of looking like an error that triggers endless retries.

The shell can store **providerEventId/paymentRef + orderId**, inspect recorded state and reply "already processed," or use a transactional inbox/deduplication table. Never assume the reducer's rejection alone achieves end-to-end exactly-once semantics.

### 10.4. Version and Idempotency Serve Different Purposes

| Mechanism | What It Solves |
| --- | --- |
| **Version / optimistic locking** | Prevents overwriting state modified by a concurrent command |
| **Idempotency key / inbox** | Handles redeliveries of the same request/event without repeating effects |
| **Outbox** | Coordinates Order state and events to publish within one DB transaction |
| **Unique constraint** | Prevents duplicate transaction codes, eventIds, or domain keys |
| **Reconciliation** | Reconciles state when a gateway effect succeeded but response/commit failed |

They complement one another; no single mechanism guarantees "exactly once" across distributed systems on its own.

### 10.5. Delivery Timing and Out-of-Order Events

A shipment event might arrive before a payment event due to networks, queues, or retries, even though real-world events happened in order. The reducer should **reject or defer** a command invalid for the current stage; the shell decides whether to park the pending event, reorder by version/key, or report a business error.

Never "jump" Draft → Delivered just because Delivered arrived first. If a domain supports importing historical orders, build a dedicated, controlled **import/reconciliation workflow**, not a shortcut in the main reducer.

## 11. Event Sourcing Differs from a State Machine

In this lesson, the reducer maps **current state + command** to **new state + event**. An application can persist current Order in a table and events in an outbox/audit log; doing so **is not automatically event sourcing**.

**Event sourcing** stores the stream of domain events as the source of truth to reconstruct state:

~~~text
OrderPlaced
PaymentRecorded
OrderDispatched
OrderDelivered
      |
      v
fold(applyEvent, InitialState, events)
      |
      v
Current Order State
~~~

With event sourcing, there are usually **two distinct functions**:

1. **decide(state, command) → events or rejection**: determines whether the command is accepted and which events occur.
2. **evolve(state, event) → new state**: applies an accepted event to rebuild state.

Never conflate the two roles in one function: **commands can be rejected**, whereas events from a valid log are historical facts that must be interpreted consistently across schema versions.

### 11.1. Be Careful with Event Naming

**RecordPayment** is a command. **PaymentRecorded** is an event created after payment notice verification and successful domain update. Publishing PaymentRecorded to a broker still requires ensuring state and outbox committed per design. Never use an event named "Paid" to imply a gateway transfer succeeded without trusted evidence.

### 11.2. Event Versioning and Schema Evolution

Long-lived events may be read by new consumers years later. Beyond `orderVersion`, consider:

- **Event schema version**: payload shape and interpretation rules.
- **Domain aggregate version**: change sequence of a single Order.
- **Event ID**: message identity and deduplication.
- **Correlation/causation ID**: tracing requests and workflows where appropriate.

These versions serve **distinct purposes**; never expect a single field to replace all of them.

### 11.3. When Not to Choose Event Sourcing?

If you only need current state and a simple audit log, event sourcing adds costs for schema evolution, replay, snapshots, ordering, and operations. **Sum types + pure transitions do not mandate event sourcing**. Choose based on audit requirements, replay needs, domain complexity, and operational maturity.

## 12. Ensuring Correctness: Invariants, Errors, and External Data

A design rich in sum types can still fail if external inputs and infrastructure are left unchecked.

### 12.1. Invariants at Three Levels

| Level | Examples | Mechanism |
| --- | --- | --- |
| **Record/value object** | Quantity > 0, non-blank tracking | Constructor/factory/decoder |
| **State transition** | Paid only from Placed, non-decreasing timestamps | Pure reducer returns Rejected |
| **System-wide** | Payment unused by other orders, no lost updates | Database unique/index, transactions, gateway verification |

System-wide invariants cannot be enforced solely by an in-memory record constructor.

### 12.2. Expected Errors Should Carry Stable Codes

~~~text
INVALID_INPUT       - missing/invalid command data
INVALID_TRANSITION  - command disallowed in current stage
TIME_ORDER          - timestamp precedes prior event
VERSION_OVERFLOW    - cannot safely increment version
CONFLICT            - shell detected stale version during DB write
UNTRUSTED_FACT      - shell failed to verify payment event
INFRASTRUCTURE      - shell hit timeout, database/network failure
~~~

The first four codes belong (or can belong) in the pure reducer; the latter three typically sit in the shell. **Business errors** and **infrastructure errors** need different HTTP/retry/telemetry policies. Never return a single generic "System Error" for everything.

### 12.3. JSON and Historical Data Require Decoding

~~~typescript
const raw: unknown = JSON.parse(receivedText);

// Never treat a type cast as validation:
// const order = raw as Order;
~~~

A payload with `kind: "Paid"` missing `paymentRef` can still arrive from an API, legacy database, or unchecked code. Build a **runtime decoder** validating fields, types, numeric ranges, version, and timestamp order before passing data to the core.

### 12.4. Immutability Must Hold Against Aliasing

In Java, `List.copyOf` creates an unmodifiable list and snapshots components, yet mutable element objects could still mutate via aliases. The example uses `record Line` with `String`, `int`, and `long`, leaving no nested mutable objects in line data.

In TypeScript, `Readonly`/`ReadonlyArray` enforce compile-time checks and `Object.freeze` guards frozen objects, yet neither automatically fixes nested external objects or held aliases.

### 12.5. Terminal Stages May Spawn Additional Workflows

For a Delivered order, a customer might request ReturnRequested → ReturnApproved → Returned → Refunded. Do not transition Delivered → Draft or Delivered → Cancelled just to "go back to step one," because those stages carry different historical semantics and side effects.

One design option is **nested state machines or separate aggregates**:

~~~text
Order lifecycle: Draft -> Placed -> Paid -> Shipped -> Delivered
Payment lifecycle: Pending -> Authorized -> Captured -> Refunded
Shipment lifecycle: Created -> Dispatched -> Delivered -> Returned
~~~

Workflows coordinate through **events and application services**. When a single state enum balloons into dozens of cross-domain combinations, revisit aggregate boundaries.

## 13. Testing the State Machine with Transition Tables and Properties

A clear benefit of a pure reducer is **needing no payment gateway, message broker, or database** to verify transition logic. Pass in a stage, command, and fixed timestamp, then assert the Outcome.

### 13.1. Test Every Valid Edge

With six stages and five command types, there are 30 theoretical stage/command pairs. In the simplified specification, **six edges** are accepted:

1. Draft + PlaceOrder → Placed.
2. Draft + CancelOrder → Cancelled.
3. Placed + RecordPayment → Paid.
4. Placed + CancelOrder → Cancelled.
5. Paid + DispatchOrder → Shipped.
6. Shipped + ConfirmDelivery → Delivered.

The remaining 24 pairs **have no valid transition edge**. Beyond stage/command pairs, test data rules: backward timestamps, blank tracking, blank paymentRef, blank cancellation reason, and version overflow.

### 13.2. Minimum Test Table

| Case | Input | Expected Result |
| --- | --- | --- |
| First order placement | Draft + PlaceOrder | Applied, Placed, version +1 |
| Pay before placement | Draft + RecordPayment | Rejected INVALID_TRANSITION |
| Ship before payment | Placed + DispatchOrder | Rejected INVALID_TRANSITION |
| Valid payment | Placed + non-blank paymentRef | Applied, Paid |
| Payment with blank ref | Placed + blank paymentRef | Rejected INVALID_INPUT |
| Payment before placement | Placed + at before placedAt | Rejected TIME_ORDER |
| Valid dispatch | Paid + DispatchOrder | Applied, Shipped |
| Deliver before dispatch | Shipped + at before shippedAt | Rejected TIME_ORDER |
| Cancel Draft | Draft + reason | Applied, Cancelled |
| Cancel Placed | Placed + reason | Applied, Cancelled |
| Cancel Paid | Paid + CancelOrder | Rejected INVALID_TRANSITION |
| Modify Delivered | Delivered + any Command | Rejected INVALID_TRANSITION |
| Modify Cancelled | Cancelled + any Command | Rejected INVALID_TRANSITION |
| Version at limit | Max version + valid command | Rejected VERSION_OVERFLOW |

### 13.3. Clock-Free TypeScript Test

The snippet below uses **the TypeScript types and functions defined in sections 5–6**:

~~~typescript
function expect(condition: boolean, label: string): void {
  if (!condition) throw new Error("FAIL: " + label);
}

const initial = createDraft("O-TEST", [
  { sku: "A", quantity: 2, unitPriceMinor: 100 }
]);

const wrong = transition(
  initial,
  { kind: "ConfirmDelivery" },
  1000
);
expect(!wrong.ok, "Draft cannot be delivered");
expect(initial.stage.kind === "Draft", "Must not mutate state");
expect(initial.version === 0, "Version stays unchanged on error");

const placedResult = transition(
  initial, { kind: "PlaceOrder" }, 1000
);
expect(placedResult.ok, "Order placement succeeds");

if (placedResult.ok) {
  const tooEarly = transition(
    placedResult.next,
    { kind: "RecordPayment", paymentRef: "P" },
    999
  );
  expect(!tooEarly.ok, "Cannot pay before placement");

  const paid = transition(
    placedResult.next,
    { kind: "RecordPayment", paymentRef: "P" },
    2000
  );
  expect(paid.ok, "Payment succeeds");
  if (paid.ok) {
    expect(paid.next.version === 2, "Version must increment");
    expect(paid.next.stage.kind === "Paid", "Correct Stage");
    expect(paid.event.version === 2, "Event matches version");
  }
}
~~~

All tests use fixed numeric timestamps; **none wait on real clocks or networks**. Across timezones and CPU speeds, logical outcomes remain invariant.

### 13.4. Testing Immutability via Old References

~~~typescript
const first = createDraft("O-OLD", [
  { sku: "B", quantity: 1, unitPriceMinor: 500 }
]);
const update = transition(
  first, { kind: "PlaceOrder" }, 1000
);
if (update.ok) {
  console.log(first.stage.kind);       // Draft
  console.log(update.next.stage.kind); // Placed
  console.log(first.version);          // 0
  console.log(update.next.version);    // 1
}
~~~

If you mutated `first.stage` directly, tests or consumers holding `first` would observe unexpected state shifts. **Returning new values** keeps data flow transparent and supports version replay.

### 13.5. Property-Based Testing

Beyond specific cases, check general properties:

- **P1 — Input immutability:** after transition, the old Order remains equal by value to its state before the call.
- **P2 — Version increment:** if Applied, `next.version = old.version + 1`.
- **P3 — Rejections produce no events:** if Rejected, neither `next` nor `event` exists.
- **P4 — Common fields preserved:** across stage transitions, `orderId`, `lines`, and `totalMinor` never silently change.
- **P5 — Event consistency:** `event.orderId = next.id`, `event.version = next.version`, and event timestamp equals input `at`.
- **P6 — Terminal stages:** for any valid Command, Delivered and Cancelled reject under this specification.
- **P7 — Monotonic timestamps:** `Paid.paidAt >= Placed.placedAt`, `Shipped.shippedAt >= Paid.paidAt`, `Delivered.deliveredAt >= Shipped.shippedAt`.
- **P8 — Determinism:** two calls to transition with equivalent input values return equivalent Outcomes.

Property-based tools can generate valid and invalid command sequences, provided they generate **invariant-valid data** and compare by value. Never merely assert "does not throw" and assume the state machine is right.

### 13.6. Model-Based Testing from the Transition Table

You can build a tiny **reference model** holding only stage names and valid command sets:

~~~text
Draft     -> {PlaceOrder, CancelOrder}
Placed    -> {RecordPayment, CancelOrder}
Paid      -> {DispatchOrder}
Shipped   -> {ConfirmDelivery}
Delivered -> {}
Cancelled -> {}
~~~

Then generate random command sequences and check whether the reducer accepts the exact same edges, alongside timestamp and data rules. This catches missing handler branches or accidentally permitted off-spec commands.

### 13.7. Shell Tests Must Differ from Core Tests

Never replace all integration tests with reducer tests. Shell tests must verify:

- Saving **Order + outbox** in one transaction commits or rolls back together per DB design.
- Two concurrent requests from the same version result in **at least one conflict** when updating state.
- Duplicate webhooks never trigger repeated charges, shipments, or emissions.
- Unauthorized accounts cannot execute commands even if the reducer considers the edge valid.
- Failing or slow event brokers follow retry/backoff policies rather than silently dropping events.
- Process crashes or timeouts between gateway and DB trigger **reconciliation**.

The core cannot prove these properties because they involve **infrastructure and external-world events**.

## 14. Composing Multiple Commands While Keeping Effects Explicit

You can write an **in-memory** sequence runner to simulate workflows, write tests, or test hypotheses. This resembles **fold/reduce**, starting from an initial state and accumulating state through each command.

### 14.1. Accumulating Results in a Pure Function

~~~typescript
type Step = Readonly<{
  command: Command;
  atMs: number;
}>;

type WorkflowResult =
  | Readonly<{
      ok: true;
      order: Order;
      events: ReadonlyArray<DomainEvent>;
    }>
  | Readonly<{
      ok: false;
      error: TransitionError;
    }>;

function simulate(
  initial: Order,
  steps: ReadonlyArray<Step>
): WorkflowResult {
  let current = initial;
  const events: DomainEvent[] = [];

  for (const step of steps) {
    const outcome = transition(
      current, step.command, step.atMs
    );
    if (!outcome.ok) {
      return { ok: false, error: outcome.error };
    }
    current = outcome.next;
    events.push(outcome.event);
  }

  return {
    ok: true,
    order: current,
    events: Object.freeze(events)
  };
}
~~~

Variables `current` and `events` use **local mutation**, yet the function never mutates the input Order, makes no network calls, and returns a new result. Over immutable inputs, `simulate` is **observably pure**.

### 14.2. Why Not Use This Simulation to Charge Real Money?

~~~typescript
const draft = createDraft("SIM", [
  { sku: "BOOK", quantity: 1, unitPriceMinor: 1000 }
]);

const result = simulate(draft, [
  { command: { kind: "PlaceOrder" }, atMs: 1000 },
  {
    command: { kind: "RecordPayment", paymentRef: "P-1" },
    atMs: 2000
  }
]);

console.log(result.ok); // true
~~~

`true` **only means the reducer accepts that transition sequence** under the specification and simulated inputs. It **does not prove money was collected**. Thus `simulate` suits learning, testing, and logic replay, never production payment proof.

### 14.3. Relation to `fold` and Monad/Result

Each transition has the shape **State → Result<Error, State × Event>**. To chain multiple transitions, we:

1. Stop and preserve the error if the previous step **Rejected**.
2. Pass the new Order into the next step if **Applied**.
3. Accumulate Events **as data**.

This is a concrete instance of **composing fallible computations**, reminiscent of **Result/Either monads**. Yet you do not need to write a generic Monad library to solve a small problem: a clear `for` loop or Result-branching `reduce` suffices.

### 14.4. Composition Does Not Permit Reordering Commands

~~~text
PlaceOrder -> RecordPayment  : potentially valid
RecordPayment -> PlaceOrder  : invalid from Draft
~~~

Pure functions are reusable, yet **domain commands do not commute**. Reordering is permitted only when proven by domain rules. Never blindly parallelize commands on **the same Order** when outcomes depend on sequence.

## 15. Refactoring from Status/Boolean Tables to Sum Types

In existing systems, order data often looks like a table:

~~~text
order_id | status | is_paid | is_shipped | tracking_code
O-1      | PAID   | true    | false      | NULL
O-2      | SHIP   | false   | true       | TRK-10
~~~

Row O-2 is a contradictory record. You cannot simply add new classes and assume every legacy row is valid.

### 15.1. Safe Migration Procedure

1. **Audit current statuses** and all existing column combinations.
2. Write a **state transition specification** signed off by domain owners.
3. Define Stage, Command, Event, and Result types.
4. Build a **decoder/validator** mapping legacy DB rows to the new model, logging unrepresentable rows.
5. Consolidate business rules into **one reducer** with full edge tests.
6. Update services to call the reducer and persist new Orders with version guards and an outbox.
7. Test on **anonymized/authorized** real data and prepare a rollback migration strategy.
8. Remove legacy logic/fields only after verifying all consumers, APIs, and reports use the new model.

### 15.2. Have a Policy for Invalid Legacy Data

Options include **quarantining for manual repair**, **mapping with warnings**, **reconciling against external systems**, or **an approved business migration**. Never silently coerce `isShipped=true, isPaid=false` into Paid just because the new code expects a valid stage.

### 15.3. How Do API Contracts Change?

An API can return stage as a discriminated union:

~~~json
{
  "orderId": "O-42",
  "version": 2,
  "stage": {
    "kind": "Paid",
    "paymentRef": "PAY-1",
    "paidAt": "2026-12-07T09:00:00Z",
    "placedAt": "2026-12-07T08:00:00Z"
  }
}
~~~

This JSON illustrates a **flat presentation payload**, distinct from the nested object structure in the TypeScript/Java examples. Use explicit decoders/mappers preserving semantics. Never assume `JSON.parse` constructs record classes or checks variants.

### 15.4. Never Let the UI Directly Mutate Status

The UI should send **intents** (PlaceOrder, CancelOrder) through authenticated APIs rather than POSTing an entire Order with an arbitrary status. The server loads the latest state, checks permissions and preconditions, and runs transitions. The UI may inspect Stage to **show/hide buttons**, yet the server must re-verify every rule.

### 15.5. Returning Meaningful Errors to Clients

Example shell mapping, depending on API conventions:

| Error | Suggested API Representation |
| --- | --- |
| INVALID_INPUT | 400 or 422 with field error |
| INVALID_TRANSITION | 409 Conflict or suitable domain error |
| TIME_ORDER | 422 or 409 depending on timestamp source |
| VERSION_CONFLICT | 409 Conflict; may prompt reload |
| UNAUTHORIZED/FORBIDDEN | 401/403 per auth context |
| INFRASTRUCTURE | 503/500 with logging and retry policy |

These are **suggestions**, not a mandatory mapping standard. APIs may use Problem Details or a unified error envelope, provided domain error codes stay stable enough for clients to handle.

## 16. Common Design Mistakes

| Anti-Pattern | Why Is It Problematic? | Fix |
| --- | --- | --- |
| Multiple independent booleans | Permits contradictory states | Stage sum type |
| Arbitrary status strings | Typos and unknown branches | Literal union / sealed types |
| Optional paymentRef on every stage | Paid can lack paymentRef | Place field inside Paid variant |
| Direct setter to Shipped | Bypasses payment precondition | Pure transition from Paid |
| Reducer calls payment gateway | Effects hard to test/retry | Shell verifies facts, core decides |
| Event = Command | Blurs intent with confirmed fact | Separate types |
| Throwing exceptions for all rejections | Hard to separate expected errors | Result / Rejected |
| Mutating old object on failure | Hard to roll back or preserve reason | Return new values, immutable inputs |
| Checking version only in RAM | Lost updates on concurrent writes | DB compare-and-swap / transaction |
| Trusting client-sent paymentRef | Forged payments | Trusted payment verification |
| Publishing event before commit | Consumers see uncommitted state | Outbox or equivalent pattern |
| Retrying charge without key | Risks double-charging | Idempotency + reconciliation |
| Treating Delivered as end of all logic | Misses returns/refunds | Separate workflows or aggregates |
| Exhaustive type checks replacing decoders | JSON can still arrive malformed | Runtime validation |
| Calling clock inside reducer | Non-deterministic tests | Pass Instant/timestamp explicitly |
| Arbitrarily reordering commands | Violates domain state rules | Transition table, keep per-order order |

### 16.1. Do Not Confuse Immutability with an Append-Only Database

An immutable in-memory Order object can still be **overwritten with a new version** in a SQL table; that is the application's storage policy. Retaining append-only history requires a dedicated event/audit log. **Immutable objects** and **immutable event stores** operate at different architectural layers.

### 16.2. Do Not Mistake Compiler Approval for Domain Correctness

A sealed Stage only constrains the set of subtypes. If Product requires cancellation within 24 hours and the reducer omits that rule, the compiler will still accept it. **Type systems assist, but never replace specifications, reviews, and business tests.**

### 16.3. Java 17 and Exhaustiveness Checking

In the Java 17 program, we used an **`if (stage instanceof ...)`** chain with a fallback Rejected branch. Sealed interfaces restrict subtypes, yet an `if` chain **is not compiler-checked for exhaustiveness**. With **pattern-matching switch** finalized in Java 21, you can write branches over sealed hierarchies with stronger compiler exhaustiveness checking. Never use preview syntax and claim the program runs unmodified on standard Java 17.

## 17. Practice Exercises by Difficulty

The exercises below use the lesson's **six-stage specification**. Unless an exercise asks to extend it, preserve the rule **no direct cancellation after payment is recorded**. Solve each exercise by **explicitly stating inputs, outputs, invariants, and tests**, rather than tweaking an `if` branch to make it compile.

### Exercise 1 — Product Types and Sum Types

Classify **OrderLine(sku, quantity, unitPriceMinor)** and **Stage = Draft | Placed | Paid** as product or sum types. Explain how Stage can be a sum type whose branches each contain a product type.

### Exercise 2 — Illegal Boolean Combinations

A class uses four boolean fields: `isPlaced`, `isPaid`, `isShipped`, `isCancelled`. How many theoretical combinations exist? List at least four nonsensical combinations under this workflow and explain how sum types prevent them.

### Exercise 3 — Which Fields Belong Inside Variants?

Design a TypeScript `Stage` for Draft, Placed, Paid, Shipped, Delivered, and Cancelled. Identify the fields specific to Paid, Shipped, and Cancelled. Why shouldn't `paymentRef` be a shared optional field across all stages?

### Exercise 4 — Draw the Transition Table

Without peeking at section 4, construct the edges for PlaceOrder, RecordPayment, DispatchOrder, ConfirmDelivery, and CancelOrder. Mark terminal stages and which stages permit cancellation.

### Exercise 5 — Invalid Transition

Given an Order in Draft, call `RecordPayment("PAY-1")` with a valid timestamp. What should the reducer return? May it mutate the Order or emit `PaymentRecorded`?

### Exercise 6 — Timestamp Invariant

An order is placed at 10:00 and payment is confirmed at 09:59. Describe the outcome and error code. If both occur at 10:00, is that accepted by this lesson's specification?

### Exercise 7 — Controlling Payment Data

A user directly submits `RecordPayment("P-1")` while the order is Placed. A pure reducer might accept the command. Why **must the server not treat that as proof of payment**? Which layer must verify it and which attributes must match?

### Exercise 8 — Preserving Version

Starting from Draft v7, what version does a valid `PlaceOrder` produce? If `DispatchOrder` is called on Draft v7 and returns Rejected, what is the version? What version does the Event carry on success?

### Exercise 9 — Preserving the Old Order

Write a TypeScript test proving that after Draft → Placed, the prior Draft object still has stage Draft and its initial version. Why is this helpful for debugging and testing?

### Exercise 10 — Rejecting Post-Payment Cancellation

An Order is Paid and the user sends `CancelOrder("Changed mind")`. Under this lesson, what does the reducer return? If the business wants refunds, why not simply transition Paid → Cancelled?

### Exercise 11 — Command Ordering

Compare two command sequences starting from Draft:

1. PlaceOrder → RecordPayment.
2. RecordPayment → PlaceOrder.

Which sequence is valid? What does this imply about commutativity and parallel execution on **the same Order**?

### Exercise 12 — Commands, Events, and Requested Effects

Distinguish PlaceOrder, OrderPlaced, and ReserveInventory. If inventory reservation fails after placement, which event must not be asserted to have occurred? State the shell's responsibilities.

### Exercise 13 — Pure Reducer

Given `transition(Order, Command, Instant)`, identify operations **forbidden inside the reducer** to preserve purity: reading Clock, writing to DB, emailing, fetching paymentRef from a gateway, or mutating the input Order. Explain how required values enter as inputs.

### Exercise 14 — Test Matrix

With six Stages and five Command types, how many type pairs exist? How many edges are valid in the current specification? Propose at least five boundary tests beyond checking Stage names.

### Exercise 15 — TypeScript Exhaustiveness

Write `stageLabel(Stage)` using `switch` and `assertNever`. After adding `RefundPending` without updating `stageLabel`, what does the TypeScript compiler catch? Does it validate runtime API JSON automatically?

### Exercise 16 — Java Sealed Interfaces and Records

In Java 17, sketch `Stage` as a sealed interface with Draft, Placed, and Paid records. Why must `Paid`'s constructor still validate `paymentRef` and timestamp ordering? Does a Java 17 `if/instanceof` chain enforce exhaustiveness automatically?

### Exercise 17 — Duplicate Webhooks

Webhook `PAY-1` arrives twice because the first acknowledgment was lost. The first call transitions Placed → Paid. The second call makes the reducer return `INVALID_TRANSITION` because the order is already Paid. What should the shell do to handle duplicates safely without charging twice?

### Exercise 18 — Two Requests on the Same Version

Request A (`RecordPayment`) and Request B (`CancelOrder`) both read Placed v3. Both reducers return Applied with version 4. Describe optimistic locking to prevent lost updates and the policy when `UPDATE` affects 0 rows.

### Exercise 19 — Outbox and Consistency

Why is publishing `OrderPlaced` to a broker **before** persisting Placed dangerous? Describe transactional outbox usage and why relays can still deliver duplicates.

### Exercise 20 — Rebuilding from Events

Distinguish a simple state machine from event sourcing. If replaying a log to rebuild Order, how do **decide** and **evolve** differ? Why can a rejected Command never be recorded as a Domain Event?

### Exercise 21 — Extending with a Refund Flow

A Paid order receives a refund request. Propose **at least three states or events** for a refund workflow, and argue whether it belongs in Order's `Stage` or a separate Payment/Refund aggregate.

### Exercise 22 — Partial Shipments

An Order has three lines and the warehouse can ship only two. What breaks in the **one Order → one Shipped → one Delivered** model? Propose modeling a separate `Shipment` to avoid contradictory aggregate states.

### Exercise 23 — Untrusted API Data

JSON arrives with `kind: "Paid"` and `paidAt`, yet lacks `paymentRef` and has a negative version. Are TypeScript assertions or Java record deserialization enough to deem it valid? List the validation checks required.

### Exercise 24 — Redesigning a Complete Workflow

Given pseudocode:

~~~text
POST /orders/{id}/pay
  order = database.load(id)
  if order.status == "PLACED":
      gateway.charge(card, order.amount)
      order.status = "PAID"
      database.save(order)
      broker.publish("PaymentRecorded")
  return order
~~~

Analyze at least **six issues** that arise under network, database, or concurrent request failures. Redesign it using **typed state, pure transitions, payment idempotency, version guards, and an outbox**, stating the sequence of responsibilities.

## 18. Suggested Solutions and Self-Assessment Criteria

**Exercise 1.** `OrderLine` is a **product type** because it requires sku, quantity, and unitPriceMinor simultaneously. `Stage` is a **sum type** because at any moment an order is in exactly one of Draft/Placed/Paid. Each variant can be a product type: Paid carries prior Placed, paymentRef, and timestamp; Stage is the sum of those product types.

**Exercise 2.** Four booleans yield **16** combinations. Nonsensical examples: `shipped=true, placed=false`; `paid=true, placed=false`; `cancelled=true, shipped=true`; `cancelled=true, paid=true` (within lesson scope); `shipped=true, paid=false`. Sum types replace independent flags with one Stage branch; branch-specific data lives inside the matching variant, preventing many invalid states structurally.

**Exercise 3.** Stage should be a union keyed by `kind`. Paid carries **Placed + paidAt + paymentRef**; Shipped carries **Paid + shippedAt + trackingCode**; Cancelled carries **prior Draft/Placed + cancelledAt + reason**. If `paymentRef` were a shared optional field, a Paid object could omit it. Combining sums and products lets the compiler enforce fields on the right variants.

**Exercise 4.** Valid edges: Draft→Placed, Draft→Cancelled, Placed→Paid, Placed→Cancelled, Paid→Shipped, Shipped→Delivered. Delivered/Cancelled are terminal. Cancellation is allowed from Draft or Placed; Paid cannot cancel directly. There are no shortcuts from Draft to Shipped/Delivered.

**Exercise 5.** Returns **Rejected(INVALID_TRANSITION)**. The old Order is unchanged and no `PaymentRecorded` event is produced. Having a valid `paymentRef` and timestamp cannot override the requirement that **current stage must be Placed**.

**Exercise 6.** With `Paid.at` before `Placed.at`, returns **Rejected(TIME_ORDER)**. When timestamps are equal, "not earlier than" passes under this specification. Real systems may require strictly increasing timestamps, requiring an updated rule and test.

**Exercise 7.** A client can fabricate a `paymentRef` string. The server must verify webhook signatures/gateway identity or query the gateway directly, matching **orderId, amount, currency, transaction status, and paymentRef**, checking for duplicates and authorization. Only a **trusted application service** constructs `RecordPayment` after verifying facts; the reducer is not an anti-spoofing layer.

**Exercise 8.** Draft v7 via valid PlaceOrder yields Placed **v8**; the Event also carries **version=8**. DispatchOrder on Draft v7 is Rejected so version remains **v7** with no Event. If version hits the numeric limit, return `VERSION_OVERFLOW` per policy.

**Exercise 9.** You can write:

~~~typescript
const draft = createDraft("OLD", [
  { sku: "X", quantity: 1, unitPriceMinor: 500 }
]);
const result = transition(
  draft, { kind: "PlaceOrder" }, 1000
);
if (!result.ok) throw new Error("Placement failed");

if (draft.stage.kind !== "Draft" ||
    draft.version !== 0 ||
    result.next.stage.kind !== "Placed" ||
    result.next.version !== 1) {
  throw new Error("Immutability violated");
}
~~~

This supports debugging, before/after comparison, replay tests, and prevents callbacks holding old references from observing unexpected mutations.

**Exercise 10.** Reducer returns **Rejected(INVALID_TRANSITION)**. Refunds require determining whether the gateway captured funds, whether refunds are permitted, and whether partial refunds or failures can occur; model them with **payment/refund states/events and reconciliation**, not just flipping Order status.

**Exercise 11.** Only **PlaceOrder → RecordPayment** is valid from Draft (assuming trusted payment verification). `RecordPayment → PlaceOrder` fails on step one. Commands on **the same Order do not commute**, and cannot be parallelized or reordered for throughput.

**Exercise 12.** PlaceOrder is a **request**; OrderPlaced is a **confirmed event that the order was placed**; ReserveInventory is a **requested effect to reserve stock**. Until the warehouse confirms, never emit `InventoryReserved`. The shell invokes the warehouse, awaits results, and runs rollback/compensation or state updates per policy.

**Exercise 13.** The reducer never reads clocks, queries DBs, charges cards, publishes real events, or mutates inputs. Pass **Order snapshot, a validated Command in the proper context, fixed Instant, and immutable policy if needed**. It returns Outcome; the shell runs I/O and manages retries/transactions.

**Exercise 14.** 6 Stages × 5 Commands = **30 type pairs**; **6 valid edges**. Boundary tests: blank ref, blank tracking, blank cancellation reason, backward timestamp, version overflow, cancel after Paid, terminal commands, and preserving the old Order on Rejected. Payload-invalid commands should be tested per branch.

**Exercise 15.** Use `switch (stage.kind)` and `default: return assertNever(stage)`. Adding an unhandled `RefundPending` makes TypeScript report **Stage has a variant not narrowed to never** in `default` (when properly type-checked). The compiler does not validate runtime `JSON.parse`; use a decoder/validator.

**Exercise 16.** Java 17:

~~~java
sealed interface Stage permits Draft, Placed, Paid {}
record Draft() implements Stage {}
record Placed(java.time.Instant at) implements Stage {}
record Paid(
    Placed placed,
    java.time.Instant paidAt,
    String paymentRef
) implements Stage {}
~~~

Constructors must verify **non-null, non-blank strings, and `paidAt` not before `placed.at`**. `sealed` restricts subtypes, yet `if/instanceof` chains in Java 17 are not compiler-checked for exhaustiveness; use fallback branches and tests, or finalized pattern-matching switch in Java 21+.

**Exercise 17.** The shell checks whether `providerEventId`/`paymentRef` was already recorded. If already processed for that order and matching facts, return an **idempotent acknowledgment**. Do not charge again; persist an **inbox/deduplication** record with uniqueness constraints and transactions. The reducer rejecting Paid→Paid does not create gateway exactly-once behavior on its own.

**Exercise 18.** Both compute from v3, yet the DB accepts only one conditional update **`WHERE version=3`**. The winner advances to v4; the loser gets **0 rows updated**, reloads current state, and handles conflict or re-evaluates the command. Never overwrite v4 from a stale snapshot, and never blindly retry external charges.

**Exercise 19.** Publishing before commit lets consumers observe an Order still in Draft or an event from a transaction that later rolls back. Transactional outbox writes **new Order + Outbox record** in the same DB transaction; a relay publishes after commit. Relays may redeliver when acknowledgments drop, so consumers still need **idempotency**.

**Exercise 20.** State machines normally decide from current state and command. Event sourcing uses an event log as truth, using **decide(state,command) → events/rejection** and **evolve(state,event) → state** for replay. Rejected commands never occurred as facts and are not Domain Events.

**Exercise 21.** A Refund flow might have **RefundRequested, RefundApproved, RefundInitiated, RefundCompleted, RefundFailed** (or RefundPending/Refunded/RefundRejected stages). When payment/refund lifecycles are independent and complex, a separate **Payment/Refund aggregate** avoids exploding Order stage combinations and clarifies transaction boundaries. An order can be Delivered while a refund is in progress; do not collapse two orthogonal facts into one ambiguous status.

**Exercise 22.** A single Shipped and Delivered model cannot represent **some lines dispatched and others pending**. Extract `Shipment(id, orderId, lines/quantities, tracking, stage)` and update each shipment independently. Order can carry a derived/summary state like `PARTIALLY_FULFILLED` with the invariant that shipped quantities never exceed ordered quantities, plus concurrency control when creating shipments.

**Exercise 23.** Type assertions perform zero runtime validation; deserialization may invoke constructors yet remain insufficient if mapping skips checks. Validate **JSON shape/types, valid `kind`, required variant fields, non-negative version, timestamp format and ordering, currency/amount, order linkage, and trusted source identity**. Reject or quarantine invalid payloads; never coerce them into Paid.

**Exercise 24.** Risks include: clients forging payment requests; double charging on retries; gateway charging succeeds then response is lost; gateway charges then DB save fails; race between cancel and charge; last-write-wins without version checks; publishing before commit; broker failures losing events; no reconciliation; amount/currency mismatches.

A sound redesign:

~~~text
1. Authenticate actor and authorize action.
2. Load Order, version, and trusted amount/currency.
3. Create payment intent / idempotency key tied to Order/version.
4. Call gateway with bounded retries and reconciliation.
5. Only once verified successful, build RecordPayment.
6. Pure reducer evaluates Placed + RecordPayment + trusted timestamp.
7. Inside DB transaction:
     update Order WHERE version = expected
     insert Outbox(PaymentRecorded, eventId)
     record inbox/payment reference if needed
8. Commit.
9. Outbox relay publishes event; consumers handle idempotently.
10. On conflict or unknown gateway outcome:
      query real gateway status; never blindly recharge.
~~~

Notably, steps 3–7 in production often require a **dedicated Payment aggregate** tracking intents, pending/captured/failed states, and compensation. No single DB call guarantees atomicity with an external payment gateway; design explicitly for **partial failures**.

## 19. Exercise Completion Checklist

Before considering a state machine ready for an application, review:

| Question | Passing Criterion |
| --- | --- |
| Is business scope clearly defined? | Explicit assumptions for cancellation, payment, shipping, refunds |
| Are stages mutually exclusive? | An Order holds exactly one Stage at any point |
| Is stage-specific data mandatory? | Paid has paymentRef, Shipped has tracking, Cancelled has reason |
| Is the transition table agreed upon? | All valid edges and rejected commands enumerated |
| Are commands separated from events? | Events only describe confirmed outcomes |
| Is the pure reducer side-effect-free? | No clock, DB, HTTP, broker calls, or input mutation |
| Does Rejected preserve state? | No next state or event emitted |
| Does Applied increment version consistently? | New version = old + 1; event matches version |
| Are inputs validated? | Field, range, timestamp, and non-blank checks present |
| Are objects structurally immutable? | Lists/snapshots and nested values protected |
| Do tests cover every edge? | Success, invalid transition, invalid data, terminal cases |
| Are concurrent updates handled? | Version guards/transactions in persistence |
| Are duplicate commands/webhooks handled? | Idempotency keys/inbox and acknowledgment policy |
| Can events be lost after commit? | Transactional outbox/recovery designed |
| Are event sources authenticated? | Never trust paymentRef/tracking/timestamps from untrusted clients |
| Are partial failures handled? | Controlled retries and reconciliation/compensation |
| Is there an evolution plan? | Returns/refunds/partial shipments split into clean aggregate boundaries |

### 19.1. Reviewing the Process One More Time

~~~mermaid
flowchart TD
    A["Specify states and invariants"] --> B["Define Stage as sum type"]
    B --> C["Define Command and Event"]
    C --> D["Transition Result: Applied or Rejected"]
    D --> E["Pure reducer returns new state"]
    E --> F["Test valid and invalid edges"]
    F --> G["Shell: auth, trusted facts, clock"]
    G --> H["Persist with version guard and outbox"]
    H --> I["Idempotent consumer + observability"]
    I --> J["Monitor, evolve workflows as domain grows"]
~~~

### 19.2. Key Functional Programming Concepts to Remember

**Pure function:** `transition` decides solely from three explicit inputs without reading the outside world.

**Immutable data:** before and after Orders are distinct values; snapshots prevent aliasing from mutating state unexpectedly.

**Sum type:** Stage, Command, and Result model **mutually exclusive** possibilities with variant-specific payloads.

**Product type:** OrderLine, Paid, Shipped, and records hold **multiple required fields simultaneously**.

**Higher-order composition / fold:** running a chain of transitions to simulate a workflow, stopping on Rejected and accumulating Events.

**Side effects:** reading databases, processing money, writing an outbox, and publishing events live in the shell; constructing an Event object is data computation, not network emission.

**Laws/invariants:** identical inputs produce equivalent outputs, applied transitions increment version, rejections leave state intact, and timestamps never move backward.

### 19.3. Summary

**Modeling order workflows with sum types** begins by treating status as a **finite set of meaningful possibilities**, not a string or independent boolean flags. A **pure state transition function** turns a business rule table into testable code: taking Order, Command, and contextual data, returning Applied with a new Order and Event, or Rejected with a reason.

This design **eliminates nonsensical states, clarifies valid actions, simplifies testing, and supports controlled state growth**. Yet system correctness does not end at the compiler: **payment verification, version conflicts, idempotency, transactions/outboxes, untrusted external inputs, and distributed failures** still require careful design at the execution boundary.

By keeping **State — Command — Event — Outcome — Effect** clearly separated, you can apply Functional Programming thinking directly inside object-oriented applications: an easily reasoned core paired with a real-world shell owning clear contracts and tests.
