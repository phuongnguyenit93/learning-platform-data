# Understanding Architecture Through an Order Request Flowing Across Boundaries

## 1. Purpose and Context

Clean Architecture organizes a system into layers with **clear responsibilities** obeying the **Dependency Rule**: source code in inner layers does not depend on outer layers. Business rules can exist and be tested without starting an HTTP server, connecting to a database, or booting a framework.

This lesson traces **a single order-placement request** from entry into the system until a response is returned. Step by step, learners will identify:

- The **Entity** holding business invariants of an order.
- The **Use case (interactor)** orchestrating the order-placement workflow.
- **Input/output boundaries** defining data and operations exchanged with the use case.
- **Interface adapters** translating data at the boundaries of HTTP, external services, and databases.
- The **Composition root** wiring concrete implementations to abstractions needed by the use case.
- How the **Dependency Rule** is preserved even when runtime execution makes outbound calls.

This is a lesson in the **Overview** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**: applying Clean Architecture to separate business policies from UI, databases, and frameworks; designing entities, use cases, boundaries, adapters, a composition root, and dependency tests to refactor systems toward greater changeability.

### End-to-end scenario

A buyer sends the request:

```http
POST /orders
Content-Type: application/json

{
  "customerId": "cus-42",
  "items": [
    { "productId": "BOOK-CLEAN", "quantity": 2 },
    { "productId": "PEN-BLUE", "quantity": 1 }
  ]
}
```

Suppose the catalog confirms both products are active for sale and returns **current prices in VND**: `BOOK-CLEAN = 120000`, `PEN-BLUE = 80000`. The system creates an order with status `PENDING`, persists the data, and responds:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "order_id": "ord-901",
  "status": "PENDING",
  "total_vnd": 320000
}
```

The total is calculated by business policy: `2 × 120000 + 1 × 80000 = 320000 VND`. This example **does not yet perform payment or inventory reservation**; `PENDING` only indicates the order request has been persisted for further processing, not that stock is reserved or payment succeeded. In a real system, customer identity should come from a verified auth session rather than trusting a client-supplied `customerId` field directly.

## 2. Viewing the Same Request from Two Perspectives

### 2.1. Execution flow: who calls whom at runtime?

```mermaid
sequenceDiagram
    autonumber
    actor Buyer as Buyer
    participant C as HTTP Controller
    participant U as PlaceOrder Use Case
    participant Cat as Catalog Adapter
    participant D as Order Entity
    participant R as SQL Order Adapter
    participant P as HTTP Presenter

    Buyer->>C: POST /orders (JSON)
    C->>U: execute(PlaceOrderCommand)
    loop Each product
        U->>Cat: ProductCatalog.findSaleable(id)
        Cat-->>U: ProductSnapshot
    end
    U->>D: Order.place(id, customerId, lines)
    D-->>U: Order (invariants verified)
    U->>R: OrderRepository.save(order)
    R-->>U: Persisted successfully
    U-->>C: PlaceOrderResult
    C->>P: present(result)
    P-->>C: HTTP response model
    C-->>Buyer: 201 Created + JSON
```

This diagram illustrates **runtime calls**. In source code, the use case does not import `CatalogHttpAdapter` or `SqlOrderRepository`: it only knows the **ports/interfaces** `ProductCatalog` and `OrderRepository`. At runtime, polymorphism or dependency injection routes calls to the concrete implementations wired at the composition root.

### 2.2. Source-code dependencies: which module may know which?

```mermaid
flowchart BT
    Domain["Domain / Entities: Order"]
    App["Application / Use Cases: PlaceOrder"]
    Ports["Application / Ports: ProductCatalog, OrderRepository, OrderIdSource"]
    HTTP["Interface Adapters: Controller, Presenter"]
    Infrastructure["Outer Adapters: Catalog HTTP, SQL Repository"]
    Root["Composition Root: startup wiring"]

    App --> Domain
    App --> Ports
    HTTP --> App
    Infrastructure --> Ports
    Infrastructure --> Domain
    Root --> HTTP
    Root --> App
    Root --> Infrastructure
