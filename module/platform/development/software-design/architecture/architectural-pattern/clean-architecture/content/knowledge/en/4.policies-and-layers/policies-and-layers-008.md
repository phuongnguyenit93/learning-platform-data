# Creating a Responsibility Ownership Matrix to Keep Logic Out of the Wrong Layer

In **Clean Architecture**, simply drawing the circles *entity – use case – interface adapter – framework* does not guarantee code is partitioned properly. A controller may still compute discounts, a repository may still decide who can cancel an order, or a use case may still contain SQL queries. The root problem is **not clearly establishing who owns each decision and why that decision belongs there**.

A **responsibility ownership matrix** is a tool that turns the requirements and decisions in a business flow into an inspectable checklist: which decisions belong to domain, use case, port, adapter, or infrastructure; who has authority to change a rule; which component executes it; and which tests prove the layering is sound.

This lesson belongs to the **Policies and Layers** section of Clean Architecture. Its goal is to help learners keep business policies independent of UI, databases, and frameworks under the **Dependency Rule**, while using an ownership matrix when designing entities, use cases, boundaries, adapters, and composition roots, and when refactoring existing systems.

After this lesson, you will be able to:

- Distinguish **owning a decision**, **executing a mechanism**, and **holding operational accountability**.
- Build an ownership matrix from a real use case, populate its core columns, and justify layer placement.
- Identify the work belonging to domain, application, boundaries, adapters, and the composition root.
- Handle commonly confused concerns: validation, authorization, transactions, idempotency, logging, and error handling.
- Use the matrix to spot misplaced logic, plan incremental refactors, and plan dependency and boundary tests.

## 1. Why do we need a responsibility ownership matrix?

Suppose a sales system has an order-cancellation API. The controller executes step by step:

1. Read the token and look up the customer.
2. Query the order directly via an ORM.
3. Check whether the caller owns the order.
4. Check whether the order status allows cancellation.
5. Update the database, write logs, and return JSON.

This flow may work fine today. Yet when order cancellation is added to a customer support app, cancellation permission and status rules are easily re-implemented in the second controller. When switching ORMs, the controller has to change too. When cancellation policy changes, maintainers struggle to locate every place to edit.

Renaming the controller to `CancelOrderService` while keeping all the logic intact solves nothing. You must clearly determine **which component acts as the source of truth for each decision**, and which components merely translate or execute it.

The ownership matrix supports three questions before writing code:

1. **Where does this decision originate?** Business rule, application workflow, protocol, technology, or operational requirement?
2. **Who may change it, and for what reason?** Business stakeholders, use case owners, API team, data team, or operations?
3. **Which components must know and test this decision?** The policy holder, port contract, adapter, or wiring point?

> **Principle:** Every decision should have one clear semantic owner, even though multiple layers may enforce additional safeguards. "One owner" does not mean a check runs in only one place.

## 2. Distinguish four concepts before filling out the matrix

| Concept | Question to answer | Example for order cancellation |
| --- | --- | --- |
| **Business decision owner** | Who determines the truth/validity of the rule? | Order operations decides which statuses can be canceled. |
| **Source-code owner** | Which component holds and enforces the rule? | `Order` entity holds state transition invariants; `CancelOrder` use case orchestrates the request. |
| **Mechanism executor** | Which technology or adapter turns the decision into action? | SQL adapter writes the new status; HTTP adapter returns the response code. |
| **Implementation/operational owner** | Who maintains, reviews, and operates the specific code? | The corresponding application team or infrastructure team. |

Here **"owner" in the architectural matrix** primarily means the component *that owns the logic and reason to change*, not necessarily an individual person's name. Business teams own the rule's meaning; a class or module in code owns how that rule is represented. Keep both perspectives explicit and avoid confusing this with a RACI staffing chart.

### 2.1. Policy differs from mechanism

**Policy** answers "when, is it allowed, and what is a valid outcome?" **Mechanism** answers "using which technology, protocol, or tool is it performed?"

| Policy | Corresponding mechanism |
| --- | --- |
| Only the order owner or authorized support staff may cancel an order. | Middleware verifies token and retrieves identity and permissions from an identity provider. |
| Shipped orders cannot be canceled. | ORM reads/updates the `status` column in the orders table. |
| A successful cancellation must be durably persisted. | SQL transaction, indexes, `UPDATE` statement, optimistic locking. |
| Customers must know whether cancellation succeeded or was rejected. | HTTP status code, JSON body, UI message. |

