# Interface, Contract, and Component Boundary Design

In software development, a system typically consists of multiple parts working together to solve a problem: user interface, business logic processing, data storage, and external services. They need to coordinate without depending on every internal detail of one another. **Designing interfaces, contracts, and component boundaries** is the way to specify what each part is responsible for, what it is allowed to exchange, and how independently it can change.

This lesson belongs to the **Software Development** topic of the **Computer Science Fundamentals (`COMPUTER_SCIENCE_FUNDAMENTALS`)** module. It connects problem decomposition thinking, data types, program correctness, algorithms, databases, networking, and testing to real-world software design work.

After this lesson, learners can:

- Distinguish user interfaces from programming interfaces and interfaces between components.
- Describe a contract in terms of inputs, outputs, conditions, errors, and behavioral guarantees.
- Define boundaries by responsibility and business rules; identify cohesion and coupling.
- Design an API along with internal communication ports for an order placement example.
- Choose approaches for testing, versioning, and error handling at boundaries.

## 1. Three related yet distinct concepts

Suppose a user clicks the **Place Order** button in an e-commerce application. The screen sends a request to the server, and the server checks the products, calculates the total amount, and saves the order. Each step crosses a boundary.

| Concept | Key question | Example in an ordering system |
| --- | --- | --- |
| **Interface** | How do other components interact with this part? | Place Order button; HTTP `POST /orders`; `createOrder(...)` method |
| **Contract** | During interaction, what may both sides expect and what must they obey? | Quantity is a positive integer; the server calculates the price; errors have clear codes |
| **Component boundary** | Which part owns the responsibilities, data, and changes? | Data-entry UI; order confirmation business logic; data store saving orders |

An interface that merely lists function names or API paths is **not enough** to describe a contract. For example, a function accepting quantity as a `number` type still needs to specify whether `0`, `-1`, decimals, or overly large numbers are valid.

The word **interface** has two common usages:

1. **User interface (UI):** screens, forms, buttons, error messages; helps humans interact with the system.
2. **Programming interface (API/interface/port):** functions, data types, events, or protocols for programs or components to coordinate.

Both types of interfaces are related but serve different consumers. Good UI design does not automatically make an API clear, and vice versa.

## 2. Why define boundaries?

Imagine a shopping cart screen directly writing SQL statements to fetch prices, calculating promotions itself, and then saving to the orders table. In that case, changing a discount rule could force updates across the web UI, mobile app, and database structure. Authorization bugs also easily appear because multiple places have permission to update the same data.

A good boundary provides the following benefits:

- **Focused responsibility:** each important rule has one primary place responsible for it.
- **Reduced dependency:** changing how orders are stored from SQL to another service minimally affects ordering logic.
- **Easier testing:** replace a real database with a fake port in unit tests.
- **Easier coordination:** teams know which data and behaviors they own.
- **Greater safety:** clearly separate user-supplied data from system-authenticated and system-computed data.

Two common mental metrics are:

- **Cohesion:** how closely related the functions within the same component are to a single purpose. A component managing ordering rules has good cohesion; a class that sends emails, queries accounts, calculates taxes, and renders HTML typically has poor cohesion.
- **Coupling:** how many details of another component one component needs to know. Depending on database tables, column names, and internal call ordering increases coupling; depending on a stable contract can reduce the impact of changes.

There is no "standard" number of components for every system. Splitting too small makes network calls, error tracing, and transaction management harder. The goal is **boundaries suited to responsibilities and rates of change**, not dividing the system into as many parts as possible.

## 3. How to determine component responsibilities

Before writing an API, write out the rules in the language of the problem domain:

- The buyer selects products and quantities.
- The system accepts only valid quantities.
- The final order price is retrieved by the server from a trusted source.
- The order belongs to an authenticated user.
- Order placement must handle retried requests caused by lost connections.
- Inventory status can change due to concurrent orders.

From there, responsibilities can be assigned:

| Component | Primary responsibility | Should not be responsible for |
| --- | --- | --- |
| **Web/Mobile UI** | Input entry, displaying cart, reporting understandable status | Deciding final price, directly writing to the orders table |
| **HTTP adapter / controller** | Authentication, reading and syntactically validating requests, mapping errors to HTTP | Containing all ordering rules |
| **Order application service** | Orchestrating the order creation use case, calling required ports | Knowing SQL details or screen UI |
| **Order domain** | Order rules and invariants | Knowing HTTP, JSON, or UI libraries |
| **Catalog/Inventory** | Product information, policy-based pricing, stock or inventory reservation | Deciding how the screen draws buttons |
| **Persistence adapter** | Implementing saving/reading orders via the database | Arbitrarily adding extra business rules |

