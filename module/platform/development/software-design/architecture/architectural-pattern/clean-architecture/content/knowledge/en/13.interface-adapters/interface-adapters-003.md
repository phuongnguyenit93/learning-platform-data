# Separating Controllers, Presenters, Persistence Adapters, and Integration Adapters

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the responsibilities and **reasons to change** of four interface adapter groups: **controller**, **presenter**, **persistence adapter**, and **integration adapter**.
2. Distinguish **runtime call flow** from **source code dependency direction** according to Clean Architecture's Dependency Rule.
3. Design input boundary, output boundary, repository port, and external-service port contracts owned by the application, without exposing HTTP, ORM, or partner SDK types.
4. Perform data and error mapping at each boundary, protecting domain model validity and sensitive data.
5. Wire adapters at the composition root, test each responsibility independently, and recognize design flaws when controllers, presenters, or adapters contain too much business policy.

## 1. What Do Interface Adapters Do?

In Clean Architecture, the **Interface Adapters** ring converts data between the perspective of **use cases/entities** and the perspective of **user interfaces, storage, and external services**. Adapters themselves are not where overall business policy is decided.

For example, a buyer wants to change the delivery address before an order ships. When handling this, the application may need to:

- Receive an HTTP request containing the address and identify the logged-in buyer.
- Check policy: does the buyer own the order, and is the order still allowed to change its address?
- Ask an external service to verify delivery coverage and standardize the address.
- Save the new address in the database with a mechanism preventing overwrites when the order changes concurrently.
- Return the accepted address or a rejection reason to the client conforming to the API contract.

These five tasks should not be crammed into a controller hundreds of lines long. Separating responsibilities ensures that the policy on **when an address may be changed** does not have to change just because REST switches to CLI, PostgreSQL switches to another storage engine, or the address-verification provider changes.

### Four Roles to Remember

| Component | What does it receive? | What does it convert into? | When does it change? |
| --- | --- | --- | --- |
| **Controller** (inbound adapter) | HTTP/GraphQL/CLI request, authentication data | Use case input model/command | Changing endpoints, transport, auth mechanism, or request format |
| **Presenter** (outbound presentation adapter) | Use case response model | JSON/view model, HTTP status, CLI message | Changing UI, response format, or API contract |
| **Persistence adapter** (outbound data adapter) | Read/write requests via repository port | SQL, ORM, data rows, commit outcomes | Changing DBMS, schema, ORM, transactions, or storage mechanism |
| **Integration adapter** (outbound service adapter) | Calls via external-service port | HTTP/SDK/messages to third-party systems; normalized responses | Changing partners, endpoints, auth, retries, SDK, payload |

An application may also have inbound adapters from message queues, schedulers, or batch jobs, and outbound adapters sending emails, calling payment gateways, or publishing events. The table above separates **four common responsibilities** without claiming every system must have exactly four classes.

## 2. Two Different Directions: Source Dependencies and Execution Flow

The diagram below depicts the components of the **ChangeDeliveryAddress** use case:

~~~mermaid
flowchart LR
    CLIENT["Web / Mobile client"] --> CTRL["HTTP Controller"]

    subgraph INNER["Application + Domain"]
        UC["ChangeDeliveryAddress Interactor"]
        DOM["DeliveryOrder + ShippingAddress"]
        RP["DeliveryOrderRepository port"]
        VP["AddressVerifier port"]
        OB["ChangeAddressOutputBoundary"]
    end

    CTRL --> UC
    UC --> DOM
    UC --> RP
    UC --> VP
    UC --> OB

    SQL["SqlDeliveryOrderAdapter"] -.->|implements| RP
    EXT["ProviderAddressVerifier"] -.->|implements| VP
    PRES["HttpChangeAddressPresenter"] -.->|implements| OB

    SQL --> DB[("Database")]
    EXT --> SERVICE["Address provider API"]
    PRES --> RESP["HTTP response"]
~~~

**Note on arrows:** solid arrows represent logical runtime calls; dashed **implements** arrows highlight that adapters implement inner interfaces. This is a conceptual diagram, not a complete import graph.

By the **Dependency Rule**, source code in outer rings **is allowed to know** use case/domain types. Use case/domain source code **must not import** HTTP frameworks, JPA entities, SQL drivers, provider SDKs, or concrete presenters.

For example:

~~~text
Execution flow:
HTTP request -> Controller -> Interactor -> AddressVerifier port
                                        -> ProviderAddressVerifier -> Provider API
                              Interactor -> DeliveryOrderRepository port
                                        -> SqlDeliveryOrderAdapter -> Database
                              Interactor -> OutputBoundary -> Presenter -> HTTP response

Source dependency direction:
Controller             -> Application input contract
Presenter              -> Application output contract
Persistence adapter    -> Application repository contract + Domain types
Integration adapter    -> Application external-service contract + Domain types
Interactor             -> Domain + interfaces owned by Application
Composition root       -> knows concrete implementations and wires them together
~~~

Because the interfaces reside in the application layer, an interactor can call repository or external-service methods **at runtime** while remaining independent of SQL/HTTP/SDK classes **at compile time**. This is **Dependency Inversion**, not a contradiction between the diagrams.

## 3. Identifying Boundaries from Business Requirements

Suppose the store applies the following **illustrative** policy:

1. Only the buyer who owns the order may change the address via self-service.
2. Only orders in **PREPARING** status may change their address. **DISPATCHED** or **CANCELLED** orders are rejected.
3. The new address must include street, city, postal code, and country code; this example system only serves **VN**.
4. An external service determines whether the address is serviceable and may return a **normalized address**.
5. Only an address confirmed as serviceable may be saved.
6. If the order changes status/version between read and write, the request must fail cleanly without overwriting the newer state.
7. A change is reported as successful **only after** storage confirms the write.

These are assumptions for learning how to place boundaries. In a real product, you would also need to clarify unnormalized address handling, delivery eligibility, supported countries, identity sources, and response latency requirements.

### Classifying Each Rule

| Rule / task | Primary owner | Why? |
| --- | --- | --- |
| Valid JSON body; required fields are strings | Controller/validation adapter | Depends on transport contract |
| Caller is authenticated | Authentication middleware/controller | Depends on boundary identity mechanism |
| Whether buyer owns the order | Use case or domain policy | Authorization policy for the use case |
| Order can only change address when PREPARING | DeliveryOrder entity | Order lifecycle invariant |
| Address must have valid components | ShippingAddress value object | Domain value invariant |
| Can deliveries reach this address? | Use case calling AddressVerifier port | Requires external data/capability |
| Calling provider API with token, timeout | Integration adapter | Interchangeable integration mechanism |
| Mapping database row into DeliveryOrder | Persistence adapter | Storage mechanism and schema |
| Saving with matching version, avoiding lost updates | Repository contract + persistence adapter | Write consistency guarantee |
| Choosing HTTP code, JSON fields, and messages | Presenter | Display/transport contract |

