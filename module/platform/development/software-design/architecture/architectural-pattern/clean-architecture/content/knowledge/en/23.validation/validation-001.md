# Classifying Syntax Checks, Application Preconditions, and Domain Invariants

An order creation API receives JSON containing a SKU, quantity, and an idempotency key. Three different questions arise:

- Does the JSON match the structure and data types accepted by the endpoint?
- Does the caller have permission to create an order in this tenant, is the product still available for sale, and does the request duplicate an already-processed operation?
- Is the order valid according to business rules: at least one line, no duplicate SKUs, positive quantity, and valid state transitions?

If everything is crammed into the controller, use case, or database, rules become duplicated, hard to test, and may be bypassed when another entry point (message consumer, CLI, batch job) invokes the business logic. **Clean Architecture classifies validation by responsibility and source of truth**: the input adapter checks the shape of external data; the application checks preconditions for executing the use case; the domain protects invariants that must always hold; and the persistence adapter/database protects integrity against contention and concurrency errors.

This lesson belongs to the **Validation** chapter of the Clean Architecture module, aiming to separate business policy from the UI, database, and framework according to the Dependency Rule. We use the **PlaceOrder** example to trace data from HTTP to the use case, domain, and database.

After this lesson, you will be able to:

- Distinguish syntax/shape validation, application preconditions, and domain invariants.
- Choose the right layer of responsibility, avoiding duplicating business rules in controllers.
- Normalize input and create meaningful data types before calling a use case.
- Represent validation errors with stable codes, field paths, and without exposing sensitive data.
- Protect invariants inside entities/value objects even without an HTTP request.
- Combine application checks with database constraints and concurrency control.
- Write unit tests for parsers, domain, and use cases, and integration tests for persistence.

## 1. Three types of validation solve three questions

| Type | Question | Example | Owner |
| --- | --- | --- | --- |
| **Syntax and structure (input validation)** | Is the input readable and conforming to the representation contract? | Valid JSON, `items` is an array, `sku` is a string, `quantity` is a safe integer, request size limit. | Input adapter / parser at the outer boundary. |
| **Application preconditions** | Can and may this use case be executed in the current context? | Actor has `orders:create` permission, product belongs to the tenant and is for sale, idempotency key does not conflict. | Application/use case, coordinated via ports. |
| **Domain invariants (business invariants)** | Does the business state always remain valid under domain rules? | An order must have at least one line, SKUs are unique after normalization, quantity is positive, a cancelled order cannot be confirmed. | Entity, value object, aggregate, or domain service. |

All three types may check the same value, but for **different reasons**. For example, `quantity`:

- The parser verifies that the JSON has a `quantity` field of type number that can be represented as a safe integer.
- The use case may limit the total number of lines or check ordering quotas according to the feature's contract.
- The `Quantity` value object enforces that the quantity lies within the domain's allowed range, regardless of whether the caller is HTTP or a worker.

Database constraints are an additional layer of protection when data is written concurrently or via another write path; they do not replace the three responsibilities above.

## 2. Identify the trust boundary before validating

Validation starts where data enters the system. HTTP bodies, query strings, message queues, file imports, and partner data are all **untrusted input** until parsed and verified.

~~~mermaid
flowchart TD
  A["HTTP / Message / CLI input"] --> B["Parse & structural validation"]
  B --> C["Authenticate caller / verify producer"]
  C --> D["Application authorization & preconditions"]
  D --> E["Load scoped resources through ports"]
  E --> F["Domain value objects & entity invariants"]
  F --> G["Persist with constraints / concurrency control"]
  G --> H["Output DTO / presenter"]
~~~

The exact ordering between authentication and shape validation may vary depending on the threat model. Usually, size limits and minimal parsing are needed before processing; however, authentication/authorization should occur before revealing resource existence or returning detailed errors that could aid enumeration. **Do not look up tenant data using a caller-supplied ID before verifying the actor.**

### 2.1. Do not trust TypeScript types from JSON

`req.body` is runtime data. Declaring:

~~~ts
const input = req.body as PlaceOrderInput;
~~~

only makes the compiler trust the assertion; it does not validate the JSON. An attacker can send `quantity: "100"`, `quantity: 1.5`, `items: null`, or an object with unexpected fields. You must parse from `unknown` at the adapter.

### 2.2. Each entry source has its own adapter, sharing one application contract

An HTTP controller can parse JSON; a message consumer parses an event schema; a CLI parses arguments. After conversion, all of them invoke the same input boundary:

~~~text
HTTP JSON ──> HTTP parser ──┐
Queue message -> message parser ─┼─> PlaceOrderInputBoundary
CLI arguments -> CLI parser ────┘
                                      |
                                      v
                               Domain model
~~~

Do not pass `Express.Request`, `KafkaMessage`, raw JSON, or framework validator objects into the domain. The adapter converts external data into types understood by the application.

## 3. Input validation: checking shape, types, and protocol limits

The parser should accept `unknown` and return either a structurally validated DTO or a list of errors with paths. It does not need to query the database or decide business rules.

### 3.1. Input contract

Example API:

~~~json
{
  "items": [
    { "sku": "sku-101", "quantity": 2 },
    { "sku": "sku-205", "quantity": 1 }
  ],
  "idempotencyKey": "checkout-2026-00017"
}
~~~

Actor/tenant **must not be in the body**. The authentication adapter constructs a verified actor and passes it separately. The client must not self-declare `tenantId`, `customerId`, or `permissions`.

### 3.2. Typed parse result

~~~ts
// adapters/http/place-order-parser.ts
import type {
  PlaceOrderCommand,
} from "../../application/place-order-contract";