Technical details can represent critical requirements for security, durability, performance, or observability. Calling them "mechanisms" does not mean they can be neglected. What to avoid is letting technology APIs dictate the shape and placement of business policies.

### 2.2. Layering by reason to change

| Layer / component | Primarily owns | Should NOT own |
| --- | --- | --- |
| **Entity, value object, domain service** | Invariants, calculations, state transitions, and stable domain rules. | HTTP requests, SQL, ORMs, framework objects. |
| **Use case / application service** | Application goal, orchestration order, use-case-level access rules, consistency requirements, and output contracts. | Concrete SQL queries, HTTP response formatting, third-party SDKs. |
| **Boundary / port** | Contracts expressing the core's communication needs. | Verbatim copies of ORM or framework APIs. |
| **Input adapter / controller** | Protocol parsing, format validation, converting inputs for the use case, mapping errors/outputs back to the protocol. | Cancellation policies, fee calculations, entity invariants. |
| **Output adapter / repository implementation** | Data mapping, calling databases/external services, fulfilling mechanisms promised by port contracts. | Sneaking in extra business conditions unknown to domain/use cases. |
| **Composition root** | Instantiating, configuring, and wiring ports to adapters; managing dependency lifetimes. | Rules deciding whether an order may be canceled. |

These are **guiding rules**, not a command of "one class per feature." A decision may require collaboration across layers, yet one component must clearly own the decision's meaning.

## 3. Ready-to-use responsibility ownership matrix template

For each use case or business flow, create one row for **each decision or responsibility with a distinct reason to change**.

| Column | What to record | Check question |
| --- | --- | --- |
| **ID** | Stable identifier, e.g., `CANCEL-03`. | Can reviews and tests point unambiguously to this decision? |
| **Decision / responsibility** | Specific, verifiable statement. | Are multiple policies or mechanisms lumped into one row? |
| **Source of change** | Business policy, use case flow, API contract, storage tech, security/ops. | Who will ask to change this, and why? |
| **Primary architectural owner** | Entity, domain service, use case, port, adapter, composition root... | Is there one clear place owning the decision's meaning? |
| **Executors / collaborators** | Calling layer, adapter, DB constraint, presenter, or related service. | Are boundaries and dependency directions clear? |
| **Boundary contract / data** | Input/output DTOs, domain types, ports, meaningful errors. | Are HTTP/ORM/SDK types leaking inward? |
| **Test evidence** | Unit, integration, architecture tests; specific test cases. | Which test fails if this decision is implemented wrongly? |

Columns such as **rule approver**, **change frequency**, **risk**, or **refactor status** can be added for large projects. Avoid adding so many columns that the team stops updating the matrix.

### Blank template to copy

~~~markdown
| ID | Decision / responsibility | Source of change | Primary owner |
| --- | --- | --- | --- |
| UC-01 | ... | Business / Use case / Protocol / Infrastructure | ... |

| ID | Executors / collaborators | Boundary contract | Verification tests |
| --- | --- | --- | --- |
| UC-01 | ... | ... | ... |
~~~

Splitting the table into two parts in large docs prevents overly wide columns; the shared **ID** links both halves. In project-management tools, all seven columns can remain in one table.

## 4. Process for building the matrix from a real requirement

### Step 1 — Pick a flow with clear start and outcome

Example: "Customer requests order cancellation; the system checks conditions, persists the new state, and responds."

Keep the scope small enough to enumerate every decision, yet complete enough to reveal boundaries. In a large system, build matrices per use case before consolidating shared policies.

### Step 2 — List rules and actions without assigning layers yet

Write each item as a verifiable statement:

- "Caller is authenticated."
- "Caller is the order owner or staff authorized to cancel on behalf."
- "Only orders in `PENDING` or `CONFIRMED` status may be canceled."
- "Successful cancellation must be persisted durably."
- "Two concurrent requests must not silently overwrite each other."
- "API returns clear outcomes for clients."

Avoid vague entries like "process order" or "validate everything," because you cannot tell who owns or tests them.

### Step 3 — Tag each as "decision" or "mechanism"