This is an **illustrative** division, not a mandatory structure. For small applications, components can be modules within a single process. For large systems, some may run as separate services. **Logical boundaries** (who is responsible) and **deployment boundaries** (where it runs) are two separate decisions.

A practical rule is to ask: "If this rule changes, where is the most reasonable place to modify it, and what places should be shielded from that change?"

## 4. Design interfaces from behavior, not from data structures

An interface should express **usage intent**, rather than exposing every internal detail.

For example, an order creation API receives line items and returns a new order. It does not need to return SQL table names, internal foreign keys, transaction states, or database connection strings.

Several principles:

1. **Intent-revealing names.** `createOrder(input)` is easier to understand than `process(data)` or `updateEverything(data)`.
2. **Minimal, strongly typed inputs.** Avoid an arbitrary object containing dozens of unrelated fields.
3. **Outputs include only information the caller needs.** Do not expose hashed passwords, internal tokens, or sensitive data columns.
4. **Separate DTOs from the business model.** JSON transmitted over the network can change its representation without forcing the business domain object to change identically.
5. **Avoid circular dependencies.** UI calls business logic; business logic depends on a storage contract; the storage layer implements that contract.
6. **Design for consumer needs.** Read, write, or admin interfaces can be separated if groups need different capabilities; avoid an overly large interface.

**Example of the difference between internal structure and external contract:**

~~~text
External:
  createOrder(items) -> { orderId, status, totalAmount }

Internal:
  ORDERS(id, customer_id, ...)
  ORDER_ITEMS(order_id, product_id, quantity, snapshot_price, ...)
  transaction, index, lock, cache, retry, ...
~~~

Callers do not need to know whether the system stores data in one table or multiple tables, as long as the observable contract is upheld.

## 5. What does a contract include?

A good contract describes at least **syntax** and **semantics**; depending on the component type, it may also need guarantees on errors, timing, authorization, and consistency.

### 5.1. Inputs, outputs, and data types

- Define field names, types, units, formats, and whether they are required or optional.
- Specify clearly which data may be empty, absent, or `null`.
- Define value domains: quantity is an integer of `1` or greater, product ID is non-empty, item list is non-empty.
- Define currency and representation: for example, total amount is an **integer in VND**, avoiding binary floating-point numbers for calculations requiring high precision.

In multi-currency systems, monetary amounts should accompany currency codes; if using the smallest currency unit, the convention must be explicitly published. A programming language's `number` type **does not automatically guarantee** that a value is a valid integer or free from overflow.

### 5.2. Preconditions, postconditions, and invariants

- **Precondition:** what must be true before execution. Example: caller is authenticated; product list is non-empty; quantities are valid.
- **Postcondition:** what is guaranteed if the operation succeeds. Example: returns an existing order ID; the order belongs to the requesting user.
- **Invariant:** what must always hold for valid states. Example: order total equals the sum of line subtotals finalized under the pricing policy.

This can be visualized notationally:

~~~text
require:
  authenticatedUser
  items.length >= 1
  forall item: item.quantity is integer and item.quantity > 0

on success:
  order.ownerId = authenticatedUser.id
  order.total = sum(acceptedLine.quantity * acceptedLine.unitPrice)
  order.id is unique
~~~

Inputs are checked at **trust boundaries**. The UI may validate early for quick feedback, but the server must still re-validate. Do not trust monetary amounts sent by the browser because users can modify requests.

### 5.3. Errors are also part of the contract

Functions or APIs must distinguish data errors, business errors, and infrastructure errors. A generic string like "Something went wrong" makes it hard for the application to decide whether to let the user edit the form, retry, or contact support.

Example:

| Scenario | Business/application error code | Reasonable reaction |
| --- | --- | --- |
| Invalid quantity | `INVALID_ITEMS` | Display the field that needs correction |
| Product no longer available | `ITEM_UNAVAILABLE` | Prompt to update the cart |
| Same idempotency key sent with different content | `IDEMPOTENCY_CONFLICT` | Report conflict, do not create a new order |
| User unauthenticated | `UNAUTHENTICATED` | Redirect to login step |
| Inventory service temporarily unresponsive | `DEPENDENCY_UNAVAILABLE` | May retry according to policy |

