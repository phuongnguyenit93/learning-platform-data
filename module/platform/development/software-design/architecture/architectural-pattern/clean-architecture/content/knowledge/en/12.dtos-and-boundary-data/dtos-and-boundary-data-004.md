# Keeping HTTP Requests, ORM Proxies, and SDK Responses Out of the Business Core

In an e-commerce system, a shipping quote feature may receive data from three sources: a customer's **HTTP request**, an **order object returned by an ORM**, and a **response from a carrier's SDK**. All three carry information needed to make a decision, yet none of those raw objects should enter entities or use cases as-is.

The reason goes beyond making source code “look clean.” An `Express.Request` can carry framework-specific headers, cookies, and authentication state; an ORM proxy may fire hidden queries when properties are read; an SDK response may change its schema, currency units, or status codes across provider versions. If the business core depends directly on these structures, changing the UI, database, or shipping carrier forces edits to business policy and makes tests boot unrelated infrastructure.

In **Clean Architecture**, the key principle is the **Dependency Rule**: policy-bearing layers remain unaware of outer-layer details. Input adapters **translate requests into application-owned input DTOs**; persistence adapters **translate ORM models/proxies into domain data or entities**; integration adapters **translate SDK responses into output port contracts**. In the reverse direction, output adapters translate application results into JSON, logs, records, or technology-specific payloads.

This lesson belongs to the **DTOs and Boundary Data** chapter. The goal is designing **intentional data boundaries**, rather than renaming `req` to `dto` and passing the exact same technological structure into inner rings.

After this lesson, you will be able to:

- Spot dependency leaks when HTTP requests, ORM proxies, SDK responses, or foreign types appear in entities, domain services, or use cases.
- Distinguish **transport DTOs**, **application input/output DTOs**, **domain entities/value objects**, and **adapter models**.
- Identify where to **parse, validate, normalize, copy data, and reconcile semantics** before crossing a boundary.
- Design application-owned output ports so adapters convert ORM/SDK data into technology-independent types.
- Build a shipping quote flow with an HTTP adapter, ORM reader, SDK adapter, domain policy, and shared use case.
- Test each translator, handle malformed external data, curb information leakage, and prevent hidden dependencies like lazy loading.

## 1. Distinguishing business data from technological containers

Suppose a user requests a shipping fee calculation for order `ORD-42`. The system needs to know:

- Which customer is calling and whether they own the order.
- The order's current status and total weight.
- Whether standard or express delivery is requested, and which delivery zone applies.
- How much the carrier quotes in VND and until when the quote remains valid.
- Whether the fee exceeds the store's maximum acceptable threshold.

Those are **business-meaningful facts and decisions**. The system **does not need** to pass into the use case:

- `req.getHeader()` methods, cookies, `res` objects, or web framework middleware.
- `Prisma.ModelGetPayload`, `Sequelize.Model`, lazy relations, entity managers, or transaction sessions.
- `AxiosResponse`, SDK request IDs, raw vendor status codes, TLS headers, or SDK retry objects.

A sound boundary separates **meaning** from **how data is transported**.

### 1.1. Example of a technology leak

~~~ts
// Poor design: the use case depends on all three outer worlds.
class QuoteOrderShipping {
  async execute(
    request: Express.Request,
    order: OrmOrderProxy,
    vendorResponse: CarrierSdkQuoteResponse,
  ) {
    const customerId = request.user.id;
    const weight = order.items.reduce(
      (total, item) => total + item.weightGrams,
      0,
    ); // May trigger unintended lazy queries.

    const fee = Number(vendorResponse.data.price.amount);
    return { customerId, weight, fee };
  }
}
~~~

Risks:

1. Changing the HTTP framework forces a use-case signature change.
2. Unit tests must fabricate fake requests and ORM proxies just to test fee rules.
3. Reading `order.items` can silently hit the database, or even crash if the session has closed.
4. `Number(...)` can lose precision on large amounts or weirdly formatted strings.
5. The SDK might quote USD while the code assumes VND.
6. The use case knows the provider's response layout, so swapping SDKs forces core edits.

**Using a TypeScript type alias does not eliminate a leak** if an interface declared in the application layer still contains `request: Express.Request` or `response: CarrierSdkQuoteResponse`.

### 1.2. Target architecture

~~~mermaid
flowchart TB
    subgraph OUT["Outer ring: framework, ORM, and SDK"]
      HTTP["HTTP Request / Auth Middleware"]
      ORM["ORM Row / Proxy"]
      SDK["Carrier SDK Response"]
      PRES["HTTP Presenter"]
    end
    subgraph ADAPTERS["Interface Adapters"]
      INPUT["HTTP Input Mapper"]
      ORDERMAP["ORM Snapshot Mapper"]
      CARRIERMAP["Carrier Anti-Corruption Mapper"]
    end
    subgraph APP["Application"]
      IB["QuoteOrderShipping Input Boundary"]
      UC["QuoteOrderShipping Interactor"]
      OP1["OrderQuoteReader Port"]
      OP2["CarrierQuoteProvider Port"]
    end
    subgraph DOM["Domain"]
      POLICY["ShippingQuotePolicy"]
      VO["MoneyVnd / Shipping Facts"]
    end

    HTTP --> INPUT
    INPUT --> IB
    UC -. "implements" .-> IB
    UC --> OP1
    UC --> OP2
    UC --> POLICY
    POLICY --> VO
    ORDERMAP -. "implements" .-> OP1
    CARRIERMAP -. "implements" .-> OP2
    ORM --> ORDERMAP
    SDK --> CARRIERMAP
    UC -. "Use case result" .-> PRES
~~~

The diagram illustrates **interaction flow** and port implementations—do not read every arrow as an import edge. From a dependency standpoint, adapters import application types/ports; domain and application **do not import** ORM/SDK types. Actual runtime calls from the use case through output ports are fulfilled by concrete adapters.

## 2. Four data types at four distinct boundaries

| Data type | Purpose | Typical owner | Must not carry |
| --- | --- | --- | --- |
| **Transport DTO** | Expresses JSON, query params, messages, or CLI args. | HTTP/queue/CLI adapter, API schema. | Domain business decisions or blindly trusted self-declared privileges. |
| **Application input DTO** | Expresses a use-case request independent of calling channel. | Application/input boundary. | `Request`, `Response`, cookies, SDK contexts, ORM handles. |
| **Domain entity/value object** | Holds identity, invariants, and business operations/policies. | Domain. | JSON serialization concerns, SQL sessions, HTTP status codes. |
| **Application output DTO** | Expresses use-case outcomes or errors in stable language. | Application/output boundary. | ORM entities/proxies, raw SDK replies, HTTP response objects. |
| **Adapter model** | Expresses SQL rows, ORM records, vendor API models, queue payloads. | Infrastructure/integration adapter. | Never enters application/domain raw. |

**DTO (Data Transfer Object)** is not synonymous with entity or value object. A DTO primarily moves data across a boundary and typically lacks complex business behavior. Entities/value objects guard rules and may produce or be constructed from similarly shaped data, yet **you must never skip invariants just because a DTO already holds matching fields**.

### 2.1. You do not need a class for every DTO

TypeScript can represent DTOs as readonly `type` or `interface` definitions:

~~~ts
type CreateOrderInput = Readonly<{
  customerId: string;
  items: readonly { sku: string; quantity: number }[];
}>;
~~~

There is no need for `new CreateOrderInputDto(...)` if a class brings no rules or clear benefit. What matters is that **the type is owned by the inner ring**, **contains no technological types**, and **the adapter performs real translation**.

### 2.2. Identically shaped data can carry different semantics