export type InputIssue = Readonly<{
  path: string;
  code:
    | "REQUIRED"
    | "INVALID_TYPE"
    | "INVALID_FORMAT"
    | "TOO_LONG"
    | "TOO_MANY_ITEMS"
    | "UNKNOWN_FIELD";
}>;

export type ParseResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly InputIssue[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

export function parsePlaceOrderBody(
  raw: unknown,
): ParseResult<PlaceOrderCommand> {
  if (!isRecord(raw)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "INVALID_TYPE" }],
    };
  }

  const issues: InputIssue[] = [];
  for (const key of Object.keys(raw)) {
    if (key !== "items" && key !== "idempotencyKey") {
      issues.push({ path: key, code: "UNKNOWN_FIELD" });
    }
  }

  const rawItems = raw.items;
  const items: Array<{ skuText: string; quantityNumber: number }> = [];
  if (!Array.isArray(rawItems)) {
    issues.push({ path: "items", code: "INVALID_TYPE" });
  } else if (rawItems.length === 0) {
    issues.push({ path: "items", code: "REQUIRED" });
  } else if (rawItems.length > 50) {
    issues.push({ path: "items", code: "TOO_MANY_ITEMS" });
  } else {
    rawItems.forEach((entry, index) => {
      const path = "items[" + index + "]";
      if (!isRecord(entry)) {
        issues.push({ path, code: "INVALID_TYPE" });
        return;
      }
      for (const key of Object.keys(entry)) {
        if (key !== "sku" && key !== "quantity") {
          issues.push({
            path: path + "." + key,
            code: "UNKNOWN_FIELD",
          });
        }
      }

      if (typeof entry.sku !== "string") {
        issues.push({ path: path + ".sku", code: "INVALID_TYPE" });
      } else if (entry.sku.length > 64) {
        issues.push({ path: path + ".sku", code: "TOO_LONG" });
      } else if (!entry.sku.trim()) {
        issues.push({ path: path + ".sku", code: "REQUIRED" });
      }

      if (typeof entry.quantity !== "number" ||
          !Number.isSafeInteger(entry.quantity)) {
        issues.push({
          path: path + ".quantity",
          code: "INVALID_TYPE",
        });
      }

      if (typeof entry.sku === "string" &&
          entry.sku.trim() &&
          entry.sku.length <= 64 &&
          typeof entry.quantity === "number" &&
          Number.isSafeInteger(entry.quantity)) {
        items.push({
          skuText: entry.sku,
          quantityNumber: entry.quantity,
        });
      }
    });
  }

  const key = raw.idempotencyKey;
  if (typeof key !== "string") {
    issues.push({
      path: "idempotencyKey",
      code: "INVALID_TYPE",
    });
  } else if (key.length > 80) {
    issues.push({
      path: "idempotencyKey",
      code: "TOO_LONG",
    });
  } else if (!/^[A-Za-z0-9._:-]{8,80}$/.test(key)) {
    issues.push({
      path: "idempotencyKey",
      code: "INVALID_FORMAT",
    });
  }

  if (issues.length > 0 || !Array.isArray(rawItems) ||
      items.length !== rawItems.length || typeof key !== "string") {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: {
      items,
      idempotencyKey: key,
    },
  };
}
~~~

The parser checks:

- Object/array/string/number runtime types.
- Element count and string length to bound input.
- Quantity can be accurately represented as a JavaScript integer.
- Idempotency key matches the published protocol format.
- Out-of-contract fields are rejected so clients do not send misspelled field names or have the adapter silently drop data.

The HTTP body byte limit should be enforced at the web server/reverse proxy **before parsing JSON**; item count and field length limits in the parser are the next layer of checks. Do not wait for the parser to receive a huge payload before rejecting it.

The parser **intentionally does not reject `quantity = -1` or `quantity = 0`**. These are integer values with valid shape, but invalid under the domain's `Quantity` rule. This distinction keeps tests and ownership clear.

The `items <= 50` limit is an endpoint limit to control payload/cost. The domain aggregate can also have its own limit if it is a genuine invariant; if both limits exist, give them distinct names and error messages rather than accidentally treating an HTTP limit as a universal domain rule.

### 3.3. Do not normalize data in ways that change its meaning

The parser can trim whitespace that has no protocol meaning, but make sure to clarify:

- Is SKU case-sensitive? If not, the domain `Sku` is responsible for canonicalizing it.
- Should emails be lowercased completely? Not every local-part has the same semantics.
- Is Unicode normalization supported? Comparison and storage must be consistent.
- Are dates/times required to include a timezone/offset? Do not guess a timezone from a local string.
- Should money be parsed through floating point? No; use decimal strings/integer minor units.

Normalization is part of the contract; do not silently alter input such that two different identifiers unintentionally become the same resource.

## 4. Application validation: preconditions to execute a use case

The application/use case knows **who is requesting what, in what context, and which dependencies are required**. It should not repeat JSON checks or depend on framework validators, but it must enforce permissions and use-case preconditions.

Example application contract:

~~~ts
// application/place-order-contract.ts
import type { Order } from "../domain/order";

export type VerifiedActor = Readonly<{
  tenantId: string;
  customerId: string;
  permissions: readonly string[];
}>;

// The application owns the command DTO; the input adapter only parses into this type.
export type PlaceOrderCommand = Readonly<{
  items: readonly Readonly<{
    skuText: string;
    quantityNumber: number;
  }>[];
  idempotencyKey: string;
}>;

export function fingerprintCommand(
  command: PlaceOrderCommand,
): string {
  // Canonical JSON: object keys/field order are explicit; SKU is normalized.
  return JSON.stringify({
    items: command.items.map((item) => ({
      sku: item.skuText.trim().toUpperCase(),
      quantity: item.quantityNumber,
    })),
  });
}