Try varying technology while holding business logic constant:

- If switching HTTP to CLI, does the cancellation rule still hold? **Yes:** likely domain or use case.
- If migrating PostgreSQL to another datastore, do state-transition rules still hold? **Yes:** should not live solely in the SQL adapter.
- If changing token encryption while keeping permission rules unchanged, what code changes? **Authentication adapter.**

Not every "technology-independent" decision belongs in domain. Orchestration policies for an application goal usually belong in use cases; invariants of business objects usually belong in entities or domain services.

### Step 4 — Select the owner using consistent criteria

Ask in order:

1. **Must the rule always hold for an entity regardless of caller?** Put it in an entity / value object / domain service.
2. **Does the rule describe orchestration, execution permissions, or task sequence for a use case?** Put it in application / use case.
3. **Does the use case need external data or actions?** Define an inner port; outer adapters implement it.
4. **Is the job strictly reading/writing/translating protocols or data?** Put it in an adapter.
5. **Is the job strictly wiring components at startup?** Put it in the composition root.

If the answer is unclear, mark the item **needs decision** and test it against hypothetical changes or tests to settle it. Never allow the same rule to be independently maintained in multiple places.

### Step 5 — Sketch dependencies and boundary data

In Clean Architecture, **source-code** dependencies point inward. Inner rings never import frameworks, databases, or adapters. A use case may call a port to persist data at runtime, yet the port's interface belongs inside and the SQL adapter depends on it.

