# Combining Object-Oriented Models at the Boundary with a Data-Processing Core

## Goal and Context

**Data Oriented Programming (DOP)** aims to represent data with clear contracts, reduce hard-to-track state mutations, and let operations act on data rather than hiding inside an object graph. However, that **does not mean eliminating every class or abandoning Object-Oriented Programming (OOP)**.

In real-world applications, components talking to HTTP, databases, SDKs, file systems, or external services often need to manage **lifecycles, connections, configuration, and stateful resources**. Classes and interfaces express those responsibilities very well. Conversely, in the **business-processing or high-volume core**, simple data records and pure functions are easy to test, easy to batch-transform, and convertible to specialized memory layouts when performance demands it.

This lesson focuses on combining both approaches, rather than arguing that one paradigm always beats the other.

After this lesson, you will be able to:

1. Distinguish **integration boundaries** (*boundary/adapters*) from the **data-processing core** by resource access rights and side effects.
2. Keep classes/services where infrastructure state is genuinely managed, while moving business rules into **functions taking and returning explicit data**.
3. Use TypeScript to build an **HTTP request → data validation → business decision → conditional write → DTO** flow for orders.
4. Identify where to place runtime checks, version control, idempotency, and new-state publication boundaries.
5. Switch representations for queries or batch processing without leaking memory/SDK details into the business domain.
6. Incrementally refactor OOP code with hidden state into a testable data-oriented core, measuring impact before optimizing further.

## 1. OOP and DOP Answer Different Questions

An OOP design typically uses **objects encapsulating state and behavior**. That helps when a component must protect invariants, manage resources, or expose a long-lived interface. Yet if every calculation hides inside methods of thousands of independently mutated objects, it becomes hard to see which fields an operation actually reads and writes, what side effects exist, and when data changes.

A DOP design emphasizes:

- **Publicly shaped data with verifiable contracts** (types, units, valid states, ID relationships).
- **Separate processing functions**: clear inputs and outputs; pure wherever possible.
- **Transparent write authority**: only a few places hold authority to change data; readers receive appropriate snapshots or views.
- **Representations matched to access patterns**: records for business actions, numeric arrays/columns for scans, indexes for lookups.
- **Measured performance**: cache locality, batching, ECS, or SIMD used only when benefiting a specific workload.

| Design Question | How OOP Helps | What DOP Thinking Adds |
| --- | --- | --- |
| Who manages DB connections? | Repository/adapter classes, resource init and teardown | The core never opens DBs directly; dependencies stay at boundaries |
| How are orders represented? | Classes with business methods are one option | Plain records with explicit invariants, easy to transform and project |
| Where is order confirmation checked? | Service/domain objects | Pure decision functions with explicit inputs/outputs and errors |
| What does the UI read? | Controllers/query services | DTOs with user-needed fields, never raw internal objects |
| Reports scanning millions of rows? | Might call methods per object | Project to columns/batches and process per access pattern |
| Who is allowed to write? | Encapsulation in adapters | Explicit owners and version publication points |

**Classes do not automatically make programs slow, and pure functions do not automatically make programs fast.** Real cost comes from data layout, memory allocation, access counts, state mutations, side effects, and runtime execution. The goal is pairing the right tools with each responsibility.

## 2. Viewing the Application as Three Contracted Zones

A common diagram:

~~~mermaid
flowchart LR
    A["HTTP / CLI / UI / Queue"] --> B["Inbound boundary: Controller / Parser"]
    B --> C["Core: plain data + decision functions"]
    C --> B
    B --> D["Outbound boundary: Repository / SDK / Event outbox"]
    D --> B
    B --> E["DTO / HTTP response"]
    C --> F["Projections for reports, batches, SoA"]
~~~

These need not be three processes or three microservices. They can be **three modules inside the same application**. The central issue is **dependency direction**:

- The inbound boundary turns untrusted requests into validated commands or data; it knows HTTP/status codes if needed.
- The core does not care whether a request arrived via REST, CLI, or a queue. It knows only data contracts and business rules.
- The outbound boundary executes actual reads/writes: DB, files, network, cache. It can implement interfaces/ports defined by the application.
- The boundary orchestrator wires steps together, manages transactions and authorization, and returns results—**never** burying business rules under I/O calls.

### Responsibility Split Table

