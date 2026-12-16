# Distinguishing Output Ports for External Services from Output Boundaries for Presenters

## Learning Objectives

After this lesson, the learner will be able to:

1. Distinguish **output ports for calling external systems** (outbound gateway ports) from **output boundaries for presenters** by responsibility, passed data, invocation timing, and error handling.
2. Diagram both directions accurately: **runtime call flow** and **source-code dependency direction** under Clean Architecture's Dependency Rule.
3. Design both inner-owned contracts: a gateway interface describing a capability needed by the use case, and an output boundary describing the result the use case wants presented.
4. Implement external-service adapters and HTTP/CLI-independent presenters without introducing SDKs, ORMs, framework responses, or technical error types into the core.
5. Test each boundary using fakes, integration tests, and architecture tests; recognize cases where no presenter interface is needed or where asynchronicity must be handled.

## 1. Both Point Outward, Yet They Do Different Jobs

In a Clean Architecture system, a use case typically has **two completely different needs**:

- **Need an external capability to complete business work:** reading data from a repository, calling a shipping rate service, checking inventory, submitting a payment request, or publishing an event. The use case invokes an **output port / gateway port** to request that capability.
- **Need to publish the use case's outcome to its caller:** reporting success, returned data, or a rejection reason. The use case sends a **response model** across an **output boundary** so a presenter converts it into a view model, HTTP response, CLI text, or corresponding delivery output.

Both contracts may be declared as interfaces in the application/use-case layer and implemented by classes in outer layers. Therefore, merely looking at where an interface sits is **not enough** to tell them apart. You must look at **the effect of the call**.

**Deciding question:**

> Does this call ask an external system to supply data or produce a side effect so the use case can continue deciding, or does it pass an already-made use-case decision to a presentation layer?

The first case is an **outbound gateway port**. The second case is a **presenter output boundary**.

### Core Comparison Table

| Criterion | Output port for external services | Output boundary for presenters |
| --- | --- | --- |
| **Purpose** | Supplies external data or capabilities to the business workflow | Translates business outcomes into a presentation form |
| **What does the use case send?** | Requests to read/write/look up/invoke a service in application terms | Response model, success or rejection outcome |
| **What does the use case usually receive back?** | Data, confirmation, expected error state, or an async outcome | Usually no business return value needed |
| **Implementing component** | Repository adapter, HTTP client adapter, email/payment adapter, message publisher | Presenter, formatter, or view-model adapter |
| **Has side effects?** | May have side effects: persistence, external calls, reservations, publishing messages | Ideally pure presentation mapping; does not alter business policy |
| **Timing** | During processing, whenever the use case needs a capability | When the use case has a result to publish |
| **Dependencies hidden** | SQL, ORM, SDKs, partner APIs, brokers, drivers | HTTP statuses, JSON, UI frameworks, CLI formatting |
| **Primary test focus** | Port contracts and integration tests with external systems | Mapping response model to view model, presenter tests |
| **When technology changes** | Swapping vendors, databases, integration protocols | Switching REST to CLI, GraphQL, web/mobile |

An output boundary can be called on multiple exit branches to publish different outcomes. It **does not** mean "an API making outbound requests" or "a second service".

## 2. Easily Confused Terminology

Different literature and architectural schools use slightly different names:

- In Clean Architecture descriptions with **interactors and presenters**, an **output boundary** is an inner-defined interface; an outer **presenter** implements it.
- In Ports and Adapters / Hexagonal Architecture, **secondary port**, **driven port**, or **outbound port** usually refers to an interface the core needs to call repositories, gateways, or external services.
- Some codebases call both kinds **output ports** because both allow the use case to interact outward. That is a naming convention, not evidence that they share the same responsibility.
- An **input boundary / input port** is the direction a controller, CLI, or message consumer invokes a use case. An **outbound port calling external services** is not "a third-party service's input port" in our own codebase's naming.

To communicate unambiguously, this lesson names them explicitly:

1. **ShippingRateGateway (outbound gateway port):** a dependency the use case calls to obtain shipping fees from a carrier provider.
2. **QuoteShippingOutputBoundary (presenter output boundary):** where the use case sends a quote decision or rejection reason.
3. **QuoteShippingInputBoundary:** the contract receiving quoting intent from a controller/CLI.

These names are illustrative suggestions; projects are not forced to use exact suffixes like Port, Boundary, or Gateway.

## 3. Dependency Direction and Execution Flow

Under the **Dependency Rule**, core source code does not depend on outer-ring details. This remains true even when at runtime the interactor calls a physical adapter.

~~~mermaid
flowchart LR
    UI["HTTP controller / CLI"]
    IB["QuoteShippingInputBoundary"]
    UC["QuoteShippingInteractor"]
    GW["ShippingRateGateway interface"]
    OB["QuoteShippingOutputBoundary interface"]
    EXT["CarrierRateAdapter"]
    API["Carrier API"]
    PRES["HttpQuotePresenter / CliQuotePresenter"]
    VIEW["HTTP JSON / CLI text"]

    UI --> IB
    UC -.->|implements| IB
    UC -->|quote rate| GW
    EXT -.->|implements| GW
    EXT --> API
    UC -->|present result| OB
    PRES -.->|implements| OB
    PRES --> VIEW