Stable error codes help clients handle errors programmatically; wording in `message` can be localized. Do not expose SQL statements, stack traces, or system secrets in public responses.

### 5.4. Non-functional guarantees

For network communication, the contract may also need to specify:

- **Timeouts and retries:** how long to wait; which errors are retryable; maximum retry count.
- **Idempotency:** whether repeating a request creates duplicate side effects.
- **Consistency:** whether reading immediately after writing reflects new data; whether events may arrive late.
- **Authorization:** who has permission to invoke the operation and access which resources.
- **Load limits:** limits on list size, request rate, and processing time.
- **Observability:** request IDs, error codes, and logs for tracing, while masking sensitive data.

These conditions **do not appear automatically** just because data types or endpoints have been defined.

## 6. Running example: designing order creation

### 6.1. Mapping flow and ownership

~~~mermaid
flowchart LR
    UI["Web / Mobile UI"] --> HTTP["HTTP adapter"]
    HTTP --> APP["CreateOrder use case"]
    APP --> DOMAIN["Order domain"]
    APP --> CP["CatalogPort"]
    APP --> OP["OrderRepositoryPort"]
    CAT["Catalog adapter"] -. "implements" .-> CP
    DB["Database adapter"] -. "implements" .-> OP
    CAT --> CATALOG[("Catalog / Inventory")]
    DB --> DATABASE[("Orders database")]
~~~

Solid arrows represent calls or dependencies in the application flow; dashed arrows represent adapters implementing a port. In dependency-inversion architecture, business logic knows **port contracts**, while the adapter layer knows specific technologies. The diagram simplifies authentication, transaction management, and concurrency control steps.

### 6.2. HTTP contract

**Illustrative request:**

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 7b1b6e79-2a6c-4c17-b950-58be1cfd83e7
Content-Type: application/json

{
  "items": [
    { "productId": "SKU-42", "quantity": 2 }
  ]
}
~~~

**Response on successful creation:**

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_1024

{
  "orderId": "ord_1024",
  "status": "CREATED",
  "currency": "VND",
  "totalAmount": 198000
}
~~~

**Illustrative business error response:**

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "ITEM_UNAVAILABLE",
  "message": "The product is not eligible to be ordered.",
  "details": { "productId": "SKU-42" }
}
~~~

In this design:

- **`customerId` is not in the request JSON.** The server derives identity from verified authentication credentials.
- **Price is not in the request.** The server determines prices and creates a price snapshot for each order line.
- **`totalAmount = 198000`** is solely example data, not a general pricing formula.
- **`Idempotency-Key`** identifies retries of the same operation; requires storage and concurrency handling on the server.
- **`Location`** indicates the address to retrieve the created order; status codes and JSON fields must be consistent with API documentation.

The example uses `409` when order creation conflicts with current resource state. Another API might use `422` for certain business errors if defined and applied consistently. Status `400` is typically for malformed/syntactically invalid requests; `401` when unauthenticated; `403` when permission is denied; `503` for temporarily unavailable dependencies.

### 6.3. Internal interfaces in TypeScript

Suppose the use case does not need to know whether prices come from SQL, a cache, or another service. The ports can be described as follows:

~~~ts
type Item = Readonly<{
  productId: string;
  quantity: number;
}>;

type PricedLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type OrderDraft = Readonly<{
  customerId: string;
  lines: readonly PricedLine[];
  totalVnd: number;
}>;

// Contract: returns one priced line corresponding to each input line,
// matching productId and quantity; throws a coded error if unable to price.
interface CatalogPort {
  quote(items: readonly Item[]): Promise<readonly PricedLine[]>;
}

// Contract: saves the order and finalized price lines as a consistent result;
// returns the identifier of the saved order.
interface OrderRepositoryPort {
  create(draft: OrderDraft): Promise<string>;
}

class OrderProblem extends Error {
  constructor(
    readonly code: "INVALID_ITEMS" | "ITEM_UNAVAILABLE"
  ) {
    super(code);
  }
}

class CreateOrder {
  constructor(
    private readonly catalog: CatalogPort,
    private readonly orders: OrderRepositoryPort
  ) {}