```

**Arrow direction is source-code dependency direction** (imports, type references), not the direction data travels at runtime. The entity imports no HTTP, ORM, repository, logger, or framework; the application also imports no catalog-service SDK or SQL driver. Outer adapters are permitted to know inner types in order to implement ports and convert data.

> Self-check rule: if switching from HTTP to a queue or replacing PostgreSQL with another storage engine forces edits to `Order` or `PlaceOrder` rules, inspect the boundary. A **genuinely business-driven** change may still require editing a use case or entity; Clean Architecture does not mean inner layers never change under new requirements.

## 3. Tracing Data Across Each Boundary

| Step | Receiver and responsibility | Data crossing boundary | What must not leak through |
| --- | --- | --- | --- |
| 1. Ingestion | Router and **controller** receive HTTP, authenticate, validate request structure. | JSON → `PlaceOrderCommand` with strings, numbers, and item list. | `Request`, `Response`, cookies, or HTTP status into entity. |
| 2. Invocation | Use case's **input boundary** receives the normalized command. | `customerId`, `{ productId, quantity }[]`. | Express/NestJS-specific data types. |
| 3. Lookup | Use case calls **output port** `ProductCatalog` for price and saleability. | `productId` → internal `ProductSnapshot`. | Catalog service's raw SDK/DTO directly into use case. |
| 4. Rule enforcement | **Entity** validates quantities, prices, line list, and computes total. | Business data → `Order`. | SQL statements, status codes, or JSON response formatting. |
| 5. Persistence | Use case calls **output port** `OrderRepository`; SQL adapter performs write. | `Order` → database rows/columns. | ORM objects becoming the core business model. |
| 6. Response | Use case returns **result DTO**; presenter turns it into UI/API output. | `PlaceOrderResult` → `201` and JSON with `order_id`. | Use case directly building `res.status(201).json(...)`. |

Three data families should be distinguished. **Transport DTOs** belong to the protocol (HTTP JSON); **use-case commands/results** express business intent and outcome; **entities/value objects** hold state and rules. These shapes may share many similar fields, yet that is not a reason to reuse one class for all three: the purpose of translation is isolating reasons to change.

## 4. Designing Each Part in TypeScript

The following snippets focus on **contracts and logic placement**; imports and library setup details are omitted for clarity. These types can live in `domain/`, `application/`, `adapters/`, `infrastructure/`, and `bootstrap/` folders, though **dependency direction matters more than folder names**.

### 4.1. Entity: technology-independent business policy

```ts
// domain/Order.ts
export type OrderLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

export class DomainViolation extends Error {}

export class Order {
  private constructor(
    readonly id: string,
    readonly customerId: string,
    readonly lines: ReadonlyArray<OrderLine>,
    readonly status: "PENDING"
  ) {}

  static place(id: string, customerId: string, lines: OrderLine[]): Order {
    if (!id.trim() || !customerId.trim() || lines.length === 0) {
      throw new DomainViolation("ORDER_MUST_HAVE_CUSTOMER_AND_LINES");
    }

    const seen = new Set<string>();
    for (const line of lines) {
      if (!line.productId?.trim() || seen.has(line.productId)) {
        throw new DomainViolation("INVALID_OR_DUPLICATED_PRODUCT");
      }
      seen.add(line.productId);

      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        throw new DomainViolation("INVALID_QUANTITY");
      }
      if (!Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd <= 0) {
        throw new DomainViolation("INVALID_UNIT_PRICE");
      }
    }

    const total = lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd, 0
    );
    if (!Number.isSafeInteger(total)) {
      throw new DomainViolation("ORDER_TOTAL_OUT_OF_RANGE");
    }

    return new Order(
      id,
      customerId,
      lines.map((line) => Object.freeze({ ...line })),
      "PENDING"
    );
  }

  get totalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd, 0
    );
  }
}
```

`Order.place(...)` defines what constitutes a valid order, so this rule set holds whether the order originates from HTTP, CLI, events, or a scheduled task. `Order` does not query prices itself because fetching data from the catalog system requires external interaction. In the example, prices are snapshotted onto each order line at creation time. For currencies with fractional units, use an appropriate money/decimal type; here VND is represented as an **integer within JavaScript's safe range**.

### 4.2. Ports: the use case describes what it needs

```ts
// application/ports.ts
export type ProductSnapshot = Readonly<{
  productId: string;
  priceVnd: number;
}>;