~~~

Arrows labeled **quote rate** and **present result** depict logical runtime interaction; arrows labeled **implements** show which class implements which interface. The diagram is simplified to highlight boundaries rather than showing every import relationship.

At the **source-code** level:

- Application defines the interfaces `QuoteShippingInputBoundary`, `ShippingRateGateway`, and `QuoteShippingOutputBoundary`.
- The interactor knows only those interfaces, domain models, and pure application types.
- `CarrierRateAdapter` imports `ShippingRateGateway` to implement it, while also knowing the carrier's SDK/HTTP API.
- `HttpQuotePresenter` imports `QuoteShippingOutputBoundary` and the response model to implement it, while also knowing JSON and HTTP.
- The composition root knows concrete implementations to instantiate and wire them together.

At **runtime**, the object injected into the gateway port may actually be `CarrierRateAdapter`; the object injected into the output boundary may be `HttpQuotePresenter`. **Control flow can travel from core to outer objects while source-code dependencies still point inward.**

### Two Branches to Keep Separate

~~~text
Fetching data to inform a decision:
Interactor -> ShippingRateGateway -> CarrierRateAdapter -> Carrier API
          <- application-contract values/conditions <-

Presenting an already-made decision:
Interactor -> QuoteShippingOutputBoundary -> HttpQuotePresenter
                                               -> HTTP response/view model
~~~

A presenter should never call the Carrier API to "fetch a bit more data", because then quoting decisions could diverge by UI channel. Conversely, a gateway adapter should never decide the HTTP message returned to customers, because partner APIs and UX contracts change for completely different reasons.

## 4. Practical Scenario: Quoting Shipping Fees for a Cart

Consider an e-commerce application with a **QuoteShipping** use case for orders in `DRAFT` status. Assumed policies:

1. Customers may only fetch quotes for their own orders.
2. The order must exist and be in `DRAFT` status.
3. Subtotal of **500,000 VND or above qualifies for free shipping**. In that case, the use case does not need to call the carrier to determine the fee.
4. Orders below the threshold must fetch a rate based on weight and destination postal code from the **shipping rate service**.
5. If the rate service confirms the destination is unsupported, the use case rejects with `DESTINATION_UNSUPPORTED`.
6. If the provider is temporarily unavailable, the use case returns `RATE_UNAVAILABLE` per application policy; never return fee 0 or fake success.
7. The current quote **is neither a price-lock commitment nor a shipment booking**. At checkout/order placement, the system must re-verify conditions and required quoting policies.

**What the use case needs:** read trustworthy order info; if not free shipping, request a shipping fee from the gateway; determine the final outcome for presentation.

**What the use case does not need:** carrier URLs, API keys, carrier JSON payloads, Spring/Express response frameworks, or database column names.

### Outcome Branches

| Condition | Calls ShippingRateGateway? | Use-case outcome |
| --- | --- | --- |
| Order not found | No | ORDER_NOT_FOUND |
| Requester does not own order | No | FORBIDDEN |
| Order is no longer DRAFT | No | ORDER_NOT_EDITABLE |
| DRAFT order, subtotal >= 500,000 VND | No | QUOTED, shippingFee = 0 |
| DRAFT order, below threshold, carrier returns rate | Yes | QUOTED, shippingFee = valid rate |
| DRAFT order, below threshold, unsupported zone | Yes | DESTINATION_UNSUPPORTED |
| DRAFT order, below threshold, carrier temporarily down | Yes | RATE_UNAVAILABLE |
| Carrier data malformed/negative/overflow | Yes | Monitored integration error; never present invalid price |

The **free shipping** path is particularly instructive: an output gateway port is called only when business policy genuinely needs the external capability, whereas the output boundary is always called to present the outcome.

## 5. Declaring Contracts on the Inside

Examples use TypeScript. Snippets are split by logical filenames; core types import no HTTP frameworks, carrier SDKs, or ORMs.

### 5.1. Pure Domain Model

~~~typescript
// domain/OrderForQuote.ts
export type OrderForQuote = Readonly<{
  id: string;
  customerId: string;
  status: "DRAFT" | "PLACED" | "CANCELLED";
  subtotalVnd: number;
  weightGrams: number;
  destinationPostalCode: string;
}>;

export const FREE_SHIPPING_THRESHOLD_VND = 500_000;

export function hasFreeShipping(order: OrderForQuote): boolean {
  return order.subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
}
~~~

`OrderForQuote` is a small data projection the use case needs from an order. In a full system, `Order` can be an entity/aggregate with `Money` and `Weight` value objects and its own behaviors. The example uses integers to focus on port design; all VND amounts must be validated as **non-negative safe integers**, weight must be positive, and order data must come from a trustworthy repository.

### 5.2. Input Boundary, Gateway Port, and Output Boundary