| Component | Example | Can Own Mutable State? | Needs HTTP/DB Awareness? |
| --- | --- | --- | --- |
| Inbound adapter | `ConfirmOrderController` | Yes, if only config/infra dependencies | Yes, at the appropriate layer |
| Parser/validator | `parseConfirmCommand` | Usually no | Not when processing extracted payloads |
| Business core | `confirmOrder`, `orderTotalVnd` | Does not mutate inputs; returns new state | No |
| Repository adapter | `SqlOrderRepository` | Yes: pools, transactions, internal cache | Knows DB; needs no HTTP knowledge |
| Query projection | `toOrderSummary` | Not needed; returns new DTO | No |
| Batch/report adapter | `buildAmountColumns` | May own private buffers | Knows buffers, needs no transport knowledge |

Note: **parsers sit at the data-trust boundary**, yet can still be written as pure functions. Whether a class is used at a spot matters far less than which side effects that spot owns.

## 3. Running Case: Confirming an Order

Let's build a feature to confirm a draft order. The example uses order `O-701` with two lines:

- 2 items of `P-01` at `150,000 VND` each.
- 1 item of `P-02` at `80,000 VND`.

Order value is calculated by an illustrative rule:

\[
2 \times 150{,}000 + 1 \times 80{,}000 = 380{,}000\ \text{VND}.
\]

Taxes, discounts, shipping, and revenue recognition timing are excluded. Never use this simplified metric in place of a real accounting contract.

### Domain Model as Plain Data

~~~ts
type OrderStatus = "draft" | "confirmed";

type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  version: number;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

type ConfirmOrderCommand = Readonly<{
  kind: "ConfirmOrder";
  commandId: string;
  orderId: string;
  expectedVersion: number;
}>;

const orderV1: Order = {
  id: "O-701",
  customerId: "C-07",
  version: 1,
  status: "draft",
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const command: ConfirmOrderCommand = {
  kind: "ConfirmOrder",
  commandId: "REQ-701",
  orderId: "O-701",
  expectedVersion: 1,
};
~~~

**Invariants** to protect:

1. Each line has a valid `lineId` unique within the order; `quantity` is a safe positive integer.
2. `unitPriceVnd` is a safe non-negative integer; each line's total and the order total do not exceed `Number.MAX_SAFE_INTEGER`.
3. `version` is a positive integer; each accepted change creates a higher version per contract.
4. Only `draft` status transitions to `confirmed`; empty orders cannot be confirmed.
5. The command must target the matching `orderId` and `expectedVersion`; never silently overwrite newer state.
6. Line prices are the prices already fixed on the order in this example; confirmation does not look up or swap in current catalog prices.

`Readonly` and `readonly` enforce TypeScript type checks, yet do not freeze JavaScript objects at runtime. Therefore repositories, parsers, and adapters must ensure unauthorized writers never mutate shared data.

## 4. Data-Processing Core: Pure Read and Decision Functions

The core knows only data and invariants. First, the order total function:

~~~ts
function orderTotalVnd(order: Order): number {
  let total = 0;
  const lineIds = new Set<string>();

  for (const line of order.lines) {
    if (lineIds.has(line.lineId) || line.lineId.length === 0) {
      throw new Error("Duplicate or empty line ID");
    }
    lineIds.add(line.lineId);

    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0
    ) {
      throw new Error("Invalid quantity or unit price");
    }

    const lineTotal = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Line total exceeds safe integer range");
    }

    total += lineTotal;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Order total exceeds safe integer range");
    }
  }

  return total;
}

console.log(orderTotalVnd(orderV1)); // 380000
~~~

No connections opened, no database queries, no logging, and no mutating `order`. Given identical inputs, it yields identical results or identical validation errors.

### Confirmation Decisions Do Not Persist Directly

We represent both success and rejection as data:

~~~ts
type ConfirmedEvent = Readonly<{
  type: "OrderConfirmed";
  commandId: string;
  orderId: string;
  orderVersion: number;
  totalVnd: number;
}>;

type ConfirmFailureCode =
  | "WRONG_ORDER"
  | "VERSION_CONFLICT"
  | "INVALID_STATE"
  | "EMPTY_ORDER"
  | "INVALID_VERSION"
  | "INVALID_AMOUNT";

type ConfirmDecision =
  | Readonly<{
      ok: true;
      next: Order;
      event: ConfirmedEvent;
    }>
  | Readonly<{
      ok: false;
      code: ConfirmFailureCode;
    }>;

