# Keeping Controllers Thin While Owning Interface Layer Responsibilities

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the true meaning of a **thin controller** in Clean Architecture: minimal business decisions, without leaving protocol and trust-boundary responsibilities unattended.
2. Clearly separate authentication, request structural validation, input translation, business authorization, domain policy enforcement, persistence, and result presentation.
3. Build a controller that translates **HTTP request → use case input boundary**, and then translates **application result → HTTP response** via a presenter/response mapper.
4. Design handling for HTTP status codes, format errors, business rejections, infrastructure errors, actor identity, logging, and security requirements without leaking frameworks into the core.
5. Test controllers independently of use cases, test use cases independently of HTTP, and verify the Dependency Rule with architecture tests.

## 1. “Thin” Means Few Business Responsibilities, Not Few Lines of Code

A Controller is an **inbound interface adapter**: it receives an interaction from the outside world and converts it into an **intent the application understands**. In an HTTP application, a controller typically receives URL, method, headers, body, and verified identity, then invokes a use case.

Two common misunderstandings arise:

- **Thinking a thin controller means doing nothing:** passing the raw request straight into the use case and letting the use case parse JSON, read headers, check tokens, and choose HTTP status codes. This leaks protocol details into application.
- **Thinking a controller can do anything as long as it is short:** a 15-line controller that directly calls an ORM and a payment SDK and returns JSON is still mixing business logic, integration, and presentation.

Thinness should be measured by **the types of decisions the controller owns**, not line count. A controller may need several branches to verify content type, route parameters, request structure, or principal presence. Those branches still belong to the **interface layer** as long as they do not decide order policies.

In this Clean Architecture module, the goal is separating business policies from UI, databases, and frameworks under the **Dependency Rule**: outer-ring code may depend on inner rings, whereas entities and use cases do not import controllers, Express, Spring MVC, HTTP responses, ORMs, or SDKs.

### A Quick Heuristic

Ask yourself:

> If we replaced REST with a CLI or message consumer, would this check or conversion still have to stay the same?

- If it exists solely because of **HTTP, JSON, headers, status codes, or cookies**, it usually belongs in the controller/transport adapter.
- If every channel must enforce a **business rule** such as “shipped orders cannot be canceled,” it usually belongs in an entity/use case.
- If it depends on **schemas, transactions, SQL, or third-party services**, it belongs behind an output port and inside an outbound adapter.
- If it transforms a **use case outcome** into a response/view model, it should live in an interface-adapter presenter or response mapper.

This is a pragmatic heuristic, not an absolute formula. Legal or security requirements can span multiple layers; the key is deciding where each rule is owned and how it is enforced consistently.

## 2. Responsibility Matrix: What Controllers Must Do and Must Not Do

| Task | Controller or Interface Middleware | Use Case / Domain | Other Adapter |
| --- | --- | --- | --- |
| Choosing HTTP route/method | **Yes** | No | Router/framework support |
| Parsing JSON, checking `Content-Type`, `Accept` | **Yes** | No | JSON parser, middleware |
| Checking missing fields, wrong types, payload size | **Yes** | May defend further at boundary | Schema validator |
| Verifying token/session/cookie | Delegate to auth middleware, use trusted principal | Never reads raw tokens | Identity provider/auth adapter |
| Checking caller **has permission to cancel this order** | Provides trusted identity | **Yes** | Policy/port supplying needed data |
| Checking order state still allows cancellation | No | **Entity/use case** | Persistence guards condition on write |
| Querying order and persisting changes | No | Calls repository port | **Persistence adapter** |
| Calling payment, email, inventory services | No | Calls port if business requires | **Integration adapter** |
| Choosing HTTP status, JSON field names, error format | Controller/presenter | No | Presenter/exception middleware |
| CORS, CSRF, request-size limits, rate limiting | Interface layer or middleware | Defines business quotas if applicable | Reverse proxy/API gateway |
| Transactions, optimistic locking | No | Declares needed guarantees via port | **Persistence adapter** |
| Tracing, correlation ID, safe logging | Initializes/forwards interface context | May use abstract observability port if needed | Middleware/observability |

Responsibilities such as authentication, rate limiting, or error handling may execute **before entering the controller** via middleware or an API gateway. That does not place them in the domain; they remain responsibilities of the **interface ring**. A thin controller collaborates well with those components instead of reimplementing everything itself.

## 3. Running Example: Canceling an Unpaid Order

Consider the **CancelOrder** use case in a sales system. To focus on architecture, adopt these **illustrative** rules:

1. Authenticated customers may only cancel orders they own.
2. Only orders in **DRAFT** or **AWAITING_PAYMENT** status may be canceled via this use case.
3. Orders already **PAID**, **SHIPPED**, or **CANCELLED** cannot be canceled in this flow; refund/return workflows are separate use cases.
4. Customers must select a reason: **CHANGED_MIND** or **ORDERED_BY_MISTAKE**.
5. A successful cancellation changes status to **CANCELLED** and stores the reason. If rules fail, the order remains unchanged.
6. Never report success before persistence is confirmed.
7. If two requests modify the same order concurrently, only the operation with valid commit-time checks/data is accepted.

Illustrative API:

~~~http
POST /v1/orders/O-100/cancel
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "reason": "CHANGED_MIND"
}
~~~