export type PlaceOrderInput = Readonly<{
  actor: VerifiedActor;
  command: PlaceOrderCommand;
}>;

export type PlaceOrderResult =
  | Readonly<{ ok: true; orderId: string }>
  | Readonly<{
      ok: false;
      code:
        | "FORBIDDEN"
        | "PRODUCT_NOT_AVAILABLE"
        | "IDEMPOTENCY_CONFLICT"
        | "INVALID_ORDER"
        | "CONFLICT";
    }>;

export type CatalogProduct = Readonly<{
  sku: string;
  unitPriceMinor: bigint;
  currency: string;
}>;

export interface ProductCatalog {
  findSellableProducts(
    tenantId: string,
    skuValues: readonly string[],
  ): Promise<readonly CatalogProduct[]>;
}

export interface OrderRepository {
  save(order: Order): Promise<void>;
}

export interface OrderIdGenerator {
  next(): string;
}

export interface Clock {
  nowEpochMs(): number;
}

export class IdempotencyKeyAlreadyClaimed extends Error {}

export interface CompletedOrderLookup {
  findCompleted(
    tenantId: string,
    customerId: string,
    key: string,
  ): Promise<Readonly<{ fingerprint: string; orderId: string }> | null>;
}

export interface IdempotencyStore extends CompletedOrderLookup {
  saveCompleted(input: {
    tenantId: string;
    customerId: string;
    key: string;
    fingerprint: string;
    orderId: string;
  }): Promise<void>;
}

export interface PlaceOrderTransaction {
  readonly orders: OrderRepository;
  readonly idempotency: IdempotencyStore;
}

export interface PlaceOrderUnitOfWork {
  run<T>(
    work: (tx: PlaceOrderTransaction) => Promise<T>,
  ): Promise<T>;
}

export interface PlaceOrderInputBoundary {
  execute(input: PlaceOrderInput): Promise<PlaceOrderResult>;
}
~~~

`CatalogProduct`, `Order`, and `Money` are application/domain types defined in the inner circles. The contract does not bring ORM models or HTTP responses into the use case.

### 4.1. Checks belonging to the application

| Condition | Why is it an application precondition? |
| --- | --- |
| Actor has `orders:create`. | Permission to execute the use case depends on the invocation's identity/permissions. |
| Product exists and is sellable in the tenant. | Requires coordinating a catalog query through a port; the use case decides how to handle absence. |
| Idempotency key was used with a different payload. | It is an operation/use-case condition tracked via a repository. |
| Customer belongs to the tenant and is allowed to place orders. | Depends on actor/resource scope, not an intrinsic invariant of a new `Order`. |

A temporarily unavailable dependency is a **system fault**, not user validation/precondition failure. The adapter classifies technical errors; the application may map them to a failure result per the contract, while configuration errors or corrupted data usually go through an internal error boundary.

This does not mean every precondition must live in one large interactor class. You can extract a policy/authorization service or small application service, as long as ownership is clear and it remains in the inner circles.

### 4.2. The use case coordinates preconditions then invokes the domain

~~~ts
// application/place-order.ts
import {
  fingerprintCommand,
  IdempotencyKeyAlreadyClaimed,
  type PlaceOrderInputBoundary,
  type PlaceOrderInput,
  type PlaceOrderResult,
  type CompletedOrderLookup,
  type ProductCatalog,
  type PlaceOrderUnitOfWork,
  type OrderIdGenerator,
  type Clock,
} from "./place-order-contract";
import { Order } from "../domain/order";
import { Sku } from "../domain/sku";

export class PlaceOrder implements PlaceOrderInputBoundary {
  constructor(
    private readonly catalog: ProductCatalog,
    private readonly idempotencyLookup: CompletedOrderLookup,
    private readonly uow: PlaceOrderUnitOfWork,
    private readonly ids: OrderIdGenerator,
    private readonly clock: Clock,
  ) {}