function confirmOrder(
  current: Order,
  input: ConfirmOrderCommand
): ConfirmDecision {
  if (current.id !== input.orderId) {
    return { ok: false, code: "WRONG_ORDER" };
  }

  if (
    !Number.isSafeInteger(current.version) || current.version <= 0 ||
    !Number.isSafeInteger(input.expectedVersion) ||
    input.expectedVersion <= 0
  ) {
    return { ok: false, code: "INVALID_VERSION" };
  }
  if (current.version !== input.expectedVersion) {
    return { ok: false, code: "VERSION_CONFLICT" };
  }
  if (current.status !== "draft") {
    return { ok: false, code: "INVALID_STATE" };
  }
  if (current.lines.length === 0) {
    return { ok: false, code: "EMPTY_ORDER" };
  }

  let total: number;
  try {
    total = orderTotalVnd(current);
  } catch {
    return { ok: false, code: "INVALID_AMOUNT" };
  }

  const version = current.version + 1;
  if (!Number.isSafeInteger(version)) {
    return { ok: false, code: "INVALID_VERSION" };
  }

  const next: Order = {
    ...current,
    version,
    status: "confirmed",
  };

  return {
    ok: true,
    next,
    event: {
      type: "OrderConfirmed",
      commandId: input.commandId,
      orderId: next.id,
      orderVersion: version,
      totalVnd: total,
    },
  };
}

const decision = confirmOrder(orderV1, command);
if (decision.ok) {
  console.log(decision.next.version); // 2
  console.log(decision.next.status);  // "confirmed"
  console.log(decision.event.totalVnd); // 380000
}
console.log(orderV1.status); // "draft" - input stays intact
~~~

`ConfirmedEvent` here is a **data description of the event to record**, not an event already emitted to the outside world. Only after storage commits successfully can the system consider the confirmation recorded. Writing the outbox and order record in the same transaction (when external event publishing is needed) belongs to the infrastructure adapter.

`confirmOrder` neither mutates the source nor emits events itself, so it can be tested without DB, HTTP, or system clocks. **Never cast incoming JSON directly as `Order`**: the core assumes trusted source data; adapters are responsible for verifying data boundaries.

### Why Does This Still Have "Business Behavior"?

Separating processing from objects **does not** mean pushing all rules into controllers. The `draft → confirmed` rule still lives in one clear place: `confirmOrder`. The difference is that the function is called with explicit data and returns results as data, rather than mutating an object referenced in many places.

## 5. Inbound Boundary: Receive Untrusted Data and Normalize

Controllers must not accept an arbitrary-shaped object and pass it straight into the core with `as ConfirmOrderCommand`. Network JSON may miss fields, use strings instead of numbers, or try altering a forbidden field.

The parser below belongs to the **integration boundary**, written purely for easy testing:

~~~ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function requireId(value: unknown, field: string): string {
  if (typeof value !== "string") {
    throw new Error(field + ": must be a string");
  }

  // Example ID rule: trim edges, preserve case.
  const id = value.trim();
  if (!/^[A-Za-z0-9-]{1,60}$/.test(id)) {
    throw new Error(field + ": invalid identifier");
  }
  return id;
}

function parseConfirmCommand(value: unknown): ConfirmOrderCommand {
  if (!isRecord(value) || value.kind !== "ConfirmOrder") {
    throw new Error("Unsupported request kind");
  }

  if (
    typeof value.expectedVersion !== "number" ||
    !Number.isSafeInteger(value.expectedVersion) ||
    value.expectedVersion <= 0
  ) {
    throw new Error("Invalid expected version");
  }

  return {
    kind: "ConfirmOrder",
    commandId: requireId(value.commandId, "commandId"),
    orderId: requireId(value.orderId, "orderId"),
    expectedVersion: value.expectedVersion,
  };
}
~~~

Here trimming IDs is an **example-assumed rule**, not right for every identifier scheme. If IDs allow meaningful whitespace or specific formatting, never alter semantics silently. Similarly, the parser does not default `expectedVersion = 1` when missing.

A request also needs **caller authentication and authorization on the specific order**. Validating JSON shape alone does not prove the caller may confirm order `O-701`.

### Return Data Should Be Separate from Storage Objects

A response shape upon successful confirmation:

~~~ts
type ConfirmResponse = Readonly<{
  orderId: string;
  version: number;
  status: "confirmed";
  totalVnd: number;
}>;

function toConfirmResponse(
  next: Order,
  event: ConfirmedEvent
): ConfirmResponse {
  return {
    orderId: next.id,
    version: next.version,
    status: "confirmed",
    totalVnd: event.totalVnd,
  };
}
~~~

A DTO (*Data Transfer Object*) reflects fields the client needs. It holds no references to repositories, database connections, Maps, or internal buffers; it avoids exposing storage layout and lets the API evolve independently of domain data.

## 6. OOP at the Boundary: Controllers and Repositories as Adapters

Here classes have a clear purpose: a controller is configured with a repository, and the repository manages lifecycle-bound resources. Instead of letting the core instantiate repositories, we define a **port**:

~~~ts
interface OrderRepository {
  load(orderId: string): Promise<Order | undefined>;

  // Must check version and write atomically.
  // If using an outbox, next + event must commit in the same transaction.
  saveIfVersion(
    expectedVersion: number,
    next: Order,
    event: ConfirmedEvent
  ): Promise<boolean>;
}

type ErrorHttpStatus = 400 | 404 | 409 | 422;

type ConfirmHttpResult =
  | Readonly<{ status: 200; body: ConfirmResponse }>
  | Readonly<{
      status: ErrorHttpStatus;
      body: Readonly<{ code: string }>;
    }>;

class ConfirmOrderController {
  constructor(private readonly repository: OrderRepository) {}

  async handle(payload: unknown): Promise<ConfirmHttpResult> {
    let command: ConfirmOrderCommand;

    try {
      command = parseConfirmCommand(payload);
    } catch {
      return {
        status: 400,
        body: { code: "INVALID_REQUEST" },
      };
    }

    // In practice: authenticate and authorize the caller.
    const current = await this.repository.load(command.orderId);
    if (!current) {
      return {
        status: 404,
        body: { code: "ORDER_NOT_FOUND" },
      };
    }

    const result = confirmOrder(current, command);
    if (!result.ok) {
      const status: ErrorHttpStatus =
        result.code === "VERSION_CONFLICT" ? 409 : 422;
      return { status, body: { code: result.code } };
    }

    const saved = await this.repository.saveIfVersion(
      current.version,
      result.next,
      result.event
    );

    if (!saved) {
      return {
        status: 409,
        body: { code: "VERSION_CONFLICT" },
      };
    }

    return {
      status: 200,
      body: toConfirmResponse(result.next, result.event),
    };
  }
}
~~~

The contract in `OrderRepository` matters more than which concrete class implements it:

- `load` must return a record validated against the domain schema, not an arbitrary raw DB object.
- `saveIfVersion` succeeds only if stored state still matches the expected version; **check and write must be atomic** to prevent lost updates.
- With an outbox, writing event and state must share suitable consistency guarantees. Two separate writes do not automatically form one transaction.
- Connection errors, timeouts, retries, transaction rollbacks, and logging belong in adapters or orchestration, never hidden inside `confirmOrder`.
- A command received twice with the same `commandId` needs an **idempotency** policy at the persistence boundary. This illustrative `ConfirmOrderController` **does not yet implement** storing results by key.

### Real Adapters and Test Adapters

You can swap in `SqlOrderRepository`, `InMemoryOrderRepository`, or a remote-service adapter without modifying `confirmOrder`. An in-memory adapter example **intended strictly for single-process demos**:

~~~ts
class InMemoryOrderRepository implements OrderRepository {
  private readonly orders = new Map<string, Order>();
  private readonly pendingEvents: ConfirmedEvent[] = [];

  constructor(seed: readonly Order[]) {
    for (const order of seed) {
      // Test double: seed data must be trusted and
      // not mutated externally during tests.
      this.orders.set(order.id, order);
    }
  }

  async load(orderId: string): Promise<Order | undefined> {
    return this.orders.get(orderId);
  }

  async saveIfVersion(
    expectedVersion: number,
    next: Order,
    event: ConfirmedEvent
  ): Promise<boolean> {
    const current = this.orders.get(next.id);

    if (!current || current.version !== expectedVersion) {
      return false;
    }

    // In a single-loop demo, no await sits between check and write.
    // Not durable, multi-process, or multi-server transactional.
    this.orders.set(next.id, next);
    this.pendingEvents.push(event);
    return true;
  }

  listEvents(): readonly ConfirmedEvent[] {
    return [...this.pendingEvents];
  }
}

const repository = new InMemoryOrderRepository([orderV1]);
const controller = new ConfirmOrderController(repository);
const reply = await controller.handle({
  kind: "ConfirmOrder",
  commandId: "REQ-701",
  orderId: "O-701",
  expectedVersion: 1,
});

console.log(reply.status); // 200
if (reply.status === 200) {
  console.log(reply.body.totalVnd); // 380000
  console.log(reply.body.version);  // 2
}
~~~

The final `await` is **top-level**, suited to TypeScript/JavaScript module environments supporting top-level await; in CommonJS or instructional setups, wrap the demo inside an `async main()`.

Do not use this test double in place of real transactions. It lacks persistence, keyed idempotency, protection against all mutable aliases, authentication/authorization, and multi-process safety. The point of the example is that **the interface allows swapping adapters without changing the core**.

## 7. Reading Data: Separate Projections Without Calling Methods on Every Entity