  async execute(input: {
    customerId: string;
    items: readonly Item[];
  }): Promise<{ orderId: string; totalVnd: number }> {
    const items = input.items;
    if (
      items.length === 0 ||
      items.some(
        (item) =>
          item.productId.trim() === "" ||
          !Number.isSafeInteger(item.quantity) ||
          item.quantity <= 0
      )
    ) {
      throw new OrderProblem("INVALID_ITEMS");
    }

    const priced = await this.catalog.quote(items);
    if (priced.length !== items.length) {
      throw new OrderProblem("ITEM_UNAVAILABLE");
    }

    // CatalogPort guarantees VND prices are valid integers and
    // each returned line matches the requested line exactly.
    const totalVnd = priced.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd,
      0
    );

    const orderId = await this.orders.create({
      customerId: input.customerId,
      lines: priced,
      totalVnd,
    });

    return { orderId, totalVnd };
  }
}
~~~

This is an example of **interface design and orchestration flow**, not complete e-commerce implementation code. The controller must authenticate before supplying `customerId`; `CatalogPort` must verify prices and availability; persistence must protect atomicity. A real application also needs to handle request retries, line-item limits, tax/promotion rules, amounts exceeding safe integer bounds, concurrent price changes, and infrastructure failures.

Key takeaway: changing the Catalog adapter from a database query to an HTTP call does not require modifying `CreateOrder` as long as the `CatalogPort` contract is preserved.

### 6.4. Distinguishing type contracts from behavioral contracts

TypeScript helps catch missing fields at compile time, but cannot prove:

- Are the returned prices actually non-negative and matched to the right products?
- Do two concurrent requests reserve the same item beyond available stock?
- Does `OrderRepositoryPort` write the order and order lines atomically?
- Does a retried request create a second order?
- Can user A view user B's order?

Those are **runtime** rules that must be implemented, tested, and observed. Static typing is a useful safeguard, not a substitute for behavioral contracts.

## 7. Trust boundaries, transactions, and concurrency

Boundaries are not merely where one module switches to another. Some boundaries involve **permissions and data sources**:

1. **User device → server:** every field in a request is untrusted data. Must authenticate, authorize, check syntax, and validate rules.
2. **Ordering service → catalog/inventory:** must know whether pricing data is still valid and whether inventory reservation is guaranteed.
3. **Business logic → database:** must specify which operations must succeed or fail together.

For instance, two people buy the last remaining unit of an item simultaneously. If both only read "stock = 1" and then concurrently write orders, the system may oversell. A clean interface does not fix this bug. Appropriate concurrency control is needed, such as conditional stock updates inside a transaction, optimistic/pessimistic locking, or a time-bounded reservation mechanism.

If order creation and inventory reservation live in two independent services, a single SQL transaction typically cannot span both. A workflow with intermediate states, compensating actions, events, and recovery rules may be required. In that case, the contract must state an observable "processing" state and when the order is considered confirmed. Do not claim an operation is complete while a critical part can still fail unhandled.

## 8. Idempotency and request retries

In networked systems, the server may have created an order while the response gets lost. The client application does not know whether creation succeeded, so it retries. If every request creates a new order, the user gets duplicate orders.

**Idempotency** of order creation can be designed using a client-provided key and server-side mechanism:

~~~text
1. Client generates an Idempotency-Key for order placement operation A.
2. Server determines key scope (e.g., userId + key),
   and records a fingerprint of the request payload.
3. First time: run business logic and store the result associated with the key.
4. Resent with same key + same content: return the recorded result.
5. Same key + different content: return a conflict error.
~~~

Must coordinate **concurrency** between holding the key and creating the order (for example, using a unique constraint inside the same transaction or equivalent mechanism). If you only check "does the key exist?" before writing, two simultaneous requests can both pass the check. The contract must also specify key retention duration, behavior for in-flight requests, and how failures before or after order creation are handled.

Not every HTTP operation is idempotent; using the `POST` method does not automatically provide this property. Retrying is only safe when side effects and deduplication policies are clearly understood.

## 9. Designing synchronous and asynchronous boundaries

Not every interaction is a function call with an immediate result.