  async execute(input: PlaceOrderInput): Promise<PlaceOrderResult> {
    const { actor, command } = input;

    if (!actor.permissions.includes("orders:create")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    // Query catalog by unique SKU; the domain still detects duplicates
    // in the command after canonicalization.
    const skuValues: string[] = [];
    for (const item of command.items) {
      const sku = Sku.create(item.skuText);
      if (!sku.ok) return { ok: false, code: "INVALID_ORDER" };
      skuValues.push(sku.value.value);
    }
    const uniqueSkuValues = [...new Set(skuValues)];
    const fingerprint = fingerprintCommand(command);
    const previous = await this.idempotencyLookup.findCompleted(
      actor.tenantId,
      actor.customerId,
      command.idempotencyKey,
    );
    if (previous) {
      return previous.fingerprint === fingerprint
        ? { ok: true, orderId: previous.orderId }
        : { ok: false, code: "IDEMPOTENCY_CONFLICT" };
    }

    const products = await this.catalog.findSellableProducts(
      actor.tenantId,
      uniqueSkuValues,
    );
    if (products.length !== uniqueSkuValues.length) {
      return { ok: false, code: "PRODUCT_NOT_AVAILABLE" };
    }

    const orderId = this.ids.next();
    const placed = Order.place({
      id: orderId,
      tenantId: actor.tenantId,
      customerId: actor.customerId,
      items: command.items,
      products,
      nowEpochMs: this.clock.nowEpochMs(),
    });
    if (!placed.ok) {
      return { ok: false, code: "INVALID_ORDER" };
    }

    try {
      return await this.uow.run(async (tx) => {
        const previous = await tx.idempotency.findCompleted(
          actor.tenantId,
          actor.customerId,
          command.idempotencyKey,
        );
        if (previous) {
          return previous.fingerprint === fingerprint
            ? { ok: true as const, orderId: previous.orderId }
            : { ok: false as const, code: "IDEMPOTENCY_CONFLICT" as const };
        }

        await tx.orders.save(placed.value);
        await tx.idempotency.saveCompleted({
          tenantId: actor.tenantId,
          customerId: actor.customerId,
          key: command.idempotencyKey,
          fingerprint,
          orderId,
        });
        return { ok: true as const, orderId };
      });
    } catch (error) {
      if (!(error instanceof IdempotencyKeyAlreadyClaimed)) throw error;
      // The previous transaction rolled back; read the winning request's outcome.
      const previous = await this.uow.run((tx) =>
        tx.idempotency.findCompleted(
          actor.tenantId,
          actor.customerId,
          command.idempotencyKey,
        ),
      );
      if (!previous) throw error;
      return previous.fingerprint === fingerprint
        ? { ok: true, orderId: previous.orderId }
        : { ok: false, code: "IDEMPOTENCY_CONFLICT" };
    }
  }
}
~~~

The snippet above illustrates **separation of responsibilities**. Reading idempotency before the catalog ensures a replay of an already-completed operation still returns the old result even if the catalog changes; re-checking inside the UoW handles races. `PlaceOrderUnitOfWork` ensures the order and idempotency record are saved in the same transaction. Check-then-insert can still race between two transactions; a unique constraint on `(tenant_id, customer_id, idempotency_key)` is the final safeguard. The adapter must translate a unique conflict into a typed signal; the application reads the winning record to compare fingerprints and returns either the prior result or `IDEMPOTENCY_CONFLICT`. `fingerprintCommand` produces a deterministic JSON representation from meaningful fields instead of hashing raw JSON with arbitrary key ordering.

The example preserves line ordering in the fingerprint. If line ordering carries no business meaning, the canonicalizer should sort by SKU before serializing; if ordering is part of the contract, keep it. This decision must be consistent between idempotency lookup and how the domain interprets the command.

The use case does not need to re-check `typeof command.items === "object"` if the boundary contract guarantees the command is already parsed; however, at another trust boundary (internal message/job), a dedicated adapter/parser is still needed. TypeScript types are not a runtime security boundary.

### 4.3. Authorization and validation are not the same thing

- **Authentication:** verifies who the caller/producer is.
- **Authorization:** is the caller allowed to perform this action on the resource in this context?
- **Input validation:** does the payload match the expected shape/format?
- **Domain invariant:** does the operation keep the business state valid?

Do not map every error to "invalid input". An invalid token, missing permission, non-existent product, and negative quantity have different meanings, affecting status codes, auditing, and error handling.

## 5. Domain invariants: always true regardless of entry point

A domain invariant is a condition the domain model must protect **before and after every valid behavior**. It does not depend on HTTP, frameworks, or database engines.

For an order, examples include:

- An order must have at least one line.
- SKUs after canonicalization must not be duplicated within the same order.
- Quantity must be a positive integer within business limits.
- An order can only transition from an allowed state to the next state.
- The total amount must be calculated from the order lines with consistent currency/precision.

If these conditions are only checked in the controller, a message consumer or internal script can construct an invalid aggregate.

### 5.1. Value objects protect individual values

~~~ts
// domain/result.ts
export type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

// domain/sku.ts
export class Sku {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static create(raw: string): Result<Sku, "INVALID_SKU"> {
    if (typeof raw !== "string") {
      return { ok: false, error: "INVALID_SKU" };
    }
    const canonical = raw.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9._-]{0,31}$/.test(canonical)) {
      return { ok: false, error: "INVALID_SKU" };
    }
    return { ok: true, value: new Sku(canonical) };
  }
}

// domain/quantity.ts
export class Quantity {
  private constructor(readonly value: number) {
    Object.freeze(this);
  }

  static create(
    raw: number,
  ): Result<Quantity, "INVALID_QUANTITY"> {
    if (typeof raw !== "number" ||
        !Number.isSafeInteger(raw) || raw < 1 || raw > 20) {
      return { ok: false, error: "INVALID_QUANTITY" };
    }
    return { ok: true, value: new Quantity(raw) };
  }
}

// domain/money.ts
export class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: string,
  ) {
    Object.freeze(this);
  }

  static create(
    minorUnits: bigint,
    currency: string,
  ): Result<Money, "INVALID_MONEY"> {
    if (typeof minorUnits !== "bigint" ||
        typeof currency !== "string" ||
        minorUnits < 0n || !/^[A-Z]{3}$/.test(currency)) {
      return { ok: false, error: "INVALID_MONEY" };
    }
    return {
      ok: true,
      value: new Money(minorUnits, currency),
    };
  }

  add(other: Money): Result<Money, "CURRENCY_MISMATCH"> {
    if (this.currency !== other.currency) {
      return { ok: false, error: "CURRENCY_MISMATCH" };
    }
    return {
      ok: true,
      value: new Money(
        this.minorUnits + other.minorUnits,
        this.currency,
      ),
    };
  }
}
~~~

Constructors are private so callers cannot instantiate objects bypassing validation. `Sku` normalizes to uppercase; `Quantity` enforces the 1–20 range; `Money` uses `bigint` minor units to avoid losing monetary precision. In a real product, currency scale and rounding rules must follow currency/domain policy; this example uses integer minor units and avoids floating point.

### 5.2. Entities protect overall invariants

~~~ts
// domain/order.ts
import { Sku } from "./sku";
import { Quantity } from "./quantity";
import { Money } from "./money";
import type { Result } from "./result";

export type OrderStatus = "PLACED" | "CANCELLED";