A **domain rule** may influence multiple adapters, yet must not be duplicated across adapters as the sole source of truth.

## 4. Domain Core: Creating Framework-Free Entities and Value Objects

The following examples use TypeScript with ECMAScript module syntax. Each snippet represents **one logical file**. The focus is responsibility design; when bringing this into a real project, add suitable TypeScript configuration, validation, packaging, and infrastructure policies.

### 4.1. ShippingAddress Enforces Data Meaning

~~~typescript
// domain/ShippingAddress.ts
export type ShippingAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: "VN";
}>;

export class InvalidShippingAddress extends Error {
  constructor() {
    super("INVALID_SHIPPING_ADDRESS");
  }
}

export function makeShippingAddress(input: {
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}): ShippingAddress {
  const street = input.street.trim();
  const city = input.city.trim();
  const postalCode = input.postalCode.trim();
  const countryCode = input.countryCode;

  if (!street || !city || !postalCode ||
      countryCode !== "VN") {
    throw new InvalidShippingAddress();
  }

  return Object.freeze({
    street, city, postalCode, countryCode: "VN" as const
  });
}
~~~

The Address factory:

- Checks that data is meaningful to the domain.
- Normalizes leading/trailing whitespace without arbitrarily altering house numbers or Vietnamese diacritics.
- Returns a runtime-immutable object (all fields are strings).
- Does not know whether the HTTP field is named `shippingAddress`, the provider uses `line_1`, or the database has a column `address_street`.

Vietnamese postal code formats, multi-line address rules, and actual regional checks must be confirmed separately. Having a **structurally valid address** does not mean **the shipping partner can deliver there**.

### 4.2. DeliveryOrder Protects State Transitions

~~~typescript
// domain/DeliveryOrder.ts
import type { ShippingAddress } from "./ShippingAddress";
import { makeShippingAddress } from "./ShippingAddress";

export type DeliveryOrderStatus =
  | "PREPARING"
  | "DISPATCHED"
  | "CANCELLED";

export class OrderCannotChangeAddress extends Error {
  constructor() {
    super("ORDER_NOT_EDITABLE");
  }
}

export class DeliveryOrder {
  private address: ShippingAddress;

  constructor(
    public readonly id: string,
    public readonly customerId: string,
    public readonly status: DeliveryOrderStatus,
    initialAddress: ShippingAddress,
    public readonly version: number
  ) {
    if (!id || !customerId ||
        !Number.isSafeInteger(version) || version < 0) {
      throw new Error("INVALID_ORDER_STATE");
    }

    // Even when restoring data, do not retain mutable references.
    this.address = makeShippingAddress(initialAddress);
  }

  canChangeAddress(): boolean {
    return this.status === "PREPARING";
  }

  changeDeliveryAddress(next: ShippingAddress): void {
    if (!this.canChangeAddress()) {
      throw new OrderCannotChangeAddress();
    }
    this.address = makeShippingAddress(next);
  }

  deliveryAddress(): ShippingAddress {
    return this.address;
  }
}
~~~

The entity knows **whether the order can still change its address** and guards assigned data. It does not decide which address API to call, does not write SQL itself, and does not know whether the presenter returns JSON or HTML.

Depending on the domain, ownership verification can sit in a domain policy if ownership is a domain concept. In this example, the use case compares `customerId` against the authenticated identity from the input.

## 5. Application Defines Contracts That Adapters Must Follow

While the domain owns intrinsic policies, the application/use case orchestrates data and external resources. Ports should be named after **needed capabilities**, not the libraries that will be used.

~~~typescript
// application/ChangeAddressContracts.ts
import type { DeliveryOrder } from "../domain/DeliveryOrder";
import type { ShippingAddress } from "../domain/ShippingAddress";

export type ChangeAddressInput = Readonly<{
  orderId: string;
  actorCustomerId: string;
  proposedAddress: ShippingAddress;
}>;

export type ChangeAddressRejection =
  | "ORDER_NOT_FOUND"
  | "NOT_AUTHORIZED"
  | "ORDER_NOT_EDITABLE"
  | "ADDRESS_UNSUPPORTED"
  | "VERIFIER_UNAVAILABLE"
  | "CONCURRENT_UPDATE";

export type ChangeAddressResponse =
  | Readonly<{
      kind: "CHANGED";
      orderId: string;
      address: ShippingAddress;
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: ChangeAddressRejection;
    }>;

// Input boundary: controller/CLI calls into use case.
export interface ChangeAddressInputBoundary {
  execute(input: ChangeAddressInput): Promise<void>;
}

// Output boundary: use case publishes result to presenter.
export interface ChangeAddressOutputBoundary {
  present(response: ChangeAddressResponse): void;
}

// Output port: use case needs ability to read/save orders.
export interface DeliveryOrderRepository {
  findById(orderId: string): Promise<DeliveryOrder | null>;
  saveAddressIfVersionMatches(
    orderId: string,
    expectedVersion: number,
    address: ShippingAddress
  ): Promise<"SAVED" | "CONFLICT">;
}

export type AddressVerification =
  | Readonly<{ kind: "VERIFIED"; address: ShippingAddress }>
  | Readonly<{ kind: "UNSERVICEABLE" }>
  | Readonly<{ kind: "TEMPORARILY_UNAVAILABLE" }>;

// Output port: use case needs ability to verify deliverability.
export interface AddressVerifier {
  verify(address: ShippingAddress): Promise<AddressVerification>;
}
~~~

In this code:

- **InputBoundary** is for input channels invoking the use case.
- **OutputBoundary** is for the presenter receiving the response model; it is not an API calling the shipping carrier.
- **DeliveryOrderRepository** expresses **version-controlled persistence** without exposing SQL/JPA.
- **AddressVerifier** expresses address-checking capability without returning JSON or provider-specific error codes.

The two output sides do not do the same thing: **repositories/integration gateways** supply data or operations needed by the use case; the **presenter output boundary** formats the outcome already decided by the use case.

### Contracts Are More Than Signatures

The behavior of `saveAddressIfVersionMatches` must be explicitly specified:

1. Update the address only when the record is still **PREPARING** and its current version equals `expectedVersion`.
2. On successful update, increment the version and confirm `SAVED` after commit.
3. When conditions are not met, leave data unchanged and return `CONFLICT`.
4. Connection errors, corrupted data, or transaction failures must never be disguised as a success result.