A read path can return summary information differing from the domain structure:

~~~ts
type OrderSummary = Readonly<{
  id: string;
  status: OrderStatus;
  version: number;
  totalVnd: number;
}>;

function toOrderSummary(order: Order): OrderSummary {
  return {
    id: order.id,
    status: order.status,
    version: order.version,
    totalVnd: orderTotalVnd(order),
  };
}

function listSummaries(orders: readonly Order[]): readonly OrderSummary[] {
  return orders.map(toOrderSummary);
}

console.log(toOrderSummary(orderV1));
// { id: "O-701", status: "draft", version: 1, totalVnd: 380000 }
~~~

`toOrderSummary` opens no database. A query adapter can read one or more Orders, verify read permissions, and invoke this function. If the system maintains a precomputed read model, the adapter can return projections updated per a freshness contract rather than recomputing totals from order lines on every request.

**Never return internal entities directly as responses just for convenience.** Storage structures may hold sensitive fields, complex relations, or mutable references. DTOs constrain exposed data, stabilize contracts, and trim network payloads.

### Separating Read and Write State Does Not Mandate Two Databases

**Command–Query Separation (CQS)** separates read operations from operations that mutate data. **CQRS** at the architectural level can pick distinct read/write models. A pure data core fits both, yet **does not require** event sourcing, message buses, or microservices.

If a read model updates asynchronously, a query might see `version = 1` right after a command commits `version = 2`. That is a **data freshness** decision to declare explicitly: read-your-writes, wait for projection to reach a minimum version, or accept bounded eventual consistency.

## 8. Boundaries Between Pure Functions and Side Effects

A quick identification table:

| Task | Where Should It Live? | Why? |
| --- | --- | --- |
| Validate `draft → confirmed` transition | Core `confirmOrder` | Decidable from input data alone |
| Sum order line values | Core `orderTotalVnd` | Pure, easy to test and reuse |
| Read JSON request, validate types | Parser boundary | Untrusted input, transport-dependent |
| Check permission to confirm order | Application boundary with identity & auth source | Needs caller identity and permissions |
| Load/commit order | Repository adapter | Involves I/O, transactions, infra errors |
| Send notification email | Post-commit side-effect adapter | Must not send if transaction failed |
| Log/trace/metrics | Boundary/infrastructure | Keep out of calculation rules |
| Build `OrderSummary` | Pure function in read/transform layer | Maps domain model to read contract |

For emails or events, pay close attention to **commit order**: sending before the transaction succeeds can notify on a rolled-back confirmation. Calling external services straight after commit can still fail and drop notifications. A transactional outbox or another durable delivery mechanism helps when high reliability is required.

Separating a pure core does not make infrastructure problems vanish. It **moves those concerns to places where they can be controlled and tested independently**, rather than mixing them into domain object methods.

## 9. From Business AoS to SoA for Batch/Reporting When Needed

An `Order` model with lines and statuses suits confirming individual orders very well. Yet a report scanning millions of orders may need only two values: **total amount** and **confirmed flag**. Carrying whole domain objects or invoking class methods on every item is unnecessary there.

We can project into numeric columns and scan them repeatedly:

~~~ts
type ReportColumns = Readonly<{
  totalVnd: Float64Array;
  confirmed: Uint8Array;
}>;

function toReportColumns(
  orders: readonly Order[]
): ReportColumns {
  const totalVnd = new Float64Array(orders.length);
  const confirmed = new Uint8Array(orders.length);

  for (let i = 0; i < orders.length; i++) {
    const order = orders[i]!;
    totalVnd[i] = orderTotalVnd(order);
    confirmed[i] = order.status === "confirmed" ? 1 : 0;
  }

  return { totalVnd, confirmed };
}

function sumConfirmedColumns(columns: ReportColumns): number {
  if (columns.totalVnd.length !== columns.confirmed.length) {
    throw new Error("Report columns are misaligned");
  }

  let sum = 0;
  for (let i = 0; i < columns.totalVnd.length; i++) {
    if (columns.confirmed[i] !== 1) continue;

    sum += columns.totalVnd[i]!;
    if (!Number.isSafeInteger(sum)) {
      throw new Error("Total exceeds safe integer limit");
    }
  }
  return sum;
}

const confirmedOrderResult = confirmOrder(orderV1, command);
if (confirmedOrderResult.ok) {
  const report = toReportColumns([
    orderV1,
    confirmedOrderResult.next,
  ]);
  console.log(sumConfirmedColumns(report)); // 380000
}
~~~