export interface ProductCatalog {
  // null: does not exist or currently not saleable
  findSaleable(productId: string): Promise<ProductSnapshot | null>;
}

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export interface OrderIdSource {
  next(): string;
}
```

`ProductCatalog`, `OrderRepository`, and `OrderIdSource` live alongside **application/use cases** because the use case is the side that **needs** these capabilities. They are *output ports*: application defines the contract, and outer adapters implement it. In TypeScript, `OrderRepository` can import `Order` from domain; domain must never know about `OrderRepository`.

### 4.3. Use case: orchestrating a user goal

```ts
// application/PlaceOrder.ts
export type PlaceOrderCommand = Readonly<{
  customerId: string;
  items: ReadonlyArray<{ productId: string; quantity: number }>;
}>;

export type PlaceOrderResult = Readonly<{
  orderId: string;
  status: "PENDING";
  totalVnd: number;
}>;

export class ProductUnavailable extends Error {
  constructor(readonly productId: string) {
    super("PRODUCT_UNAVAILABLE");
  }
}

// Input boundary: adapters call through this contract.
export interface PlaceOrderInputBoundary {
  execute(command: PlaceOrderCommand): Promise<PlaceOrderResult>;
}

export class PlaceOrder implements PlaceOrderInputBoundary {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly orders: OrderRepository,
    private readonly ids: OrderIdSource
  ) {}

  async execute(command: PlaceOrderCommand): Promise<PlaceOrderResult> {
    const lines: OrderLine[] = [];

    for (const item of command.items) {
      const product = await this.catalog.findSaleable(item.productId);
      if (product === null) {
        throw new ProductUnavailable(item.productId);
      }
      lines.push({
        productId: product.productId,
        quantity: item.quantity,
        unitPriceVnd: product.priceVnd
      });
    }

    const order = Order.place(this.ids.next(), command.customerId, lines);
    await this.orders.save(order);

    return {
      orderId: order.id,
      status: order.status,
      totalVnd: order.totalVnd
    };
  }
}
```

Key point: the use case **decides the order of work** (fetch product info → create valid entity → save → report result), without knowing whether lookup uses REST, GraphQL, or SQL queries. `PlaceOrderInputBoundary` is the inbound port; interfaces required by the constructor are outbound ports. The returned result is application data, containing no HTTP status codes. When a use case serves multiple presentation channels, the return DTO can be replaced with an **output boundary** (e.g., `PlaceOrderOutputBoundary.present(result)`); that interface must still be defined on the inside and implemented by a presenter on the outside.

Placing the **positive quantity** rule in `Order` rather than only in the controller protects every order-creation path. Conversely, verifying that JSON `items` is an array belongs to the transport adapter; the entity does not need to understand JSON.

### 4.4. Outbound adapters: translate protocols, do not write policies

The catalog adapter maps external schemas to the application-defined `ProductSnapshot` type:

```ts
// infrastructure/HttpProductCatalog.ts (illustrative code)
class HttpProductCatalog implements ProductCatalog {
  constructor(private readonly http: CatalogHttpClient) {}

  async findSaleable(id: string): Promise<ProductSnapshot | null> {
    const response = await this.http.getProduct(id);
    if (response.status === 404) return null;
    if (response.status !== 200) throw new CatalogUnavailable();

    const external = response.body; // { sku, price_vnd, active }
    if (!external.active) return null;
    return { productId: external.sku, priceVnd: external.price_vnd };
  }
}
```

`CatalogHttpClient` is an HTTP communication detail and `CatalogUnavailable` is an application/infrastructure error normalized at the boundary; the example does not depend on a specific SDK. Adapters should validate returned payloads before mapping in a real implementation. When the external service renames `price_vnd`, most changes stay confined to the adapter.

The persistence adapter maps the entity to tables and can ensure atomic writes of **order header + order lines** when sharing a single database:

```ts
// infrastructure/SqlOrderRepository.ts (illustrative code)
class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: Database) {}

  async save(order: Order): Promise<void> {
    await this.db.transaction(async (tx) => {
      await tx.orders.insert({
        id: order.id,
        customer_id: order.customerId,
        status: order.status,
        total_vnd: order.totalVnd
      });
      await tx.order_lines.insertMany(order.lines.map((line) => ({
        order_id: order.id,
        product_id: line.productId,
        quantity: line.quantity,
        unit_price_vnd: line.unitPriceVnd
      })));
    });
  }
}
```

`Database`/`tx` is only an illustrative interface for the adapter's SQL/ORM operations. The repository **does not** decide which products are bought or the formula for the total; it only maps and stores a validated entity. If the transaction fails, `save` must fail so the use case never returns a false-positive created order.

### 4.5. Inbound adapter and presenter: HTTP lives in the outer layer

```ts
// adapters/http/PlaceOrderHttp.ts (illustrative code)
function presentPlaceOrder(result: PlaceOrderResult) {
  return {
    statusCode: 201,
    body: {
      order_id: result.orderId,
      status: result.status,
      total_vnd: result.totalVnd
    }
  };
}