A TypeScript interface cannot express all of this. Integration tests provide the evidence that the persistence adapter truly honors the commitment.

## 6. Use Case Coordinates Four Adapters Without Knowing Implementations

~~~typescript
// application/ChangeDeliveryAddressInteractor.ts
import type {
  AddressVerifier,
  ChangeAddressInput,
  ChangeAddressInputBoundary,
  ChangeAddressOutputBoundary,
  ChangeAddressRejection,
  DeliveryOrderRepository
} from "./ChangeAddressContracts";

export class ChangeDeliveryAddressInteractor
    implements ChangeAddressInputBoundary {
  constructor(
    private readonly orders: DeliveryOrderRepository,
    private readonly verifier: AddressVerifier,
    private readonly output: ChangeAddressOutputBoundary
  ) {}

  async execute(input: ChangeAddressInput): Promise<void> {
    const reject = (reason: ChangeAddressRejection): void => {
      this.output.present({ kind: "REJECTED", reason });
    };

    const order = await this.orders.findById(input.orderId);
    if (!order) return reject("ORDER_NOT_FOUND");

    if (order.customerId !== input.actorCustomerId) {
      return reject("NOT_AUTHORIZED");
    }
    if (!order.canChangeAddress()) {
      return reject("ORDER_NOT_EDITABLE");
    }

    const verification = await this.verifier.verify(
      input.proposedAddress
    );

    if (verification.kind === "UNSERVICEABLE") {
      return reject("ADDRESS_UNSUPPORTED");
    }
    if (verification.kind === "TEMPORARILY_UNAVAILABLE") {
      return reject("VERIFIER_UNAVAILABLE");
    }

    // Domain policy re-checks state and data.
    order.changeDeliveryAddress(verification.address);

    const saveResult = await this.orders.saveAddressIfVersionMatches(
      order.id, order.version, order.deliveryAddress()
    );
    if (saveResult === "CONFLICT") {
      return reject("CONCURRENT_UPDATE");
    }

    // Publish success ONLY AFTER storage confirms.
    this.output.present({
      kind: "CHANGED",
      orderId: order.id,
      address: order.deliveryAddress()
    });
  }
}
~~~

The execution order is intentional:

1. Load the order from the repository port.
2. Check authorization and state preconditions **before calling the external service**, avoiding unnecessary integration requests.
3. Call the `AddressVerifier` port to get a verified and potentially normalized address.
4. Ask the entity to apply the change via domain behavior.
5. Call the repository port for a conditional write; on conflict, return a rejection outcome.
6. Send the response model to the presenter only once a final result exists.

This interactor **does not import Express/Fastify, PostgreSQL drivers, ORMs, provider clients, or concrete HTTP presenters**. That is what keeps business policy independent of UI and infrastructure.

An unclassified exception from the database or provider is a system failure; it should be handled at the outer boundary rather than swallowed and arbitrarily converted into `ADDRESS_UNSUPPORTED`.

## 7. Controller: Turning Transport into Application Intent

The controller sits on the **input** side. Its job is to receive protocol requests, check syntactic validity, extract the authenticated principal, construct the input model, and invoke the input boundary.

Suppose the API exposes:

~~~http
PATCH /v1/orders/O-72/delivery-address
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "shippingAddress": {
    "street": "12 Đường Số 5",
    "city": "TP. Hồ Chí Minh",
    "postalCode": "700000",
    "countryCode": "VN"
  }
}
~~~

The controller must not take `customerId` from a client-supplied body. An authentication adapter/middleware must verify the token before supplying a trusted principal.

### Illustrative HTTP DTO and Controller

~~~typescript
// adapters/http/ChangeAddressController.ts
import {
  InvalidShippingAddress,
  makeShippingAddress
} from "../../domain/ShippingAddress";
import type {
  ChangeAddressInputBoundary
} from "../../application/ChangeAddressContracts";
import type { HttpChangeAddressPresenter }
  from "./HttpChangeAddressPresenter";

type HttpRequest = Readonly<{
  params: { orderId: unknown };
  body: unknown;
  principal?: { customerId: string };
}>;

type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function isObject(value: unknown):
    value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null && !Array.isArray(value);
}

export class ChangeAddressController {
  constructor(
    private readonly useCase: ChangeAddressInputBoundary,
    private readonly presenter: HttpChangeAddressPresenter
  ) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    if (!request.principal) {
      return {
        status: 401,
        body: { code: "UNAUTHENTICATED" }
      };
    }
    if (typeof request.params.orderId !== "string" ||
        !request.params.orderId.trim()) {
      return {
        status: 400,
        body: { code: "INVALID_ORDER_ID" }
      };
    }

    const body = request.body;
    if (!isObject(body) || !isObject(body.shippingAddress)) {
      return {
        status: 400,
        body: { code: "INVALID_ADDRESS_PAYLOAD" }
      };
    }
    const raw = body.shippingAddress;
    if (
      typeof raw.street !== "string" ||
      typeof raw.city !== "string" ||
      typeof raw.postalCode !== "string" ||
      typeof raw.countryCode !== "string"
    ) {
      return {
        status: 400,
        body: { code: "INVALID_ADDRESS_PAYLOAD" }
      };
    }

    try {
      const proposedAddress = makeShippingAddress({
        street: raw.street,
        city: raw.city,
        postalCode: raw.postalCode,
        countryCode: raw.countryCode
      });

      await this.useCase.execute({
        orderId: request.params.orderId,
        actorCustomerId: request.principal.customerId,
        proposedAddress
      });
      return this.presenter.response();
    } catch (error) {
      if (error instanceof InvalidShippingAddress) {
        return {
          status: 400,
          body: { code: "INVALID_ADDRESS_PAYLOAD" }
        };
      }
      throw error; // outer middleware handles unexpected failures
    }
  }
}
~~~

In a real project, the framework route adapter also handles safe JSON parsing, body size limits, rate limiting, contextual CSRF/CORS, token verification, and correlation ID logging. Those details stay in the outer layer.

**Why is the controller allowed to call `makeShippingAddress`?** A controller may depend **inward on the domain** to convert valid data into a Value Object. The dependency direction from outside to inside remains valid. Constructing a VO from input does not give the controller authority to decide "which order may be edited," because state-transition policy lives in the entity/use case.

### What a Controller Must Not Do

~~~typescript
// Anti-pattern: controller holds all business logic and SQL/SDK.
async function badController(req: any, db: any, provider: any) {
  const row = await db.query("SELECT ...");
  if (row.status === "PREPARING") {
    const verified = await provider.validate(req.body.address);
    await db.query("UPDATE orders SET address = ...");
    return { status: 200, body: verified };
  }
  return { status: 409 };
}
~~~