~~~typescript
// application/QuoteShippingContracts.ts
import type { OrderForQuote } from "../domain/OrderForQuote";

export type QuoteShippingInput = Readonly<{
  orderId: string;
  actorCustomerId: string;
}>;

export type QuoteShippingRejection =
  | "ORDER_NOT_FOUND"
  | "FORBIDDEN"
  | "ORDER_NOT_EDITABLE"
  | "DESTINATION_UNSUPPORTED"
  | "RATE_UNAVAILABLE";

export type QuoteShippingResponse =
  | Readonly<{
      kind: "QUOTED";
      orderId: string;
      subtotalVnd: number;
      shippingFeeVnd: number;
      totalVnd: number;
      feeSource: "PROMOTION" | "CARRIER";
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: QuoteShippingRejection;
    }>;

// Input port: caller wants to execute the use case.
export interface QuoteShippingInputBoundary {
  execute(input: QuoteShippingInput): Promise<void>;
}

// Output boundary: presenter receives business outcome for rendering.
export interface QuoteShippingOutputBoundary {
  present(response: QuoteShippingResponse): void;
}

// Gateway port #1: order data needed for decision making.
export interface OrderReader {
  findById(orderId: string): Promise<OrderForQuote | null>;
}

export type ShippingRateResult =
  | Readonly<{ kind: "RATE"; feeVnd: number }>
  | Readonly<{ kind: "DESTINATION_UNSUPPORTED" }>
  | Readonly<{ kind: "TEMPORARILY_UNAVAILABLE" }>;

// Gateway port #2: external capability needed by the use case.
export interface ShippingRateGateway {
  quote(input: Readonly<{
    destinationPostalCode: string;
    weightGrams: number;
  }>): Promise<ShippingRateResult>;
}
~~~

Notice the differences **right in the signatures**:

- `ShippingRateGateway.quote` accepts a rate-calculation request and **returns data so the use case can continue deciding**.
- `QuoteShippingOutputBoundary.present` receives **the outcome already decided by the use case** and returns no business data for further computation.
- `OrderReader` is also an outbound gateway port in the broad sense, even though it reads a database rather than calling a partner HTTP API.
- `QuoteShippingInputBoundary.execute` is how the controller/CLI asks the system to fulfill a goal; it is not a gateway calling another service.

Inside, **both kinds of output interfaces use types owned by application/domain**. Never declare `ShippingRateGateway.quote` returning `CarrierSdkResponse` or `QuoteShippingOutputBoundary.present` accepting `HttpResponse`.

## 6. Interactor Uses Each Port at the Right Moment

~~~typescript
// application/QuoteShippingInteractor.ts
import {
  hasFreeShipping,
  type OrderForQuote
} from "../domain/OrderForQuote";
import type {
  OrderReader,
  QuoteShippingInput,
  QuoteShippingInputBoundary,
  QuoteShippingOutputBoundary,
  QuoteShippingRejection,
  ShippingRateGateway
} from "./QuoteShippingContracts";

function requireValidOrder(order: OrderForQuote): void {
  if (
    !Number.isSafeInteger(order.subtotalVnd) ||
    order.subtotalVnd < 0 ||
    !Number.isSafeInteger(order.weightGrams) ||
    order.weightGrams <= 0 ||
    !order.destinationPostalCode
  ) {
    throw new Error("INVALID_ORDER_DATA");
  }
}

export class QuoteShippingInteractor
    implements QuoteShippingInputBoundary {
  constructor(
    private readonly orders: OrderReader,
    private readonly rates: ShippingRateGateway,
    private readonly output: QuoteShippingOutputBoundary
  ) {}

  async execute(input: QuoteShippingInput): Promise<void> {
    const reject = (reason: QuoteShippingRejection): void => {
      this.output.present({ kind: "REJECTED", reason });
    };

    const order = await this.orders.findById(input.orderId);
    if (!order) return reject("ORDER_NOT_FOUND");

    // Caller identity must come from a trusted authentication mechanism.
    if (order.customerId !== input.actorCustomerId) {
      return reject("FORBIDDEN");
    }
    if (order.status !== "DRAFT") {
      return reject("ORDER_NOT_EDITABLE");
    }
    requireValidOrder(order);

    let shippingFeeVnd: number;
    let feeSource: "PROMOTION" | "CARRIER";

    if (hasFreeShipping(order)) {
      shippingFeeVnd = 0;
      feeSource = "PROMOTION";
    } else {
      // OUTBOUND GATEWAY PORT USAGE.
      const result = await this.rates.quote({
        destinationPostalCode: order.destinationPostalCode,
        weightGrams: order.weightGrams
      });

      if (result.kind === "DESTINATION_UNSUPPORTED") {
        return reject("DESTINATION_UNSUPPORTED");
      }
      if (result.kind === "TEMPORARILY_UNAVAILABLE") {
        return reject("RATE_UNAVAILABLE");
      }
      if (!Number.isSafeInteger(result.feeVnd)
          || result.feeVnd < 0) {
        throw new Error("INVALID_RATE_RESULT");
      }

      shippingFeeVnd = result.feeVnd;
      feeSource = "CARRIER";
    }

    const totalVnd = order.subtotalVnd + shippingFeeVnd;
    if (!Number.isSafeInteger(totalVnd)) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    // PRESENTER OUTPUT BOUNDARY USAGE.
    this.output.present({
      kind: "QUOTED",
      orderId: order.id,
      subtotalVnd: order.subtotalVnd,
      shippingFeeVnd,
      totalVnd,
      feeSource
    });
  }
}
~~~