function makePlaceOrderHandler(useCase: PlaceOrderInputBoundary) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      // Validate shape and types; map JSON to command.
      const command = parsePlaceOrderRequest(req.body);
      const result = await useCase.execute(command);
      const view = presentPlaceOrder(result);
      res.status(view.statusCode).json(view.body);
    } catch (error) {
      const view = mapOrderErrorToHttp(error);
      res.status(view.statusCode).json(view.body);
    }
  };
}
```

In this snippet, `HttpRequest`, `HttpResponse`, `parsePlaceOrderRequest`, and `mapOrderErrorToHttp` belong to the **HTTP adapter**. `parsePlaceOrderRequest` must reject malformed payloads before calling the use case; the controller also obtains `customerId` from authenticated credentials when login exists. `mapOrderErrorToHttp` expresses errors via HTTP—for example, business error `ProductUnavailable` → `422 Unprocessable Content`, `DomainViolation` from invalid command content → `400 Bad Request`, temporary catalog unavailability → `503 Service Unavailable`. Choosing HTTP statuses is an API interface policy, not entity knowledge.

The **input boundary** accepts a neutral command; the use case's **output** is a neutral `PlaceOrderResult`; only the presenter decides `snake_case` keys, `201`, and JSON. Therefore, the same use case can serve a GraphQL resolver or message consumer through different inbound/outbound adapters.

### 4.6. Composition root: the single place wiring concrete dependencies

```ts
// bootstrap/main.ts (illustrative code)
const catalog: ProductCatalog = new HttpProductCatalog(catalogHttpClient);
const orders: OrderRepository = new SqlOrderRepository(database);
const ids: OrderIdSource = { next: () => randomUUID() };