If the same business capability is invoked from a CLI, batch job, or message consumer, the team would have to copy logic out of `badController`. Adding a rule like "do not change address after carrier handoff" could cause channels to diverge. The controller should focus on **converting transport → input boundary**.

## 8. Presenter: Converting Response Models into Response Contracts

The presenter belongs to **output presentation**. It receives a response model determined by the interactor and transforms it into the shape required by the consuming channel. An HTTP presenter chooses status codes, JSON field names, hides sensitive data, and formats public messages.

~~~typescript
// adapters/http/HttpChangeAddressPresenter.ts
import type {
  ChangeAddressOutputBoundary,
  ChangeAddressRejection,
  ChangeAddressResponse
} from "../../application/ChangeAddressContracts";

type HttpView = Readonly<{
  status: number;
  body: unknown;
}>;

const codeToHttp: Record<ChangeAddressRejection, number> = {
  ORDER_NOT_FOUND: 404,
  NOT_AUTHORIZED: 404,
  ORDER_NOT_EDITABLE: 409,
  ADDRESS_UNSUPPORTED: 422,
  VERIFIER_UNAVAILABLE: 503,
  CONCURRENT_UPDATE: 409
};

export class HttpChangeAddressPresenter
    implements ChangeAddressOutputBoundary {
  private view: HttpView | null = null;

  present(result: ChangeAddressResponse): void {
    if (result.kind === "REJECTED") {
      const publicCode = result.reason === "NOT_AUTHORIZED"
        ? "ORDER_NOT_FOUND"
        : result.reason;

      this.view = {
        status: codeToHttp[result.reason],
        body: { code: publicCode }
      };
      return;
    }

    this.view = {
      status: 200,
      body: {
        orderId: result.orderId,
        deliveryAddress: {
          street: result.address.street,
          city: result.address.city,
          postalCode: result.address.postalCode,
          countryCode: result.address.countryCode
        }
      }
    };
  }

  response(): HttpView {
    if (!this.view) {
      throw new Error("PRESENTER_NOT_CALLED");
    }
    return this.view;
  }
}
~~~

Presenter decisions:

- A **CHANGED** outcome is published as HTTP 200 and JSON matching the current API version.
- **NOT_AUTHORIZED** is rendered externally like **ORDER_NOT_FOUND** in this example, avoiding leaking whether someone else's order exists. This is a product-level security choice that must be aligned.
- **CONCURRENT_UPDATE** is 409; the client can refresh state before retrying.
- **VERIFIER_UNAVAILABLE** is 503; the UI can instruct the user to try again later.
- Internal version numbers, provider tokens, SQL exceptions, and full entity internals are not exposed.

The presenter **does not call the repository** to update the order, does not ask the provider "is this address deliverable," and does not re-decide edit permissions. It presents what the use case concluded.

### A Presenter Can Serve Multiple Channels

If the application adds a CLI for customer support staff, a `CliChangeAddressPresenter` can receive the same `ChangeAddressResponse` and produce text:

~~~typescript
// adapters/cli/CliChangeAddressPresenter.ts
import type {
  ChangeAddressOutputBoundary,
  ChangeAddressResponse
} from "../../application/ChangeAddressContracts";

export class CliChangeAddressPresenter
    implements ChangeAddressOutputBoundary {
  text = "";

  present(result: ChangeAddressResponse): void {
    if (result.kind === "REJECTED") {
      this.text = "Cannot change address: " + result.reason;
    } else {
      this.text =
        "Order " + result.orderId + " updated address in " +
        result.address.city;
    }
  }
}
~~~

HTTP and CLI are **not** two separate implementations of address-change policy. They differ only in how intent is received and how results are presented; use cases and entities are reused.

### Is a Presenter Interface Always Mandatory?

No. For a small use case, the interactor can return a plain **application response DTO**, and the HTTP controller calls a presenter/mapper to produce JSON. That still obeys the Dependency Rule as long as the application does not depend on HTTP types. An interface-based output boundary is useful when decoupling the interactor from the presenter in classic Clean Architecture style, supporting multiple presenters, or testing with a spy.

Avoid creating interfaces that merely forward data through many layers without clear change boundaries. **Separation of responsibilities** matters more than class count.

## 9. Persistence Adapter: Hiding Databases, ORMs, and Transactions

The persistence adapter implements `DeliveryOrderRepository`. It knows how data is stored, whereas the application only knows **it needs to find an order** and **save an address if the version still matches**.

Suppose the data table has these columns:

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    address_street TEXT NOT NULL,
    address_city TEXT NOT NULL,
    address_postal_code VARCHAR(32) NOT NULL,
    address_country_code CHAR(2) NOT NULL,
    version BIGINT NOT NULL
);
~~~

This is only an illustrative schema; real systems also have constraints, indexes, foreign key relationships, and migration plans.

### Persistence Rows and Mappers Outside the Domain

~~~typescript
// adapters/persistence/OrderRowMapper.ts
import {
  DeliveryOrder,
  type DeliveryOrderStatus
} from "../../domain/DeliveryOrder";
import {
  makeShippingAddress,
  type ShippingAddress
} from "../../domain/ShippingAddress";

export type OrderRow = Readonly<{
  id: string;
  customer_id: string;
  status: string;
  address_street: string;
  address_city: string;
  address_postal_code: string;
  address_country_code: string;
  version: number;
}>;

function parseStatus(value: string): DeliveryOrderStatus {
  if (value === "PREPARING" ||
      value === "DISPATCHED" ||
      value === "CANCELLED") return value;
  throw new Error("INVALID_PERSISTED_ORDER_STATUS");
}

export function orderFromRow(row: OrderRow): DeliveryOrder {
  const address = makeShippingAddress({
    street: row.address_street,
    city: row.address_city,
    postalCode: row.address_postal_code,
    countryCode: row.address_country_code
  });

  return new DeliveryOrder(
    row.id,
    row.customer_id,
    parseStatus(row.status),
    address,
    row.version
  );
}

export function addressToColumns(address: ShippingAddress) {
  return {
    address_street: address.street,
    address_city: address.city,
    address_postal_code: address.postalCode,
    address_country_code: address.countryCode
  };
}
~~~

Key points:

- The domain `DeliveryOrder` has no `customer_id`, `address_street` column names, or ResultSet types.
- **Row → domain** mapping constructs valid VOs and entities; stored data cannot bypass validation undetected.
- **Domain → row** mapping preserves values and units without altering address semantics.
- When the schema or ORM changes, update the mapper/adapter instead of adding arbitrary setters to the entity.

### Repository Adapter Implementing the Application Contract