On the fee-bearing success path, the interactor follows **read order → check ownership/status → call gateway for rate → compute total per policy → send response model to presenter**. On the free-shipping path, the interactor **skips the gateway**, yet still uses the output boundary to publish the quote.

### Separating Error Types at the Right Boundary

`ShippingRateResult` captures **states recognized by the application as expected outcomes**: a valid rate, unsupported zone, or temporarily unavailable service. Conditions such as DNS errors, SDK signature errors, malformed response payloads, or programming bugs can be classified by the adapter and thrown as technical exceptions; never quietly return fee `0`.

In the example, `INVALID_ORDER_DATA`, `INVALID_RATE_RESULT`, and `AMOUNT_OVERFLOW` are data/integration failures that should be monitored, **not** converted into normal business rejections. If the system wants to show a generic error to clients, the outer exception handler does that without leaking details.

### One Final Outcome per Execution

For expected branches, the interactor calls `present` **once**, after determining the outcome. If the gateway call throws an unexpected exception, the interactor does not call `present` with success; the outer adapter handles system failures. This convention ensures the presenter always has one consistent model to render.

Never put "try another carrier" fallback logic inside the presenter. If quoting policy supports multi-carrier fallback, a **composite `ShippingRateGateway`** or an application service coordinating rate sources can implement fallback under agreed contracts while keeping the presenter strictly focused on presentation.

## 7. Outbound Adapter Implements the Output Gateway Port

A carrier has an SDK or HTTP client with its own data types. The adapter converts those types into `ShippingRateResult` before returning to the use case.

~~~typescript
// adapters/carrier/CarrierRateAdapter.ts
import type {
  ShippingRateGateway,
  ShippingRateResult
} from "../../application/QuoteShippingContracts";

// Simulated contract of an external client.
// In practice this client may be implemented via SDK or HTTP.
export interface CarrierClient {
  getRate(input: {
    postal_code: string;
    weight_grams: number;
  }): Promise<
    | { success: true; shipping_fee_vnd: number }
    | { success: false; error: "ZONE_BLOCKED" | "UNAVAILABLE" }
  >;
}

export class CarrierRateAdapter implements ShippingRateGateway {
  constructor(private readonly client: CarrierClient) {}

  async quote(input: {
    destinationPostalCode: string;
    weightGrams: number;
  }): Promise<ShippingRateResult> {
    const result = await this.client.getRate({
      postal_code: input.destinationPostalCode,
      weight_grams: input.weightGrams
    });

    if (!result.success) {
      if (result.error === "ZONE_BLOCKED") {
        return { kind: "DESTINATION_UNSUPPORTED" };
      }
      return { kind: "TEMPORARILY_UNAVAILABLE" };
    }

    if (
      !Number.isSafeInteger(result.shipping_fee_vnd) ||
      result.shipping_fee_vnd < 0
    ) {
      throw new Error("INVALID_CARRIER_PAYLOAD");
    }
    return { kind: "RATE", feeVnd: result.shipping_fee_vnd };
  }
}
~~~

**Benefits of the adapter mapper:**

- The carrier uses `postal_code` and `shipping_fee_vnd`, yet the application never has to know those field names.
- If the provider changes error codes or SDK types, edit the adapter, not `QuoteShippingInteractor`.
- Provider errors are translated according to agreed **semantics**; never make the application switch on vendor-specific strings.
- Networking, service auth, timeouts, circuit breakers, retries, and logging are adapter/configuration mechanisms; retry policies that affect business guarantees must be agreed upon explicitly rather than guessed.

**Example limitation:** this adapter assumes `CarrierClient` already classifies failure responses and does not drop network errors. Production code needs bounded timeouts, mapping expected failures to appropriate states, and service health monitoring. Avoid infinite retries or returning success when no valid rate was received.

### Repositories Are Also Output Gateway Ports

`OrderReader` can be implemented via JDBC, an ORM, or another microservice. It returns `OrderForQuote` **under the application contract**, never a `ResultSet`, Prisma model, or JPA entity. The persistence adapter converts technical records into trustworthy domain models, validating schemas and currency/weight units upon rehydration.

For state-mutating output ports (e.g., `PaymentGateway.charge` or `OrderRepository.save`), transactions, idempotency, and commit guarantees must be defined explicitly in the contract. A gateway is not an arbitrary wrapper around an SDK: it expresses **the capabilities and guarantees the use case requires**.

## 8. Presenter Implements the Output Boundary

The presenter uses **the response model already decided by the interactor** to build a representation for the delivery channel. It never verifies carrier rates or queries repositories itself.