Two objects may both have `amount: number`, yet one is VND and the other is USD. Two objects may both have `expiresAt: number`, yet one counts **seconds** and the other **milliseconds**. Two `"SUCCESS"` status codes may mean **accepted for processing** versus **completed**.

Boundaries must specify **units, states, timestamps, trust levels, and guarantees**, not just rename properties.

## 3. HTTP requests must stop at the input adapter

`Express.Request`, `FastifyRequest`, or framework request objects are built for the HTTP protocol. They commonly hold headers, IPs, cookies, middleware state, streams, and potentially sensitive data.

A use case should not accept `req` merely to read `params.id` and `body.service`. Doing so forces a CLI or background worker to fabricate a fake request or make an HTTP call just to accomplish the same goal.

### 3.1. Structure of an input boundary

~~~ts
// application/quote-shipping-contract.ts
import type {
  DeliveryService, DeliveryZone,
} from "../domain/shipping-types";

export type VerifiedCustomer = Readonly<{
  customerId: string;
}>;

export type QuoteOrderShippingInput = Readonly<{
  orderId: string;
  actor: VerifiedCustomer;
  service: DeliveryService;
  zone: DeliveryZone;
}>;

export type QuoteOrderShippingResult =
  | Readonly<{
      ok: true;
      orderId: string;
      service: DeliveryService;
      feeVnd: string;
      validUntilEpochMs: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "NOT_FOUND"
        | "NOT_QUOTABLE"
        | "OFFER_EXPIRED"
        | "FEE_TOO_HIGH"
        | "CARRIER_UNAVAILABLE";
    }>;

export interface QuoteOrderShippingInputBoundary {
  execute(input: QuoteOrderShippingInput):
    Promise<QuoteOrderShippingResult>;
}
~~~

This contract knows nothing about routes, HTTP methods, bearer tokens, or response headers. `VerifiedCustomer` signals by name that identity must come from **trusted authentication**, not a client-submitted `customerId` field.

### 3.2. Three validation layers that cannot be arbitrarily swapped

| Where checked | Examples | Responsibility |
| --- | --- | --- |
| **Transport/input adapter** | Body is a JSON object; `service` is a supported enum; payload within size limits; valid token. | Reject malformed input, authenticate source, translate protocol. |
| **Application/use case** | Caller owns the order; order exists; eligible to execute the goal. | Object-level authorization and application workflow. |
| **Domain** | Placed orders cannot be quoted under this policy; fee cannot exceed threshold; offer not expired. | Business invariants and decisions. |

Adapter checks giving early error messages **do not replace** essential checks inside application/domain. If a background job invokes the use case directly, it must still be protected against blank IDs, invalid actors, and unquotable order states.

### 3.3. Build DTOs selectively, do not dump raw requests

Wrong:

~~~ts
// Leaks excessive data and privileges.
await quoteOrderShipping.execute(req as unknown as QuoteOrderShippingInput);
~~~

Better:

~~~ts
await quoteOrderShipping.execute({
  orderId: req.params.orderId,
  actor: { customerId: req.auth.customerId },
  service: parsedBody.service,
  zone: parsedBody.zone,
});
~~~

When a request carries cookies, sessions, tokens, headers, or extra caller-injected fields, **explicit allowlist mapping** keeps them out of the core. TypeScript `Readonly` only restricts property assignment at compile time—it does not make request data trustworthy at runtime.

## 4. ORM proxies are not business entities

ORMs provide persistence utilities: change tracking, lazy loading, relations, transactions, sessions, proxies, or models with dynamic getters. An object returned by an ORM **may hold a business entity's data**, yet that does not make it a Clean Architecture entity.

Not every ORM uses proxies or lazy loading; many queries return plain objects. Even so, **ORM data types and lifecycles remain persistence details** and should stay out of use-case/domain contracts.

### 4.1. Subtle hidden dependencies often overlooked

| Leak type | Risk |
| --- | --- |
| Use case accepts `Prisma.OrderGetPayload<...>` or `Sequelize.Model`. | Changing ORMs or persistence schemas forces use-case edits. |
| Domain entity holds a reference to an ORM proxy. | Domain behavior may trigger hidden I/O; hard to unit-test cleanly. |
| Accessing `order.lines` after the session closes. | Lazy loading can fail at runtime or issue uncontrolled queries. |
| Calling `JSON.stringify(model)` or `{ ...model }`. | May expose sensitive columns, fire getters, or fail to create an independent snapshot. |
| Passing an ORM transaction through an input DTO. | Use case depends directly on database lifecycle and APIs. |
| Returning an ORM model to the controller. | API may expose internal columns whenever schemas change. |

### 4.2. Select targeted projections and map while the session is active

If the use case only needs `id`, `customerId`, `status`, and `weightGrams`, have the adapter select only those columns and construct a **fresh, plain object with no proxy behavior**.

~~~ts
// Infrastructure-only, illustrated with hypothetical ORM select syntax.
const row = await orm.order.findUnique({
  where: { id: requestedId },
  select: {
    id: true,
    customer_id: true,
    status: true,
    weight_grams: true,
  },
});

// Construct an explicit snapshot; never return the raw row.
const snapshot = {
  id: row.id,
  customerId: row.customer_id,
  status: row.status,
  weightGrams: row.weight_grams,
};
~~~

This snippet illustrates **field-selection strategy**; a complete mapper must check that `row` is non-null, validate data types, verify status semantics, and check numeric precision. If the ORM uses lazy fields, materialize all needed data before the transaction/session closes. **Do not treat `JSON.parse(JSON.stringify(proxy))` as a universal fix**: `bigint`, `Date`, circular references, and getters with side effects can all fail or alter semantics.

### 4.3. Domain can use snapshots or rehydrated entities

A **read-only quoting** use case may need only a plain snapshot. A use case that **transitions order status** typically needs a rehydrated entity/aggregate enforcing invariants.

The ORM does not dictate that choice. The output port returns precisely what the use case needs in application/domain-owned types. The persistence adapter converts stored data into those objects and catches corrupt storage records.

## 5. SDK responses must be translated through an anti-corruption layer

Third-party SDKs are free to change versions, field names, units, and status codes. If the domain reads `vendorReply.data.rate.amount` directly, the external provider effectively dictates your business core's API.

An **Anti-Corruption Layer (ACL)** translates and isolates external system terminology from our own model. In the shipping quote example, it is implemented by the `CarrierQuoteProvider` adapter.

### 5.1. Discrepancies that easily cause business bugs

| SDK data | Needs conversion to | Questions to answer |
| --- | --- | --- |
| `"EXP"` or `"STD"` | `"EXPRESS"` or `"STANDARD"` | Is the mapping exhaustive? Could unsupported codes arrive? |
| `"32000"` and `"VND"` | `32000n` VND | Is this whole VND or another minor unit? |
| `expires_at_epoch_seconds` | `validUntilEpochMs` | Must multiply by 1,000—does it stay within safe integer range? |
| `status: "quoted"` | Quoted offer | Means a temporary quote, not a purchased shipping label. |
| `status: "unavailable"` | Temporary failure or unsupported route | Should the client retry or choose another carrier? |
| Headers, request ID, debug metadata | Adapter logs/traces | What may be logged, and what counts as PII? |

Never default `currency` to VND if the vendor returned USD; never silently map unknown codes to STANDARD or turn `null` fees into 0. **Fail closed** on missing or contradictory external data when money and transaction decisions are involved.

### 5.2. SDK data is still technically untrusted input

“From an official SDK” does not guarantee a response matches the contract: you can encounter legacy API responses, misconfigurations, parse failures, stale data, or network interruptions. The adapter should:

1. Distinguish **connection/temporary unavailability** from **schema-invalid responses**.
2. Validate data types and units at runtime.
3. Map external codes to internal enums via explicit lookup tables.
4. Return a new object matching the **application-owned port**, holding no reference to the raw response.
5. Keep request IDs/tracing in infrastructure logs if needed without forcing the domain to understand vendor metadata.

## 6. End-to-end scenario: shipping quote for a draft order

The following rules are **illustrative teaching assumptions**, not universal carrier rules:

1. Only the authenticated order owner may request a shipping quote for their order.
2. Only `DRAFT` orders can be quoted in this flow; placed or cancelled orders cannot be re-quoted by this use case.
3. Orders must have a positive integer total weight in **grams**.
4. `STANDARD`/`EXPRESS` services and `URBAN`/`REMOTE` zones are supported.
5. The SDK returns fees as integer VND strings and expiration in **Unix seconds**.
6. Store policy rejects quotes whose fee **exceeds 150,000 VND**; never clamp an SDK fee down to the cap.
7. The quote must still be **valid at evaluation time**: `validUntilEpochMs > nowEpochMs`.
8. This is a **temporary quote**, not a label purchase or a locked-in fee commitment on the order.

### 6.1. Data contracts at each boundary

| Boundary | Accepts/returns only | Never accepts/returns |
| --- | --- | --- |
| HTTP → application | Order ID, authenticated actor, internal enum service and zone. | `Request`, headers, cookies, self-declared privilege fields. |
| Order reader → application | Order snapshot: ID, owner, status, weight in grams. | ORM proxies, transactions, lazy relations. |
| Carrier adapter → application | Offer: internal service code, `bigint` VND fee, expiration in epoch ms. | Raw SDK statuses, headers, price strings, vendor-versioned objects. |
| Application → domain | Normalized values/facts; current time obtained via port. | Axios responses, DB records, framework `Date`s. |
| Application → HTTP | Success/typed error and price serialized as integer string. | Domain entities, ORM proxies, raw SDK responses. |

### 6.2. Why use integer money and consistent time units?

JavaScript `number` cannot accurately represent all large integers or all decimals. Using `bigint` for VND inside the domain and **digit strings** in HTTP output avoids JSON precision loss. If a system handles fractional VND or multiple currencies, use a Money Value Object/decimal representation matching the real domain.

Unix timestamps have two common conventions: **seconds** and **milliseconds**. Mixing the two causes wildly inaccurate expiration checks. The adapter converts seconds to milliseconds once, so the domain works exclusively in a single unified unit.

## 7. Domain owns policy checks, not the SDK

A pure policy can rely on small data types and explicit contracts. The following types are owned by the **domain** with zero framework imports:

~~~ts
// domain/shipping-types.ts
export type DeliveryService = "STANDARD" | "EXPRESS";
export type DeliveryZone = "URBAN" | "REMOTE";
export type OrderStatus = "DRAFT" | "PLACED" | "CANCELLED";

export type ShippingOrderFacts = Readonly<{
  status: OrderStatus;
  weightGrams: number;
}>;

export type CarrierOffer = Readonly<{
  service: DeliveryService;
  feeVnd: bigint;
  validUntilEpochMs: number;
}>;

export class InvalidShippingData extends Error {}
export class OrderNotQuotable extends Error {}
export class OfferExpired extends Error {}
export class FeeAboveLimit extends Error {}
~~~

Money Value Object:

~~~ts
// domain/money-vnd.ts
export class MoneyVnd {
  private constructor(private readonly value: bigint) {
    Object.freeze(this);
  }

  static of(value: bigint): MoneyVnd {
    if (typeof value !== "bigint" || value < 0n) {
      throw new Error("VND amount must be a non-negative bigint");
    }
    return new MoneyVnd(value);
  }

  greaterThan(other: MoneyVnd): boolean {
    return this.value > other.value;
  }

  toVndString(): string {
    return this.value.toString();
  }
}
~~~

Domain policy:

~~~ts
// domain/shipping-quote-policy.ts
import { MoneyVnd } from "./money-vnd";
import type {
  CarrierOffer, DeliveryService, ShippingOrderFacts,
} from "./shipping-types";
import {
  InvalidShippingData, OrderNotQuotable,
  OfferExpired, FeeAboveLimit,
} from "./shipping-types";

export class ShippingQuotePolicy {
  private readonly maxFee = MoneyVnd.of(150_000n);

  evaluate(
    order: ShippingOrderFacts,
    offer: CarrierOffer,
    requestedService: DeliveryService,
    nowEpochMs: number,
  ): MoneyVnd {
    if (!Number.isSafeInteger(order.weightGrams) ||
        order.weightGrams <= 0 ||
        !Number.isSafeInteger(nowEpochMs) ||
        nowEpochMs < 0 ||
        !Number.isSafeInteger(offer.validUntilEpochMs) ||
        offer.validUntilEpochMs < 0 ||
        offer.service !== requestedService) {
      throw new InvalidShippingData("Inconsistent shipping quote data");
    }
    if (order.status !== "DRAFT") throw new OrderNotQuotable();
    if (offer.validUntilEpochMs <= nowEpochMs) throw new OfferExpired();

    const fee = MoneyVnd.of(offer.feeVnd);
    if (fee.greaterThan(this.maxFee)) throw new FeeAboveLimit();
    return fee;
  }
}
~~~

`ShippingQuotePolicy` **does not know** that the SDK uses `"EXP"`, string amounts, or timestamps in seconds. It receives an internally meaningful `CarrierOffer` and evaluates only store policy: order status, expiration, matching service, and maximum fee.

If an adapter mistakenly converts `"32.000"` into 32 VND or leaves time in seconds, the bug lives in the **boundary mapper**; the domain policy cannot guess the original raw format. Hence mappers need their own contracts and tests.

## 8. Application defines the input boundary and output ports

Application needs two external capabilities: reading order info and asking the carrier. Both are expressed as inner-layer interfaces, **leaking neither ORM nor SDK types**.

~~~ts
// application/quote-shipping-ports.ts
import type {
  CarrierOffer, DeliveryService, DeliveryZone,
  ShippingOrderFacts,
} from "../domain/shipping-types";

export type OrderQuoteSnapshot = ShippingOrderFacts & Readonly<{
  id: string;
  customerId: string;
}>;

export interface OrderQuoteReader {
  findForQuote(id: string): Promise<OrderQuoteSnapshot | null>;
}

export type CarrierQuoteRequest = Readonly<{
  weightGrams: number;
  service: DeliveryService;
  zone: DeliveryZone;
}>;

export interface CarrierQuoteProvider {
  quote(request: CarrierQuoteRequest): Promise<CarrierOffer>;
}

export interface Clock {
  nowEpochMs(): number;
}

// Contract errors translated by adapters into application-specific types.
export class CarrierUnavailable extends Error {}
export class InvalidCarrierResponse extends Error {}
export class CorruptOrderRecord extends Error {}
~~~

Ports are named after the **capabilities the use case needs**, not copies of ORM or SDK methods. For instance, `CarrierQuoteProvider.quote()` does not return `CarrierSdk.QuoteResponse`; `OrderQuoteReader.findForQuote()` does not return a model with `save()` or `reload()`.

**An intentional point:** `Clock` can be shared across use cases if all agree `nowEpochMs()` provides a trusted absolute timestamp. Each other output port can have one or more implementations: SQL, an in-memory fake, or another carrier's SDK.

### 8.1. Use case orchestrates without parsing raw responses