~~~typescript
// adapters/persistence/SqlDeliveryOrderAdapter.ts
import type {
  DeliveryOrderRepository
} from "../../application/ChangeAddressContracts";
import type {
  ShippingAddress
} from "../../domain/ShippingAddress";
import type {
  DeliveryOrder
} from "../../domain/DeliveryOrder";
import { orderFromRow, type OrderRow }
  from "./OrderRowMapper";

// Abstraction of a SQL client managed by the adapter/infrastructure.
export interface SqlClient {
  oneOrNone<T>(
    sql: string,
    params: readonly unknown[]
  ): Promise<T | null>;

  execute(
    sql: string,
    params: readonly unknown[]
  ): Promise<number>; // number of rows affected after commit
}

export class SqlDeliveryOrderAdapter
    implements DeliveryOrderRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(orderId: string): Promise<DeliveryOrder | null> {
    const row = await this.db.oneOrNone<OrderRow>(
      "SELECT id, customer_id, status, address_street, " +
      "address_city, address_postal_code, address_country_code, " +
      "version FROM orders WHERE id = $1",
      [orderId]
    );
    return row ? orderFromRow(row) : null;
  }

  async saveAddressIfVersionMatches(
    orderId: string,
    expectedVersion: number,
    address: ShippingAddress
  ): Promise<"SAVED" | "CONFLICT"> {
    const affected = await this.db.execute(
      "UPDATE orders SET address_street = $1, " +
      "address_city = $2, address_postal_code = $3, " +
      "address_country_code = $4, version = version + 1 " +
      "WHERE id = $5 AND version = $6 " +
      "AND status = 'PREPARING'",
      [
        address.street,
        address.city,
        address.postalCode,
        address.countryCode,
        orderId,
        expectedVersion
      ]
    );
    if (affected === 0) return "CONFLICT";
    if (affected !== 1) throw new Error("UNEXPECTED_ROW_COUNT");
    return "SAVED";
  }
}
~~~

This example uses PostgreSQL-style placeholders, and `SqlClient` is an internal interface of the **adapter**, not an application port. Concrete drivers may require adapting placeholder syntax, affected-row APIs, and transaction control. **Checking `version + status` inside the `UPDATE`** prevents overwriting an order whose state changed while calling the provider.

**Concurrency guarantees hold only if all relevant write paths update `version` consistently.** If another flow transitions `PREPARING` to `DISPATCHED` without incrementing `version`, the status condition still blocks the update in this example. However, more complex checks may require transactions or locking. If multiple tables must change together, the repository adapter must preserve atomicity as promised by the contract.

### Do Not Arbitrarily Turn Infrastructure Errors into Business Errors

A SQL timeout, connection drop, or broken constraint does not mean the order **does not exist**. The adapter must let technical errors be handled cleanly at the system boundary rather than returning `null` so the use case reports `ORDER_NOT_FOUND`. When historical data is invalid, the system needs explicit logging and a migration strategy rather than fabricating an entity with a fake status.

If an ORM framework requires default constructors, annotations, or proxies, use a separate persistence entity and mapper. The domain does not need to import the ORM just to satisfy infrastructure demands.

## 10. Integration Adapter: Hiding APIs, SDKs, and Connection Policies

The application needs to know "is delivery supported to this address?" without knowing that the partner service uses fields like `line_1`, `region_name`, error code `OUTSIDE_SERVICE_AREA`, or a custom authentication protocol.

Accordingly, an `AddressVerifier` port is implemented by an adapter wrapping the provider's client.

~~~typescript
// adapters/integration/ProviderAddressVerifier.ts
import type {
  AddressVerifier,
  AddressVerification
} from "../../application/ChangeAddressContracts";
import {
  makeShippingAddress,
  type ShippingAddress
} from "../../domain/ShippingAddress";

type ProviderResult =
  | Readonly<{
      status: "OK";
      normalized: {
        line_1: string;
        region_name: string;
        postal: string;
        country: string;
      };
    }>
  | Readonly<{ status: "OUTSIDE_SERVICE_AREA" }>
  | Readonly<{ status: "TEMPORARY_FAILURE" }>;

export interface AddressProviderClient {
  checkAddress(input: {
    line_1: string;
    region_name: string;
    postal: string;
    country: string;
  }): Promise<ProviderResult>;
}

export class ProviderAddressVerifier
    implements AddressVerifier {
  constructor(private readonly client: AddressProviderClient) {}

  async verify(
    address: ShippingAddress
  ): Promise<AddressVerification> {
    const result = await this.client.checkAddress({
      line_1: address.street,
      region_name: address.city,
      postal: address.postalCode,
      country: address.countryCode
    });

    if (result.status === "OUTSIDE_SERVICE_AREA") {
      return { kind: "UNSERVICEABLE" };
    }
    if (result.status === "TEMPORARY_FAILURE") {
      return { kind: "TEMPORARILY_UNAVAILABLE" };
    }

    // Provider data cannot be blindly trusted as a valid VO.
    const normalizedAddress = makeShippingAddress({
      street: result.normalized.line_1,
      city: result.normalized.region_name,
      postalCode: result.normalized.postal,
      countryCode: result.normalized.country
    });
    return {
      kind: "VERIFIED",
      address: normalizedAddress
    };
  }
}
~~~

In production, `AddressProviderClient` can be implemented via REST, GraphQL, gRPC, or an SDK. Key responsibilities of an integration adapter include:

1. **Protocol translation:** converting `ShippingAddress` into the provider's request schema and turning the response into `AddressVerification`.
2. **Authentication and secret management:** reading tokens from secure configuration without exposing secrets to the domain or responses.
3. **Timeouts/deadlines:** bounding call durations so requests do not hang indefinitely.
4. **Retries/backoff/circuit breakers:** applied according to call idempotency and system policy, bounded to avoid amplifying load when a provider is failing.
5. **Error classification:** unserviceable address is an expected business outcome; temporary provider outage is a separately handled failure; malformed payloads are integration incidents.
6. **Observability:** metrics, traces, and safe logs; avoid logging full addresses or tokens unnecessarily.
7. **Contract versioning:** when the provider renames fields or error codes, the adapter updates without leaking new structures into the application.

**Never turn every error into `UNSERVICEABLE`.** If a network timeout occurs, returning "address not supported" misleads the user. The adapter can classify expected connectivity failures as `TEMPORARILY_UNAVAILABLE`; unexpected errors or corrupted payloads should be monitored as technical errors.

### How Does an Integration Adapter Differ from a Persistence Adapter?

Both may call an out-of-process system and both implement output ports. The distinction is **responsibility**:

- Persistence adapters manage **representation, querying, and storage commitments** for data owned by the system.
- Integration adapters manage **contracts and interactions with an external capability/provider**, such as address verification, payment gateways, ERPs, or email services.

A repository implemented over HTTP calling a data service can still be viewed as a persistence adapter by its data-ownership role; a payment gateway caching temporary data in a database is still an integration adapter by its payment role. **HTTP or SQL technology alone does not determine adapter type.**

## 11. Composition Root: Wiring Without Reversing Dependencies

The composition root sits in the startup/deployment layer and is allowed to know concrete implementations. For stateful presenters, avoid sharing a single instance across multiple requests.

~~~typescript
// bootstrap/changeAddressHandler.ts
import { ChangeDeliveryAddressInteractor }
  from "../application/ChangeDeliveryAddressInteractor";
import { ChangeAddressController }
  from "../adapters/http/ChangeAddressController";
import { HttpChangeAddressPresenter }
  from "../adapters/http/HttpChangeAddressPresenter";
import type { DeliveryOrderRepository, AddressVerifier }
  from "../application/ChangeAddressContracts";

export type RuntimeDependencies = Readonly<{
  orders: DeliveryOrderRepository;
  verifier: AddressVerifier;
}>;

export async function handleRequest(
  request: {
    params: { orderId: unknown };
    body: unknown;
    principal?: { customerId: string };
  },
  deps: RuntimeDependencies
) {
  // Fresh presenter per request to avoid state collisions.
  const presenter = new HttpChangeAddressPresenter();
  const interactor = new ChangeDeliveryAddressInteractor(
    deps.orders, deps.verifier, presenter
  );
  const controller = new ChangeAddressController(
    interactor, presenter
  );
  return controller.handle(request);
}
~~~

At startup, the bootstrap module instantiates `SqlDeliveryOrderAdapter` from a real database client and `ProviderAddressVerifier` from a real provider client, passing them into `handleRequest`. A DI container can be configured, yet **the application and domain must not import the container or concrete adapters**.

The snippet above passes interfaces into the handler to keep the illustration concise; in larger applications, dependency instances and request scopes are configured by the container or HTTP server. The principle stays the same: **the wiring site knows implementations; the core knows only contracts**.

### Watch Out for Shared Mutable Presenter State

If `HttpChangeAddressPresenter` holds a mutable `view` field and is registered as a singleton, two concurrent requests can overwrite each other's responses. Use a **request-scoped presenter**, immutable response transformations, or have the controller receive a plain application DTO to avoid shared state.

## 12. Protecting Data and Error Boundaries

All four adapters translate data, yet **they do not translate the same things**.

| Boundary | Outer data | Inner data | Errors to express |
| --- | --- | --- | --- |
| Controller → Use case | JSON, route, principal from middleware | ChangeAddressInput + ShippingAddress | Missing field, invalid format, unauthenticated |
| Use case → Presenter | ChangeAddressResponse | HttpView/CLI text | Mapping business codes to public messages |
| Repository port → Persistence | DeliveryOrder, ID, version, Address | Row/columns/SQL/ORM | Conflict, corrupted stored data, connection lost |
| Verifier port → Integration | ShippingAddress | Provider request/response | Unserviceable area, temporarily unavailable, malformed payload |

### Validation Is Not Just One Layer

- **Controller:** checks request schema and data types; does not decide whether an order has already shipped.
- **Value object:** guards the meaning of `ShippingAddress`; does not know which provider accepts the address.
- **Use case/entity:** checks identity, state, workflow, and postconditions.
- **Integration adapter:** does not blindly trust provider payloads; converts to valid application/domain types.
- **Persistence adapter:** does not unconditionally trust old stored data; verifies mappings and protects consistency at commit.
- **Presenter:** decides which data is published; does not leak technical exceptions.

A check can be executed across multiple layers for **defense in depth**, while distinguishing the owner of the **authoritative rule** from layers performing **format or mechanism checks**.

### Distinguishing Expected Failures from Infrastructure Errors

| Scenario | Application response | Suggested HTTP | Responsible party |
| --- | --- | --- | --- |
| Unauthenticated | Blocked by controller | 401 | Authentication + controller |
| Malformed payload | Blocked by controller | 400 | Controller |
| Order does not exist | ORDER_NOT_FOUND | 404 | Use case → presenter |
| Does not own order | NOT_AUTHORIZED (may mask as 404) | 404/403 per policy | Use case → presenter |
| Order already dispatched | ORDER_NOT_EDITABLE | 409 | Entity/use case → presenter |
| Provider confirms unserviceable | ADDRESS_UNSUPPORTED | 422 | Integration adapter → use case → presenter |
| Provider temporarily unavailable | VERIFIER_UNAVAILABLE | 503 | Integration adapter → use case → presenter |
| Version no longer matches | CONCURRENT_UPDATE | 409 | Persistence adapter → use case → presenter |
| DB driver failure or corrupted stored data | Technical error | 5xx | Persistence/outer exception handler |
| Provider returns anomalous data | Integration error | 5xx/502 per contract | Integration/outer exception handler |

HTTP statuses in the table are **suggestions contingent on the API contract**, not intrinsic properties of the use case. A presenter can display errors via CLI, message responses, or GraphQL without changing policy in the interactor.

### Avoid Over-Logging Sensitive Data

Delivery addresses are personal data. When logging and tracing, prefer request IDs, error codes, latencies, and integration statuses over full street addresses or access tokens. Redacting fields in the presenter **does not replace** log hygiene at the controller, repository, and integration adapter.

## 13. Testing Each Adapter and Use Case Independently

Separation of responsibilities is valuable only when verifiable independently. A pragmatic strategy:

| Test group | What to instantiate? | What is NOT needed? | Goal |
| --- | --- | --- | --- |
| Domain unit test | ShippingAddress, DeliveryOrder | HTTP server, DB, provider | Invariants and valid transitions |
| Use case unit test | Interactor + fake repository + fake verifier + spy presenter | SQL, SDK, framework | Correct order, branches, and outcomes |
| Controller test | Controller + fake input boundary + presenter | Full domain, real DB | Parsing/auth/input mapping |
| Presenter test | Presenter + sample response model | Use case, DB, provider | JSON/status/data redaction |
| Persistence integration test | SQL adapter + test DB | HTTP, provider | Mapping, transactions, concurrency |
| Integration contract test | Provider adapter + mock server/sandbox | DB, presenter | Request/response mapping, errors/timeouts |
| Architecture test | Import graph/packages/modules | Running system | Block reverse source dependencies |

### 13.1. Fake Repository, Fake Integration, and Spy Presenter