| Communication style | Example | What the contract must state clearly |
| --- | --- | --- |
| **In-process synchronous** | `CreateOrder` calls `CatalogPort` within the same application | Parameters, results, exceptions, invariants |
| **Network synchronous** | Order API calls inventory service | Schema, timeouts, retries, authorization, consistency |
| **Asynchronous via events** | `OrderCreated` emitted for email sending system | Event data, identifier, version, redelivery, ordering |

An event like `OrderCreated` should express a business fact that already occurred, rather than arbitrarily instructing every component to mutate data in hard-to-control ways. Receivers must be able to handle **duplicate events**, since message queues can redeliver messages upon failure.

Example event payload:

~~~json
{
  "eventId": "evt_402",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-01-10T08:00:00Z",
  "orderId": "ord_1024",
  "customerId": "cus_58"
}
~~~

Senders should publish only necessary information, avoiding leaking sensitive data. Persisting the order and emitting the event need a reliable mechanism, such as a **transactional outbox**, to mitigate the risk of saving an order while losing the event if the process terminates abruptly.

## 10. Changing contracts without breaking existing users

A contract is the meeting point of components; changing one side can break the other. When multiple application versions coexist, **backward compatibility** must be considered.

Initial example:

~~~json
{
  "orderId": "ord_1024",
  "status": "CREATED"
}
~~~

If an optional field needs to be added:

~~~json
{
  "orderId": "ord_1024",
  "status": "CREATED",
  "estimatedDeliveryDate": "2026-01-15"
}
~~~

Adding fields is often **compatible** if receivers tolerate unknown fields and the new field is genuinely optional. Do not assume all consumers accept the change: a decoder configured to "reject unknown fields" can still break.

Changes prone to breaking contracts include:

- Renaming or removing required fields.
- Changing currency units from VND to another unit without notice.
- Changing data types from number to string, or changing the meaning of a status code.
- Tightening input rules so previously valid requests are now rejected.
- Changing when an event is emitted, causing receivers to misinterpret state.

A safe change process can include: identifying active consumers of the contract; expanding the contract to support both old and new forms; deploying receivers before senders start emitting new data; monitoring; announcing a deprecation schedule; and finally removing the old form as planned. Versions in URLs or `schemaVersion` help distinguish contracts but **do not solve** compatibility automatically.

## 11. Testing across each boundary

The same feature can be tested at multiple levels, each catching a different class of issues.

| Testing level | What to verify | Example |
| --- | --- | --- |
| **Unit test** | Rules and orchestration independent of infrastructure | `quantity = 0` is rejected; total computed from valid prices |
| **Contract test** | Provider and caller understand the same schema/behavior | `CatalogPort` always returns matching IDs and quantities; JSON has documented error codes |
| **Integration test** | Adapters work correctly with real dependencies | Order creation saves both header and order lines in one transaction |
| **End-to-end test** | Full flow from UI to final data | User clicks place order, sees the right order status |
| **Concurrency/resilience test** | Resource contention, lost responses, retries | Two requests sent with the same key; two orders competing for the last unit |

An example unit test using fake ports:

~~~ts
const fakeCatalog: CatalogPort = {
  quote: async (items) =>
    items.map((item) => ({
      ...item,
      unitPriceVnd: 99000,
    })),
};

const fakeOrders: OrderRepositoryPort = {
  create: async () => "ord_test_1",
};

const useCase = new CreateOrder(fakeCatalog, fakeOrders);

const result = await useCase.execute({
  customerId: "cus_test",
  items: [{ productId: "SKU-42", quantity: 2 }],
});

console.assert(result.orderId === "ord_test_1");
console.assert(result.totalVnd === 198000);
~~~

This test only proves that the **use case** behaves properly with the two supplied fake ports. It does not prove that the database adapter handles transactions properly, that inventory prevents overselling, or that the API enforces authorization. Testing layers must complement each other.

**One way to use contract tests:** consumers specify the expectations they genuinely rely on; providers run tests to ensure new versions still satisfy them. This is a safeguard when components are developed or deployed independently.

## 12. Signs of poor boundary design

### 12.1. Interface is just a thin wrapper around the database

If an API exposes statements like `updateColumn(table, rowId, value)`, callers become coupled to table structure and can bypass business rules. Provide intent-based operations like `changeShippingAddress(orderId, address)` with specific permissions and conditions.

### 12.2. Duplicating rules across multiple places