const placeOrder: PlaceOrderInputBoundary = new PlaceOrder(catalog, orders, ids);
httpApp.post("/orders", makePlaceOrderHandler(placeOrder));
```

The composition root knows every concrete implementation in order to select and instantiate the right objects. `PlaceOrder` receives dependencies via its constructor, so unit tests can replace `HttpProductCatalog` or `SqlOrderRepository` with fakes without starting an HTTP server or database. This is **dependency inversion**: application needs determine interfaces; infrastructure depends on those interfaces to fulfill the needs.

## 5. Retracing the Request Path with Concrete Data

1. **Controller** receives `POST /orders`, authenticates the caller, validates JSON, and builds command `{ customerId: 'cus-42', items: [...] }`. It does not calculate totals itself.
2. **Input boundary** `execute` receives the command; the use case calls `ProductCatalog.findSaleable('BOOK-CLEAN')` and `findSaleable('PEN-BLUE')`. At runtime these calls are fulfilled by the HTTP catalog adapter, though the use case knows only the interface.
3. **Catalog adapter** converts an external response such as `{ sku: 'BOOK-CLEAN', price_vnd: 120000, active: true }` into `{ productId: 'BOOK-CLEAN', priceVnd: 120000 }` and returns it to the application.
4. **Use case** builds `OrderLine[]` with two lines and passes it to `Order.place(...)` along with ID `ord-901` supplied by `OrderIdSource`.
5. **Entity** verifies non-empty lines, positive-integer quantities and prices, no duplicate products, and total within safe integer range; then computes `totalVnd = 320000`.
6. **Use case** calls `OrderRepository.save(order)`. `SqlOrderRepository` maps the entity into table rows and commits the transaction.
7. **Use case** returns `{ orderId: 'ord-901', status: 'PENDING', totalVnd: 320000 }`. **Presenter** turns the result into public JSON, and the controller sends `201 Created`.

This path **is not equivalent** to an import chain. For instance, `PlaceOrder` invokes an object of type `ProductCatalog` at runtime, yet `PlaceOrder.ts` never imports `HttpProductCatalog.ts`. Distinguishing **runtime call flow** from **source-code dependency direction** is the key to understanding the Dependency Rule.

## 6. Error Paths Must Also Follow Boundaries

| Situation | Where detected / handled | Suggested response | Why? |
| --- | --- | --- | --- |
| Missing `items` or non-numeric `quantity` | HTTP parser/validator; entity still guards value invariants | `400 Bad Request` | Input shape belongs to the transport protocol; business invariants are guarded independently. |
| Product missing or temporarily not for sale | `ProductCatalog` returns `null`; use case throws `ProductUnavailable` | `422 Unprocessable Content` | Application expresses failure of ordering conditions; HTTP adapter chooses the status code. |
| Quantity equals `0` | `Order.place` throws `DomainViolation` | `400 Bad Request` | No entry channel may create an entity violating policy. |
| Catalog service fails or times out | HTTP catalog adapter translates tech error into meaningful error | `503 Service Unavailable` or `502 Bad Gateway` | Use case does not need to know HTTP SDK-specific exceptions. |
| Save transaction fails | SQL adapter throws; use case does not report success | `500` or `503` depending on cause | Must not return `201` if data was not committed. |

One concrete error path: if `PEN-BLUE` is discontinued, the adapter returns `null`; the use case throws `ProductUnavailable`; the HTTP adapter maps it to an error response. No persistence write is invoked. If writing to the database fails, the exception propagates back across the boundary and the caller receives an error; the transaction must roll back to avoid saving half an order.

For API stability, use clearly named **business error codes** and let adapters translate them into each channel's format. Never expose internal SQL messages or stack traces in JSON returned to users.

## 7. What to Test at Each Layer?

| Test level | Scope | Example expectation |
| --- | --- | --- |
| **Domain unit test** | `Order` only, no HTTP/DB. | Two lines priced `120000`, `80000` with quantities `2`, `1` → total `320000`; quantity `0` must be rejected. |
| **Use-case unit test** | `PlaceOrder` with fake `ProductCatalog`, `OrderRepository`, `OrderIdSource`. | Reads prices from fake, saves one order, returns expected result; catalog returns unavailable product → `save` not called. |
| **Adapter contract/integration test** | HTTP catalog adapter, SQL repository against corresponding dependencies. | `price_vnd` maps accurately to `priceVnd`; transaction saves both header and lines or rolls back. |
| **API test** | Router + controller + presenter + use case. | Valid payload → `201` and schema-compliant JSON; invalid payload → matching HTTP status/response. |
| **Architecture/dependency test** | Import rules across packages. | `domain/` does not import `application/`, `adapters/`, `infrastructure/`; `application/` does not import HTTP/ORM/frameworks. |

A use-case test can be written independently of persistence technology:

```ts
const saved: Order[] = [];
const catalog: ProductCatalog = {
  findSaleable: async (id) => ({
    productId: id,
    priceVnd: id === "BOOK-CLEAN" ? 120000 : 80000
  })
};
const repository: OrderRepository = {
  save: async (order) => { saved.push(order); }
};
const ids: OrderIdSource = { next: () => "ord-901" };

const result = await new PlaceOrder(catalog, repository, ids).execute({
  customerId: "cus-42",
  items: [
    { productId: "BOOK-CLEAN", quantity: 2 },
    { productId: "PEN-BLUE", quantity: 1 }
  ]
});