The example puts two **versions of the same order** in the array solely to illustrate status filtering; real business reports **must never double-count multiple versions of the same ID**. An aggregation input set must define a clear snapshot, per-order uniqueness, filter permissions, and observation point.

### Focus on Converting Representation by Need

- `Order[]` is an array of **logical records (AoS)**, convenient for inspecting individual orders.
- `ReportColumns` is a **Structure of Arrays (SoA)** for two fields serving scans.
- `Float64Array` stores numbers in contiguous buffers. Integer VND values within JavaScript's safe integer range are represented exactly by Float64; yet addition/overflow still needs checks in the pipeline.
- Flags `confirmed[i]` and `totalVnd[i]` **must belong to the same order**; filtering/sorting one column out of sync corrupts data even if each value looks valid.
- `Readonly<ReportColumns>` does not prevent writers from mutating `TypedArray` elements. Manage owners and projection publication points explicitly.
- Converting from objects to columns costs time, memory, and checks; for one-off reports, it may not pay off.

**ECS (Entity–Component–System)** applies a similar idea in games/simulations: systems process required component sets without going through each object's full behavior. **Batch processing** groups uniform operations across many items; **SIMD** can operate across numeric lanes if runtime/CPU support it. Simply using `TypedArray` or turning classes into records does not guarantee SIMD or cache improvements.

Measure **total time: read source → build projection → scan → update on changes**, never only the scan loop excluding conversion cost.

## 10. What Breaks If Boundaries Are Designed Poorly?

### Anti-pattern A: Domain Objects with Too Much Authority

~~~ts
// Illustrative counterexample, not a recommended architecture.
class DangerousOrder {
  constructor(
    public status: "draft" | "confirmed",
    private readonly emailClient: { send(s: string): Promise<void> }
  ) {}

  async confirm(): Promise<void> {
    this.status = "confirmed";
    await this.emailClient.send("Order confirmed");
  }
}
~~~

Here `confirm` mutates in-memory state and sends email at once. If email fails, state has already mutated yet the caller sees an error; if a DB write fails afterward, the email has already gone out. The flaw is not `class` syntax, but **side effects mixed into business decisions**.

Cleaner split: decisions produce next state and event descriptions; the application layer commits conditionally; adapters ensure reliable notification delivery per policy.

### Anti-pattern B: Core Depends on SDKs or HTTP Requests

If pricing functions take `Express.Request`, an ORM entity, or an SDK client directly, they couple to infrastructure lifecycles and rules. Unit tests must mock external APIs instead of passing an `Order`. Framework upgrades ripple into domain code. Adapters should convert external objects into validated data before calling the core.

### Anti-pattern C: "Plain Data" That Anyone Can Mutate

~~~ts
const shared = {
  quantity: 2,
};
const ui = shared;
const report = shared;

ui.quantity = 5;
console.log(report.quantity); // 5: report observes unintended mutation
~~~

Not using classes does not automatically eliminate aliasing. Assign write authority or build fresh snapshots at needed boundaries. TypeScript `Readonly` does not lock mutable references at runtime.

### Anti-pattern D: Everything Is a Class or Everything Is an Array

A DB connection with lifecycle and retry logic makes a sensible class. A numeric array running multiple batches makes a sensible data representation. Forcing numeric data through millions of method calls *just to be OOP*, or turning network infrastructure into loose functions without resource management *just to be DOP*, both risk adding needless complexity.

## 11. Consistency, Idempotency, and Version Ownership

A pure core decides accurately only on **the snapshot it receives**. It cannot by itself prevent two people from confirming the same order concurrently.

Suppose A and B both read `version = 1` and call `confirmOrder` with that version. Both produce a `next` at version 2. Only a repository executing conditional check-and-write via transactions or atomic mechanisms ensures two competing writes are never improperly accepted.

Likewise, a command carrying `commandId` may be retried after a client loses a response. Checking `expectedVersion` alone returns `VERSION_CONFLICT` even though the first attempt succeeded. For an **idempotent API**, the application layer needs a store recording results by key and payload fingerprint, distinguishing "retry of same command" from "reusing key for a different command." Idempotency records must commit atomically with the order write to avoid double writes or wrong replies.

### Boundary Checklist

| Guarantee | Who Enforces It? | Can Pure Functions Guarantee It Alone? |
| --- | --- | --- |
| Valid request schema | Parser / inbound boundary | No, if merely passed type-cast data |
| Valid `draft → confirmed` transition | Business core | Yes, on valid input snapshots |
| Caller authorized to edit order | Application boundary and auth system | No, without identity/auth sources |
| Versioned writes without lost updates | Repository / transaction | No |
| Retries do not re-execute commands | Idempotency store at boundary | No |
| Events/emails only after reliable commit | Outbox / delivery adapter | No |
| Queries reflect expected version | Read adapter and freshness policy | No, if projections update asynchronously |
| Report buffers safe from silent edits | Owner / boundary + copy/sync rules | No, not via `Readonly` alone |