export type OrderLine = Readonly<{
  sku: Sku;
  quantity: Quantity;
  unitPrice: Money;
}>;

export class Order {
  private constructor(
    readonly id: string,
    readonly tenantId: string,
    readonly customerId: string,
    readonly lines: readonly OrderLine[],
    readonly total: Money,
    private currentStatus: OrderStatus,
    readonly placedAtEpochMs: number,
  ) {}

  get status(): OrderStatus {
    return this.currentStatus;
  }

  static place(input: {
    id: string;
    tenantId: string;
    customerId: string;
    items: readonly {
      skuText: string;
      quantityNumber: number;
    }[];
    products: readonly {
      sku: string;
      unitPriceMinor: bigint;
      currency: string;
    }[];
    nowEpochMs: number;
  }): Result<Order, string> {
    if (!input || typeof input !== "object" ||
        typeof input.id !== "string" || !input.id.trim() ||
        typeof input.tenantId !== "string" ||
        !input.tenantId.trim() ||
        typeof input.customerId !== "string" ||
        !input.customerId.trim() ||
        !Number.isSafeInteger(input.nowEpochMs) ||
        input.nowEpochMs < 0 ||
        !Array.isArray(input.items) ||
        input.items.length === 0 ||
        !Array.isArray(input.products)) {
      return { ok: false, error: "INVALID_ORDER" };
    }

    const productsBySku = new Map<
      string,
      (typeof input.products)[number]
    >();
    for (const product of input.products) {
      if (!product || typeof product !== "object" ||
          typeof product.sku !== "string" || !product.sku.trim()) {
        return { ok: false, error: "INVALID_PRODUCT_SNAPSHOT" };
      }
      productsBySku.set(
        product.sku.trim().toUpperCase(),
        product,
      );
    }
    const seen = new Set<string>();
    const lines: OrderLine[] = [];
    let total: Money | undefined;

    for (const item of input.items) {
      if (!item || typeof item !== "object") {
        return { ok: false, error: "INVALID_ORDER_LINE" };
      }
      const sku = Sku.create(item.skuText);
      const quantity = Quantity.create(item.quantityNumber);
      if (!sku.ok || !quantity.ok) {
        return { ok: false, error: "INVALID_ORDER_LINE" };
      }
      if (seen.has(sku.value.value)) {
        return { ok: false, error: "DUPLICATE_SKU" };
      }
      seen.add(sku.value.value);

      const product = productsBySku.get(sku.value.value);
      if (!product) {
        return { ok: false, error: "PRODUCT_MISSING" };
      }
      const unitPrice = Money.create(
        product.unitPriceMinor,
        product.currency,
      );
      if (!unitPrice.ok) {
        return { ok: false, error: "INVALID_PRICE" };
      }
      if (total && total.currency !== unitPrice.value.currency) {
        return { ok: false, error: "CURRENCY_MISMATCH" };
      }
      const lineTotal = Money.create(
        unitPrice.value.minorUnits *
          BigInt(quantity.value.value),
        unitPrice.value.currency,
      );
      if (!lineTotal.ok) {
        return { ok: false, error: "INVALID_TOTAL" };
      }
      if (!total) {
        total = lineTotal.value;
      } else {
        const added = total.add(lineTotal.value);
        if (!added.ok) {
          return { ok: false, error: added.error };
        }
        total = added.value;
      }
      lines.push(Object.freeze({
        sku: sku.value,
        quantity: quantity.value,
        unitPrice: unitPrice.value,
      }));
    }

    if (!total) return { ok: false, error: "EMPTY_ORDER" };
    return {
      ok: true,
      value: new Order(
        input.id,
        input.tenantId,
        input.customerId,
        Object.freeze(lines),
        total,
        "PLACED",
        input.nowEpochMs,
      ),
    };
  }

  cancel(): Result<void, "ORDER_NOT_CANCELLABLE"> {
    if (this.currentStatus !== "PLACED") {
      return { ok: false, error: "ORDER_NOT_CANCELLABLE" };
    }
    this.currentStatus = "CANCELLED";
    return { ok: true, value: undefined };
  }
}
~~~

This example emphasizes where invariants are protected; a production implementation also needs to validate snapshots when restoring from the database, guard against overflow per domain limits, and design an immutable aggregate or event/version model if appropriate. Do not trust `products` sent by the client; in the example, it comes from the catalog port queried by the application within the tenant scope.

The catalog adapter must validate returned data against the contract before constructing `CatalogProduct`, such as non-negative price, valid currency, and unambiguous SKU mapping. The domain still re-checks necessary invariants when placing an order; the adapter is responsible for converting external data into meaningful types, while the domain is responsible for protecting business state.

### 5.3. The domain should not know the error source

`Order.place()` does not return HTTP 422, does not instantiate a framework `ValidationError`, and does not read the database. It returns meaningful domain errors such as `DUPLICATE_SKU` or `INVALID_ORDER_LINE`. The presenter/HTTP adapter decides the protocol code; the application can map domain errors to the use case result.

## 6. Distinguishing invariants, preconditions, and context-dependent policies

Some rules are easily placed in the wrong layer. Use these questions:

1. **Must the rule always hold for every valid state of the entity/aggregate?** If yes, domain.
2. **Does the rule depend on the actor, permissions, tenant, invocation time, or specific workflow?** Usually application.
3. **Does the rule only concern whether the request/message matches the protocol structure?** Input adapter.
4. **Does the rule need protection against two concurrent write transactions or any DB writer?** Additional database constraint/atomic operation.