// Expected: result.totalVnd === 320000
// Expected: result.status === "PENDING"
// Expected: saved.length === 1 && saved[0].totalVnd === 320000
```

Fakes allow fast verification of policies and output ordering, yet they do not prove SQL executes transactions properly; hence adapter integration tests remain necessary. For dependency rules, CI import/module-boundary checks can block use cases from accidentally importing ORMs or HTTP clients.

## 8. What Happens as the System Grows?

In a real application, placing an order typically also has to handle **duplicate orders from client retries, inventory contention, price fluctuations, and post-processing events**. These cases highlight the value of boundaries:

- **Idempotency:** Controller extracts `Idempotency-Key` from HTTP and passes it as a neutral field such as `requestKey` in the command. Application decides the same key yields the same result; repository/transaction enforces uniqueness. Checking the key in the controller without durable guarantees in storage is insufficient against concurrent requests.
- **Inventory:** If stock must be reserved, the use case adds an output port such as `InventoryReservation`; an adapter calls the inventory system. Merely calling `checkStock()` before saving does not prevent race conditions: two orders can both see sufficient stock. Atomic reservation, inventory versioning, or a compensating workflow is required depending on the system.
- **Cross-system transactions:** The SQL transaction in the example guarantees atomicity **only within the same database**. If saving to SQL and calling remote inventory/payment, a SQL transaction cannot roll back an action already completed on another service; consider sagas/compensation, outbox, and idempotent event handling.
- **Pricing/promotion rules:** When discounts depend on business conditions, place calculations and invariants in appropriate domain services/entities/value objects; adapters only fetch conditions or price tables. Selected order prices should be snapshotted with clear policy when catalog prices change.
- **Multi-channel:** Adding a CLI, message-queue consumer, or GraphQL typically needs new adapters and mappings; the application continues using `PlaceOrderInputBoundary` for the same business intent.

Thus Clean Architecture does not automatically provide distributed consistency, security, or performance. It **locates where policies are expressed and where technical mechanisms are implemented** so those concerns can be handled transparently, testably, and with controlled change.

## 9. Common Design Mistakes When Reading Flow Diagrams

| Problematic design | Consequence | How to restore the boundary |
| --- | --- | --- |
| `PlaceOrder` calls `axios.get(...)` or writes SQL statements. | Use case depends on protocols, hard to test and swap infrastructure. | Declare output ports in application; adapters handle Axios/SQL. |
| `Order` is an ORM entity with annotations, sessions, or lazy-loading relations. | Domain depends on framework and persistence state. | Independent business entity; mapper/repository translates between entity and storage model. |
| Controller calculates prices and checks core invariants itself. | Other channels may create invalid orders; rules duplicate. | Controller only parses/delegates; domain/use case owns policies. |
| Use case returns `Response`, `HttpException`, or public JSON schemas. | Business workflow is tied to HTTP interface. | Use case returns neutral results/errors; presenter/controller maps to HTTP. |
| Application directly imports the `SqlOrderRepository` class. | Dependency arrow flips outward despite an interface existing elsewhere. | Application depends on `OrderRepository`; composition root instantiates the SQL implementation. |
| Repository recalculates totals from client-sent data. | Two sources of truth for monetary rules. | Entity governs totals; repository persists only validated snapshots. |

## 10. Practice Exercises on the Order Flow

1. **Draw two separate diagrams:** one `sequence` diagram showing runtime calls and one `import` arrow diagram showing dependencies. Explain why `PlaceOrder → SqlOrderRepository` can appear in execution yet must not appear in imports.
2. **Swap technologies:** replace the catalog HTTP API with cached data, or PostgreSQL with another storage engine. Identify which adapters and composition root code change; verify which rules in `Order`/`PlaceOrder` remain unchanged.
3. **Add a business condition:** customers may order at most 10 units per line. Put the constraint in the entity and add a domain test; explain why checking only in the controller is insufficient.
4. **Design an error path:** suppose the catalog returns 503 after looking up the first product successfully. Should the use case call the repository? Which status should the HTTP adapter return, and what internal error data must not leak?
5. **Extend with stock reservation:** propose an `InventoryReservation` port, pinpoint the risk if reservation succeeds while saving the order fails, and outline a compensating action or eventual-consistency workflow.

### Self-check questions

- Who is responsible for a **valid total amount**? — **Entity/domain** enforces the formula and invariants; the use case supplies trusted price data.
- Who knows the catalog service endpoint and `price_vnd` schema? — The **catalog adapter**, not `PlaceOrder`.
- Who knows HTTP `201` and the `order_id` key? — The **presenter/controller**, not the entity/use case.
- Who chooses `SqlOrderRepository` in production versus a fake in tests? — The **composition root / test setup**.
- Why does the use case calling the repository at runtime not violate the Dependency Rule? — Because **use-case source code depends only on an application-owned interface**; the implementation sits outside and is injected at startup.

Tracing a request from `POST /orders` to `201 Created`, every data transformation should correspond to **an intentional boundary**. That practical perspective distinguishes execution flow from dependency direction while keeping ordering policies changeable and testable independently of UI, databases, and frameworks.