~~~mermaid
flowchart TB
  subgraph OUT["Outer ring: adapters / frameworks"]
    CT["HTTP Controller"]
    DB["SQL Order Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["CancelOrder Use Case"]
    PORT["OrderStore Port"]
  end
  subgraph DOM["Domain"]
    ORD["Order Entity"]
  end
  CT --> UC
  UC --> PORT
  UC --> ORD
  DB -. "implements / depends on" .-> PORT
  ROOT --> CT
  ROOT --> DB
  ROOT --> UC
~~~

Arrows on the diagram denote **source-code dependencies**, not runtime call order. The outer composition root is allowed to know the components it wires. When using a separate input boundary, the controller depends on the input interface defined by application, and the interactor implements it.

### Step 6 — Attach tests and review "unowned" decisions

Every policy row should have behavioral tests; every important adapter should have integration tests; every architectural dependency rule should have import/module dependency checks if project tooling allows. A matrix with many untested or unowned rows is a strong signal to prioritize refactoring.

## 5. Complete example: responsibility ownership matrix for canceling an order

**Example business assumptions** (not universal rules for every store):

- The system manages **unpaid** orders; refund handling is outside this use case's scope.
- Orders in `PENDING` or `CONFIRMED` status can be canceled. `SHIPPED` or `CANCELED` orders cannot be canceled again.
- Customers can cancel only their own orders; support staff with proper permissions can cancel on a customer's behalf.
- Status updates must prevent lost updates under concurrent modifications.
- The system exposes an HTTP API today and may add an internal staff interface later.

### 5.1. Decision ownership matrix

| ID | Decision or responsibility | Source of change | Primary owner | Executors / collaborators |
| --- | --- | --- | --- | --- |
| C-01 | Parse HTTP request, extract order ID from path. | API protocol | **HTTP controller** | HTTP router, request validator. |
| C-02 | Authenticate caller and produce a trusted identity. | Security mechanism | **Authentication adapter** | Middleware, identity provider. |
| C-03 | Only the owner or staff with cancel-on-behalf permission may request cancellation. | Business access policy | **CancelOrder use case** (or domain policy if shared across use cases) | Controller passes authenticated caller info. |
| C-04 | Only `PENDING` and `CONFIRMED` may transition to `CANCELED`. | Order lifecycle rule | **Order entity / domain policy** | Use case calls `order.cancel()`. |
| C-05 | Load order, check permission, request cancel, persist, and return result in order. | Application workflow | **CancelOrder use case** | Invokes domain and `OrderStore` port. |
| C-06 | Express order read/save needs without tying to a concrete database. | Application contract | **OrderStore port** | `getById`, `saveIfVersion`. |
| C-07 | Map storage records to entities and back. | Persistence technology | **SQL Order adapter** | ORM, SQL, mappers. |
| C-08 | Detect overwrites when two requests modify the same order version. | Data consistency requirement | **Use case/port** defines the guarantee; **adapter** executes atomic check | Version column, optimistic locking; meaningful concurrency error in application. |
| C-09 | Return cancellation result as application data. | Use case contract | **CancelOrder use case** | Output DTO. |
| C-10 | Map outcomes and errors to HTTP `200`, `403`, `404`, `409`. | API protocol | **HTTP controller / presenter** | Error mapper, response DTO. |
| C-11 | Emit technical metrics, traces, and logs. | Operational requirement | **Observability adapter / infrastructure** | Middleware, tracer, logger; does not alter cancellation policy. |
| C-12 | Instantiate repository, use case, controller, and wire dependencies. | Deployment config | **Composition root** | DI container or manual wiring. |

**How to read a row:** C-04 is owned by domain because cancellation eligibility is a lifecycle invariant, even though the SQL adapter updates the `status` column. C-08 has **two clear halves**: use case/port specifies the consistency guarantee, and the adapter chooses how to enforce it; never bury the entire concurrency policy in an undocumented SQL statement.

### 5.2. Boundary contracts and test evidence table

| ID | Boundary contract / data | Required tests |
| --- | --- | --- |
| C-01, C-02 | HTTP request → `CancelOrderInput`; `AuthenticatedActor` from authentication. | Adapter tests: invalid path, malformed body, missing or invalid identity. |
| C-03 | `AuthenticatedActor` + `Order.customerId`. | Use case tests: owner; stranger; staff with and without permission. |
| C-04 | `Order.cancel()` and domain statuses. | Domain tests: allowed and forbidden transitions. |
| C-05, C-06 | `OrderStore`, `CancelOrderInput`, and `CancelOrderOutput`. | Use case tests: correct step order; no save on rejection. |
| C-07, C-08 | `saveIfVersion(order, expectedVersion)`. | Integration tests: data mapping, two competing requests, 0 rows updated. |
| C-09, C-10 | Output DTO / app error codes → HTTP response. | Controller/presenter tests: `403`, `404`, `409`, and success payloads. |
| C-11, C-12 | Logger/tracer; injected ports. | Integration/smoke tests: boots cleanly, logs contain no sensitive data. |

Both tables share the **same IDs** to trace every decision to its proof. When a requirement changes, the team can review all affected rows and their corresponding tests.

## 6. Illustrative code after assigning responsibilities

The TypeScript code below focuses on dependency structure and cancellation rules. Error classes, identity sources, and detailed mapping are condensed to highlight ownership.

### 6.1. Domain owns state transition rules

~~~ts
// domain/order.ts
export type OrderStatus =
  | "PENDING"
  | "CONFIRMED"
  | "SHIPPED"
  | "CANCELED";

export class OrderNotCancelable extends Error {}

export class Order {
  constructor(
    public readonly id: string,
    public readonly customerId: string,
    private currentStatus: OrderStatus,
    public readonly version: number,
  ) {}

  get status(): OrderStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "PENDING" &&
        this.currentStatus !== "CONFIRMED") {
      throw new OrderNotCancelable("Order status does not allow cancellation");
    }
    this.currentStatus = "CANCELED";
  }
}
~~~

The entity knows nothing about HTTP, databases, or identity-system roles. Domain owns the rule: which statuses can transition to `CANCELED`. When all entry points use this entity to change state, cancellation rules stay consistent.

### 6.2. Use case owns orchestration and execution permissions

~~~ts
// application/cancel-order.ts
import { Order } from "../domain/order";

export type AuthenticatedActor = Readonly<{
  userId: string;
  canCancelAnyOrder: boolean;
}>;

export type CancelOrderInput = Readonly<{
  orderId: string;
  actor: AuthenticatedActor;
}>;

export type CancelOrderOutput = Readonly<{
  orderId: string;
  status: "CANCELED";
}>;

export interface OrderStore {
  getById(id: string): Promise<Order | null>;
  saveIfVersion(order: Order, expectedVersion: number): Promise<void>;
}

export class OrderNotFound extends Error {}
export class CancelNotAllowed extends Error {}

export class CancelOrder {
  constructor(private readonly store: OrderStore) {}