~~~ts
// application/quote-order-shipping.ts
import {
  InvalidShippingData, OrderNotQuotable,
  OfferExpired, FeeAboveLimit,
} from "../domain/shipping-types";
import { ShippingQuotePolicy } from "../domain/shipping-quote-policy";
import type {
  QuoteOrderShippingInput, QuoteOrderShippingResult,
  QuoteOrderShippingInputBoundary,
} from "./quote-shipping-contract";
import type {
  OrderQuoteReader, CarrierQuoteProvider, Clock,
} from "./quote-shipping-ports";
import { CarrierUnavailable } from "./quote-shipping-ports";

export class QuoteOrderShipping
  implements QuoteOrderShippingInputBoundary {

  constructor(
    private readonly orders: OrderQuoteReader,
    private readonly carriers: CarrierQuoteProvider,
    private readonly clock: Clock,
    private readonly policy: ShippingQuotePolicy,
  ) {}

  async execute(
    input: QuoteOrderShippingInput,
  ): Promise<QuoteOrderShippingResult> {
    if (!input ||
        typeof input.orderId !== "string" || !input.orderId.trim() ||
        typeof input.actor?.customerId !== "string" ||
        !input.actor.customerId.trim() ||
        (input.service !== "STANDARD" && input.service !== "EXPRESS") ||
        (input.zone !== "URBAN" && input.zone !== "REMOTE")) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const order = await this.orders.findForQuote(input.orderId);
    // Do not disclose that an order exists if it belongs to another customer.
    if (order === null || order.customerId !== input.actor.customerId) {
      return { ok: false, code: "NOT_FOUND" };
    }
    if (order.status !== "DRAFT") {
      return { ok: false, code: "NOT_QUOTABLE" };
    }

    let offer;
    try {
      offer = await this.carriers.quote({
        weightGrams: order.weightGrams,
        service: input.service,
        zone: input.zone,
      });
    } catch (error) {
      if (error instanceof CarrierUnavailable) {
        return { ok: false, code: "CARRIER_UNAVAILABLE" };
      }
      // A contract-invalid SDK response is an integration bug that must be observed.
      throw error;
    }

    const now = this.clock.nowEpochMs();
    try {
      const fee = this.policy.evaluate(order, offer, input.service, now);
      return {
        ok: true,
        orderId: order.id,
        service: offer.service,
        feeVnd: fee.toVndString(),
        validUntilEpochMs: offer.validUntilEpochMs,
      };
    } catch (error) {
      if (error instanceof OrderNotQuotable) {
        return { ok: false, code: "NOT_QUOTABLE" };
      }
      if (error instanceof OfferExpired) {
        return { ok: false, code: "OFFER_EXPIRED" };
      }
      if (error instanceof FeeAboveLimit) {
        return { ok: false, code: "FEE_TOO_HIGH" };
      }
      // InvalidShippingData => internal/adapter data bug, not user input error.
      // Propagate upward for operational handling.
      throw error;
    }
  }
}
~~~

The use case knows only **intent**: read the order, check ownership, request a quote, apply policy, and return the result. It does not care whether the ORM uses lazy loading, the SDK names a field `amount_vnd`, or what the HTTP route is called.

If the ORM yields corrupt data, the adapter should raise `CorruptOrderRecord`; if the SDK changes schema, the adapter raises `InvalidCarrierResponse`. **Never convert every infrastructure error into `INVALID_INPUT` or `NOT_FOUND`**, as that hides incidents and misleads users about the root cause.

### 8.2. Output DTOs do not expose entities

The success result contains `feeVnd: string` and `validUntilEpochMs: number`, ready for JSON serialization. Do not return `MoneyVnd` straight to the HTTP adapter via `JSON.stringify(domainObject)` when public serialization has not been explicitly defined. Do not return `CarrierOffer` if it may contain unused provider fields.

Although the output DTO looks similar to an HTTP response, it **contains no status code, headers, cookies, or framework response**. REST, GraphQL, CLI, and tests can each handle the same result in their own way.

## 9. HTTP input adapter: intentional parsing and mapping

This example uses an Express-style router. `req.auth.customerId` is assumed to be populated by authentication middleware after verifying a session/token; if unauthenticated, the route must reject before calling the use case.

~~~ts
// infrastructure/http/quote-order-shipping-route.ts (illustrative code)
import type {
  DeliveryService, DeliveryZone,
} from "../../domain/shipping-types";
import type {
  QuoteOrderShippingInputBoundary,
} from "../../application/quote-shipping-contract";

function isService(value: unknown): value is DeliveryService {
  return value === "STANDARD" || value === "EXPRESS";
}

function isZone(value: unknown): value is DeliveryZone {
  return value === "URBAN" || value === "REMOTE";
}