~~~typescript
// adapters/http/HttpQuotePresenter.ts
import type {
  QuoteShippingOutputBoundary,
  QuoteShippingResponse,
  QuoteShippingRejection
} from "../../application/QuoteShippingContracts";

export type HttpView = Readonly<{
  status: number;
  body: unknown;
}>;

const statusByReason: Record<QuoteShippingRejection, number> = {
  ORDER_NOT_FOUND: 404,
  FORBIDDEN: 403,
  ORDER_NOT_EDITABLE: 409,
  DESTINATION_UNSUPPORTED: 422,
  RATE_UNAVAILABLE: 503
};

export class HttpQuotePresenter
    implements QuoteShippingOutputBoundary {
  private view: HttpView | null = null;

  present(model: QuoteShippingResponse): void {
    if (model.kind === "REJECTED") {
      this.view = {
        status: statusByReason[model.reason],
        body: { code: model.reason }
      };
      return;
    }

    this.view = {
      status: 200,
      body: {
        orderId: model.orderId,
        amounts: {
          subtotal: String(model.subtotalVnd),
          shipping: String(model.shippingFeeVnd),
          total: String(model.totalVnd),
          currency: "VND"
        },
        freeShipping: model.shippingFeeVnd === 0
      }
    };
  }

  response(): HttpView {
    if (!this.view) {
      throw new Error("PRESENTER_HAS_NO_RESULT");
    }
    return this.view;
  }
}
~~~

The presenter decides:

- HTTP status 200, 403, 404, 409, 422, or 503.
- JSON field names and formatting VND amounts as strings to avoid precision loss in JavaScript clients.
- Which error codes are exposed and which internal details are hidden.
- Details aligned with the current API contract.

The use case knows nothing about status 503, JSON `amounts`, or `freeShipping`. When migrating the HTTP response to a new API version, swap the adapter/presenter; shipping fee policy stays intact.

**Code sample note:** the JSON view model here is just one option; in a real API, response contracts and currency formats must be locked down, tested, and versioned. A shipping fee of 0 could come from a promotion or a carrier returning 0; if the UI needs to distinguish why it is free, the presenter should inspect `feeSource` rather than guessing from the amount.

### A CLI Presenter Can Use the Same Output Boundary

~~~typescript
// adapters/cli/CliQuotePresenter.ts
import type {
  QuoteShippingOutputBoundary,
  QuoteShippingResponse
} from "../../application/QuoteShippingContracts";

export class CliQuotePresenter
    implements QuoteShippingOutputBoundary {
  public text = "";

  present(model: QuoteShippingResponse): void {
    if (model.kind === "REJECTED") {
      this.text = "Unable to quote: " + model.reason;
    } else {
      this.text =
        "Order " + model.orderId +
        ": shipping fee " + model.shippingFeeVnd +
        " VND, total " + model.totalVnd + " VND";
    }
  }
}
~~~

The exact same `QuoteShippingInteractor` and `ShippingRateGateway` can be invoked from the CLI; only the input adapter and presenter change. This demonstrates why **a presenter output boundary is not an outbound external-service gateway**.

## 9. Composition Root and Presenter Lifecycle

The composition root wires concrete implementations to inner interfaces. Example HTTP handler:

~~~typescript
// adapters/http/quoteShippingHandler.ts
import type {
  OrderReader,
  ShippingRateGateway
} from "../../application/QuoteShippingContracts";
import { QuoteShippingInteractor }
  from "../../application/QuoteShippingInteractor";
import { HttpQuotePresenter }
  from "./HttpQuotePresenter";

export async function handleQuoteRequest(
  request: {
    orderId: string;
    authenticatedCustomerId: string;
  },
  deps: {
    orders: OrderReader;
    rates: ShippingRateGateway;
  }
) {
  const presenter = new HttpQuotePresenter();
  const useCase = new QuoteShippingInteractor(
    deps.orders, deps.rates, presenter
  );

  await useCase.execute({
    orderId: request.orderId,
    actorCustomerId: request.authenticatedCustomerId
  });
  return presenter.response();
}
~~~

A real HTTP framework authenticates the user before calling `handleQuoteRequest`, validates `orderId` format, and maps unexpected exceptions in error middleware. `authenticatedCustomerId` must come from a **trusted authentication context**, not from a client-submitted body field.

**Lifecycle matters greatly:** the example creates **a new presenter per request**. If a single presenter holding a mutable `view` field were shared as a singleton across concurrent requests, one request's response could overwrite another's. Stateful presenters need request-scoped lifetimes; pure presenters can directly produce a view model without retaining state.

In a project with a DI container, the composition root can configure `ShippingRateGateway` and `OrderReader` with longer lifetimes while keeping presenters request-scoped. Container/framework dependencies belong in bootstrap/adapters, never in application contracts.

## 10. Why Presenters Must Never Replace Gateways

Consider this flawed design:

~~~typescript
// Anti-pattern: presenter calls the rate service directly.
class ShippingPresenter {
  async present(order: OrderForQuote) {
    const rawRate = await carrierSdk.getRate(order.destinationPostalCode);
    return {
      total: order.subtotalVnd + rawRate.shipping_fee_vnd
    };
  }
}
~~~