  async execute(input: CancelOrderInput): Promise<CancelOrderOutput> {
    const order = await this.store.getById(input.orderId);
    if (order === null) throw new OrderNotFound();

    const isOwner = order.customerId === input.actor.userId;
    if (!isOwner && !input.actor.canCancelAnyOrder) {
      throw new CancelNotAllowed();
    }

    const expectedVersion = order.version;
    order.cancel();
    await this.store.saveIfVersion(order, expectedVersion);

    return { orderId: order.id, status: "CANCELED" };
  }
}
~~~

Critical security point: `AuthenticatedActor` **must come from a trusted authentication mechanism** and never directly from a client-supplied body. The input adapter or an auth boundary supplies the verified identity. The use case decides whether that identity may cancel this order.

`saveIfVersion` expresses an **application requirement**: save only if no concurrent modification occurred. The use case does not care whether optimistic locking uses SQL, NoSQL, or another mechanism.

### 6.3. Storage adapter implements the contract

The SQL adapter can implement `saveIfVersion` with an atomic conditional update:

~~~sql
UPDATE orders
SET status = :new_status,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

The adapter must check the affected row count. If zero rows were updated, it must inspect why and translate it into a concurrency or not-found error matching the application contract. In systems updating multiple records/events together, the adapter also needs a transaction or matching consistency mechanism.

Do not put business conditions like `status IN ('PENDING', 'CONFIRMED')` **exclusively** in the adapter while omitting `Order.cancel()`. SQL constraints can serve as an extra defense layer, yet the domain must still express the rule so other flows cannot accidentally bypass policy.

### 6.4. HTTP adapter converts protocol to input

~~~ts
// infrastructure/http/cancel-order-route.ts (illustrative)
router.delete("/orders/:id", async (request, response, next) => {
  try {
    const result = await cancelOrder.execute({
      orderId: request.params.id,
      actor: {
        userId: request.auth.userId,
        canCancelAnyOrder: request.auth.permissions.includes("order:cancel:any"),
      },
    });
    response.status(200).json(result);
  } catch (error) {
    next(error);
  }
});
~~~

This snippet assumes middleware has already authenticated `request.auth`, validated request shape, and an error handler maps errors deliberately. The controller contains no cancelable-status checks. When switching from HTTP to CLI, the new adapter can call the exact same use case.

### 6.5. Testing rules and dependency boundaries

~~~ts
// Illustrative snippets; assumes assert and required classes are imported.
const shipped = new Order("o-1", "customer-1", "SHIPPED", 2);
assert.throws(() => shipped.cancel(), OrderNotCancelable);

const pending = new Order("o-2", "customer-1", "PENDING", 1);
pending.cancel();
assert.equal(pending.status, "CANCELED");

const saved: Order[] = [];
const fakeStore: OrderStore = {
  async getById() {
    return new Order("o-3", "customer-1", "PENDING", 1);
  },
  async saveIfVersion(order) {
    saved.push(order);
  },
};

await assert.rejects(
  new CancelOrder(fakeStore).execute({
    orderId: "o-3",
    actor: { userId: "someone-else", canCancelAnyOrder: false },
  }),
  CancelNotAllowed,
);
assert.equal(saved.length, 0);
~~~

These tests verify **policies** and **use case behavior** without starting an HTTP server or SQL connection. Separate adapter tests must confirm that version updates are genuinely atomic. Architecture tests can assert `domain` imports neither `application` nor `infrastructure`, and `application` imports no frameworks or ORMs.

## 7. Responsibilities frequently placed in the wrong layer

Some decisions have **policy** and **mechanism** aspects sitting very close together. In the matrix, split them into two linked rows rather than assigning everything to one layer.