| Rule | Primary classification | Notes |
| --- | --- | --- |
| JSON `items` must be an array. | Input shape | HTTP/message parser. |
| Request body does not exceed byte limit. | Transport/resource protection | HTTP server/gateway before parsing. |
| SKU has valid format/canonicalization. | Value object/domain | Parser only checks string shape/length. |
| Quantity is an integer with safe representation. | Input representation | Parser. |
| Quantity is from 1 to 20. | Domain invariant | `Quantity.create`. |
| Caller has `orders:create` permission. | Application authorization | Verified actor. |
| Product is for sale in the tenant. | Application precondition + domain snapshot | Catalog query and policy. |
| An order does not contain duplicate SKUs. | Domain invariant | Checked after canonicalization. |
| A cancelled order cannot be confirmed. | Domain state transition | Entity method. |
| One idempotency key does not create two orders. | Application protocol + persistence concurrency | Unique constraint/transaction. |
| `order_lines.quantity > 0`. | DB constraint + domain invariant | Defense in depth. |
| Version does not change between read and write. | Persistence concurrency | Optimistic locking/CAS. |

### 6.1. A rule may need multiple layers of protection

For example, positive quantity:

- `Quantity.create()` protects every code path in the domain.
- The parser ensures the value is a safe integer number to avoid unrepresentable input.
- DB `CHECK(quantity > 0)` protects data if there are scripts/imports or other writers.

These are not three pointless duplicates. Each layer protects **a different boundary**. What to avoid is writing three inconsistent implementations, three different error messages, and three sources of truth for the limit.

### 6.2. Do not turn every precondition into an entity invariant

`Actor has permission to place orders` is not an intrinsic invariant of `Order`: an entity may be created by a migration, event replay, or back-office workflow with a different policy. Permission is a precondition of the **action/use case**. Conversely, an `Order` with no order lines is an invalid state regardless of whether the actor has permission; it belongs in the domain.

## 7. Validation in the database and concurrent contention

The application can read that a product is sellable and then create an order, but between reading and writing, data can change. Checks in the application do not automatically provide atomicity.

### 7.1. Constraints protect data

Simplified schema example:

~~~sql
CREATE TABLE orders (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  customer_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (
    status IN ('PLACED', 'CANCELLED')
  ),
  version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE order_lines (
  tenant_id TEXT NOT NULL,
  order_id TEXT NOT NULL,
  sku TEXT NOT NULL,
  quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 20),
  PRIMARY KEY (tenant_id, order_id, sku),
  FOREIGN KEY (tenant_id, order_id)
    REFERENCES orders(tenant_id, id)
);
~~~

The primary key `(tenant_id, order_id, sku)` prevents duplicate SKUs within an order; the check constraint protects the quantity range; the foreign key prevents orphaned lines. The domain must still enforce corresponding invariants to produce meaningful business errors before the DB raises a constraint violation.

### 7.2. Idempotency needs a unique constraint

Two concurrent requests may both check `findCompleted()`, receive `null`, and both create an order. A check-then-insert is not atomic. A unique key at persistence is required:

~~~sql
CREATE TABLE order_idempotency (
  tenant_id TEXT NOT NULL,
  customer_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  request_fingerprint TEXT NOT NULL,
  order_id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, customer_id, idempotency_key)
);
~~~

Within a single transaction, insert the idempotency record and the order; on a unique conflict, read the existing record and compare fingerprints. Same key/same payload can return the previous result; same key/different payload returns `IDEMPOTENCY_CONFLICT`. If the commit ACK is lost, a retried request also needs reconciliation by key.

### 7.3. Optimistic concurrency protects state transitions

A state-changing command can use a version:

~~~sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE tenant_id = $1
  AND id = $2
  AND status = 'PLACED'
  AND version = $3;
~~~

If the affected row count is 0, the state/version changed or the resource is no longer eligible. The adapter returns a conflict signal; the application decides the mapping. If multiple tables must change together, use a transaction/UoW on the same connection and roll back if any step fails.

**Do not catch generic constraint errors and return `INVALID_INPUT`**: a duplicate key may be an idempotency race, an FK failure may be a data integrity issue, and a serialization failure may be a transient abort. Classify by specific constraint/code and context.

## 8. Representing validation errors and mapping to protocols

Errors should have stable codes, locations, and error types. Avoid exposing raw values, SQL messages, or tokens in responses.

### 8.1. Error contract at the input boundary

Example parse error:

~~~json
{
  "code": "INVALID_INPUT",
  "issues": [
    { "path": "items[0].quantity", "code": "INVALID_TYPE" },
    { "path": "items[1].sku", "code": "REQUIRED" }
  ]
}
~~~

Domain/application errors after parsing can have a different contract:

~~~json
{
  "code": "INVALID_ORDER",
  "reason": "DUPLICATE_SKU"
}
~~~

You do not necessarily expose all internal domain codes. Choose a level of detail appropriate for security/product; however, internal logs/telemetry must retain the correlation ID and classified root cause.

### 8.2. HTTP mapping is the presenter/controller's responsibility

| Result | Typical HTTP mapping | Notes |
| --- | ---: | --- |
| Malformed JSON/shape | 400 | Some APIs use 422; keep the contract consistent. |
| Missing/invalid token | 401 | Authentication failure. |
| Authenticated actor lacking permission | 403 | Authorization failure. |
| Resource does not exist/out of scope | 404 | Can be used to prevent resource enumeration. |
| Domain state conflict | 409 or 422 | Choose per API semantics. |
| Dependency unavailable | 503 | Temporary infrastructure failure. |
| Internal error/DB corruption | 500 | Do not return raw exceptions. |

These are conventions, not a single mandatory rule. The application returns neutral results; the controller does not force the domain to know HTTP status codes.

### 8.3. Expected invalid input differs from a system fault