~~~typescript
// application/ChangeDeliveryAddressInteractor.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { DeliveryOrder } from "../domain/DeliveryOrder";
import { makeShippingAddress } from "../domain/ShippingAddress";
import { ChangeDeliveryAddressInteractor }
  from "./ChangeDeliveryAddressInteractor";
import type {
  DeliveryOrderRepository,
  AddressVerifier,
  ChangeAddressOutputBoundary,
  ChangeAddressResponse
} from "./ChangeAddressContracts";

const oldAddress = makeShippingAddress({
  street: "1 Đường A",
  city: "Hà Nội",
  postalCode: "100000",
  countryCode: "VN"
});

const newAddress = makeShippingAddress({
  street: "12 Đường B",
  city: "Hà Nội",
  postalCode: "100000",
  countryCode: "VN"
});

class SpyOutput implements ChangeAddressOutputBoundary {
  readonly calls: ChangeAddressResponse[] = [];
  present(response: ChangeAddressResponse): void {
    this.calls.push(response);
  }
}

test("reports CHANGED only after repository confirms SAVED", async () => {
  const saved: string[] = [];
  let verificationCalls = 0;

  const orders: DeliveryOrderRepository = {
    findById: async () =>
      new DeliveryOrder(
        "O-72", "C-1", "PREPARING", oldAddress, 7
      ),
    saveAddressIfVersionMatches: async (id, ver, address) => {
      assert.equal(id, "O-72");
      assert.equal(ver, 7);
      assert.deepEqual(address, newAddress);
      saved.push(id);
      return "SAVED";
    }
  };
  const verifier: AddressVerifier = {
    verify: async () => {
      verificationCalls++;
      return { kind: "VERIFIED", address: newAddress };
    }
  };
  const output = new SpyOutput();

  await new ChangeDeliveryAddressInteractor(
    orders, verifier, output
  ).execute({
    orderId: "O-72",
    actorCustomerId: "C-1",
    proposedAddress: newAddress
  });

  assert.equal(verificationCalls, 1);
  assert.deepEqual(saved, ["O-72"]);
  assert.deepEqual(output.calls, [{
    kind: "CHANGED",
    orderId: "O-72",
    address: newAddress
  }]);
});

test("dispatched order neither calls provider nor writes", async () => {
  let externalCalls = 0;
  let writeCalls = 0;
  const orders: DeliveryOrderRepository = {
    findById: async () =>
      new DeliveryOrder(
        "O-72", "C-1", "DISPATCHED", oldAddress, 8
      ),
    saveAddressIfVersionMatches: async () => {
      writeCalls++;
      return "SAVED";
    }
  };
  const verifier: AddressVerifier = {
    verify: async () => {
      externalCalls++;
      return { kind: "VERIFIED", address: newAddress };
    }
  };
  const output = new SpyOutput();

  await new ChangeDeliveryAddressInteractor(
    orders, verifier, output
  ).execute({
    orderId: "O-72",
    actorCustomerId: "C-1",
    proposedAddress: newAddress
  });

  assert.equal(externalCalls, 0);
  assert.equal(writeCalls, 0);
  assert.deepEqual(output.calls, [{
    kind: "REJECTED",
    reason: "ORDER_NOT_EDITABLE"
  }]);
});

test("version conflict must not return success", async () => {
  const orders: DeliveryOrderRepository = {
    findById: async () =>
      new DeliveryOrder(
        "O-72", "C-1", "PREPARING", oldAddress, 7
      ),
    saveAddressIfVersionMatches: async () => "CONFLICT"
  };
  const verifier: AddressVerifier = {
    verify: async () =>
      ({ kind: "VERIFIED", address: newAddress })
  };
  const output = new SpyOutput();

  await new ChangeDeliveryAddressInteractor(
    orders, verifier, output
  ).execute({
    orderId: "O-72",
    actorCustomerId: "C-1",
    proposedAddress: newAddress
  });

  assert.deepEqual(output.calls, [{
    kind: "REJECTED",
    reason: "CONCURRENT_UPDATE"
  }]);
});
~~~

Use case unit tests do not run against a real database or provider. They prove orchestration logic, **not that transaction/version checks in the SQL adapter actually work**. Dedicated integration tests are needed for that.

### 13.2. Testing the Controller

With a fake `ChangeAddressInputBoundary` and presenter, verify:

1. Missing principal: returns 401 and **does not call the use case**.
2. Empty `orderId` or wrong body type: returns 400, does not call the use case.
3. Valid JSON: use case receives `orderId` and **`customerId` from the authenticated principal**, not from the body.
4. Unsupported country code or empty address: returns input error per contract.
5. When the use case throws a system exception, the controller **does not turn the exception into fake success**.

These tests cover protocol logic and mapping; they do not replace entity policy unit tests.

### 13.3. Testing the Presenter

Pass `ChangeAddressResponse` values directly to `HttpChangeAddressPresenter` and verify:

- `CHANGED` produces JSON with exact field names and HTTP 200.
- `ORDER_NOT_EDITABLE` maps to 409.
- `NOT_AUTHORIZED` does not leak the order's ID/existence; for example, it maps to 404.
- No provider tokens, internal version numbers, or SQL exceptions appear in the body.
- A request-scoped presenter does not share mutable views across requests.

Presenter tests require neither an HTTP server nor a database.

### 13.4. Persistence and Provider Integration Tests

**Persistence adapter:**

- Reads a row into `DeliveryOrder` with exact address, version, and status.
- Writing `PREPARING` with matching version succeeds and increments version by one.
- Writing with a stale version or `DISPATCHED` status returns `CONFLICT` and leaves address unchanged.
- Two concurrent requests with the same version allow at most one write to succeed.
- Malformed data or null rows are not mapped into fake valid entities.

**Integration adapter:**

- Request sends exact `line_1`, `region_name`, `postal`, and `country`.
- Provider returning `OK` creates a valid VO with the normalized address.
- `OUTSIDE_SERVICE_AREA` → `UNSERVICEABLE`; `TEMPORARY_FAILURE` → `TEMPORARILY_UNAVAILABLE`.
- Timeouts/rate limits/unexpected payloads are classified, logged, metered, and handled per policy without becoming an accepted address.
- Changing the provider API version does not change the application's `AddressVerifier` interface.

### 13.5. Testing Dependency Direction

Use dependency-cruiser, ESLint import rules, or module analysis tools to verify:

~~~text
domain/*          MUST NOT import application/* or adapters/*
application/*     MAY import domain/*
application/*     MUST NOT import adapters/*, express, SQL drivers, provider SDKs
adapters/http/*   MAY import application/* and domain/*
adapters/sql/*    MAY import application/*, domain/*, and SQL/ORM
adapters/vendor/* MAY import application/*, domain/*, and provider SDK
bootstrap/*       MAY import all concrete implementations needed for wiring
~~~

Do not confuse **the application must not import integration adapters** with "the application cannot call external services." It calls external services **through an interface**; the adapter is the implementation injected at runtime.

## 14. Common Design Mistakes

| Symptom | Risk | Improvement |
| --- | --- | --- |
| Controller directly queries database and calls provider | Business logic tied to HTTP, hard to reuse | Controller only maps and calls input boundary |
| Presenter decides whether an order can change address | UI holds business rules; CLI may behave differently | Move policy into entity/use case |
| Repository port returns ORM model | Core depends on schema/ORM | Map row/entity to domain model inside adapter |
| Integration port returns raw vendor JSON | Use case coupled to partner contract | Normalize to types/enums owned by application |
| Use case calls `new SqlRepository()` or `new ProviderClient()` | Cannot swap implementations or test independently | Inject interfaces from composition root |
| JSON DTO used as domain entity | Domain carries transport fields, annotations/framework coupling | Separate transport DTOs from domain VOs/entities |
| Database timeout treated as `ORDER_NOT_FOUND` | Returns wrong reason, hides system outages | Separate expected outcomes from infrastructure exceptions |
| Provider timeout treated as unsupported address | Falsely rejects valid requests | Classify temporary unavailability separately |
| Singleton presenter holds mutable response | Cross-request response contamination | Request scope or pure presenter |
| Version checked only before calling provider | Lost update if order changes while waiting | Conditional update/transaction at commit |
| Unit tests with fakes deemed sufficient for SQL | Races and mappings may fail in real DB | Adapter and concurrency integration tests |
| Interface created for every class despite no reason to change | Unnecessary complexity | Create boundaries with specific responsibilities |

### Anti-Corruption Layer and Integration Adapters

When an external system has concepts markedly different from the application domain, an integration adapter can act as an **anti-corruption layer**: it translates partner concepts, status codes, and data shapes into language the application understands.

For example, a provider uses status `VALID_ADDRESS` to mean "syntactically valid address format" rather than "deliverable." The adapter **must not treat those two meanings as equivalent**. Clarify the provider contract before returning `VERIFIED`; if the provider does not confirm serviceability, the use case needs another data source or a clearer policy.

The goal is not to build a 1:1 wrapper around an SDK; the goal is to protect **use case semantics** from changes or misinterpretations of external contracts.

## 15. Guide to Decomposing a Large Controller

Suppose an application currently has a controller performing over ten steps: parsing JSON, checking permissions, querying the orders table, calling a carrier API, updating a row, choosing an HTTP status, and rendering JSON. You can split it incrementally:

1. **Document business rules and edge cases** before moving code: authorization, state preconditions, serviceability, write postconditions, and conflicts.
2. **Create use case input/output models** free of HTTP/ORM/SDK types, named in business language.
3. **Move intrinsic policy into entities/VOs:** enforce state rules and guard valid data.
4. **Create the repository port:** describe find/save capabilities and concurrency guarantees; move existing SQL into a persistence adapter.
5. **Create the integration port:** describe address-verification capability; wrap the SDK/HTTP client in an integration adapter.
6. **Move orchestration into the interactor:** call ports, handle expected outcomes, publish a response model.
7. **Slim down the controller:** authenticate/parse/validate transport, construct input, and call the use case.
8. **Extract the presenter:** map use case results to JSON/status/CLI without altering data.
9. **Wire at the composition root** and run boundary-level tests.
10. **Verify hypothetical changes:** swap the provider, swap the DB, swap the HTTP framework, add a CLI. Confirm domain policy does not need modification merely because technical choices changed.

Proceeding one tested flow at a time reduces refactoring risk. Do not change schema, provider, and HTTP contract all at once just to "look like Clean Architecture."

## 16. Applied Exercise: Refund Approval

An e-commerce service has an endpoint **POST /orders/{id}/refund**. The legacy controller:

1. Accepts `orderId` and an amount from JSON.
2. Reads the order from PostgreSQL; checks whether the order is paid and the amount has not yet been refunded.
3. Calls a payment gateway API to execute the refund.
4. Inserts a refund record and updates the total refunded amount in the database.
5. Returns JSON with status `REFUNDED` or an error.

Key business characteristic to note: the payment gateway **may execute the refund successfully yet its response times out**; the internal database and payment gateway do not share a single transaction.

**Practice tasks:**

1. Classify each step as the responsibility of the controller, presenter, persistence adapter, integration adapter, or use case/domain.
2. Propose an input boundary, output boundary, `RefundRepository` port, and `PaymentRefundGateway` port that do not expose PostgreSQL drivers or payment SDKs.
3. Design a response model distinguishing **confirmed refund**, **processing**, **declined**, and **unknown outcome** instead of returning `REFUNDED` immediately upon sending the request.
4. Propose idempotency keys, state transitions, verified webhook handling, and reconciliation/timeout-resolution mechanisms.
5. Explain why the presenter must not call the payment API, and why the persistence adapter must not arbitrarily change business status unknown to the use case.
6. Write at least six test cases: malformed payload, insufficient permissions, invalid amount, payment declined, uncertain timeout, and duplicate callback.

### Reference Solution Hints

- **Controller** receives the command, verifies the principal, and converts the amount into `Money` per the API contract.
- **Use case/domain** checks permissions, order status, remaining refundable amount, orchestrates the refund process, and decides the business outcome.
- **Persistence adapter** reads/saves orders and refund transactions, supporting versions, local transactions, and an outbox where needed.
- **Integration adapter** implements `PaymentRefundGateway`, translates requests/results between the payment SDK and application data, protects idempotency, and handles network errors.
- **Presenter** only turns the response model into HTTP codes/JSON without performing refunds itself.
- **Composition root** wires interfaces to appropriate implementations.

When the payment gateway executes a refund but the response times out, do not blindly issue another refund request with a new idempotency key. A workflow with intermediate states, provider reconciliation, and idempotency prevents duplicate refunds. This illustrates why separating adapters must go hand in hand with **state and consistency contracts**, not merely moving code between files.

## Key Takeaways

**The controller receives intent from a channel; the presenter formats the outcome; the persistence adapter reads and writes data; the integration adapter interacts with external systems.** These four components have distinct reasons to change and are connected through contracts owned by the application. Business policy resides in entities/use cases, data and errors are mapped at boundaries, and the composition root selects concrete implementations. When source code dependencies obey the **Dependency Rule**, swapping the UI, database, provider, or framework does not force the business core to change—and each part can be tested independently.