| Topic | Policy part / owner | Mechanism part / executor | Sign of wrong layer |
| --- | --- | --- | --- |
| **Validation** | Entity protects invariants; use case validates business conditions of the action. | Controller checks syntax, schema, request field types. | Controller is the only place checking "cancelable status." |
| **Authentication / authorization** | Use case or domain policy decides who may act on which object. | Middleware decodes and verifies tokens; adapter provides trusted identity. | Entity imports a JWT library; only middleware decides per-order access. |
| **Transaction / consistency** | Use case specifies which related changes must succeed or fail together. | SQL adapter, transaction manager, optimistic locking, outbox. | Use case directly calls `BEGIN TRANSACTION` via an ORM API. |
| **Idempotency** | Use case / API contract defines the effect of repeated requests. | Idempotency store, unique keys, message deduplication. | Retrying an HTTP request creates two unintended business actions. |
| **Time** | Domain/use case decides deadlines and how time conditions evaluate. | Clock port, system clock adapter, date/time library. | Entity reads the system clock directly, making tests depend on run time. |
| **Error reporting** | Domain/use case produces business-meaningful errors. | Presenter/controller maps errors to HTTP statuses or other UI forms. | Entity returns `HttpResponse` directly or throws framework errors. |
| **Notifications / integrations** | Use case decides when events must emit or notifications must be requested. | Email provider, message broker, webhook adapter. | External provider API directly decides whether an order may be canceled. |
| **Caching** | Use case/domain requires data fresh enough for valid decisions. | Cache adapter, TTL, invalidation, storage. | Stale cached data bypasses invariants with no consistency strategy. |
| **Logging / tracing** | Business audit policy defines which events must be recorded. | Tracer/logger/metric SDK records technical telemetry. | Domain imports logger SDKs or technical logs replace mandatory audit records. |

### 7.1. One rule may be checked across multiple layers

For example, "order quantity must be a positive integer" can be:

- Checked early by the controller to return clear input validation feedback.
- Checked by the domain / value object to protect invariants across all entry points.
- Enforced by an appropriate database constraint to guard data against bugs in another write path.

This does not necessarily violate DRY. **The domain owns the rule's meaning**, while other layers add safeguards or improve UX. When the rule changes, supplemental checks must be reviewed together so they never become contradictory policies.

### 7.2. A transaction is a guarantee, not just an API call

If canceling an order must also record a business audit log, the use case must specify **which two changes must stay consistent**. A port can offer an atomic operation or a transaction boundary; the adapter decides whether to use a database transaction or an outbox.

If external email or refund calls are also involved, a single SQL transaction does not automatically cover network calls. Consider outboxes, safe retries, idempotency, sagas, or compensation as required. The matrix must record both the **business guarantee** and **execution mechanism**, rather than just writing "transaction: repository."

### 7.3. Assign owners by reason to change, not folder name

A file inside `domain/` that imports `PrismaClient` still depends on an ORM. A file `application/Service` that merely forwards calls to another controller without orchestrating an application goal is not a true use case.

Inspecting import directions and types exposed in method signatures matters more than folder location. In Clean Architecture, outer-ring source dependencies point inward toward inner contracts; runtime calls flow across adapters in the opposite direction.

## 8. Using the matrix to refactor an existing system

When you cannot rewrite the whole app at once, the matrix becomes a refactoring plan slice by slice.

| Current state | Decision to extract | Priority change | How to verify |
| --- | --- | --- | --- |
| Controller contains `if (order.status === ...)`. | Status rule in C-04. | Move cancel behavior into entity; controller invokes use case. | Status unit tests; API regression tests. |
| Controller uses ORM directly. | Orchestration in C-05, storage in C-06/C-07. | Create `OrderStore` port and SQL adapter; inject into use case. | Use case unit tests with fakes; SQL adapter integration tests. |
| User roles checked per route. | Business permission in C-03; identity extraction in C-02. | Standardize trusted actor; move cancel permission check to use case/policy. | Test stranger, owner, support staff; test missing token. |
| Cancellation can overwrite concurrent edits. | Consistency guarantee in C-08. | Add version/concurrency contract; implement conditional update. | Integration test with two competing cancel/edit commands. |
| Use case directly returns framework response objects. | App outcome in C-09, HTTP in C-10. | Return plain output DTO; map to HTTP in adapter. | Adapter tests and dependency checks. |

A practical execution order:

1. **Record current behavior:** identify active APIs or flows, including success and failure cases.
2. **Build an "as-is" matrix:** document where logic actually sits today, even when in the wrong layer.
3. **Build a "target" matrix:** designate policy owners, new contracts, and needed tests.
4. **Add behavioral tests before moving complex logic** if regression risk is high.
5. **Move one decision at a time** in the order domain → use case/port → adapter/composition root; update callers.
6. **Delete the old execution path** once the new path is verified, avoiding two parallel sources of truth.
7. **Run architecture checks:** inspect inward-to-outward imports, duplicated business logic in controllers/SQL, and framework types leaking through ports.