- Wrong `quantity` type is a predictable input error.
- Negative quantity is a predictable domain error.
- Missing permission is an authorization outcome.
- DB timeout is a dependency fault.
- Database row with invalid schema/enum is an integrity or mapping error.

You can use `Result` for expected failures and exceptions for unexpected/unrecoverable faults. If using exceptions for domain rejections, use typed exceptions and catch them at the application boundary; do not use a generic exception for all validation and swallow it into `INVALID_INPUT`.

## 9. Testing each layer

A good test suite proves proper ownership: parser tests check shape; domain tests check invariants; use case tests check preconditions/orchestration; adapter integration tests check constraints and races.

### 9.1. Parser tests: verify representation, do not decide business rules

~~~ts
import { strict as assert } from "node:assert";
import { parsePlaceOrderBody } from "./place-order-parser";

const valid = {
  items: [{ sku: "sku-101", quantity: 2 }],
  idempotencyKey: "checkout-2026-00017",
};

const parsed = parsePlaceOrderBody(valid);
assert.equal(parsed.ok, true);

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    items: [{ sku: "sku-101", quantity: "2" }],
  }).ok,
  false,
);

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    items: [{ sku: "sku-101", quantity: 1.5 }],
  }).ok,
  false,
);

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    items: [{ sku: "sku-101", quantity: -1 }],
  }).ok,
  true,
); // Valid integer representation; the domain will reject it.

assert.equal(
  parsePlaceOrderBody({
    ...valid,
    tenantId: "TENANT-FROM-CLIENT",
  }).ok,
  false,
); // Do not accept identity in the body.
~~~

The last test ensures callers cannot self-declare a tenant. The parser does not replace the authentication adapter; the request actor is still verified separately.

### 9.2. Domain tests: invariants always hold

~~~ts
import { strict as assert } from "node:assert";
import { Quantity } from "./quantity";
import { Sku } from "./sku";

assert.equal(Quantity.create(1).ok, true);
assert.equal(Quantity.create(20).ok, true);
assert.equal(Quantity.create(0).ok, false);
assert.equal(Quantity.create(-1).ok, false);
assert.equal(Quantity.create(1.5).ok, false);
assert.equal(Quantity.create(21).ok, false);

const sku = Sku.create(" sku-101 ");
assert.equal(sku.ok, true);
if (sku.ok) assert.equal(sku.value.value, "SKU-101");

assert.equal(Sku.create("bad sku").ok, false);
~~~

Testing the aggregate directly:

~~~ts
import { strict as assert } from "node:assert";
import { Order } from "./order";

const base = {
  id: "ORDER-1",
  tenantId: "TENANT-1",
  customerId: "CUSTOMER-1",
  items: [{ skuText: "sku-a", quantityNumber: 2 }],
  products: [{
    sku: "SKU-A",
    unitPriceMinor: 15000n,
    currency: "VND",
  }],
  nowEpochMs: 1_700_000_000_000,
};

const created = Order.place(base);
assert.equal(created.ok, true);
if (created.ok) {
  assert.equal(created.value.total.minorUnits, 30000n);
  assert.equal(created.value.status, "PLACED");
  assert.equal(created.value.cancel().ok, true);
  assert.equal(created.value.status, "CANCELLED");
  assert.equal(created.value.cancel().ok, false);
}

const duplicate = Order.place({
  ...base,
  items: [
    { skuText: "sku-a", quantityNumber: 1 },
    { skuText: "SKU-A", quantityNumber: 1 },
  ],
});
assert.deepEqual(duplicate, {
  ok: false,
  error: "DUPLICATE_SKU",
});
~~~

Domain tests do not need an HTTP server, DB, or framework. These cases prove duplicates are detected **after canonicalization**, money is calculated with integer minor units, and state transitions are protected by the entity.

### 9.3. Application tests: permissions and preconditions

~~~ts
import { strict as assert } from "node:assert";
import { PlaceOrder } from "./place-order";
import type {
  CompletedOrderLookup,
  PlaceOrderCommand,
  PlaceOrderTransaction,
  PlaceOrderUnitOfWork,
} from "./place-order-contract";

let catalogCalls = 0;
const catalog = {
  async findSellableProducts() {
    catalogCalls++;
    return [];
  },
};
const fakeUow: PlaceOrderUnitOfWork = {
  async run<T>(
    _work: (tx: PlaceOrderTransaction) => Promise<T>,
  ): Promise<T> {
    throw new Error("UoW must not be called when actor lacks permission");
  },
};
const fakeIdempotencyLookup: CompletedOrderLookup = {
  async findCompleted() {
    return null;
  },
};
const validCommand: PlaceOrderCommand = {
  items: [{ skuText: "SKU-101", quantityNumber: 1 }],
  idempotencyKey: "checkout-2026-00017",
};
const useCase = new PlaceOrder(
  catalog,
  fakeIdempotencyLookup,
  fakeUow,
  { next: () => "ORDER-TEST" },
  { nowEpochMs: () => 1_700_000_000_000 },
);

const denied = await useCase.execute({
  actor: {
    tenantId: "T-1",
    customerId: "C-1",
    permissions: [],
  },
  command: validCommand,
});
assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.equal(catalogCalls, 0);
~~~

Add tests for:

- Product not belonging to tenant/not sellable → `PRODUCT_NOT_AVAILABLE`.
- Idempotency key with same payload → returns old order, does not create a new one.
- Idempotency key with different payload → `IDEMPOTENCY_CONFLICT`.
- Domain rejects duplicate SKU/quantity → `INVALID_ORDER`.
- Catalog timeout → dependency error is classified, not turned into product not found.
- Two concurrent requests using the same key → persistence guarantees a single result.