Problems:

1. The presenter now **makes business decisions** (fetching and adding fees) instead of only formatting results.
2. Presenting the same use case via HTTP vs. CLI could call different services or calculate different totals.
3. Unit-testing the use case is no longer sufficient to verify quoting policy; integration bugs hide in the UI layer.
4. Carrier data and currency units leak into the presenter, creating unnecessary coupling.

The opposite design is also broken:

~~~typescript
// Anti-pattern: gateway port returns HTTP status or raw JSON response.
interface ShippingRateGateway {
  getRate(orderId: string): Promise<{
    httpStatus: number;
    responseBody: unknown;
  }>;
}
~~~

The use case is now forced to understand HTTP status codes or carrier response payloads. Outbound ports should return outcomes **in application semantics**, such as VND fees, unsupported zone, or temporary unavailability.

### Which Category Does "Send Email" Belong To?

An email adapter sometimes builds formatted content, blurring the line. Look at **the use case's intent**:

- Use case asks to **send a notification** via `NotificationGateway`: that is an **outbound gateway port with side effects**. The adapter may use SMTP, an email API, or a queue.
- Use case publishes an **Order Placed** result so a presenter builds JSON/HTML/view models: that is a **presenter output boundary**.

If the email itself is the presentation artifact shown to the user, the adapter may double as formatter, yet the contract must clearly distinguish **dispatching a message** from **converting a response model to a view model**. Never use "sends data outward" as the sole classification rule.

## 11. Testing: Two Interfaces Require Two Kinds of Evidence

### 11.1. Testing the Use Case with a Fake Gateway and Spy Presenter

We can verify business logic without an HTTP server or calling a real carrier:

~~~typescript
// application/QuoteShippingInteractor.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { QuoteShippingInteractor } from "./QuoteShippingInteractor";
import type {
  OrderReader,
  QuoteShippingOutputBoundary,
  QuoteShippingResponse,
  ShippingRateGateway
} from "./QuoteShippingContracts";
import type { OrderForQuote }
  from "../domain/OrderForQuote";

const order: OrderForQuote = {
  id: "O-17",
  customerId: "C-2",
  status: "DRAFT",
  subtotalVnd: 200_000,
  weightGrams: 800,
  destinationPostalCode: "700000"
};

class SpyPresenter implements QuoteShippingOutputBoundary {
  readonly responses: QuoteShippingResponse[] = [];
  present(response: QuoteShippingResponse): void {
    this.responses.push(response);
  }
}

test("below threshold: gateway is called, presenter receives quote", async () => {
  const presenter = new SpyPresenter();
  let rateCalls = 0;
  const orders: OrderReader = {
    findById: async () => order
  };
  const rates: ShippingRateGateway = {
    quote: async () => {
      rateCalls++;
      return { kind: "RATE", feeVnd: 25_000 };
    }
  };
  const useCase = new QuoteShippingInteractor(
    orders, rates, presenter
  );

  await useCase.execute({
    orderId: "O-17", actorCustomerId: "C-2"
  });

  assert.equal(rateCalls, 1);
  assert.deepEqual(presenter.responses, [{
    kind: "QUOTED",
    orderId: "O-17",
    subtotalVnd: 200_000,
    shippingFeeVnd: 25_000,
    totalVnd: 225_000,
    feeSource: "CARRIER"
  }]);
});

test("free shipping: does not call gateway", async () => {
  const presenter = new SpyPresenter();
  let rateCalls = 0;
  const orders: OrderReader = {
    findById: async () => ({ ...order, subtotalVnd: 500_000 })
  };
  const rates: ShippingRateGateway = {
    quote: async () => {
      rateCalls++;
      return { kind: "RATE", feeVnd: 25_000 };
    }
  };

  await new QuoteShippingInteractor(
    orders, rates, presenter
  ).execute({ orderId: "O-17", actorCustomerId: "C-2" });

  assert.equal(rateCalls, 0);
  assert.deepEqual(presenter.responses, [{
    kind: "QUOTED",
    orderId: "O-17",
    subtotalVnd: 500_000,
    shippingFeeVnd: 0,
    totalVnd: 500_000,
    feeSource: "PROMOTION"
  }]);
});

test("does not own order: skips gateway and only rejects", async () => {
  const presenter = new SpyPresenter();
  let rateCalls = 0;
  const orders: OrderReader = {
    findById: async () => order
  };
  const rates: ShippingRateGateway = {
    quote: async () => {
      rateCalls++;
      return { kind: "RATE", feeVnd: 25_000 };
    }
  };

  await new QuoteShippingInteractor(
    orders, rates, presenter
  ).execute({ orderId: "O-17", actorCustomerId: "OTHER" });

  assert.equal(rateCalls, 0);
  assert.deepEqual(presenter.responses, [
    { kind: "REJECTED", reason: "FORBIDDEN" }
  ]);
});
~~~

What to assert is **communication across both boundaries**:

- When a business condition rejects, the gateway is not unnecessarily invoked.
- When the gateway returns a rate, the use case computes the right result and calls the presenter exactly once.
- When the gateway reports an unsupported zone, the presenter receives `DESTINATION_UNSUPPORTED` rather than raw carrier JSON.
- When the provider errors unexpectedly or returns a negative number, `QUOTED` is never presented as if it succeeded.

### 11.2. Testing the Presenter Independently

For `HttpQuotePresenter`, pass a simulated `QuoteShippingResponse` and assert:

1. `QUOTED` produces HTTP 200 with VND amounts formatted as strings per specification.
2. `ORDER_NOT_FOUND` maps to 404 with only the published error code in the body.
3. `RATE_UNAVAILABLE` maps to 503.
4. The presenter never calls the carrier, database, clock, or re-checks free-shipping policy.
5. No internal payloads, API keys, or stack traces leak.

This test needs neither the interactor nor real HTTP requests; if using a specific framework/controller, add endpoint mapping tests in the adapter suite.

### 11.3. Integration-Testing the Gateway Adapter

For `CarrierRateAdapter`, use a mock server or provider contract sandbox to verify:

- `postal_code` and `weight_grams` map in the exact expected units.
- Success responses preserve exact VND fees without silent rounding.
- `ZONE_BLOCKED` → `DESTINATION_UNSUPPORTED`; `UNAVAILABLE` → `TEMPORARILY_UNAVAILABLE`.
- Malformed/negative payloads, timeouts, rate limits, unauthorized errors, and network failures are handled per policy; never return fake quotes.
- Changing SDK/endpoint does not alter `ShippingRateGateway`'s type contract.

**Unit-testing the interactor with a fake gateway cannot prove the real adapter interprets the external API properly.** Conversely, gateway integration tests cannot replace unit tests of the free-shipping policy.

### 11.4. Architecture Tests for Dependency Direction

In TypeScript projects, ESLint dependency rules, `dependency-cruiser`, or similar tools can prevent application/domain from importing adapters, HTTP frameworks, or vendor SDKs. Target checks:

~~~text
domain/*        MUST NOT IMPORT application/*, adapters/*, vendor-sdk/*
application/*   MAY IMPORT domain/*
application/*   MUST NOT IMPORT adapters/*, express/*, carrier-sdk/*
adapters/*      MAY IMPORT application/*, domain/*, external SDKs
composition     MAY KNOW both interfaces and implementations
~~~

Do not block an adapter from using a carrier SDK. It is placed there specifically to isolate technology from the core.

## 12. Edge Cases and Practical Trade-Offs

### 12.1. Must Every Use Case Have a Presenter Interface?

**No.** A small use case can return an **application response model** directly, and then the controller/CLI converts it into a view model. This still complies with the Dependency Rule provided the return type contains no HTTP/ORM/SDK types and application imports no adapters.

A presenter output boundary interface is useful when:

- You want strict interactor–presenter separation in classic Clean Architecture style.
- Multiple distinct presenters consume the same response model.
- You need to separate use-case control flow from view-model formatting/preparation.
- You want to test the use case via a spy presenter or enforce an explicit presenter interaction contract.

If an output boundary merely forwards identical data across layers with no clear benefit, **returning an application DTO directly** can be simpler. That is a design choice, not an automatic violation.

### 12.2. Must an Output Boundary Always Be Synchronous?

There is no absolute rule. A presenter may have an async API in a specific design, yet **waiting on a presenter to return data from an external service to finish business logic** signals inverted responsibilities. Data needed for decisions should come from gateway ports before the use case determines its response.

For standard HTTP request/response, presenters usually transform a pure response model. For streaming, WebSockets, long reports, or push updates, an event/stream-oriented output boundary may be needed; keep responsibilities clearly defined.

### 12.3. Can One Use Case Call Multiple Gateways and One Presenter?

Yes. Order placement may call `OrderRepository`, `InventoryGateway`, and `PaymentGateway`, and then publish its outcome through `PlaceOrderOutputBoundary`. **The number of gateways does not dictate the number of presenters**, and vice versa. For side effects that cannot share a single transaction, add state models, idempotency, outboxes, or business compensation—presenters do not solve distributed atomicity.

### 12.4. Sending Asynchronous Commands via a Message Broker

A `MessagePublisher` port is an outbound gateway: the use case asks to publish a message or write to an outbox under an application contract. The presenter still reports only actual outcomes such as **accepted for processing**, **pending**, or **completed**. Never report `COMPLETED` when merely enqueued if business semantics require consumer completion.

When a message consumer receives commands into a use case, that consumer is an **input adapter**. The same broker technology can play two different roles depending on **interaction direction and responsibility**.

### 12.5. Can an Output Gateway and a Presenter Be Combined into One Class?

Technically possible, yet consider **two independent reasons to change**:

- Vendor changes API or retry policy: the gateway adapter must change.
- UI changes formatting or error codes: the presenter must change.

Merging them risks creating a class coupled to both vendor SDKs and HTTP rendering, making testing and configuration harder to separate. Combine them only with clear justification, very small scope, and explicit awareness of the trade-off.

## 13. Design Review Checklist

| Question | Good sign | Warning sign |
| --- | --- | --- |
| What external data does the use case need? | Gateway ports named after business capabilities | Interactor imports SDKs or writes SQL |
| Who defines the response model? | Application defines channel-independent outcomes | Use case returns HttpResponse/ResponseEntity |
| What does the presenter decide? | Formatting, HTTP status, view models, messages | Presenter calculates fees, checks stock, or charges payments |
| What do gateways return? | Business/application types and expected results | Raw provider DTOs, raw exceptions/responses |
| Compile-time direction? | Adapters implement inner interfaces | Application imports concrete adapters |
| Are integration errors handled? | Distinguishes expected errors from technical failures | All errors return success or a misleading business code |
| Are layers tested separately? | Interactor unit tests, presenter tests, gateway integration tests | Only end-to-end tests, hard to isolate failure causes |
| Does the presenter hold state? | Request-scoped or stateless | Mutable singleton shared across requests |
| Multiple channels supported? | HTTP and CLI share the same use case/ports | Each UI reimplements business policy |
| Side effects after commit? | Explicit gateway/outbox and state policies | Presenter silently sends emails or charges cards |

### Workflow for Applying This to a New Use Case

1. Write the goal, inputs, and expected outcomes in **business language**.
2. List every external interaction: reading data, calling services, persisting state, publishing messages. For each interaction, create a gateway port where boundaries need protection.
3. List the final data the UI/API/CLI needs to display. Define an application response model; decide whether to use a presenter output boundary interface or return DTOs directly.
4. Place interfaces in application; implement adapters and presenters in outer layers. Have the composition root inject concrete implementations.
5. Verify the use case has no dependencies on HTTP, ORM, SDKs, carrier clients, or storage schemas.
6. Write unit tests with fake gateways + spy output boundaries, isolated presenter tests, real gateway integration tests, and dependency-rule checks.
7. Try swapping a vendor and swapping the UI **independently**. If changing one forces arbitrary edits to domain policy, inspect the boundaries.

## 14. Applied Exercise: Payment and Order Result Presentation

A system receives a `PlaceOrder` command. To complete it, the system must read the cart, reserve inventory, submit a payment request, and present the status to the buyer.

An initial design has an `OrderPresenter` class that both calls the payment SDK and constructs the JSON response:

~~~typescript
// Intentionally flawed design for analysis.
class OrderPresenter {
  async present(order: any) {
    const payment = await paymentSdk.charge(order.total);
    return {
      status: payment.ok ? 200 : 402,
      body: { orderId: order.id }
    };
  }
}
~~~

**Tasks:**

1. Identify at least three responsibilities mixed inside `OrderPresenter`.
2. Propose a `PaymentGateway` port for the use case to invoke payment, and a `PlaceOrderOutputBoundary` for a presenter to receive the final result.
3. Define an application response model for: order placed successfully; payment declined; payment processing; payment status uncertain due to timeout.
4. Diagram source-code dependencies when using the Stripe/PayPal SDK in the outer layer and a REST presenter adapter.
5. Explain why a payment gateway **can** cause side effects that cannot roll back together with the database, and why a presenter should never trigger charges.
6. Propose tests using a fake `PaymentGateway`, a spy presenter, and integration tests with a payment sandbox.

### Suggested Solution Hints

- `PaymentGateway` provides the **payment capability** to the use case, accepting amount/transaction ID and idempotency key under an application contract; an adapter implements it via the payment SDK.
- `PlaceOrderOutputBoundary` receives a **response model** such as `ORDER_CONFIRMED`, `PAYMENT_DECLINED`, or `PENDING_PAYMENT`; the HTTP presenter maps it to JSON/status codes, while a CLI presenter can format plain text.
- The use case coordinates order, inventory, and payment policies. When a provider times out, never declare it failed or refunded automatically; use transaction lookup, verified webhooks, idempotency, and intermediate states for reconciliation.
- The controller invokes the use case via the input boundary. The interactor depends on the `PaymentGateway` interface and `PlaceOrderOutputBoundary` interface. `PaymentSdkAdapter` and `HttpPlaceOrderPresenter` both **have source-code dependencies pointing inward** to the inner interfaces.
- Use-case unit tests verify that provider declines never emit success, the presenter receives the exact outcome, and timeouts are never misrepresented as declines. Integration tests verify SDK mapping in the adapter and protection against double charging.

## Key Takeaways

**Output ports for external services supply data or capabilities so a use case can execute business work; output boundaries for presenters publish the use case's decisions for outer layers to render.** Both interface kinds may live in application and be implemented by outer adapters, yet they **do not share the same responsibility**. Gateways hide SDKs/databases/brokers; presenters hide HTTP/CLI/view models. Properly separating data flows, errors, and side effects—while keeping source-code dependencies pointed inward per the **Dependency Rule**—lets you swap providers and UIs independently, test each piece in isolation, and shield business policy from technological change.