A successful response:

~~~json
{
  "orderId": "O-100",
  "status": "CANCELLED",
  "reason": "CHANGED_MIND"
}
~~~

Using POST for a business action is an **API design choice**. Some systems use DELETE or PATCH; method selection depends on the contract and defined idempotency behavior. Never infer order cancellation policy from the HTTP method name.

### Separating Technical Questions from Business Questions

| Question | Decision Category | Primary Owner |
| --- | --- | --- |
| Must the body be a JSON object? | Protocol | Controller/parser |
| Is the caller's token valid? | Authentication | Middleware/auth adapter |
| Does route `orderId` have an acceptable format? | Input syntax | Controller or value-object factory |
| Does this order belong to this customer? | Use-case authorization | Use case/domain policy |
| Can a `PAID` order be canceled? | Business rule | Domain |
| Did saving the cancellation hit a version conflict? | Data consistency | Repository contract + adapter |
| Should rejections return 409, 404, or 422? | HTTP contract | Presenter |
| Should an order-canceled event be emitted? | Workflow requirement | Use case, output port, and adapter |

## 4. Examining the Architecture Before Writing the Controller

~~~mermaid
flowchart LR
    CLIENT["Web / mobile"] --> ROUTER["Router + auth + JSON middleware"]
    ROUTER --> CTRL["CancelOrderController"]
    CTRL --> UC["CancelOrder input boundary / interactor"]
    UC --> DOMAIN["Order domain policy"]
    UC --> PORT["OrderRepository port"]
    REPO["SQL / ORM adapter"] -.->|implements| PORT
    REPO --> DB[("Orders database")]
    UC --> RESULT["CancelOrder result"]
    RESULT --> PRES["CancelOrderHttpPresenter"]
    PRES --> CLIENT
~~~

**Execution flow** in the diagram may run from the use case to the repository adapter. However, **source code dependencies** still point inward:

~~~text
domain/*         never imports HTTP, application, or database
application/*    may import domain/*; never imports adapters/*
adapters/http/*  imports application/* and domain types if needed for mapping
adapters/db/*    implements ports defined by application
bootstrap/*      knows concrete adapters to wire them
~~~

The use case does not accept **HttpRequest**, return **ResponseEntity**, call **res.status(409)**, or know SQL statements. The controller does not need to know whether the database uses PostgreSQL, an ORM, or a remote storage service.

If a codebase follows the Clean Architecture style with an **output boundary interface** where the interactor invokes the presenter directly, dependency directions stay the same. In this lesson, the use case **returns a pure application result** for an outer-ring presenter to map into an HTTP response. Both styles uphold the Dependency Rule; do not introduce a presenter interface merely to add ceremony layers.

## 5. Step 1: Cancellation Policy Lives in the Domain

A minimal domain model can use TypeScript and immutable objects. The example below intentionally avoids frameworks:

~~~typescript
// domain/Order.ts
export type OrderStatus =
  | "DRAFT"
  | "AWAITING_PAYMENT"
  | "PAID"
  | "SHIPPED"
  | "CANCELLED";

export type CancelReason =
  | "CHANGED_MIND"
  | "ORDERED_BY_MISTAKE";

export type Order = Readonly<{
  id: string;
  ownerId: string;
  status: OrderStatus;
  version: number;
  cancelReason?: CancelReason;
}>;

export type CancelViolationCode =
  | "ALREADY_CANCELLED"
  | "NOT_CANCELLABLE";

export class CancelViolation extends Error {
  constructor(public readonly code: CancelViolationCode) {
    super(code);
  }
}

export function cancelOrder(
  order: Order,
  reason: CancelReason
): Order {
  if (order.status === "CANCELLED") {
    throw new CancelViolation("ALREADY_CANCELLED");
  }
  if (
    order.status !== "DRAFT" &&
    order.status !== "AWAITING_PAYMENT"
  ) {
    throw new CancelViolation("NOT_CANCELLABLE");
  }
  return {
    ...order,
    status: "CANCELLED",
    cancelReason: reason
  };
}
~~~

The **cancelOrder** function expresses a valid state transition without mutating the original object in place. This is a simplified domain model for teaching; complex systems may use entity classes, value objects, and domain events.

**Input trust note:** TypeScript types check only at compile time. At runtime, the `reason` value coming from JSON still needs validation. Production domains should also guard invariants at factories/boundaries rather than assuming data loaded from databases or message queues is always valid.

If policy changes to “PAID orders can be canceled if unshipped and must be refunded,” the team must analyze workflow and consistency before updating the use case/domain. Never add a branch calling a payment SDK directly inside the HTTP controller.

## 6. Step 2: Use Case Defines HTTP-Free Input and Output

Application expresses the **cancel order command**, expected results, and external capabilities required:

~~~typescript
// application/CancelOrder.ts
import {
  cancelOrder,
  CancelViolation,
  type Order,
  type CancelReason
} from "../domain/Order";

export type CancelOrderInput = Readonly<{
  orderId: string;
  actorCustomerId: string;
  reason: CancelReason;
}>;

export type CancelOrderProblem =
  | "ORDER_NOT_FOUND"
  | "NOT_OWNER"
  | "ALREADY_CANCELLED"
  | "NOT_CANCELLABLE"
  | "CONCURRENT_CHANGE";

export type CancelOrderResult =
  | Readonly<{
      kind: "CANCELLED";
      orderId: string;
      reason: CancelReason;
    }>
  | Readonly<{
      kind: "REJECTED";
      code: CancelOrderProblem;
    }>;

export interface CancelOrderInputBoundary {
  execute(input: CancelOrderInput): Promise<CancelOrderResult>;
}

export interface OrderRepository {
  findById(orderId: string): Promise<Order | null>;

  // True only when the cancellation update actually committed.
  saveCancellationIfUnchanged(
    cancelled: Order,
    expectedVersion: number
  ): Promise<boolean>;
}

export class CancelOrder implements CancelOrderInputBoundary {
  constructor(private readonly orders: OrderRepository) {}

  async execute(input: CancelOrderInput): Promise<CancelOrderResult> {
    const order = await this.orders.findById(input.orderId);
    if (!order) {
      return { kind: "REJECTED", code: "ORDER_NOT_FOUND" };
    }
    if (order.ownerId !== input.actorCustomerId) {
      return { kind: "REJECTED", code: "NOT_OWNER" };
    }

    let cancelled: Order;
    try {
      cancelled = cancelOrder(order, input.reason);
    } catch (error) {
      if (error instanceof CancelViolation) {
        return { kind: "REJECTED", code: error.code };
      }
      throw error;
    }

    const saved = await this.orders.saveCancellationIfUnchanged(
      cancelled, order.version
    );
    if (!saved) {
      return { kind: "REJECTED", code: "CONCURRENT_CHANGE" };
    }

    return {
      kind: "CANCELLED",
      orderId: cancelled.id,
      reason: cancelled.cancelReason!
    };
  }
}
~~~

**Use case owns:** loading the order, checking ownership, invoking the cancellation policy, requesting a version-guarded write, and choosing the application result. It does not verify JWTs itself and does not pick HTTP 404/409.

**Repository port owns the contract:** saving the cancellation must be conditional on version and status; it returns `true` only after commit. The outer-ring SQL/ORM adapter is responsible for upholding these guarantees.

For access permissions, the use case can return **NOT_OWNER** to distinguish the internal cause; the presenter decides whether to conceal that as `ORDER_NOT_FOUND` externally to avoid leaking order existence.

The example intentionally omits a cancellation request ID or idempotency key. If the contract requires retries of the same operation to return the original result, both the application input and persistence mechanism must be analyzed and extended—never just add a header and ignore it.

## 7. Step 3: Controller Takes Ownership of Interface Concerns

The controller receives a **request already processed by JSON parsing and authentication middleware**. The controller's responsibilities are:

1. Ensure the principal exists from a **trusted** authentication source.
2. Read route parameters, apply minimal syntax checks, and extract `orderId`.
3. Verify `Content-Type` and body structure against the endpoint contract.
4. Allow only `reason` values from the defined set, never forwarding arbitrary data.
5. Construct `CancelOrderInput` from validated data and the **authenticated principal**, never taking a self-declared `ownerId` from JSON.
6. Invoke the input boundary and hand the application result to the presenter.

### A Request DTO Is Not a Domain Entity

External body in this example:

~~~json
{
  "reason": "CHANGED_MIND"
}
~~~

It **must not** allow fields like `status`, `ownerId`, `isAdmin`, or `version` to tamper with an order. If clients send them, the controller must enforce schema policy (e.g., rejecting unknown fields). This helps prevent **mass assignment/overposting** when client data is bound directly onto entities or ORM models.

### Illustrative Controller in Pure TypeScript

~~~typescript
// adapters/http/CancelOrderController.ts
import type {
  CancelOrderInputBoundary
} from "../../application/CancelOrder";
import type { CancelReason } from "../../domain/Order";
import {
  CancelOrderHttpPresenter,
  type HttpReply
} from "./CancelOrderHttpPresenter";

// Principal created by middleware/auth adapter after verification.
export type HttpCancelRequest = Readonly<{
  params: { orderId: unknown };
  headers: Readonly<Record<string, string | undefined>>;
  body: unknown; // JSON parser has converted to JavaScript value
  principal?: Readonly<{ customerId: string }>;
}>;

function isRecord(value: unknown):
    value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

function isCancelReason(value: unknown):
    value is CancelReason {
  return value === "CHANGED_MIND"
    || value === "ORDERED_BY_MISTAKE";
}

export class CancelOrderController {
  constructor(
    private readonly useCase: CancelOrderInputBoundary,
    private readonly presenter: CancelOrderHttpPresenter
  ) {}

  async handle(request: HttpCancelRequest): Promise<HttpReply> {
    if (!request.principal) {
      return {
        status: 401,
        body: { code: "UNAUTHENTICATED" }
      };
    }

    const id = request.params.orderId;
    if (
      typeof id !== "string" ||
      id.length > 64 ||
      id.trim().length === 0
    ) {
      return {
        status: 400,
        body: { code: "INVALID_ORDER_ID" }
      };
    }

    const contentType = (request.headers["content-type"] || "")
      .split(";")[0].trim().toLowerCase();
    if (contentType !== "application/json") {
      return {
        status: 415,
        body: { code: "UNSUPPORTED_MEDIA_TYPE" }
      };
    }

    if (
      !isRecord(request.body) ||
      !isCancelReason(request.body.reason) ||
      Object.keys(request.body).some(key => key !== "reason")
    ) {
      return {
        status: 400,
        body: { code: "INVALID_CANCEL_REQUEST" }
      };
    }

    const result = await this.useCase.execute({
      orderId: id,
      actorCustomerId: request.principal.customerId,
      reason: request.body.reason
    });
    return this.presenter.toHttp(result);
  }
}
~~~

This controller has multiple branches **yet never decides which orders may be canceled**. It owns branches required by the **HTTP contract and trust boundary**. Every branch can be tested in isolation without a real database, ORM, or payment service.

**Code sample limits:** `request.headers` is assumed to have lowercased header names; the JSON parser already separated malformed JSON and oversized bodies; middleware verified the principal. With Express, Fastify, or Spring, actual request extraction and principal passing differ, yet the controller performs the exact same role.

Rejecting all unknown fields is an **API convention of this example**. A system needing forward compatibility with newer clients might ignore unknown fields instead of returning 400, provided they are never bound into the domain and a versioning policy is agreed upon.

### What Happens with Malformed JSON?

If the body is syntactically invalid JSON, the framework parser usually rejects it **before calling `handle`**. The interface layer should translate that failure into HTTP 400 with a consistent public error code; never pass raw JSON strings into the use case to parse itself.

Likewise, oversized bodies can be blocked by middleware/proxies with HTTP 413. Missing routes return 404, and unsupported methods can return 405 with an `Allow` header per framework/API conventions. Not all of that needs to sit inside every controller method.

## 8. Step 4: Presenter Owns HTTP Formatting, Not Cancellation Policy

An application result can be represented differently across HTTP, CLI, or message consumers. The presenter converts **use case outcomes** into status codes and bodies per the API contract.

~~~typescript
// adapters/http/CancelOrderHttpPresenter.ts
import type {
  CancelOrderProblem,
  CancelOrderResult
} from "../../application/CancelOrder";

export type HttpReply = Readonly<{
  status: number;
  body: unknown;
  headers?: Readonly<Record<string, string>>;
}>;

const statusByCode: Record<CancelOrderProblem, number> = {
  ORDER_NOT_FOUND: 404,
  NOT_OWNER: 404,
  ALREADY_CANCELLED: 409,
  NOT_CANCELLABLE: 409,
  CONCURRENT_CHANGE: 409
};

export class CancelOrderHttpPresenter {
  toHttp(result: CancelOrderResult): HttpReply {
    if (result.kind === "CANCELLED") {
      return {
        status: 200,
        body: {
          orderId: result.orderId,
          status: "CANCELLED",
          reason: result.reason
        }
      };
    }

    const publicCode = result.code === "NOT_OWNER"
      ? "ORDER_NOT_FOUND"
      : result.code;

    return {
      status: statusByCode[result.code],
      body: { code: publicCode }
    };
  }
}
~~~

The presenter decides **404 to conceal the existence of unauthorized orders**, 409 for state conflicts, and 200 when cancellation has committed. Those codes **do not** appear in the `Order` entity or `CancelOrder` use case.

In a real API, the presenter may also add:

- Appropriate `Content-Type`/`Cache-Control` headers.
- A standardized error structure per organizational API guidelines, such as an error object with `code`, `message`, and `requestId`.
- Display fields permitted for the caller's role.
- Message language and formatting if required by the contract.

**Never let the presenter query a repository to check order state.** If the presenter needs to read the database to decide whether cancellation is allowed, policy is leaking out of the use case.

In projects using an output boundary interface (`interactor → presenter`), the interface receiving `CancelOrderResult` should still be defined by application. The adapter presenter implements that interface; HTTP mapping functions similarly to above.

## 9. Repository Adapter Guarantees Write Postconditions

A thin controller does not execute SQL itself, yet it depends on **the use case succeeding only when the write succeeds**. To illustrate, the application repository port can be implemented with a conditional update:

~~~sql
-- Illustrative SQL. Placeholders and transaction syntax vary by DBMS.
UPDATE orders
SET status = 'CANCELLED',
    cancel_reason = :reason,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status IN ('DRAFT', 'AWAITING_PAYMENT');
~~~

The adapter inspects the affected row count:

- **One row:** cancellation saved successfully; return `true` after commit.
- **Zero rows:** data changed or no longer meets conditions; return `false` so the use case reports `CONCURRENT_CHANGE` or reloads if policy demands.
- **Connection/transaction error:** raise an infrastructure failure; never disguise it as `ORDER_NOT_FOUND` or `NOT_CANCELLABLE`.

Checking status conditions in SQL **does not replace domain policy**. It is a consistency safeguard at write time when multiple requests run concurrently. All other writers altering order status/version must honor the agreed concurrency mechanism.

**Never perform “SELECT status; if valid then UPDATE” without concurrency control.** Between the two statements, another actor could pay for or modify the order.

If canceling an order requires refunding payment or updating multiple resources, add corresponding policies and ports; calling a payment SDK inside the controller for “convenience” breaks boundaries and risks inconsistent states.

## 10. Who Owns Authentication and Authorization?

Two concepts must remain separate:

- **Authentication:** who is sending the request? Is the token/session valid? Did the system identify a trusted principal?
- **Authorization:** is that principal **permitted to perform this specific action on this order**?

In this example:

1. Middleware verifies signature, expiration, and required token claims.
2. Controller receives the principal from middleware, **never** taking a self-declared `customerId` from the body.
3. Use case loads the order and compares `ownerId` against `actorCustomerId`, or calls an appropriate policy/port when permissions are more complex.
4. Presenter can mask `NOT_OWNER` as `ORDER_NOT_FOUND` to avoid revealing someone else's order.

### A Common Anti-Pattern

~~~typescript
// Wrong: client decides which actor the use case operates as.
const command = {
  orderId: req.params.orderId,
  actorCustomerId: req.body.customerId,
  reason: req.body.reason
};
~~~

An attacker can swap `customerId`. JSON schema validation alone never turns self-declared data into a trusted identity.

Moreover, **being authenticated does not mean being authorized**. A login-guarded route must still enforce permissions on the specific resource. When using RBAC, ABAC, or an external policy engine, the use case still needs a way to enforce policies matching the exact action and context.

For simple permissions or API-gateway contracts, middleware can reject certain requests early to reduce load. Yet critical invariants and ownership checks still need protection at the application layer whenever multiple paths call the use case.

## 11. Which Kinds of Input Checks Does a Controller Need?

Input validation is not a single activity. There are at least four groups with **different sources of truth**.

| Category | Example | Where Checked |
| --- | --- | --- |
| **Transport syntax** | Body is valid JSON, right `Content-Type`, request within size limit | Parser/controller/middleware |
| **API schema** | `reason` is one of two published codes; `orderId` is non-empty | Controller/schema validator |
| **Domain values and invariants** | `OrderId` valid per domain; cannot cancel `PAID` order | Domain/value object/entity |
| **System-state conditions** | Order exists, belongs to caller, version still matches | Use case + repository port |

A controller may verify `reason` belongs to an enum to guard runtime inputs; the domain may also re-validate `reason` if constructed from multiple sources or in languages lacking runtime type enforcement. **Defense in depth does not mean duplicating all business policies.**

### Never Bind Requests Directly onto Entities

A dangerous pattern is copying all JSON fields into an object and saving directly:

~~~typescript
// Wrong: mass assignment can allow overwriting status/owner/total.
const order = { ...req.body };
await repository.save(order);
~~~

Construct an **input DTO enumerating permitted fields**, then map it into the use case command. Transport DTOs can differ completely from domain models; that difference is the payoff of a clean boundary.

### Date/Time and Money Types

When an API accepts dates or monetary amounts, the controller must recognize formats and convert safely:

- ISO 8601, time zones, and calendar dates vs. timestamps must be explicitly defined.
- JSON numbers can lose precision on large integers in some runtimes; money should use an exact representation that is properly validated.
- Never call `Date.now()` in a controller to substitute for use-case time policies; when time has business meaning, use a `Clock` port or trusted context.
- A parse error is not the same as a business rule like “cancellation window expired.”

## 12. HTTP Semantics Remain an Important Responsibility

Moving business logic into use cases **does not mean neglecting HTTP**. A controller/HTTP presenter is responsible for delivering a clear, consistent API.

### Illustrative Response Matrix

| Situation | Suggested HTTP Status | Decision Source |
| --- | --- | --- |
| Canceled successfully, returns body | `200 OK` | Presenter based on application result |
| Canceled successfully, no body | `204 No Content` | Alternative API contract choice |
| Unauthenticated or invalid token | `401 Unauthorized` | Authentication middleware |
| Method not allowed | `405 Method Not Allowed` | Router/framework |
| Unsupported media type | `415 Unsupported Media Type` | Controller/middleware |
| Malformed JSON, invalid body schema | `400 Bad Request` | Parser/controller |
| Unauthorized for order, conceal existence | `404 Not Found` | Presenter per security policy |
| Order does not exist | `404 Not Found` | Use case → presenter |
| Order already canceled or uncancellable state | `409 Conflict` | Use case → presenter |
| Version changed before write | `409 Conflict` | Repository → use case → presenter |
| Database temporarily unavailable | `503` or appropriate 5xx | Outer error handler |
| Programming bug or corrupt data | `500 Internal Server Error` | Outer error handler and observability |

This is an **illustrative contract scheme**, not a rigid rule. Some systems use 422 for certain business errors, or make repeated cancellations idempotent successes. What matters is settling semantics and staying consistent rather than letting each controller invent different codes.

### Do Not Confuse 401 and 403

- **401** fits missing or invalid authentication credentials; normally includes an authentication challenge when using HTTP auth schemes.
- **403** fits authenticated callers lacking permission.
- **404 instead of 403** can be chosen to protect resource existence. This policy must be consistent rather than applied haphazardly, which hampers client troubleshooting.

### Headers Not to Forget

Controllers or middleware should consider **`Content-Type`**, **`Cache-Control`**, **`ETag`/`If-Match`**, **`Retry-After`**, **`Location`**, **`Allow`**, CORS, and security headers appropriate to the endpoint.

For sensitive state-changing requests, responses generally should not be cached unexpectedly. If an API supports **`If-Match`**, the controller validates ETag syntax and passes a meaningful token/version to the application contract; never pass raw header strings into entities to handle HTTP details themselves.

## 13. Error Handling: Classify at the Right Layer

Errors can be detected at several distinct points:

~~~mermaid
flowchart TD
    REQ["HTTP request"] --> PARSE{"Valid transport?"}
    PARSE -- "No" --> HTTPERR["400 / 415 / 413"]
    PARSE -- "Yes" --> AUTH{"Trusted principal?"}
    AUTH -- "No" --> UNAUTH["401"]
    AUTH -- "Yes" --> UC["CancelOrder use case"]
    UC --> DOMAIN{"Business conditions?"}
    DOMAIN -- "Rejected" --> PRES1["Application code → Presenter → 4xx"]
    DOMAIN -- "Allowed" --> DB{"Commit?"}
    DB -- "Conflict" --> PRES2["CONCURRENT_CHANGE → 409"]
    DB -- "Succeeded" --> OK["CANCELLED → 200"]
    DB -- "Technical failure" --> ERROR["Outer error handler → 5xx"]
~~~

Never write a catch-all inside the controller that turns every exception into a business rejection:

~~~typescript
// Wrong: database connection failure disguised as a user error.
try {
  return await cancelOrderUseCase.execute(input);
} catch {
  return { status: 409, body: { code: "NOT_CANCELLABLE" } };
}
~~~

**NOT_CANCELLABLE** is an expected policy outcome; a **database timeout** is an infrastructure outage. Mixing them leaves clients unsure whether to retry and blinds operations teams to incidents.

A sound design:

- Parsers and middleware handle input/transport errors.
- Use cases return application results for predictable business rejections.
- Presenters map application results to public statuses and JSON.
- Outer error middleware catches unexpected infrastructure exceptions, logs/traces safely, and returns an appropriate generic error code.
- Never return stack traces, SQL, tokens, connection strings, or secrets in responses.

If an operation causes remote side effects and the response times out, never blindly assume it did not commit. Design idempotency, status lookup, or reconciliation as required.

## 14. Idempotency and Concurrency: Controllers Participate at the Contract Level

A controller can accept an **`Idempotency-Key`** header and validate format and length, yet **never store a “processed” flag in an in-memory server variable** to promise duplicate prevention.

A complete idempotency policy typically requires:

1. Keys scoped to the actor, operation kind, and request content.
2. Backend persistence of the request's result or state using a sufficiently consistent mechanism.
3. Two requests with the same key must not trigger two side effects violating policy.
4. Same key with a different payload must be rejected.
5. Key retention window, expiration handling, and timeout recovery strategy.

In this lesson, **ALREADY_CANCELLED** returns 409 per the chosen convention. If the product wants a re-sent cancellation command to return 200 with the original cancellation result, update the **business/idempotency contract**—do not simply make the presenter return 200 for every `ALREADY_CANCELLED`: a brand-new caller and a retry of the original command do not necessarily carry the same intent.

Similarly, **optimistic locking** belongs to repository contracts and persistence adapters. The controller can participate via `If-Match` or returning 409/412 per API, yet cannot prevent races by reading a version in the controller and checking before saving.

## 15. Middleware, Filters, Controllers, and Presenters: Splitting Work for Changeability

APIs often share repetitive transport tasks across routes. There is no need to pile everything into each controller method.

| Interface Sublayer | Example Responsibilities | Notes |
| --- | --- | --- |
| **API gateway / reverse proxy** | TLS termination, size limits, coarse rate limiting | Does not replace business authorization |
| **Authentication middleware** | Verifying tokens, creating trusted principal | Never reads `userId` directly from body |
| **JSON parser / schema validator** | Body syntax, content type, required fields | Can attach per route to cut boilerplate |
| **Controller** | Maps route/body/principal to command, invokes use case | Holds transport concerns, avoids domain policies |
| **Presenter / response mapper** | Maps application results to HTTP status and body | Never queries DB to decide business outcomes |
| **Global error handler** | Classifies infra errors, tracing, 5xx responses | Avoids exposing internal details |
| **Composition root** | Configures adapters, creates use cases, injects ports | Contains no order cancellation policies |

A controller might shrink to just a few lines once frameworks/middleware handle validation. However, **moving transport mechanics into middleware does not erase the boundary**: the team still owns and tests the entire interface contract.

### Avoid Abusing a “Generic Base Controller”

Creating a generic `BaseController` that automatically accepts any entity, builds queries, and persists changes to save lines often leads to:

- Direct binding of requests onto persistence models.
- Bypassing use case rules because every action becomes generic CRUD.
- Difficulty designing distinct access permissions per behavior.
- Difficulty changing transports because application and ORM are locked to a controller base class.

Reuse components that **truly carry shared transport semantics**, such as schema validation, error formatting, or authentication; represent business actions with explicitly named use cases.

## 16. Testing Controllers: Verify the Protocol, Do Not Re-Run Domain Tests

Controller testing primarily verifies that **valid inputs reach the right input boundary**, invalid inputs are blocked, and application results are represented accurately.

### Isolated Testing with a Fake Input Boundary

~~~typescript
// adapters/http/CancelOrderController.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import type {
  CancelOrderInputBoundary,
  CancelOrderInput,
  CancelOrderResult
} from "../../application/CancelOrder";
import { CancelOrderController }
  from "./CancelOrderController";
import { CancelOrderHttpPresenter }
  from "./CancelOrderHttpPresenter";

class FakeCancelUseCase implements CancelOrderInputBoundary {
  readonly inputs: CancelOrderInput[] = [];
  result: CancelOrderResult = {
    kind: "CANCELLED",
    orderId: "O-100",
    reason: "CHANGED_MIND"
  };

  async execute(input: CancelOrderInput):
      Promise<CancelOrderResult> {
    this.inputs.push(input);
    return this.result;
  }
}

function validRequest() {
  return {
    params: { orderId: "O-100" },
    headers: { "content-type": "application/json" },
    principal: { customerId: "CUSTOMER-7" },
    body: { reason: "CHANGED_MIND" }
  };
}

test("controller takes identity from trusted principal", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );

  const response = await controller.handle(validRequest());
  assert.equal(response.status, 200);
  assert.deepEqual(fake.inputs, [{
    orderId: "O-100",
    actorCustomerId: "CUSTOMER-7",
    reason: "CHANGED_MIND"
  }]);
});

test("unauthenticated request does not call use case", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );
  const { principal, ...withoutAuth } = validRequest();

  const response = await controller.handle(withoutAuth);
  assert.equal(response.status, 401);
  assert.equal(fake.inputs.length, 0);
});

test("unknown field is not passed to use case", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );
  const response = await controller.handle({
    ...validRequest(),
    body: { reason: "CHANGED_MIND", status: "SHIPPED" }
  });

  assert.equal(response.status, 400);
  assert.equal(fake.inputs.length, 0);
});

test("unsupported media type returns 415", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );
  const response = await controller.handle({
    ...validRequest(),
    headers: { "content-type": "text/plain" }
  });

  assert.equal(response.status, 415);
  assert.equal(fake.inputs.length, 0);
});
~~~

These tests use no database and do not run real cancellation logic. They prove **the controller owns the right boundary**, not that shipped orders cannot be canceled. That belongs in **domain/use case unit tests**.

### Isolated Presenter Tests

~~~typescript
// adapters/http/CancelOrderHttpPresenter.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { CancelOrderHttpPresenter }
  from "./CancelOrderHttpPresenter";

test("conceals NOT_OWNER as public 404", () => {
  const presenter = new CancelOrderHttpPresenter();
  assert.deepEqual(
    presenter.toHttp({
      kind: "REJECTED", code: "NOT_OWNER"
    }),
    {
      status: 404,
      body: { code: "ORDER_NOT_FOUND" }
    }
  );
});

test("conflict returns 409", () => {
  const presenter = new CancelOrderHttpPresenter();
  assert.equal(
    presenter.toHttp({
      kind: "REJECTED", code: "CONCURRENT_CHANGE"
    }).status,
    409
  );
});
~~~

### Which Layers Should a Test Suite Cover?

| Test Layer | Primary Focus | What Is Not Needed |
| --- | --- | --- |
| **Domain test** | `DRAFT`/`AWAITING_PAYMENT` allowed; `PAID`/`SHIPPED` rejected | HTTP, SQL, framework |
| **Use case test** | Ownership checks; result branches; version conflicts | HTTP server, real DB |
| **Controller test** | Auth principal, body/schema, content type, route, invoking use case | Domain policies, payment SDK |
| **Presenter test** | Mapping 200/404/409; concealment; JSON formatting | Database |
| **Repository integration test** | Conditional updates, commits, versioning, race conditions | HTTP controller |
| **HTTP integration test** | Router, middleware, parser, content negotiation, error handler | Real external providers if suitable fakes/fixtures exist |
| **Architecture test** | Domain/application never import adapters/frameworks | Running application |

**Important:** a fake repository cannot prove a SQL update is safe under two concurrent requests. Persistence adapters require integration tests for transactions and locking. Likewise, pure controller tests do not prove JWT authentication middleware works correctly: separate tests are required for auth adapters and route configuration.

## 17. Blocking Reverse Dependencies with Architecture Tests

A controller might be short in lines yet still couple application to a framework if the input boundary is defined like this:

~~~typescript
// Wrong: application is locked to framework types.
interface CancelOrderInputBoundary {
  execute(request: Express.Request): Promise<Express.Response>;
}
~~~

The proper contract uses application business data:

~~~typescript
// Right direction: application knows nothing about HTTP.
interface CancelOrderInputBoundary {
  execute(input: CancelOrderInput): Promise<CancelOrderResult>;
}
~~~

ESLint import rules or `dependency-cruiser` can enforce import constraints:

~~~text
domain/*        MUST NOT import application/* or adapters/*
application/*   MUST NOT import adapters/*, express, nestjs, spring types
adapters/http/* MAY import application/* and domain/*
adapters/db/*   MAY import application/*, domain/*, ORM, and SQL drivers
bootstrap/*     MAY import concrete implementations to wire dependencies
~~~

An architectural rule must be checked against the actual dependency graph of the codebase. Do not trust folder names like `controller`/`service`/`repository` alone: **actual import directions and responsibilities** determine whether the Dependency Rule holds.

## 18. Checklist When Reviewing a Controller

| Review Question | Good Sign | Needs Fixing |
| --- | --- | --- |
| Does the controller receive properly parsed/validated inputs? | Explicit parser/DTO, size limits | `unknown` data forwarded straight into domain |
| Where does identity come from? | Principal verified by middleware | `customerId` read from self-declared body/header |
| Where is ownership checked? | Use case/domain policy | Relies solely on route having an auth guard |
| Is there business logic inside the controller? | Only mapping and transport coordination | State/pricing/promotion conditions inside controller |
| Does the controller touch ORM/SQL? | Calls input boundary only | Uses transactions/`EntityManager` inside endpoint |
| Does it call third-party SDKs directly? | Use case calls output ports | Controller invokes payment/stock/carrier SDKs |
| Are HTTP statuses decided centrally? | Consistent presenter/response mapper | Each branch arbitrarily picks statuses |
| Are technical errors and sensitive data hidden? | Error handler, safe logs/traces | Stack traces, SQL, tokens returned to clients |
| Is overposting/mass assignment prevented? | DTO whitelists allowed fields | Body spread directly onto entity |
| Are retries and versioning handled properly? | Idempotency/`If-Match` contracts when needed | In-memory controller variable used for deduplication |
| Are boundaries tested independently? | Controller fakes use case; integration tests parser/auth | Only end-to-end tests, hard to pinpoint failures |
| Is the use case reusable from other channels? | Unaware of HTTP and controller | Imports request objects or returns `ResponseEntity` |

### A Safe Refactoring Workflow

1. **List everything the current controller does:** categorize transport, authentication, policy, SQL, integration, and presentation.
2. **Rewrite the use case specification:** inputs, outcomes, preconditions, postconditions, and alternative flows in business language.
3. **Extract domain policy** from the controller, keeping invariants close to entities/value objects.
4. **Create application-owned input boundaries and repository/integration ports**; move orchestration into the use case.
5. **Keep the controller doing parsing, validation, and identity mapping**, invoking only the input boundary.
6. **Build a presenter/response mapper** for every application outcome, applying public error conventions.
7. **Wire dependencies in the composition root**, never instantiating concrete SQL/payment adapters inside application.
8. **Migrate endpoint by endpoint and add tests:** domain, use case, controller, presenter, integration, and architecture tests.
9. **Test swapping channels:** write a tiny CLI adapter calling the same input boundary. If cancellation logic in the use case must change because the CLI lacks an HTTP request, the boundary isn't clean yet.

Do not swap the entire ORM, API version, and domain policy simultaneously just to shorten a controller. Refactoring flow by flow with tests minimizes risk.

## 19. Practice Exercise: Leave-Request Approval Controller

An HR system has an endpoint:

~~~http
POST /v1/leave-requests/L-21/approve
Content-Type: application/json

{ "approverId": "M-9", "status": "APPROVED" }
~~~

The legacy controller queries the database, verifies remaining leave days, checks that the approver is the direct manager, updates status, and calls an email API to send notifications. It also accepts client-supplied `approverId` and `status`.

Assumed policies: only the direct manager may approve; the request must be `PENDING`; leave balance must suffice; approval creates a decision record and updates status; email may be sent after the state change commits.

**Practice tasks:**

1. Assign each responsibility of the legacy controller to controller/middleware, use case, domain, persistence adapter, integration adapter, or presenter.
2. Design **`ApproveLeaveRequestInput`** without HTTP requests, ORM entities, or arbitrary client-sent `status`.
3. Explain how to obtain a trusted `approverId` and prevent spoofing manager privileges.
4. Write four rejection flows: unauthenticated, not direct manager, request no longer `PENDING`, insufficient leave balance.
5. Propose a response model and HTTP mapping for success, version conflict, format error, and email service failure.
6. Explain how to avoid sending “approved” emails if the transaction fails to commit; consider an outbox when async notifications are needed.
7. Propose tests proving the controller calls neither SQL nor email directly, and that approval rules hold across multiple channels.

### Suggested Solution Hints

**Controller/middleware** verifies the principal, reads `leaveRequestId` from the route, validates body schema, and builds `ApproveLeaveRequestInput`. It **never** trusts client-sent `approverId`/`status`; the use case enforces permissions using the principal and request state, querying management hierarchy through an appropriate port.

**Domain/use case** enforces `PENDING` status, leave balance, and write postconditions; the **persistence adapter** saves the decision and status inside a concurrency-controlled transaction; the **integration adapter** implements the notification port. The **presenter** maps application results to JSON/status codes; if notifications must reliably follow commits, consider saving an outbox event in the same transaction and dispatching asynchronously.

Controller tests use a fake use case to verify `approverId` from JSON is never forwarded; use case tests use fake repositories/policies; integration tests verify transactions and prevent duplicate approvals; notification adapter tests verify retries and deduplication when idempotency is required.

## Key Takeaways

**A thin controller is not an irresponsible controller.** It owns the interface contract: accepting authenticated requests, checking syntax/schemas, mapping trusted inputs to use case commands, invoking input boundaries, and coordinating result presentation for HTTP/CLI. It **does not own business policies**, directly decide entity states, execute SQL queries, or invoke SDKs on behalf of use cases. Place domain policies, output ports, and persistence/integration adapters where they belong; use presenters and middleware for errors, responses, and security. When source dependencies obey the **Dependency Rule**, UI, frameworks, or databases can change without rewriting business logic.