Do not create new classes merely to satisfy "enough layers." When a pure function and rule are already clear, avoid pointless interfaces. Focus on boundaries that contain reasons to change and reduce testing cost.

## 9. Checklist for reviewing a responsibility ownership matrix

Before approving a design or pull request, check:

- [ ] Every rule has **one primary semantic owner**, stated in business language.
- [ ] Every use case has clear responsibilities and input/output contracts.
- [ ] Domain imports no HTTP, ORM, SDK, or adapter classes.
- [ ] Application knows only needed ports and data types; concrete adapters live outside.
- [ ] Controllers do not decide core invariants or business calculations.
- [ ] Repositories/adapters do not sneak in business rules unknown to domain/use cases.
- [ ] Authentication (verifying identity) is separated from authorization (deciding permissions).
- [ ] Transaction/idempotency/concurrency guarantees are stated as requirements with matching mechanisms.
- [ ] Checks across multiple layers share one consistent source of meaning without contradicting each other.
- [ ] Every key decision has verifying tests; key adapters have integration tests.
- [ ] Changing a UI channel or database does not force rewriting related business policies.
- [ ] The composition root clearly shows where ports are wired to concrete adapters.

If the matrix still has vague rows like "process data," "validate input," "handle order," or "business logic," break them down until you can name a **specific decision, specific owner, and specific test**.

## 10. Practice exercises

### Scenario A — Order placement discount

Requirement: orders of 1,000,000 VND or more receive a 10% discount capped at 100,000 VND. The app has a website, an order-import CLI, and a SQL database. Draft at least five rows for an ownership matrix covering the discount formula, fetching unit prices, saving the order, and returning responses.

**Hint:**

| Responsibility | Appropriate owner | Tests |
| --- | --- | --- |
| Compute discount by threshold and cap. | Domain policy / domain service. | Below threshold, at threshold, exceeding cap. |
| Orchestrate fetching prices, computing total, requesting persistence. | `PlaceOrder` use case. | Fake catalog and fake order store. |
| Define reliable price-lookup capability. | `ProductCatalog` port in application. | Contract tests against adapter. |
| Persist finalized price and order. | Persistence adapter implementing `OrderStore` port. | Integration tests and transactions. |
| Return JSON or print CLI output. | Respective input/output adapters. | Channel-specific mapping tests. |

### Scenario B — Users must not view other users' orders

One team puts permission checks in middleware by reading the URL ID and querying the database. Another team checks only inside the use case. Which approach reflects proper ownership?

**Hint:** Middleware can verify identity, normalize caller info, and do preliminary checks. **The decision on access to a specific order** must be owned by a reusable policy in the use case or domain policy so new APIs cannot skip it. Avoid tying the sole policy check to a framework middleware.

### Scenario C — Notification after order cancellation

Requirement: "Upon successful cancellation, the system must record a business event so a notification can be sent; no event may be lost if the process crashes right after saving the order." Classify the requirement and mechanism.

**Hint:** "Successful cancellation must produce a notification event" and "do not lose events" are **behavioral/consistency guarantees** specified by the use case. Writing status plus an outbox record in one transaction, running a worker, and calling an email provider are adapter/infrastructure mechanisms. Tests include transaction rollback, safe republication, and duplicate handling when the worker retries.

### Scenario D — Change impact analysis

A bank wants to migrate transaction data from PostgreSQL to another datastore without changing transaction limit rules. Identify three rows in the matrix that should stay unchanged and three rows that may change.

**Hint:** Domain limit calculation rules, use case orchestration order, and stable port contracts typically remain unchanged if requirements stay constant. Persistence adapters, schema mappings, and composition root wiring may change. Adapter integration tests must be re-run against the new datastore.

## Conclusion

A responsibility ownership matrix turns the advice "put logic in the right layer" into reviewable decisions: **which rule, which source of change, which owner, which contract, and which test**. Domain owns invariants and core policies; use cases own application workflows; ports express inner needs; adapters implement with concrete technologies; the composition root wires components together.

The matrix's value lies not in row count or class count, but in **establishing a single source of truth for every policy, catching inverted dependencies, and isolating impact when UIs, databases, or frameworks change**.