**Good boundaries reveal where guarantees belong instead of hiding them.** Every responsibility needs a concrete owner: a DB transaction, a version coordinator, or a single-task write-owned buffer.

## 12. Incrementally Refactoring an Existing OOP System

You do not have to rewrite an entire system to get a data-processing core. A lower-risk path:

1. **Observe current state:** find methods reading/writing many fields, calling SDKs, or triggering unpredictable side effects. Record current business outputs and state transitions.
2. **Define data snapshots:** build an explicit `Order` type or record and a converter from legacy ORM entities/classes to snapshots. Validate values at the boundary.
3. **Extract pure calculations:** move totals, condition checks, and DTO builders into functions taking data and returning results. Test them with fixed data.
4. **Separate decisions from persistence:** create functions like `confirmOrder` returning `next` and event descriptions; old OOP methods can temporarily act as adapters calling these functions.
5. **Move I/O to boundaries:** move DB, email, clock, logs, and retries into controllers/services/repositories while keeping business logic unchanged.
6. **Control concurrency:** establish versioning, transactions, idempotency, and read-model freshness before adding new write paths.
7. **Compare against legacy behavior:** use matching test cases and anonymized real data where appropriate to catch unintended diffs.
8. **Only then optimize representation:** for high-volume workloads, test columnar projections, indexes, or batching; measure total performance and memory.
9. **Phase out legacy bindings:** never leave two competing write authorities without clear conversion/sync rules.

A legacy conversion adapter can be tiny:

~~~ts
type LegacyOrderEntity = {
  getId(): string;
  getCustomerId(): string;
  getVersion(): number;
  getStatus(): OrderStatus;
  getLines(): ReadonlyArray<{
    getLineId(): string;
    getSku(): string;
    getQuantity(): number;
    getUnitPriceVnd(): number;
  }>;
};

function fromLegacyEntity(entity: LegacyOrderEntity): Order {
  const value: Order = {
    id: entity.getId(),
    customerId: entity.getCustomerId(),
    version: entity.getVersion(),
    status: entity.getStatus(),
    lines: entity.getLines().map((line) => ({
      lineId: line.getLineId(),
      sku: line.getSku(),
      quantity: line.getQuantity(),
      unitPriceVnd: line.getUnitPriceVnd(),
    })),
  };

  // Data from adapters still needs invariant checks.
  orderTotalVnd(value);
  if (!Number.isSafeInteger(value.version) || value.version <= 0) {
    throw new Error("Invalid version");
  }
  return value;
}
~~~

This converter illustrates **copying out of infrastructure objects** so the core never accidentally depends on getters or ORM sessions. In production, also check IDs, statuses, relationships, and constraints the legacy adapter might not enforce. Never assume every getter is pure; ORM getters can trigger lazy-loading/I/O. Identify and run conversions at boundaries permitted to perform them.

## 13. Two-Tier Testing: Pure Logic and Effectful Adapters

**Tier 1 — Core tests:** no database, HTTP server, or mocked SDKs. Feed fixed inputs, compare outputs, and verify inputs stay unmodified.

~~~ts
const confirmResult = confirmOrder(orderV1, command);
if (!confirmResult.ok) {
  throw new Error("Valid command must be accepted");
}
if (
  confirmResult.next.status !== "confirmed" ||
  confirmResult.next.version !== 2 ||
  confirmResult.event.totalVnd !== 380000
) {
  throw new Error("Confirmed data incorrect");
}
if (orderV1.status !== "draft" || orderV1.version !== 1) {
  throw new Error("Function mutated input state");
}

const retryAgainstNewVersion = confirmOrder(confirmResult.next, command);
if (retryAgainstNewVersion.ok ||
    retryAgainstNewVersion.code !== "VERSION_CONFLICT") {
  throw new Error("Must detect stale version");
}
~~~

Additional cases to test: empty orders, negative line quantities, non-integer unit prices, amount overflow, already-confirmed status, wrong `orderId`, invalid versions, and duplicate `lineId`s.

**Tier 2 — Adapter tests:** use test doubles or real test infrastructure to verify authorization, transactions, I/O errors, version conflicts, idempotency, events, and HTTP status codes. If confirmation succeeds yet DB and outbox fail to commit together, core unit tests alone cannot catch it.

### Minimum Test Matrix

