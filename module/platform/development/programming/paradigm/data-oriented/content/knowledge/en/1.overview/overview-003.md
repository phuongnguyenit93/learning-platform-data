# Separating Data from Behavior and Representing Operations Explicitly

## Learning Objectives

After this lesson, you will be able to:

1. Explain what it means to **separate data from behavior** in *Data-Oriented Programming* (DOP).
2. Represent state, operation requests, and results as data structures with clear contracts.
3. Write state transition functions that take **current state + command → new state or error**, making processing flows readable, testable, and reproducible.
4. Distinguish **business transformations** from reading/writing databases, making network calls, or sending notifications.
5. Recognize the limits of this approach and connect it with memory layout, ECS, batch processing, and SIMD when optimizing performance.

## 1. Why Revisit the Relationship Between Data and Behavior?

Imagine the shopping cart feature of an online store. A user selects products, changes quantities, and checks out. The system must keep track of:

- **Current state:** cart ID, product line items, open/checked-out status, data version.
- **User intent:** add product, remove product, request checkout.
- **Business rules:** cannot add items to a checked-out cart; quantity must be a positive integer; cannot check out an empty cart.
- **External side effects:** save the cart to the database, collect payment, send confirmation email.

One implementation might bundle everything into a single object:

```typescript
// Illustrative example of bundling multiple responsibilities, not a complete API.
class ShoppingCart {
  // Owns state, mutates it, and performs I/O all at once.
  async checkout() {
    // Validate data...
    // Mutate fields on this...
    // Write to database...
    // Call payment gateway...
    // Send email...
  }
}
```

To understand what `checkout()` actually does, a reader has to trace object fields, helper methods, and called services. Testing a simple rule like "cannot check out an empty cart" may require setting up a database or mocking numerous dependencies. If an external call fails midway, state may be left partially modified.

**Separating data from behavior** breaks the problem down into clear questions:

1. **What data** is the shopping cart?
2. **What operation** does the user want to perform?
3. Given that data and operation, **what outcome do business rules allow**?
4. Once the outcome is known, **what external effects must the system perform**?

This is a design choice, not a claim that classes, encapsulation, or methods are wrong. A program can still use objects where managing resources, interfaces, or lifecycles is needed. The goal is to **make data and operations explicit**, avoiding reliance on hard-to-observe state mutations.

## 2. What Exactly Are We "Separating"?

In a data-oriented design, four roles can be identified:

| Role | Answers the Question | Shopping Cart Example |
|---|---|---|
| **State data** | What is the system currently recording? | `Cart` containing ID, item list, status, version |
| **Command data** | What change is being requested? | `{ type: "add_item", line: ... }` |
| **Transition** | Is this request valid, and what is the next state? | `transitionCart(cart, command)` |
| **External effect** | How should the result be persisted/transmitted/displayed? | Write database, charge payment, emit event |

An explicit transition typically has the form:

\[
\operatorname{transition}(S, C)
=
\begin{cases}
\operatorname{Success}(S') & \text{when the operation is valid}\\
\operatorname{Failure}(E) & \text{when the operation is rejected}
\end{cases}
\]

Where:

- \(S\) is the initial state, \(C\) is the command, \(S'\) is the new state, and \(E\) is a structured error.
- **The same \(S\) and \(C\)** must yield the same result if the transition is a *pure function*.
- Volatile information such as current time, product price fetched over the network, or actor identity must be passed in as **explicit inputs**, or resolved beforehand in the orchestration layer.

```mermaid
flowchart TD
    A["External Request<br/>HTTP / UI / Queue"] --> B["Validate Data<br/>and Authorization"]
    B --> C["Valid Command"]
    D["Current State"] --> E["transition(state, command)"]
    C --> E
    E --> F{"Result?"}
    F -->|Failure| G["Return Structured Error"]
    F -->|Success| H["Next State"]
    H --> I["Save with Concurrency Control"]
    I --> J["Response / Other Side Effects"]
```

The diagram depicts **order of responsibilities**, not an assumption that every request must be persisted. For instance, previewing a subtotal may only read data and return a value.

### What Does It Mean for an Operation to Be Data?

Instead of calling a method with hidden side effects, we can represent **intent** as a value:

```json
{
  "type": "add_item",
  "line": {
    "sku": "BOOK-01",
    "quantity": 2,
    "unitPriceVnd": 120000
  }
}
```

This value can be logged safely after stripping sensitive fields, validated against a schema, passed across components, or fed into a handler function. The `type` field identifies the operation kind; the remaining fields are its parameters.

**Note:** a request to *add an item* is a **command** (an intent that may be rejected), whereas the fact that an item *was added* is an **event** (an occurrence already accepted/recorded). The two concepts should not be used interchangeably when designing business flows.

## 3. Design Data First: State, Commands, and Contracts

Suppose the application manages open and checked-out carts. We define data shapes independently of the processing logic:

```typescript
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  id: string;
  status: "open" | "checked_out";
  lines: ReadonlyArray<CartLine>;
  version: number;
}>;

type CartCommand =
  | Readonly<{ type: "add_item"; line: CartLine }>
  | Readonly<{ type: "remove_item"; sku: string }>
  | Readonly<{ type: "checkout" }>;
```

These three structures express three distinct concepts:

- `CartLine` is information about **a single product line item**.
- `Cart` is the **state being managed**.
- `CartCommand` is the **set of recognizable operation requests**.

`CartCommand` is a **discriminated union** (a union type discriminated by the `type` field). The compiler can narrow the type inside `switch (command.type)`: for `"remove_item"`, the payload definitely has `sku`; for `"checkout"`, there is no `line` parameter.

### Contracts Are More Than Type Names

We must state the business invariants:

| Data | Contract and Meaning |
|---|---|
| `Cart.id` | Non-empty cart ID assigned by the system under a consistent naming rule |
| `Cart.status` | Only `"open"` or `"checked_out"` is allowed |
| `CartLine.sku` | Non-empty product SKU after trimming leading/trailing whitespace |
| `CartLine.quantity` | Positive safe integer |
| `CartLine.unitPriceVnd` | Non-negative safe integer, in **Vietnamese dong** in this example |
| `Cart.lines` | No two lines share the same `sku` under this lesson's convention |
| `Cart.version` | Change version number, used to detect concurrent updates |
| Checked-out cart | Disallows adding, removing, or checking out again via normal commands |

In TypeScript, `Readonly` prevents certain erroneous assignments **at compile time**; it **does not freeze objects at runtime**. Data from an API, file, or queue also **does not become valid automatically** just because we declare a `CartCommand` type: actual values must still be validated at the I/O boundary.

The example above uses `number` for whole-dong amounts to clarify the concept. Real financial systems require exact rules for currency, pricing, taxes, rounding, numeric bounds, and may need big integers or a decimal library. Do not treat this learning example as a production payment calculation standard.

## 4. Expressing Business Rules as State Transition Functions

We will write a function that takes only `cart` and `command` and returns **success or error**. The function does not read a database, send emails, or mutate the original `cart`.

### 4.1. Representing Results and Errors as Data

```typescript
type DomainErrorCode =
  | "CART_NOT_FOUND"
  | "CART_CLOSED"
  | "INVALID_LINE"
  | "DUPLICATE_SKU"
  | "ITEM_NOT_FOUND"
  | "EMPTY_CART"
  | "WRITE_CONFLICT"
  | "AMOUNT_OVERFLOW";

type DomainError = Readonly<{
  code: DomainErrorCode;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: DomainError }>;

function fail(code: DomainErrorCode, message: string): Result<never> {
  return { ok: false, error: { code, message } };
}

function assertNever(value: never): never {
  throw new Error("Loại command chưa được xử lý");
}
```

With `Result<T>`, success and failure branches are distinguished by `ok`. Callers must inspect the result. Returning errors as data **does not mean every error should be swallowed or turned into a domain error**: dropped network connections, programming bugs, or corrupted storage data may need handling, reporting, and monitoring at another layer.

### 4.2. Standalone Handler Function Without Hidden State

The following snippet uses the types from Sections 3 and 4.1:

```typescript
function isValidLine(line: CartLine): boolean {
  return (
    typeof line.sku === "string" &&
    line.sku.trim().length > 0 &&
    Number.isSafeInteger(line.quantity) &&
    line.quantity > 0 &&
    Number.isSafeInteger(line.unitPriceVnd) &&
    line.unitPriceVnd >= 0
  );
}

function transitionCart(cart: Cart, command: CartCommand): Result<Cart> {
  if (cart.status !== "open") {
    return fail("CART_CLOSED", "Giỏ hàng không còn mở");
  }

  if (!Number.isSafeInteger(cart.version) ||
      cart.version < 0 ||
      !Number.isSafeInteger(cart.version + 1)) {
    throw new RangeError("Phiên bản giỏ hàng không hợp lệ");
  }

  switch (command.type) {
    case "add_item": {
      if (!isValidLine(command.line)) {
        return fail("INVALID_LINE", "Dòng sản phẩm không hợp lệ");
      }
      if (cart.lines.some(line => line.sku === command.line.sku)) {
        return fail("DUPLICATE_SKU", "Sản phẩm đã có trong giỏ");
      }

      return {
        ok: true,
        value: {
          ...cart,
          version: cart.version + 1,
          lines: [...cart.lines, { ...command.line }]
        }
      };
    }

    case "remove_item": {
      if (!cart.lines.some(line => line.sku === command.sku)) {
        return fail("ITEM_NOT_FOUND", "Không tìm thấy sản phẩm");
      }

      return {
        ok: true,
        value: {
          ...cart,
          version: cart.version + 1,
          lines: cart.lines.filter(line => line.sku !== command.sku)
        }
      };
    }

    case "checkout": {
      if (cart.lines.length === 0) {
        return fail("EMPTY_CART", "Không thể thanh toán giỏ trống");
      }

      return {
        ok: true,
        value: {
          ...cart,
          version: cart.version + 1,
          status: "checked_out"
        }
      };
    }

    default:
      return assertNever(command);
  }
}
```

Notable properties:

1. **Explicit inputs:** no `this`, global variables, or hidden services used implicitly by the function.
2. **Each branch corresponds to one operation:** `switch` openly lists all supported behaviors. `assertNever` enables exhaustiveness checking when adding new command variants in a strictly checked union.
3. **Invariants are enforced at the point of processing:** only valid line items are accepted, duplicate SKUs are disallowed, and empty carts cannot be checked out.
4. **The next state is constructed explicitly:** the function returns a new cart record rather than abruptly mutating fields on the input cart.
5. **Expected errors become data:** the UI or API can branch on `error.code` without parsing message strings.

This function **assumes `cart` is already valid internal state** and `command` was produced through an appropriate input validation boundary. `isValidLine` guards several critical invariants, but it does not replace full payload validation, authorization, or verifying product prices against a trusted pricing source.

### 4.3. Running a Sequence of Operations and Inspecting the Output

```typescript
const initial: Cart = {
  id: "CART-41",
  status: "open",
  lines: [],
  version: 0
};

const addCommand: CartCommand = {
  type: "add_item",
  line: {
    sku: "BOOK-01",
    quantity: 2,
    unitPriceVnd: 120_000
  }
};

const added = transitionCart(initial, addCommand);

if (added.ok) {
  const checkedOut = transitionCart(
    added.value,
    { type: "checkout" }
  );

  // added.value:
  // { id: "CART-41", status: "open",
  //   lines: [{ sku: "BOOK-01", quantity: 2,
  //             unitPriceVnd: 120000 }], version: 1 }

  // checkedOut when successful:
  // { ok: true, value: {
  //     id: "CART-41", status: "checked_out",
  //     lines: [...], version: 2
  //   } }
}

// initial is still an empty cart with version = 0.
```

This is a form of **state transition**. The `checkout` command moves the cart from `open` to `checked_out` if it has at least one line item. Calling `checkout` again on a checked-out cart returns `CART_CLOSED`.

Note: transitioning to `checked_out` in the example only expresses a **state rule**; a real commerce system must tie this state to a trusted payment outcome and consistency-preserving workflow. Calling `transitionCart(..., { type: "checkout" })` must not be equated with having actually collected funds.

## 5. Computation Is Another Operation That Can Share the Same Data

We can add a subtotal calculation completely independent of all cart-modification operations:

```typescript
function calculateSubtotal(cart: Cart): Result<number> {
  let total = 0;

  for (const line of cart.lines) {
    // Guard multiplication/addition when using number.
    const lineTotal = line.quantity * line.unitPriceVnd;

    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(total + lineTotal)) {
      return fail(
        "AMOUNT_OVERFLOW",
        "Tổng tiền vượt giới hạn số nguyên an toàn"
      );
    }

    total += lineTotal;
  }

  return { ok: true, value: total };
}

const quote = transitionCart(
  {
    id: "CART-41",
    status: "open",
    lines: [],
    version: 0
  },
  {
    type: "add_item",
    line: { sku: "BOOK-01", quantity: 2, unitPriceVnd: 120_000 }
  }
);

if (quote.ok) {
  const amount = calculateSubtotal(quote.value);
  // On success: { ok: true, value: 240000 }
}
```

Because data and behavior are separated, `Cart` can be used by:

- `transitionCart` to transition state;
- `calculateSubtotal` to compute the monetary total;
- presentation functions to build UI view models;
- analytics functions to aggregate line counts or quantities;
- mapper functions to build DTOs sent to other services.

Functions have **different concerns** without stuffing every behavior into a single cart object.

**Do not duplicate derived data arbitrarily.** If `subtotalVnd` can be computed from line items, storing it redundantly across multiple records increases the risk of the two values drifting out of sync. In some systems, storing the computed total is necessary for performance, price history, or auditing rules; in those cases, clearly define the source of truth and the moment prices are locked.

## 6. Separating I/O Effects from Business Rules

`transitionCart` only answers "given this input, which state is valid?" To use it in an application, you also need to load the cart from storage and persist the new version.

An application orchestration layer can receive its dependencies **via parameters**:

```typescript
interface CartRepository {
  findById(cartId: string): Promise<Cart | null>;

  // Must perform check and write atomically at the data store.
  saveIfVersionMatches(
    next: Cart,
    expectedVersion: number
  ): Promise<boolean>;
}

async function handleCartCommand(
  cartId: string,
  command: CartCommand,
  repository: CartRepository
): Promise<Result<Cart>> {
  const current = await repository.findById(cartId);

  if (current === null) {
    return fail("CART_NOT_FOUND", "Không tìm thấy giỏ hàng");
  }

  const next = transitionCart(current, command);
  if (!next.ok) return next;

  const saved = await repository.saveIfVersionMatches(
    next.value,
    current.version
  );

  if (!saved) {
    return fail(
      "WRITE_CONFLICT",
      "Giỏ hàng đã thay đổi, cần tải lại và thử lại"
    );
  }

  return next;
}
```

Here:

- `handleCartCommand` is the **orchestration layer** (*application service*): reads data, invokes business rules, saves results.
- `transitionCart` remains a **pure function**: it does not know whether the database is PostgreSQL, Redis, or an in-memory fake for tests.
- `saveIfVersionMatches` expresses **optimistic concurrency control**. The data store writes only if the current version still equals `expectedVersion`, and the check/write must be **atomic**.
- `version` increments on every successful state transition. Two requests both reading version 3 cannot both write successfully if the adapter implements the version check properly.

### Why Separate Orchestration?

Suppose two add-item requests arrive almost simultaneously. If both read cart version 3 and overwrite each other, the change from one request can be lost. With `saveIfVersionMatches`, one request succeeds and advances to version 4, while the other receives `WRITE_CONFLICT` so the application can handle it deliberately.

**This example does not include all production requirements.** At the API boundary, you must validate an `unknown` command, verify user authorization to edit the cart, fetch prices from a trusted source, handle database errors, and define a retry strategy. If you need to publish events or send emails after saving, you must consider transactions, the **outbox** pattern, idempotency keys, and replay safety to avoid duplicate notifications or firing notifications when the transaction failed.

Explicitness about operations helps **pinpoint exactly where these concerns must be solved**. It does not automatically solve distributed transactions, security, or network failures.

## 7. Distinguishing Command, Event, and Effect

These three concepts often appear together yet describe different stages:

| Concept | Meaning | Example | Can Be Rejected? |
|---|---|---|---|
| **Command** | Request or intent to perform an operation | `AddItem { sku, quantity }` | Yes; may violate invariants or authorization |
| **Event** | Business fact that has occurred | `ItemAdded { cartId, sku, quantity }` | It is an accepted fact; *processing the event* can still fail |
| **Effect** | Interaction with the world outside pure computation | `saveCart`, `chargePayment`, `sendEmail` | Can fail; must decide handling and retry policy |

Not every system needs an event log. For a simple CRUD app, receiving a command → transitioning state → saving may suffice. For systems integrating multiple services, events communicate what happened, but bring questions of duplicate delivery, ordering, and consistency.

**A more explicit pattern when there are multiple side effects** is for the computation to return both the new state and descriptions of actions to perform:

```typescript
type Effect =
  | Readonly<{
      type: "emit_cart_updated";
      cartId: string;
      newVersion: number;
    }>
  | Readonly<{
      type: "request_checkout";
      cartId: string;
    }>;

type Decision = Readonly<{
  next: Cart;
  effects: ReadonlyArray<Effect>;
}>;
```

Here `Effect` is only a **description of an effect**, not an action that has already occurred. An interpreter layer (*effect interpreter*) decides how to execute it. For example, during tests, that layer can record effects instead of making real network calls. When using this pattern, the timing of persisting data and dispatching effects must still guarantee consistency; simplifying representation does not replace infrastructure reliability.

## 8. Clarifying Conditions, Ordering, and State Ownership

### 8.1. Avoid Implicit Dependencies on Time, Randomness, and Environment

Consider checking whether a promotion is active:

```typescript
// Hard to reproduce because it reads current time implicitly:
function isPromotionActiveImplicit(endAtMs: number): boolean {
  return Date.now() < endAtMs;
}

// Explicit: time is an input to the computation.
function isPromotionActive(
  endAtMs: number,
  nowMs: number
): boolean {
  return nowMs < endAtMs;
}
```

The second function makes boundary-time testing and result reproduction straightforward. The same principle applies to exchange rates, discount rules, configuration sources, or random numbers: if they affect the outcome, specify them in the input contract or pass dependencies in explicitly.

### 8.2. Separating Data Does Not Mean Everywhere Can Mutate Every Field

If every module can directly mutate `cart.status`, invariants are still easily broken. Pure data structures must be paired with **clear ownership**:

- The domain module defines types, constructors/validators, and valid state transitions.
- The application layer controls when reads/writes happen and who has permission to act.
- Presentation, analytics, or integration components generally receive only **copies / read-only values** or narrowly scoped interfaces.

`Readonly` is a design aid; enforcing write permissions also relies on module boundaries, runtime checks, and data workflows. If data contains secrets, avoid dumping entire records into logs or events unnecessarily.

### 8.3. Immutability or In-Place Updates?

This lesson favors creating new states in the cart example because it helps readers track before/after values. However, copying a million-element array for every single change is far too expensive.

A pragmatic rule:

- At **business boundaries**, use data with clear contracts and favor easily verifiable transformations.
- In **large compute loops**, numeric arrays updated in place are valid when a single system owns the memory region.
- For **concurrently shared state**, design appropriate synchronization, versioning, or transactions.

The common thread is not "never `mutate`", but **where state changes, by whom, and under what rules must all be identifiable**.

## 9. Connecting to Memory, ECS, Batch Processing, and SIMD

"Separating data from behavior" is first a choice about **clarity and responsibility organization**. When data volume grows, the question shifts to **how data and processing are arranged so the machine reads less, reads sequentially, and computes more efficiently**.

### Another Example: Entity Simulation

Suppose there are one million objects, each with position and velocity. A per-object design often looks like:

```text
entity1.update(dt)
entity2.update(dt)
entity3.update(dt)
...
```

If every call simply computes position from velocity, we can express the operation centrally:

```text
updatePositions(positions, velocities, dt)
```

Then:

- **Data:** arrays of positions and velocities, potentially laid out as *Structure of Arrays* (SoA).
- **Behavior:** a loop updating positions inside one system.
- **Batch processing:** applying the same transformation across many elements in one pass.
- **Data locality:** placing frequently read values in memory regions favorable to sequential access.
- **SIMD:** potentially processing multiple numeric elements in one operation when language, compiler/runtime, and hardware support it.
- **ECS:** the system can group data by components such as `Position` and `Velocity` and run `MovementSystem` over matching entities.

TypeScript example illustrating the principle:

```typescript
type MotionColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
};

function updatePositions(data: MotionColumns, dt: number): void {
  const size = data.x.length;
  if (
    data.y.length !== size ||
    data.vx.length !== size ||
    data.vy.length !== size
  ) {
    throw new Error("Các mảng phải có cùng kích thước");
  }

  for (let i = 0; i < size; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

This function **intentionally mutates in place**, because the goal is avoiding large allocations along a continuous processing path. It is not a pure function like `transitionCart`, yet which data is read and modified remains explicit in its parameters.

**Points to distinguish:**

1. DOP emphasizes explicit contracts, data flow, and operations; it does not force you to use SoA/ECS.
2. Performance-oriented Data-Oriented Design (DOD) focuses on memory layout and access patterns; it does not require every function to be pure or all data to be immutable.
3. ECS has many component storage strategies; the name ECS alone does not guarantee locality.
4. SoA, batching, or SIMD are only worth adopting when **real measurements** show benefits exceeding the added complexity.

A design can combine pure state transitions at the business layer with in-place updates at the numeric-processing layer. The two levels address two different classes of problems.

## 10. How Testing Becomes Direct

Because state transitions accept inputs and return outputs, we can test with fixed values without spinning up a database.

```typescript
// Reuse the types and functions declared above.
const emptyCart: Cart = {
  id: "C-TEST",
  status: "open",
  lines: [],
  version: 0
};

const checkoutEmpty = transitionCart(
  emptyCart,
  { type: "checkout" }
);

if (checkoutEmpty.ok || checkoutEmpty.error.code !== "EMPTY_CART") {
  throw new Error("Kiểm thử thanh toán giỏ trống thất bại");
}

const first = transitionCart(emptyCart, {
  type: "add_item",
  line: { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 }
});

if (!first.ok) {
  throw new Error("Thêm sản phẩm phải thành công");
}

const duplicate = transitionCart(first.value, {
  type: "add_item",
  line: { sku: "BOOK", quantity: 2, unitPriceVnd: 50_000 }
});

if (duplicate.ok || duplicate.error.code !== "DUPLICATE_SKU") {
  throw new Error("Phải từ chối SKU trùng");
}

if (emptyCart.lines.length !== 0 || emptyCart.version !== 0) {
  throw new Error("Hàm đã làm thay đổi đầu vào");
}
```

These tests verify **important rules** rather than mirroring how the function was implemented. To test the I/O layer, you can use a fake repository to confirm the expected version is passed into `saveIfVersionMatches`, followed by integration tests against the real data store to verify conditional updates are genuinely atomic.

You can expand coverage with *property-based testing*, for instance:

- If a command fails, the input state remains unchanged.
- After every successful transition, `version` increases by exactly one.
- A `checked_out` cart cannot accept further modification commands.
- No two lines share a duplicate SKU after any sequence of valid operations.

These are **behavioral invariants**; they are stronger than testing only single concrete example outputs.

## 11. Comparing Both Styles to Choose the Right Fit

| Criterion | Behavior Embedded in Stateful Objects | Data + Explicit Operations |
|---|---|---|
| Reading an operation | `cart.addItem(item)` | `transitionCart(cart, {type: "add_item", line: item})` |
| Where invariants live | Can live in methods, constructors, setters | Can live in constructors/validators and transition functions |
| Observing changes | Depends on how methods mutate state | Inputs, outputs, and errors are usually clear in the signature |
| Testing | Can be very easy if the object has few dependencies | Easy to test pure functions with values |
| Encapsulation | Built-in class/module access restrictions | Requires designing module boundaries and update permissions |
| Distributing or logging operations | May require converting calls into data | Commands are values that can be validated/serialized |
| Performance | Depends on object model and access patterns | Depends on storage layout, allocations, and function execution |

Not every model with methods causes hidden side effects; an immutable object with pure methods can be perfectly clear. Conversely, a "bag of data" mutable from anywhere can lead to an *anemic domain model* lacking invariant protection. Design quality lies in **consistent boundaries and contracts**, not in whether the `class` keyword appears.

### When Is This Separation Especially Helpful?

- Complex branching business rules needing easy testing and change traceability.
- The same data used by multiple operations without needing shared lifecycle ownership.
- Systems receiving commands over APIs, queues, or UIs.
- Applications needing to replay decisions from stored inputs or audit change history.
- Batch processing or computation over large numbers of entities undergoing uniform operations.

### Trade-Offs Not to Ignore

- **More types and functions:** for tiny apps, adding intermediate layers can make code harder to follow.
- **State copies:** continuous immutable updates on large arrays incur memory and allocation overhead.
- **Unauthorized data mutation:** without encapsulating valid transitions, another module may still break contracts.
- **Evolving command schemas:** when multiple services communicate, you must manage versioning, compatibility, and invalid payloads.
- **I/O remains complex:** pure operations do not automatically solve transactions, retries, authorization, or duplicate event delivery.
- **Guesswork optimization:** jumping prematurely into ECS/SoA without profiling can add complexity with zero speedup.

## 12. Practical Workflow for a New Feature

When designing a feature, you can follow this sequence:

1. **Write down the facts the system needs to record.** Identify records, relationships, valid states, and data units.
2. **Represent user intent as data.** Define concrete commands; avoid one catch-all command packed with unrelated fields.
3. **Place contracts at input boundaries.** Validate schemas, permission scopes, valid values, and trusted data sources.
4. **Write rules as functions with explicit outcomes.** Current data + command → new state or error; pass time/randomness if they affect decisions.
5. **Designate state owners.** Control where state is created, modified, persisted, version-checked, or transacted.
6. **Put I/O in the orchestration layer.** Read/write repositories, call external APIs, and emit events with appropriate reliability guarantees.
7. **Test invariants and failure cases.** Include tests for empty carts, duplicate SKUs, closed carts, concurrency conflicts, and invalid inputs.
8. **Optimize data layout only after measuring.** If bulk processing is a bottleneck, evaluate locality, batching, SoA, ECS, or vectorization.

### Practice Exercises

**Exercise 1 — Make behavior explicit.** A function `updateProfile(userId, fields)` currently updates profile data, computes profile completion status, writes to the database, and sends an email. Propose inputs, pure functions, and I/O steps. If sending the email fails after the save succeeds, how should the system handle it?

**Exercise 2 — Extend commands.** Add a `change_quantity` command with `sku` and `quantity`. Require the new quantity to be a positive integer; if the SKU is not found, return `ITEM_NOT_FOUND`. Only increment `version` on success. Write the extra `switch` branch and a test verifying the original cart is unchanged.

**Exercise 3 — Concurrency control.** Two requests both read cart version 7. Request A adds item A, and Request B adds item B. Describe the condition for `saveIfVersionMatches` to succeed and how the application handles conflict to avoid overwriting either change.

**Exercise 4 — Performance trade-offs.** A system must update coordinates for one million particles every frame. Explain why copying every particle on each loop iteration can be costly. Which parts would you keep pure, which parts would you update in place, and which metrics would you measure before adopting SoA/SIMD?

**Reference Hints:**

- Exercise 1: profile data and edit request go into a validation/transition function; persistence and notifications are external effects. You can store the email job via an outbox for controlled retries.
- Exercise 2: the new command branch should validate quantity, locate the SKU, build a new array via `map`, and increment `version` only when the update succeeds.
- Exercise 3: if check-and-write is atomic, only one request can write from version 7; the other must reload data, inspect it, and decide whether to reapply its command.
- Exercise 4: use contiguous arrays and clearly owned in-place updates on the hot computation path; measure runtime, memory allocations, garbage collection, cache behavior, and result correctness.

## 13. Summary

**Separating data from behavior** helps a program state three things clearly: **what data exists, what operation is requested, and what valid result follows**. When state, commands, transitions, and I/O are represented as recognizable components, code is typically easier to read, test, and reason about responsibility boundaries.

In Data-Oriented Programming, that principle works alongside **data contracts, reducing hard-to-observe mutable state, and explicit processing functions**. When moving to compute-intensive workloads, the same data-centric thinking helps evaluate **memory layout, locality, ECS, batch processing, and SIMD**. These performance techniques must be selected based on real data and measurements; they do not replace requirements for correctness, ownership, and program understandability.