### 9.4. Persistence integration tests

Run against the corresponding DB/schema to verify:

1. Inserting quantity 0 or 21 is rejected by the check constraint.
2. Two lines with the same `(tenant, order, sku)` are rejected by the unique constraint.
3. FK prevents order lines without a parent.
4. Two requests inserting the same idempotency key create only one record/order.
5. Optimistic update allows only one transaction to modify the same version.
6. A tenant ID matching an order ID in another tenant cannot read/write across scopes.
7. An error after one write rolls back the entire transaction.

Fake repositories do not prove real database constraints, isolation, or transaction behavior. Conversely, DB integration tests do not replace domain unit tests; they are not the sole place to verify business rules.

## 10. Common design mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Controller checks all business rules. | Workers/CLIs can bypass the controller; rules get duplicated. | Shape in adapter, policy in application, invariants in domain. |
| Only using TypeScript type assertions. | Compile-time types do not verify runtime JSON. | Parse `unknown` at the boundary. |
| Entity only has public setters. | Callers can create invalid state without invoking domain behavior. | Private constructor/factory and methods protecting invariants. |
| Application calculates every invariant itself. | Domain is bypassed by other call paths. | Move always-true rules into entity/value object/domain service. |
| Domain calls the database to validate. | Domain depends on infrastructure and becomes race-prone. | Application loads data via ports; domain decides on snapshots/arguments. |
| Using DB constraints instead of a domain model. | DB raises technical errors and does not express policy/behavior. | Domain validates first; DB constraints protect persistence. |
| Only `SELECT` then `INSERT` for idempotency. | Two requests can both pass the check. | Unique constraint/transaction and conflict handling. |
| Catching every exception into `INVALID_INPUT`. | Hides outages, bugs, corruption, and misconfigurations. | Separate expected rejections from system faults. |
| Returning raw SQL/validation exceptions. | Leaks internal structure or sensitive data. | Stable error codes, presenter mapping, and safe logging. |
| Re-validating the same rule across layers with different limits. | Inconsistent behavior. | Clarify which boundary each layer protects and its source of truth. |

## 11. Refactoring roadmap for validation in Clean Architecture

1. **Inventory existing rules** across controllers, DTO decorators, use cases, entities, repositories, and the database.
2. **Classify each rule**: representation/transport, actor/use-case precondition, invariant, persistence/concurrency.
3. **Write characterization tests** for important valid and invalid cases.
4. **Create a parser in the input adapter** accepting `unknown`, bounding payloads, and returning path/code issues.
5. **Create a command DTO** without HTTP requests, raw tokens, or framework types.
6. **Verify the actor at the authentication adapter**, passing `VerifiedActor` separately without reading identity from the body.
7. **Move authorization/preconditions into the application** and express them via results/typed failures.
8. **Create value objects/entity factories** to protect invariants across all call paths.
9. **Keep application orchestration through ports**, without letting the domain query the DB.
10. **Add DB constraints and atomic concurrency control** for invariants that need protection against concurrent writers/races.
11. **Design error mapping** from parser/application/domain/adapter to the protocol, without leaking raw details.
12. **Test each boundary** with appropriate unit tests and integration tests.
13. **Remove duplicated logic** after confirming all entry points invoke the same application/domain contract.

## 12. Review checklist

- [ ] All external inputs are parsed from `unknown` at the adapter.
- [ ] Request/body/array/string limits exist to prevent oversized payloads.
- [ ] Parser checks types, shape, format, and representation; contains no SQL/business workflow.
- [ ] Type assertions are not used as a substitute for runtime validation.
- [ ] Actor/tenant/permissions come from a verified source, not from caller-supplied body/query parameters.
- [ ] Application checks authorization and preconditions depending on the actor/use case.
- [ ] Resource lookups are tenant-scoped and avoid leaking resource enumeration where needed.
- [ ] Domain value objects/factories protect valid value ranges.
- [ ] Entities/aggregates protect state transitions and overall invariants.
- [ ] Domain does not import HTTP/framework/ORM or read the database directly.
- [ ] Rules are defined with a single source of truth; other layers protect appropriate boundaries/concurrency.
- [ ] Money, time, integers, and Unicode are parsed/normalized without losing meaning.
- [ ] Database has constraints for integrity rules that must hold across all writers.
- [ ] Idempotency and concurrency are protected by unique constraints/transactions or atomic mechanisms.
- [ ] Validation errors have stable codes/paths and do not contain raw secrets/PII.
- [ ] Expected business rejections are separated from infrastructure faults and programming errors.
- [ ] HTTP status mapping resides in the adapter/presenter, not in the domain.
- [ ] Parser, domain, application, and persistence have tests matching their responsibilities.
- [ ] Integration tests cover critical constraints, races, and rollbacks.
- [ ] Architecture tests enforce the Dependency Rule.

## Conclusion

Validation in Clean Architecture is not a single `validate()` function. **Input adapters** ensure data matches the contract's structure and representation; **the application** ensures the actor, permissions, resources, and preconditions for executing the use case are satisfied; **the domain** protects invariants so business states and behaviors are always valid. **The database** adds constraints and concurrency control so invariants cannot be broken by other writers or two concurrent operations.

With `PlaceOrder`, the parser validates JSON and bounds payloads; the use case checks order-creation permission, products within the tenant, and idempotency; `Sku`, `Quantity`, `Money`, and `Order` protect business rules; and the database protects unique keys, foreign keys, and versions. Layers collaborate without replacing each other's responsibilities. When errors have clear codes and are tested at the right boundaries, the system can easily swap frameworks, databases, or request ingestion mechanisms while keeping business policies intact.