export function registerShippingQuoteRoute(
  router: Router,
  useCase: QuoteOrderShippingInputBoundary,
): void {
  router.post(
    "/orders/:orderId/shipping-quote",
    requireAuthenticatedCustomer,
    async (req, res, next) => {
      try {
        const rawBody: unknown = req.body;
        if (!rawBody || typeof rawBody !== "object" ||
            Array.isArray(rawBody)) {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }
        const body = rawBody as Record<string, unknown>;
        if (!isService(body.service) || !isZone(body.zone)) {
          res.status(400).json({ code: "INVALID_INPUT" });
          return;
        }

        const result = await useCase.execute({
          orderId: req.params.orderId,
          actor: { customerId: req.auth.customerId },
          service: body.service,
          zone: body.zone,
        });

        if (result.ok) {
          res.status(200).json({
            orderId: result.orderId,
            service: result.service,
            feeVnd: result.feeVnd,
            validUntilEpochMs: result.validUntilEpochMs,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          NOT_FOUND: 404,
          NOT_QUOTABLE: 409,
          OFFER_EXPIRED: 409,
          FEE_TOO_HIGH: 422,
          CARRIER_UNAVAILABLE: 503,
        } as const;
        res.status(statusByCode[result.code])
          .json({ code: result.code });
      } catch (error) {
        next(error); // Adapter/infrastructure errors go to error middleware.
      }
    },
  );
}
~~~

`Router`, `requireAuthenticatedCustomer`, and `req.auth` are illustrative HTTP adapter elements, not a universal API for every framework. Error middleware can map `InvalidCarrierResponse` to a gateway error (such as `502`) with logging/alerting, never returning stack traces or raw SDK replies to clients.

**Notice:** the controller does not know how the 150,000 VND limit is evaluated. It simply parses transport input, maps the trusted identity, calls the boundary, and converts the result into an HTTP response.

### 9.1. TypeScript is not a runtime validator

Even if a request is type-cast:

~~~ts
const input = req.body as QuoteOrderShippingInput;
~~~

a client can still send `service: "OVERNIGHT"`, `zone: null`, or an object with malicious getters. Type assertions perform zero runtime checks. Use a schema validator in the input adapter or type guards as shown above for the required shape; the use case still protects essential preconditions before touching the domain.

### 9.2. Do not forward unnecessary sensitive data

The quoting use case needs only a trusted `customerId`, not access tokens, emails, phone numbers, full addresses, or cookies. Less data curbs leaks in logs/tests and lowers coupling to the authentication system.

## 10. ORM output adapter: returning plain snapshots instead of proxies

`OrderQuoteReader` asks for only a small snapshot. A SQL/ORM adapter can implement it as follows:

~~~ts
// infrastructure/orm/orm-order-quote-reader.ts (illustrative code)
import type {
  OrderQuoteReader, OrderQuoteSnapshot,
} from "../../application/quote-shipping-ports";
import type { OrderStatus } from "../../domain/shipping-types";
import { CorruptOrderRecord } from
  "../../application/quote-shipping-ports";

type OrderRow = Readonly<{
  id: unknown;
  customer_id: unknown;
  status: unknown;
  weight_grams: unknown;
}>;

interface OrderOrmClient {
  order: {
    findUnique(args: {
      where: { id: string };
      select: {
        id: true;
        customer_id: true;
        status: true;
        weight_grams: true;
      };
    }): Promise<OrderRow | null>;
  };
}

function isOrderStatus(value: unknown): value is OrderStatus {
  return value === "DRAFT" ||
         value === "PLACED" ||
         value === "CANCELLED";
}

export class OrmOrderQuoteReader implements OrderQuoteReader {
  constructor(private readonly orm: OrderOrmClient) {}

  async findForQuote(id: string): Promise<OrderQuoteSnapshot | null> {
    const row = await this.orm.order.findUnique({
      where: { id },
      select: {
        id: true,
        customer_id: true,
        status: true,
        weight_grams: true,
      },
    });
    if (row === null) return null;

    // Read scalars while the query/session is active; never retain proxies.
    const idValue = row.id;
    const owner = row.customer_id;
    const status = row.status;
    const weight = row.weight_grams;

    if (typeof idValue !== "string" || !idValue.trim() ||
        typeof owner !== "string" || !owner.trim() ||
        !isOrderStatus(status) ||
        typeof weight !== "number" ||
        !Number.isSafeInteger(weight) || weight <= 0) {
      throw new CorruptOrderRecord("Invalid order record");
    }

    return Object.freeze({
      id: idValue,
      customerId: owner,
      status,
      weightGrams: weight,
    });
  }
}
~~~

This pattern assumes `weight_grams` is a safe integer from the ORM. If the database returns decimals or `bigint`, the adapter must convert and validate the value properly rather than blindly calling `Number(...)` if precision could be lost. The SQL query could also sum weights across order line items instead of reading a single summary column—that is an **adapter detail**, provided the returned value honors the contract.

**Never return `row`, spread `{...row}`, or pass lazy collections across a port.** Because the result contains only validated primitives, application code can safely use it after the ORM connection/session ends without triggering hidden queries.

### 10.1. Entity hydration follows different rules than read snapshots

If a use case needs to mutate order state, the mapper can build `Order.restore(snapshot)` or invoke a domain factory and enforce invariants. Not every ORM column becomes a public entity property. Fields like `created_by_admin_id`, `row_version`, or `deleted_at` may require explicit contract roles, never inclusion solely because they exist in the table.

### 10.2. Corrupt data is not the same as not found

`row === null` means the order was not found. Conversely, a row with `weight_grams = -1` or an unknown status means **corrupt data or a broken mapping**. The adapter must throw a named error with proper logging and remediation mechanisms, never return `null` so the use case silently assumes the order does not exist.

## 11. SDK output adapter: translating provider schemas and units

Suppose a shipping SDK returns a response shaped like this (a **hypothetical schema for illustration**, not any specific carrier's real API):

~~~json
{
  "status": "quoted",
  "service_code": "EXP",
  "price": {
    "amount_vnd": "32000",
    "currency": "VND"
  },
  "valid_until_epoch_seconds": 1890000000,
  "request_id": "vendor-trace-123"
}
~~~

Application does not need `request_id`; domain does not need `"EXP"` or `amount_vnd`. The adapter converts it to:

~~~ts
{
  service: "EXPRESS",
  feeVnd: 32000n,
  validUntilEpochMs: 1890000000000
}
~~~

### 11.1. Implementing the anti-corruption mapper

~~~ts
// infrastructure/carrier/carrier-quote-adapter.ts
import type {
  CarrierQuoteProvider, CarrierQuoteRequest,
} from "../../application/quote-shipping-ports";
import {
  CarrierUnavailable, InvalidCarrierResponse,
} from "../../application/quote-shipping-ports";
import type { CarrierOffer } from "../../domain/shipping-types";

interface CarrierSdk {
  requestQuote(input: {
    service_code: "STD" | "EXP";
    zone_code: "U" | "R";
    grams: number;
  }): Promise<unknown>;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new InvalidCarrierResponse("SDK response is not an object");
  }
  return value as Record<string, unknown>;
}

export class CarrierQuoteAdapter implements CarrierQuoteProvider {
  constructor(private readonly sdk: CarrierSdk) {}

  async quote(request: CarrierQuoteRequest): Promise<CarrierOffer> {
    if ((request.service !== "STANDARD" && request.service !== "EXPRESS") ||
        (request.zone !== "URBAN" && request.zone !== "REMOTE") ||
        !Number.isSafeInteger(request.weightGrams) ||
        request.weightGrams <= 0) {
      throw new TypeError("Invalid carrier port request");
    }
    const serviceCode = request.service === "EXPRESS" ? "EXP" : "STD";
    const zoneCode = request.zone === "REMOTE" ? "R" : "U";

    let raw: unknown;
    try {
      raw = await this.sdk.requestQuote({
        service_code: serviceCode,
        zone_code: zoneCode,
        grams: request.weightGrams,
      });
    } catch (error) {
      // Classify more finely if the SDK distinguishes permanent auth or config
      // errors; this simple example treats call failures as unavailable.
      throw new CarrierUnavailable("Failed to fetch shipping quote");
    }

    const response = asRecord(raw);
    if (response.status === "unavailable") {
      throw new CarrierUnavailable("Carrier service unavailable");
    }
    if (response.status !== "quoted" ||
        response.service_code !== serviceCode) {
      throw new InvalidCarrierResponse("Mismatched status or service");
    }

    const price = asRecord(response.price);
    if (price.currency !== "VND" ||
        typeof price.amount_vnd !== "string" ||
        !/^(0|[1-9][0-9]*)$/.test(price.amount_vnd)) {
      throw new InvalidCarrierResponse("Invalid currency or amount format");
    }

    const seconds = response.valid_until_epoch_seconds;
    if (typeof seconds !== "number" ||
        !Number.isSafeInteger(seconds) || seconds < 0 ||
        !Number.isSafeInteger(seconds * 1000)) {
      throw new InvalidCarrierResponse("Invalid expiration timestamp");
    }

    return Object.freeze({
      service: request.service,
      feeVnd: BigInt(price.amount_vnd),
      validUntilEpochMs: seconds * 1000,
    });
  }
}
~~~

Key points:

- `CarrierSdk` exists solely inside the adapter directory. Application ports never import SDK types.
- Mapping translates internal enums to provider codes and verifies the echoed service code.
- `price.currency` must genuinely be VND; never treat USD as VND.
- `amount_vnd` must be a non-negative integer digit string, rejecting separators or uncontracted decimals.
- `valid_until_epoch_seconds` is converted to milliseconds **once inside the adapter**.
- The adapter returns a fresh object with only the fields needed by application, holding no reference to the SDK response.
- Transient unavailability and contract-violating responses are **distinguished**, preventing integration failures from looking like user input errors.

This example uses a simple mapping table. A real SDK may involve retry policies, rate limits, auth error codes, timeouts, versioning, and richer currency representations; those belong inside the adapter with dedicated tests.

### 11.2. Do not hide provider failures behind homemade fallbacks

Wrong:

~~~ts
const fee = Number(raw?.price?.amount) || 0;
const service = raw?.service_code || "STD";
~~~

If `amount` is a malformed string or a legitimate 0, `||` destroys the distinction. If a new unrecognized service arrives, defaulting to STANDARD can quote a fee never offered by the carrier. Handle **explicitly defined cases** and reject everything else cleanly.

### 11.3. Watch timestamps and expired responses

The adapter checks types and units; the domain policy checks `validUntilEpochMs > nowEpochMs`. A schema-valid response that has already expired is **structurally valid data that fails business policy**—these are two separate levels of checks.

If a vendor returns ISO strings with timezones, the adapter must parse while validating timezone presence and precision, then convert to epoch ms. Never call `new Date(ambiguousString)` on timezone-less strings and leave interpretation up to the runtime environment.

## 12. Composition root: where concrete technologies are wired in

The use case depends only on interfaces:

- `OrderQuoteReader`;
- `CarrierQuoteProvider`;
- `Clock`;
- `ShippingQuotePolicy` (pure domain policy).

An outer-ring composition root instantiates concrete implementations:

~~~ts
// infrastructure/bootstrap.ts (illustrative code)
const orders = new OrmOrderQuoteReader(ormClient);
const carriers = new CarrierQuoteAdapter(carrierSdkClient);
const clock: Clock = { nowEpochMs: () => Date.now() };
const policy = new ShippingQuotePolicy();

const quoteOrderShipping = new QuoteOrderShipping(
  orders, carriers, clock, policy,
);

registerShippingQuoteRoute(router, quoteOrderShipping);
~~~

This snippet assumes classes are imported and the ORM/SDK are properly initialized. **The composition root is allowed to know domain, application, and infrastructure**; domain and use cases must never import bootstrap back.

### 12.1. When adding a CLI or worker

A CLI adapter can invoke the exact same input boundary:

~~~ts
await quoteOrderShipping.execute({
  orderId: parsedArgs.orderId,
  actor: { customerId: verifiedCliIdentity.customerId },
  service: parsedArgs.service,
  zone: parsedArgs.zone,
});
~~~

Yet the CLI must parse/validate arguments and verify the operator or service account identity. Never treat a user-typed `--customer-id` flag as a trusted identity. A worker may also invoke the use case when that matches its business goal and appropriate authorization context.

**Sharing a use case does not require sharing one runtime instance across processes.** Each process has its own composition root while reusing the same application/domain modules and port contracts.

## 13. A quote is not a transactional commitment

In this example, `QuoteOrderShipping` **does not save the order**, purchase a label, or charge payment. It returns a temporary fee and carrier expiration timestamp. This brings important limitations:

1. **The order may change** after the reader loads its snapshot (items, weight, status).
2. **The quote may expire** before the customer clicks pay.
3. **The carrier may change rates** or lose capacity.
4. **Customer eligibility/permissions may change** between quoting and checkout.

Therefore, an order-checkout or label-purchase use case must **re-verify** relevant data, check quote validity, validate order version/snapshot, and commit payment under its own policy. If a product promises “lock price for 10 minutes,” you must design explicit quote/reservation persistence with a real carrier guarantee; merely returning a timestamp does not lock a price.

### 13.1. ORM transactions and external quotes

Avoid holding a database transaction open across a network call to a shipping carrier by default. That causes long locks, pool exhaustion, and contention. Instead, read a snapshot, call the SDK, and **re-check version** at commit time. Choosing transaction boundaries depends on actual guarantees; there is no one-size-fits-all solution.

### 13.2. Ports must state accurately what they promise

`CarrierQuoteProvider.quote()` promises a **normalized offer**; it does not promise that payment succeeded or a label was issued. If an adapter merely submits an asynchronous request and receives `ACCEPTED`, never pretend it is `quoted` with a concrete fee. Split or adjust the contract if the nature of the result differs.

## 14. Testing boundaries layer by layer, not with a single end-to-end test

To prove that requests/ORMs/SDKs do not leak, test both **translations** and **business invariants**. A single end-to-end test can easily miss edge cases like mismatched money units or lazy loading after session closure.

### 14.1. Test matrix

| Boundary | Cases to test | How to verify |
| --- | --- | --- |
| HTTP input | Unknown `service`, null `zone`, array body, missing token. | Adapter test; use case not called on invalid payload. |
| HTTP auth | Request submits another user's `customerId`. | Middleware supplies authenticated actor; self-declared field ignored. |
| Application | Another customer requests a quote for someone else's order. | Unit test returns `NOT_FOUND`, never calls carrier port. |
| Domain policy | `PLACED` or `CANCELLED` order. | Domain/unit test throws unquotable error. |
| Domain policy | Offer expires right at `now`. | Unit test confirms `validUntil == now` is rejected. |
| Domain policy | Fees of 150,000 and 150,001 VND. | Exact cap accepted; above cap rejected. |
| ORM mapper | Null row, negative weight, unknown status. | Adapter test distinguishes null from corrupt data errors. |
| ORM mapper | Closed-session proxy or unused getters. | Integration/adapter test works independently of proxy after mapping. |
| SDK mapper | USD currency, `"32.5"` amount, mismatched service code. | Contract test throws `InvalidCarrierResponse`. |
| SDK mapper | Epoch seconds multiplied by 1,000. | Contract test confirms exact epoch ms value. |
| SDK mapper | Timeouts and `unavailable` status. | Adapter test throws `CarrierUnavailable` appropriately. |
| Output serialization | Large VND amounts or `bigint`. | JSON DTO preserves exact digits; no raw bigint serialization. |
| Architecture | Application imports ORM/SDK/HTTP types. | Static dependency/lint rules catch inverted imports. |

### 14.2. Unit testing the use case with fake ports

~~~ts
// application/quote-order-shipping.test.ts (illustrative code)
import { strict as assert } from "node:assert";
import { QuoteOrderShipping } from "./quote-order-shipping";
import { ShippingQuotePolicy } from "../domain/shipping-quote-policy";
import type {
  OrderQuoteReader, CarrierQuoteProvider, Clock,
} from "./quote-shipping-ports";

const reader: OrderQuoteReader = {
  async findForQuote() {
    return {
      id: "ORD-42",
      customerId: "customer-1",
      status: "DRAFT",
      weightGrams: 1_500,
    };
  },
};

let carrierCalls = 0;
const carrier: CarrierQuoteProvider = {
  async quote(input) {
    carrierCalls += 1;
    assert.equal(input.weightGrams, 1_500);
    return {
      service: input.service,
      feeVnd: 32_000n,
      validUntilEpochMs: 20_000,
    };
  },
};

const clock: Clock = { nowEpochMs: () => 10_000 };
const useCase = new QuoteOrderShipping(
  reader, carrier, clock, new ShippingQuotePolicy(),
);

const result = await useCase.execute({
  orderId: "ORD-42",
  actor: { customerId: "customer-1" },
  service: "EXPRESS",
  zone: "URBAN",
});

assert.deepEqual(result, {
  ok: true,
  orderId: "ORD-42",
  service: "EXPRESS",
  feeVnd: "32000",
  validUntilEpochMs: 20_000,
});
assert.equal(carrierCalls, 1);

const denied = await useCase.execute({
  orderId: "ORD-42",
  actor: { customerId: "other-customer" },
  service: "EXPRESS",
  zone: "URBAN",
});
assert.deepEqual(denied, { ok: false, code: "NOT_FOUND" });
assert.equal(carrierCalls, 1); // Do not query carrier for unauthorized users.
~~~

This test runs without spinning up an HTTP server, ORM proxy, or SDK. It proves **the use case honors port contracts and business policy** under simulated conditions, though it does not prove infrastructure mappers are right. Test adapters separately.

### 14.3. Unit testing the domain at policy thresholds

~~~ts
import { strict as assert } from "node:assert";
import {
  OfferExpired, FeeAboveLimit, OrderNotQuotable,
} from "./shipping-types";
import { ShippingQuotePolicy } from "./shipping-quote-policy";

const policy = new ShippingQuotePolicy();
const order = { status: "DRAFT", weightGrams: 1_500 } as const;
const offer = {
  service: "STANDARD", feeVnd: 150_000n, validUntilEpochMs: 20_000,
} as const;

assert.equal(
  policy.evaluate(order, offer, "STANDARD", 10_000).toVndString(),
  "150000",
);
assert.throws(
  () => policy.evaluate(order, offer, "STANDARD", 20_000),
  OfferExpired,
);
assert.throws(
  () => policy.evaluate(order, {
    ...offer, feeVnd: 150_001n,
  }, "STANDARD", 10_000),
  FeeAboveLimit,
);
assert.throws(
  () => policy.evaluate({
    ...order, status: "PLACED",
  }, offer, "STANDARD", 10_000),
  OrderNotQuotable,
);
~~~

Here `offer` is **already normalized data**, not an SDK response. Domain tests know nothing about `status: "quoted"` or `service_code: "STD"`.

### 14.4. Testing the SDK mapper with fixed raw responses

~~~ts
// infrastructure/carrier/carrier-quote-adapter.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { CarrierQuoteAdapter } from "./carrier-quote-adapter";
import { InvalidCarrierResponse } from
  "../../application/quote-shipping-ports";

const adapter = new CarrierQuoteAdapter({
  async requestQuote() {
    return {
      status: "quoted",
      service_code: "EXP",
      price: { amount_vnd: "32000", currency: "VND" },
      valid_until_epoch_seconds: 19_000,
      request_id: "trace-1",
    };
  },
});

const offer = await adapter.quote({
  weightGrams: 1_500,
  service: "EXPRESS",
  zone: "URBAN",
});
assert.equal(offer.feeVnd, 32_000n);
assert.equal(offer.validUntilEpochMs, 19_000_000);
assert.equal(
  Object.prototype.hasOwnProperty.call(offer, "request_id"),
  false,
);

const invalidCurrency = new CarrierQuoteAdapter({
  async requestQuote() {
    return {
      status: "quoted",
      service_code: "EXP",
      price: { amount_vnd: "32000", currency: "USD" },
      valid_until_epoch_seconds: 19_000,
    };
  },
});
await assert.rejects(
  () => invalidCurrency.quote({
    weightGrams: 1_500, service: "EXPRESS", zone: "URBAN",
  }),
  InvalidCarrierResponse,
);
~~~

What matters is **having adapter-level tests for schema and unit conversion**, instead of faking `CarrierOffer` and assuming SDK integration works.

### 14.5. Testing the ORM mapper and data lifetime beyond transactions

A helpful test:

1. Create a fake ORM row with getters that count property accesses.
2. Call `findForQuote`; the adapter reads the four fields while the row is valid.
3. Mark the session closed or mutate the original row.
4. Read `snapshot.weightGrams`, `snapshot.status` and assert they hold the original primitive values **without invoking any getters/ORM again**.
5. Return a row with an unknown status or negative weight; assert the adapter throws `CorruptOrderRecord` rather than returning `null`.

In a real application, integration tests should verify queries select only needed columns, avoid unexpected N+1 queries, and lose no data when the ORM driver alters representations.

## 15. Data boundaries and security controls

Data from HTTP, ORMs, and SDKs do not share the same level of trust. Even **“authenticated source”** does not guarantee data satisfies all domain rules.

### 15.1. Questions to answer at every boundary

- **Who is the source?** Arbitrary client, internally managed database, or external provider?
- **Is it authenticated?** Token/session, service principal, authenticated SDK connection?
- **How thoroughly is format validated?** JSON schema, enum, regex, numeric range, and nullability?
- **Is there sensitive data?** Tokens, cookies, personal info, customer notes, internal IDs?
- **Does it carry business meaning?** Real status, validity period, currency, operation rights?
- **What happens on unexpected values?** Named error, log/alert, never guessing a default?
- **Does data outlive its connection/session?** Proxies, streams, lazy objects, or SDK objects retaining references?

### 15.2. Authorization does not live in the ORM mapper

An ORM adapter may add query filters or row-level security as **defense in depth**, yet the use case must still express application-level access policy. In our example, the use case checks `order.customerId === actor.customerId` and returns the same `NOT_FOUND` code for both missing and unauthorized orders to avoid order enumeration.

For systems with admin roles or delegated access, authorization policies can be more complex; create dedicated policies/ports rather than deleting checks from the use case just because a controller has middleware.

### 15.3. Logs and errors must never return raw responses

Never send SDK `error.response`, SQL queries, tokens, or request objects to clients. Error handlers can log a request ID, error code, and **redacted** details while returning a neutral contract error code. If customer data appears inside an SDK response, map and retain only the fields genuinely required.

## 16. Common mistakes when building DTOs and mappers

| Sign | Why it is dangerous | Fix |
| --- | --- | --- |
| `useCase.execute(req)`. | Core depends on framework, cookies, and request lifecycle. | Build an input DTO from parsed fields and authenticated actor. |
| `useCase.execute(req.body as Input)`. | Type cast skips runtime checks; may trust forged privileges and extra fields. | Validate schema, map allowlist, re-check essential conditions. |
| Application imports ORM models. | Persistence schema/behavior invades business policy. | Output port returns plain snapshots or rehydrated entities. |
| Domain holds proxies with lazy relations. | Hidden queries, session-lifetime coupling, impure tests. | Load needed data in adapter and build fresh objects/VOs. |
| `return { ...ormModel }` thinking it is a DTO. | May copy sensitive fields or fire getters. | Map explicitly and verify each required field. |
| `JSON.stringify(sdkResponse)` straight to client. | Leaks provider API, metadata, and unverified data. | Presenter serializes only the output DTO. |
| `Number(vendor.amount)` without checking currency. | Precision loss and unit mismatch. | Parse contracted money format, check VND, use suitable integer/decimal types. |
| SDK returns seconds while domain expects milliseconds. | Corrupted expiration checks. | Normalize units in the adapter and test boundary timestamps. |
| `unknown`/`any` flows through every layer. | No validation boundary; errors surface too late. | Convert raw data into internal types right at the adapter. |
| Mapper silently sets fee to 0 on SDK error. | Hides policy and causes revenue loss. | Classify errors; let domain/application decide approved fallbacks. |
| Catching all exceptions as `NOT_FOUND`. | Masks data corruption and integration outages. | Separate missing records, corrupt data, unavailable services, and violations. |
| Sharing one DTO across HTTP, ORM, and SDK. | Couples three independently evolving models. | Separate contracts by boundary; share only genuinely stable domain types. |

### 16.1. “Not importing the SDK” is not enough by itself

Even if a developer manually re-declares `type CarrierResponse = { data: { price: ... } }` inside the application layer, if its shape and semantics mirror the SDK verbatim, the core still suffers from **semantic coupling**. A new API renaming `data.price.amount` to `quote.total_fee` will still break the use case.

A proper contract states **what the inside needs**—such as `CarrierQuoteProvider.quote()` returning a normalized `CarrierOffer`—rather than mimicking an external JSON tree.

### 16.2. Do not add DTOs on every line of code

If two pure domain functions exchange the same `MoneyVnd`, there is no need to wrap it in a `MoneyDto` between them. DTOs earn their keep at **axes of change, trust boundaries, or use-case contracts**; excessive meaningless conversions bloat code and risk losing information.

## 17. Refactoring workflow for a flow leaking HTTP/ORM/SDK

Suppose the current controller looks like:

~~~ts
// Legacy code: all details mixed inside one handler.
router.post("/quote", async (req, res) => {
  const order = await orm.order.findUnique({ where: {
    id: req.body.orderId,
  }});
  const vendor = await carrierSdk.requestQuote({
    grams: order.weight_grams,
    service_code: req.body.service,
  });
  const fee = Number(vendor.price.amount);
  res.json({ fee });
});
~~~

A controlled migration path:

1. **Document current behavior and risks:** authentication, order ownership, quotable statuses, weight units, currency units, expiration, and external failures.
2. **Design the input contract:** `QuoteOrderShippingInput` containing only needed fields; actor never read from the body.
3. **Extract domain policy:** fee ceiling, order status, and expiration expressed as pure, testable rules.
4. **Define output ports:** `OrderQuoteReader` and `CarrierQuoteProvider` returning internally meaningful types.
5. **Write the ORM mapper:** select fields, validate rows, produce snapshots; retain no proxies/lazy data.
6. **Write the SDK adapter:** normalize service codes, currency, amounts, and time; distinguish schema errors from transient outages.
7. **Write the interactor:** orchestrate via ports, map domain errors into use-case results; import zero outer technology.
8. **Slim down the controller:** parse, authenticate, map DTOs, invoke the boundary, return status/body.
9. **Wire in the composition root:** instantiate adapters and inject them into the use case.
10. **Add unit + contract + integration tests:** verify edge values and real database/SDK adapter behavior.
11. **Remove legacy paths once compatibility is verified:** never leave two fee-calculation paths or two unit-mapping rules running in parallel.
12. **Audit dependencies and operational errors:** domain/application import no HTTP/ORM/SDK; logs are redacted and error replies leak no raw metadata.

Changing fee policy, SDK, and database simultaneously makes it hard to tell refactoring bugs apart from business changes. Separate changes and lock behavior with contract-specifying tests.

## 18. Practice exercises

### Exercise A — Spotting an HTTP leak

A use case accepts `Express.Request` because it needs `params.orderId`, `body.quantity`, and `user.id`. A new background worker cannot invoke the use case without faking a request object.

**Task:** redesign the input DTO and assign responsibilities.

**Hint:** The input DTO holds `orderId`, `quantity`, and a trusted `actor`. The HTTP adapter parses and authenticates requests; the worker supplies an authorized service identity/actor. The use case owns authorization and orchestration; domain owns invariants.

### Exercise B — ORM proxy escaping a transaction

An adapter returns a raw object with a lazy relation `order.items`. The use case calls `order.items.map(...)` after the transaction has closed.

**Task:** identify two risks and propose a new contract.

**Hint:** Lazy loading may crash or issue hidden/N+1 queries; the use case depends on the ORM session. The port should return a plain snapshot or rehydrated entity with eagerly loaded, validated data captured while the adapter's connection/session is still active.

### Exercise C — SDK returns fees in USD

The carrier returns `price = { amount: "120", currency: "USD" }`, yet the use case reads `120` as VND.

**Task:** where should currency validation live and what should the system do?

**Hint:** The SDK adapter must verify currency/units before returning `CarrierOffer`. If the contract only supports VND, throw a clear integration error; if currency conversion is supported, design an explicit FX policy and port contract rather than silently treating USD as VND.

### Exercise D — Expiration boundary

The carrier returns `valid_until_epoch_seconds = 1890000000`, whereas the use case compares against `Date.now()` in milliseconds.

**Task:** compute the required unit normalization, identify who is responsible, and list test cases.

**Hint:** The SDK adapter multiplies by 1,000 with integer-safety checks; the port returns only milliseconds. Test timestamps before, equal to, and after expiration. Domain remains unaware of the SDK's seconds field name.

### Exercise E — Avoiding disclosure of other users' orders

An HTTP caller sends another customer's `orderId`, along with a self-declared `customerId` field matching the real owner.

**Task:** propose how to protect against this.

**Hint:** The HTTP adapter takes `actor.customerId` solely from authentication middleware; application compares it against the snapshot's `customerId` and returns a uniform `NOT_FOUND` to prevent enumeration. Never trust `customerId` in the body.

### Exercise F — Classifying errors

Three cases: ORM finds no row; ORM returns negative weight; SDK returns a fee string with commas. A developer wants to return `NOT_FOUND` for all three.

**Task:** identify the proper error categories and the consequences of merging them.

**Hint:** Missing row is `NOT_FOUND`; negative weight is a data/persistence-mapping error; malformed vendor price string is an integration error. Collapsing all into `NOT_FOUND` misleads users, blinds monitoring to corrupt data, and hinders debugging.

### Exercise G — Swapping SDKs without editing the use case

The old SDK uses `service_code: "EXP"` and `amount_vnd: "32000"`. The new SDK uses `delivery_mode: "fast"` and `cost: { units: 32000, currency: "VND" }`.

**Task:** describe which parts must change.

**Hint:** Write/update the carrier adapter/mapper, verify the new schema and mapping, and run contract tests against `CarrierQuoteProvider`. Provided `CarrierOffer` semantics stay intact, domain policy and use case remain untouched. If the new SDK changes semantics from “live quote” to “async request accepted,” revisit the port contract rather than faking equivalence.

### Exercise H — Quoting and placing an order are two different commitments

A customer receives a 50,000 VND shipping quote, then edits cart items, increasing weight before clicking “Place Order.”

**Task:** can the old quote be reused directly to charge the customer?

**Hint:** Not by default. A quote may only be a temporary estimate. The order-placement use case must re-verify order version/snapshot, weight, quote expiration, and any business/carrier price-lock rules. A time-bounded quote ID or fresh quote may be required.

## 19. Data boundary review checklist

- [ ] Use-case input boundary never accepts `Request`, `Response`, or framework message types.
- [ ] Application/domain never import ORM/SDK classes, types, clients, or modules.
- [ ] HTTP adapter parses and validates data at runtime, not merely via TypeScript casts.
- [ ] Actor and privileges come from an authenticated source; client-declared fields are never trusted.
- [ ] Only necessary fields cross boundaries (data minimization).
- [ ] ORM adapter selects data tailored to use-case needs and creates fresh snapshots/VOs/entities.
- [ ] No proxies, lazy relations, entity managers, or transaction handles are passed into domain.
- [ ] Timestamps, monetary amounts, measurement units, and enums are translated explicitly.
- [ ] SDK adapter applies anti-corruption mapping and handles unknown schemas/codes deliberately.
- [ ] Never default missing data to 0 fees, default currencies, or synthetic statuses.
- [ ] Output DTOs contain no raw SDK responses, ORM models, or sensitive data.
- [ ] `NOT_FOUND`, invalid input, domain violations, corrupt records, and `SDK unavailable` are distinguished.
- [ ] Output port contracts reflect true guarantees (quote vs. accepted vs. committed), not just type signatures.
- [ ] Use-case unit tests use fake ports rather than constructing HTTP requests or ORM proxies.
- [ ] Adapter contract tests cover mapping, nullability, currency, precision, time units, and unknown statuses.
- [ ] Architecture tests/lint rules enforce import directions per the Dependency Rule.
- [ ] Transaction-committing features explicitly handle re-verification of temporary quotes, concurrent updates, and quote expiry.
- [ ] Composition root owns wiring; business policies stay inside domain/application.

## Conclusion

**HTTP requests, ORM proxies, and SDK responses are outer-ring structures**, even when they carry business-critical data. Letting them penetrate into entities or use cases couples the system to frameworks, database lifecycles, provider schemas, and hidden queries or conversions.

In Clean Architecture, **adapters handle protocol translation and data validation**, **application defines DTOs/ports around use-case needs**, **domain protects policies and invariants**, and **the composition root wires concrete implementations**. A sound boundary is more than a field-by-field copy: it establishes **units, trust boundaries, semantics, errors, validity windows, and guarantees**. Consequently, swapping HTTP frameworks, ORMs, or shipping carriers does not force rewrites of core logic; domain tests run standalone, and integration bugs surface right where they originate.