| Scenario | Expectation |
| --- | --- |
| Confirm valid draft order v1 | Yields v2, `confirmed`, and total `380000` |
| Query before/after on old snapshot | Leaves `orderV1` unmodified |
| Already confirmed status | Rejected, no new event emitted |
| Version mismatch | Rejected, or returns stored result if key already processed |
| Line with quantity 0 or negative price | Rejected |
| Two requests writing v1 concurrently | Only one update commits per chosen mechanism |
| Same idempotency key, same payload | Returns saved result without re-executing |
| Same key, different payload | Rejects improper key reuse |
| DB rollback | Confirmation not treated as committed, no events leaked externally |
| Querying lagging read model | Returns version/freshness per policy |
| AoS and SoA from same data | Computes identically with aligned columns |

## 14. Considerations Before Choosing a Combination

| Signal | Approach Worth Trying | What to Verify |
| --- | --- | --- |
| Small domain, few rules | One module with pure functions + simple adapter | Avoid unnecessary layers |
| Many SDKs/connections | Lifecycle adapter classes with DI | Core stays unaware of SDK details |
| Frequent, hard-to-trace state changes | Immutable state + explicit commands/decisions | Alias control and transactions |
| Read queries differ sharply from writes | Separate DTOs / read projections | Freshness policy and rebuild plan |
| Scanning many records on few fields | AoS → SoA or workload-driven batching | Conversion cost, GC, cache, measured SIMD |
| Large existing ORM/domain classes | Snapshot adapter + incremental refactor | Preserve old invariants and behavior |
| Added complexity outweighs gains | Keep design simple | Correctness, latency, and maintainability |

No single "ideal architecture" fits every project. A small app may need just a few pure functions and a repository; a multi-source system needs specialized adapters; a large simulation engine may need SoA buffers and ECS. **Start from read/write patterns and business contracts**, then pick the right degree of separation.

## 15. Applied Exercises

**Exercise 1 — Assigning Responsibilities.** An app has `OrderController`, `SqlOrderRepository`, `StripeClient`, `Order`, `calculateTotal`, `confirmOrder`, and `EmailSender`. Place each into inbound boundary, core, or outbound boundary; identify which functions should stay unaware of networks and databases.

**Exercise 2 — Separating Side-Effecting Methods.** Given an `OrderService.confirm()` class method that mutates state, writes to DB, and sends email, rewrite it into (a) a pure decision function, (b) a conditional repository commit, and (c) a notification adapter. Explain how to avoid emailing on rolled-back transactions.

**Exercise 3 — Invariants and Versions.** From order `O-701` version 1, call `confirmOrder` to obtain version 2. Verify input remains unchanged and total is `380000`. Then retry confirming against the old version and explain the error. Why does this still not replace database transactions?

**Exercise 4 — Untrusted Data Boundaries.** Given requests with `expectedVersion = "1"`, `commandId = ""`, or an extra field `status = "confirmed"`, explain which are rejected, which a parser may ignore per contract, and why callers must never set order status directly.

**Exercise 5 — Refactoring ORM.** A `LegacyOrderEntity` has getters triggering lazy loading and a price-updating method. Write a read-only snapshot adapter, mark where I/O can occur, and list invariants to verify before calling `orderTotalVnd`.

**Exercise 6 — Reporting Read Path.** Given 10,000 orders, a query needs only the total of confirmed orders. Compare `Order[]` vs. `ReportColumns`. Measure column creation and 1×/100× scans; verify identical results and no double-counting multiple versions of the same ID.

**Exercise 7 — Memory Ownership.** One worker builds `Float64Array` columns while another reads results. Propose snapshots/copy-on-write or separate write regions with explicit publication timing; explain why `Readonly<ReportColumns>` is insufficient to protect buffers.

**Exercise 8 — Architectural Judgment.** In a small service handling a few hundred orders/day, should you immediately split read/write databases, emit events, and rewrite all reports into SoA? State the business conditions, recovery needs, and measurements required before adding complexity.

## Takeaways

**Combining OOP at the boundaries with a data-processing core is not a half-measure; it places each kind of responsibility where it fits best.** Classes and interfaces excel at managing connections, lifecycles, and integration; plain records and pure functions excel at expressing data rules, producing new versions, and enabling isolated testing.

The flow should stay clear: **external data → contract validation → decision core on snapshots → conditional write at authoritative store → data projections for reads**. When a problem is genuinely bounded by access patterns or memory layout, add AoS/SoA, ECS, batching, and SIMD on the appropriate paths. Protect correctness and ownership first, then measure total cost to pick effective optimizations.