If the UI, API, and payment service each compute totals using different algorithms, results easily diverge. The UI may display an estimated price, but one authoritative source must finalize the amount according to clear policies and timing.

### 12.3. Components know too many details about each other

If service A knows B's internal data schema, a column change can ripple across multiple modules. Place a stable contract at the boundary and map DTOs to internal models inside the adapter.

### 12.4. Catching all errors and returning success

Catching exceptions and returning HTTP `200` with a "failed" message confuses clients, monitoring, and retry policies. Classify errors and choose statuses and messages according to the contract; do not hide errors the system needs to know about for recovery.

### 12.5. Splitting into too many services too early

An in-process function call is much cheaper and easier to trace than a network call. Service extraction should happen only when there are concrete benefits such as operational independence, load scaling, data ownership, or rate of change; at that point, latency, network failures, deployment, and observability must be accounted for.

## 13. Practical workflow for designing a component

1. **State the use case:** Who does what, what outcome is valuable, when is it rejected?
2. **List invariants:** What must always remain true about data and behavior?
3. **Identify owners of rules and data:** Which component holds final authority?
4. **Draw interaction flows:** Who calls whom, which trust boundaries does data cross, which parts must be synchronous?
5. **Define interfaces:** Operation names, input/output types, schemas, units, and required fields.
6. **Write behavioral contracts:** Preconditions, postconditions, error codes, permissions, timeouts, retries, idempotency, and consistency.
7. **Assess change impact:** If the database changes, fields are added, or multiple app versions run concurrently, who is affected?
8. **Select tests by risk:** Unit for rules, contract for compatibility, integration for adapters, E2E and concurrency for critical flows.

The following small table can serve as a contract draft before implementation:

| Item | Example entry |
| --- | --- |
| Behavior | Create an order from a list of products |
| Caller | Authenticated user via the application |
| Input | `productId`, `quantity`, `Idempotency-Key` |
| Success output | `orderId`, `status`, `totalAmount`, `currency` |
| Conditions | `quantity > 0`; valid products; server-determined pricing |
| Errors | `INVALID_ITEMS`, `ITEM_UNAVAILABLE`, `IDEMPOTENCY_CONFLICT` |
| Ownership | Order service creates orders; Catalog/Inventory provides pricing and availability |
| Guarantees | Prevents duplicate order creation within published key scope/lifetime |
| Needed tests | Retried requests, out-of-stock products, dependency failures, concurrency |

## 14. Practice exercises

**Exercise 1 — Finding boundaries.** A learning application has assignment submission, grading, and notification features. Propose three components with clear responsibilities. Explain where a synchronous contract is needed and where events are appropriate.

**Exercise 2 — Completing a contract.** Given an interface `submitAnswer(questionId, answer)` returning `score`. Determine: what inputs are valid, access permissions, what happens if a user submits twice, whether the score might not be available immediately, and appropriate error codes.

**Exercise 3 — Finding design flaws.** An API accepts JSON containing `userId`, `items`, and `totalPrice` and stores it verbatim in the database. Point out the violated trust boundaries and redesign so the server authoritatively determines the user and monetary amount.

**Exercise 4 — Assessing compatibility.** An API returns `priceVnd` as an integer. The development team renames it to `amount` and changes the value to a string. Evaluate what errors old client versions might encounter and outline a safe transition sequence.

**Exercise 5 — Testing deduplication.** Create a test suite for two requests sharing the same `Idempotency-Key` but with (a) identical payload, (b) different payload, (c) sent concurrently, and (d) first request succeeds but response is lost.

Hint for solving: write **rules and expected observations** before picking a framework or database. A good solution explains who owns the rules, what callers are guaranteed, and how failure scenarios are represented.

## 15. Key takeaways

- An **interface** is the point of interaction; a **contract** is the commitments at that point; a **boundary** defines responsibilities and dependencies.
- Data types express only part of a contract. Correctness also depends on business conditions, permissions, errors, concurrency, and side effects.
- Designing around behavior and data ownership reduces coupling to implementation details.
- All data entering the system from untrusted sides must be authenticated and validated on the server.
- Stable contracts allow individual components to change; contract, integration, and failure-case testing verify those promises.

As you continue studying databases, operating systems, computer networks, and distributed systems, keep asking: **which component owns state, what is guaranteed when failures occur, and how much must callers know?** These questions connect computer science fundamentals to software design that can evolve and operate over the long term.
