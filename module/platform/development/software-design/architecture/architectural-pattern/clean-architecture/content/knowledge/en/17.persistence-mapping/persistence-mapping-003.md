# Rehydrating Entities from Persisted Data While Protecting Domain Validity

When reading a record from a database, an application is not merely copying columns into object properties. In Clean Architecture, **entity rehydration** (or *reconstitution*) is the process of rebuilding a **domain object with valid identity, state, and invariants** from previously persisted data. The result must be an entity that a use case can trust to continue executing business logic, not an arbitrary copy of a SQL row.

For example, suppose the `orders` table has `state_code = 'S'` (shipped) but `shipped_at = NULL`. If the ORM builds an `Order` despite this contradiction, a use case might allow changing the address or miscalculate fees. Conversely, if the mapper silently changes the status to `PLACED` to make it "easy to process," the application has **fabricated business history**. The right approach is to **detect incompatible data**, clearly distinguish it from "order not found," and then repair or migrate it through a deliberate process.

This lesson belongs to the **Persistence Mapping** chapter of the Clean Architecture module. Its focus is moving from **row/document/ORM model → decoded domain snapshot → invariant-enforcing rehydration factory → entity**. This serves the goal of separating business policy from databases, frameworks, and UI according to the **Dependency Rule**; outer-ring repositories/gateways depend on domain/use cases, while entities know nothing about column names, SQL, or ORMs.

## 1. Why Can Reading Data Corrupt the Domain?

An entity is not just a set of stored fields. It can contain:

- **Stable identity:** `orderId` distinguishes this order from others.
- **Value objects:** delivery address, currency, product SKU, timestamps.
- **Intrinsic invariants:** positive line item quantities, total amount equal to the sum of lines, shipping status consistent with shipment timestamp.
- **Behavioral rules:** transition to packing only from permitted statuses, disallow address edits after shipping.
- **Coordination metadata:** `version` to control concurrent updates.
- **Newly raised domain events:** emitted only when a business action **actually occurs**, not merely because a record was read.

Persisted data can become invalid due to legacy schemas, incomplete migrations, operational scripts, previous version bugs, out-of-band updates, missing related records, or incorrect type conversions. Simply "already being in the database" **does not guarantee** it satisfies current policy.

### A Concrete Example

```text
orders:
  order_id = "O-17"
  customer_id = "C-9"
  state_code = "S"             # SHIPPED
  shipped_at_epoch_ms = NULL   # business contradiction
  total_minor_units = 325000

order_lines:
  (O-17, position=1, sku="BOOK-A", quantity=2, unit_price_minor=150000)
  (O-17, position=2, sku="BOOK-B", quantity=1, unit_price_minor=25000)
```

The total of 325,000 minor units may be arithmetically correct, yet the **SHIPPED status missing a shipment timestamp** violates the example domain's rules. The mapper must detect this contradiction rather than producing a half-valid entity.

### Three Completely Different Read Outcomes

| Situation | Meaning | Correct Handling |
| --- | --- | --- |
| No order ID within search scope | Resource not found | Repository returns `null` / `NOT_FOUND` outcome per contract |
| Order exists and snapshot is valid | Entity reconstituted successfully | Return complete domain `Order` |
| Order exists but snapshot cannot form a valid entity | Anomalous persisted data incompatible with domain contract | Report integration/data integrity error; do not disguise as `NOT_FOUND` |

A money parsing failure, unrecognized status code, or missing line items **must not be masked as the business outcome "order does not exist."** Doing so hides corrupt data and can mislead users.

## 2. Separating Create, Rehydrate, Mapper, and Repository

| Component | Input | Responsibility | Must Not Do |
| --- | --- | --- | --- |
| **Creation factory** `Order.place(...)` | Command/values for a new order | Validate data, establish initial state and creation-behavior events | Arbitrarily restore historical states |
| **Rehydration factory** `Order.rehydrate(snapshot)` | Decoded domain state | Check **all invariants** and build an entity with historical identity/version | Emit `OrderPlaced` just for being read; skip validation |
| **Persistence mapper** | SQL row, document, ORM DTO | Convert enums, types, units, nulls, relations, line ordering, and data errors into a **domain snapshot** | Decide business rules itself or silently "fix" bad data |
| **Repository output port** | Query from use case, e.g., `getById(orderId)` | Guarantee returning a valid entity or documented outcome/error | Expose `OrderRow`/`PrismaModel`/`SQLException` |
| **Persistence adapter** | Port and database/driver | Read data consistently, invoke mapper, classify errors, return entity through port | Require domain to import drivers or ORMs |
| **Use case** | Goal and actor identity | Coordinate behavior on an already-valid entity | Fill default values into corrupt data itself |

**Key distinction:** `place` and `rehydrate` may share an invariant validation suite, yet **do not share the same side effects**. `place` expresses a new action and can emit domain events. `rehydrate` reconstructs *already-persisted truth* without replaying a creation action.

### Why Not Call a Public Constructor for Every Case?

If you use `new Order(id, status, total, ...)` without validation, any caller can construct an invalid state. If every field has defaults, an incomplete snapshot can turn into a "falsely valid" order. A cleaner, more controllable pattern is a **private/protected constructor**, a dedicated creation factory, and an explicitly validating rehydration factory.

Still, there is no rigid naming requirement among `rehydrate`, `restore`, `fromSnapshot`, or `reconstitute`. What is architecturally mandatory is that **the reconstructed object satisfies all required invariants and does not emit unintended events**.

## 3. Flow Model and Dependency Direction in Clean Architecture

```mermaid
flowchart LR
    UI["HTTP controller"] --> UC["GetOrderDetails use case"]
    UC --> PORT["OrderRepository (output port)"]
    UC --> DOMAIN["Order / DeliveryAddress / OrderLine"]
    SQL["SqlOrderRepository (adapter)"] --> PORT
    SQL --> MAPPER["OrderSnapshotMapper"]
    MAPPER --> DOMAIN
    SQL --> GW["OrderRowsGateway / transaction"]
    GW --> DB[("SQL DB / ORM")]
    ROOT["Composition root"] --> UC
    ROOT --> SQL
    ROOT --> GW
```

In **source code dependencies**, `application` references only `OrderRepository` and `domain`; `SqlOrderRepository` and the mapper sit in the outer ring and are allowed to import domain and ports. Domain does **not** import `OrderSnapshotMapper`, `DbOrderRow`, frameworks, or `EntityManager`. The composition root injects the concrete adapter into the use case.

At **runtime**, the call `useCase → repository instance → database` is normal. It does not violate the Dependency Rule because the use case does not import outer implementations.

### One Aggregate May Require Multiple Data Rows

```mermaid
flowchart TD
    Head["orders row: O-17"] --> Snapshot["OrderSnapshot (domain-shaped data)"]
    Lines["order_lines rows: O-17"] --> Snapshot
    Snapshot --> Validate{"Validate types and invariants"}
    Validate -->|"Valid"| Entity["Order entity"]
    Validate -->|"Invalid"| Failure["DataIntegrityFailure"]
    Missing["No orders row"] --> NotFound["null / NOT_FOUND"]
```

The **not found** and **invalid data** branches must be separated right inside the adapter. For an aggregate, the mapper also needs to check **completeness of child relationships** before concluding reconstitution succeeded.

## 4. Defining Domain Invariants Before Writing the Mapper

The example uses `Order` and **illustrative** rules (not representative of every e-commerce platform):

**R1.** `id` and `customerId` are non-empty strings; `version` is a non-negative safe integer.

**R2.** Status is one of `PLACED`, `PACKING`, `SHIPPED`, `CANCELLED`. Do not default unknown codes automatically.

**R3.** An order has at least one line item. Each `sku` is non-empty and unique within the order; `quantity` is a positive integer; `unitPriceMinor` is a non-negative integer in **minor units**. Do not use floating-point arithmetic for unguarded money addition.

**R4.** `currencyCode` is a three-letter uppercase string per the lesson's convention, and all line items use the order's currency.

**R5.** `totalMinorUnits` equals the sum of `quantity × unitPriceMinor` across all lines; multiplication and addition must stay within JavaScript's safe integer range. The total stored in the DB is a value to **verify**, not an infallible source of truth.

**R6.** `createdAtEpochMs` is a valid UTC instant represented as a non-negative integer. If status is `SHIPPED`, `shippedAtEpochMs` must be present and not earlier than `createdAtEpochMs`; other statuses must have `shippedAtEpochMs = null`. This is a simplified rule for the example: a system allowing cancellation after delivery or returns needs a different model.

**R7.** `DeliveryAddress` has `line1`, `city`, and a two-letter country code; `postalCode` may be empty. This is a **structural** check, not verifying whether the street address exists in the real world.

**R8.** When **placing a new order**, the domain may record `ORDER_PLACED`. When **rehydrating** an existing order, the unraised domain events list must be **empty**.

**R9.** Both header and line items must be read from a consistent snapshot per contract; never mix a version `N` header with version `N+1` lines due to reading across two concurrent writes.

A mapper that "reads any kind of data" while ignoring R1–R9 is **not** a suitable mapper for the active domain.

### Invariant Matrix and Enforcement Locations

| Invariant | Mapper / decoder | Domain factory | Database |
| --- | --- | --- | --- |
| SQL status codes `P/K/S/X` | Convert to domain names, reject unknown codes | Accept only valid statuses | May have `CHECK` |
| Non-empty ID | Do not coerce null to string | Validate ID | `PK`/`NOT NULL` where appropriate |
| Order ≥ 1 line | Verify complete load | Reject empty array | FK alone does not ensure lines always exist |
| Quantity and unit price | Parse safe integers | Validate positive/non-negative and overflow | `CHECK`/`DECIMAL`/`BIGINT` |
| Total matches line details | Put total and lines into snapshot | Recalculate and compare | Trigger/constraint if needed |
| `SHIPPED` has timestamp | Convert null/epoch transparently | Check status–timestamp relation | Additional `CHECK` if sensible |
| Domain events on read | Do not synthesize new events | `rehydrate` adds no events | Not DB's responsibility |
| Consistent snapshot | Read within appropriate transaction/snapshot | Validates received values only | Isolation/transaction |

**Repeating an invariant across multiple layers can be intentional.** The domain is where model truth is expressed; the database controls concurrency and guards against out-of-band writes; the mapper is the boundary converting untrusted data into an understandable form.

## 5. Domain: Value Objects and Validating Rehydration Factory

TypeScript is used to illustrate the boundaries. Each code block below is **a separate file**, and the code intentionally contains no Express, Prisma, or ORM decorators in the domain.

### 5.1. Address Is a Value Object, Not a Table DTO

```typescript
// domain/orders/DeliveryAddress.ts
export type AddressState = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

export class InvalidDomainState extends Error {
  constructor(public readonly reason: string) {
    super(reason);
    this.name = "InvalidDomainState";
  }
}

export class DeliveryAddress {
  private constructor(
    public readonly line1: string,
    public readonly city: string,
    public readonly postalCode: string,
    public readonly countryCode: string
  ) {}

  static fromState(state: AddressState): DeliveryAddress {
    if (!state ||
        typeof state.line1 !== "string" ||
        typeof state.city !== "string" ||
        typeof state.postalCode !== "string" ||
        typeof state.countryCode !== "string") {
      throw new InvalidDomainState("ADDRESS_FIELDS_INVALID");
    }

    const line1 = state.line1.trim();
    const city = state.city.trim();
    const postalCode = state.postalCode.trim();
    const countryCode = state.countryCode.trim().toUpperCase();

    if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
      throw new InvalidDomainState("ADDRESS_INVALID");
    }
    return new DeliveryAddress(
      line1, city, postalCode, countryCode
    );
  }

  toState(): AddressState {
    return {
      line1: this.line1,
      city: this.city,
      postalCode: this.postalCode,
      countryCode: this.countryCode
    };
  }

  equals(other: DeliveryAddress): boolean {
    return this.line1 === other.line1 &&
      this.city === other.city &&
      this.postalCode === other.postalCode &&
      this.countryCode === other.countryCode;
  }
}
```

`fromState` enforces invariants whether called during creation or DB reads. The adapter can map columns `ship_address_line1`, `ship_city` into `AddressState`, while the domain **knows no column names**.

Note: uppercasing the country code is merely a confirmed rule in this example domain. Do not arbitrarily trim, round money, or mutate historical addresses on a whim. **Business-meaningful normalization must be defined**, not invented merely because the mapper happens to be touching the fields.

### 5.2. `OrderLine` and Domain Snapshot

```typescript
// domain/orders/Order.ts
import {
  DeliveryAddress,
  InvalidDomainState,
  type AddressState
} from "./DeliveryAddress";

export type OrderStatus =
  | "PLACED"
  | "PACKING"
  | "SHIPPED"
  | "CANCELLED";

export type OrderLineState = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

export type OrderState = Readonly<{
  id: string;
  customerId: string;
  version: number;
  status: OrderStatus;
  currencyCode: string;
  createdAtEpochMs: number;
  shippedAtEpochMs: number | null;
  address: AddressState;
  lines: readonly OrderLineState[];
  totalMinorUnits: number;
}>;

export type OrderDomainEvent =
  Readonly<{ kind: "ORDER_PLACED"; orderId: string }>;

function isNonEmpty(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function totalOf(
  lines: readonly OrderLineState[]
): {
  safeLines: ReadonlyArray<OrderLineState>;
  total: number;
} {
  if (!Array.isArray(lines) || lines.length === 0) {
    throw new InvalidDomainState("ORDER_REQUIRES_LINES");
  }

  const seen = new Set<string>();
  const normalized: OrderLineState[] = [];
  let total = 0;

  for (const line of lines) {
    if (!line || !isNonEmpty(line.sku) ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0) {
      throw new InvalidDomainState("ORDER_LINE_INVALID");
    }

    const sku = line.sku.trim();
    if (seen.has(sku)) {
      throw new InvalidDomainState("DUPLICATE_ORDER_SKU");
    }
    seen.add(sku);

    const lineTotal = line.quantity * line.unitPriceMinor;
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(total + lineTotal)) {
      throw new InvalidDomainState("ORDER_AMOUNT_OVERFLOW");
    }
    total += lineTotal;

    normalized.push(Object.freeze({
      sku,
      quantity: line.quantity,
      unitPriceMinor: line.unitPriceMinor
    }));
  }

  return {
    safeLines: Object.freeze(normalized),
    total
  };
}
```

Here `OrderLineState` is a **domain data shape**, not an `order_lines` row. Even when using plain objects rather than an `OrderLine` class, line items are validated, copied, and frozen before being stored inside the entity. Systems needing richer behavior can model `OrderLine` as its own entity or value object.

### 5.3. `rehydrate` Checks Full State Before Creating the Object

```typescript
// domain/orders/Order.ts (continued)

export class Order {
  private readonly pendingEvents: OrderDomainEvent[] = [];

  private constructor(
    public readonly id: string,
    public readonly customerId: string,
    public readonly version: number,
    public readonly status: OrderStatus,
    public readonly currencyCode: string,
    public readonly createdAtEpochMs: number,
    public readonly shippedAtEpochMs: number | null,
    private readonly addressValue: DeliveryAddress,
    private readonly lineValues: ReadonlyArray<OrderLineState>,
    public readonly totalMinorUnits: number
  ) {}

  static rehydrate(state: OrderState): Order {
    if (!state ||
        !isNonEmpty(state.id) ||
        !isNonEmpty(state.customerId) ||
        !Number.isSafeInteger(state.version) ||
        state.version < 0) {
      throw new InvalidDomainState("ORDER_ID_OR_VERSION_INVALID");
    }

    if (!["PLACED", "PACKING", "SHIPPED", "CANCELLED"]
          .includes(state.status)) {
      throw new InvalidDomainState("ORDER_STATUS_INVALID");
    }

    if (typeof state.currencyCode !== "string" ||
        !/^[A-Z]{3}$/.test(state.currencyCode)) {
      throw new InvalidDomainState("CURRENCY_INVALID");
    }

    if (!Number.isSafeInteger(state.createdAtEpochMs) ||
        state.createdAtEpochMs < 0) {
      throw new InvalidDomainState("CREATED_AT_INVALID");
    }

    if (state.status === "SHIPPED") {
      if (!Number.isSafeInteger(state.shippedAtEpochMs) ||
          state.shippedAtEpochMs! < state.createdAtEpochMs) {
        throw new InvalidDomainState("SHIPPED_AT_REQUIRED");
      }
    } else if (state.shippedAtEpochMs !== null) {
      throw new InvalidDomainState("SHIPPED_AT_UNEXPECTED");
    }

    const address = DeliveryAddress.fromState(state.address);
    const { safeLines, total } = totalOf(state.lines);

    if (!Number.isSafeInteger(state.totalMinorUnits) ||
        total !== state.totalMinorUnits) {
      throw new InvalidDomainState("ORDER_TOTAL_MISMATCH");
    }

    // Do not re-execute place(), ship(), or emit domain events.
    return new Order(
      state.id.trim(),
      state.customerId.trim(),
      state.version,
      state.status,
      state.currencyCode,
      state.createdAtEpochMs,
      state.shippedAtEpochMs,
      address,
      safeLines,
      total
    );
  }

  static place(input: {
    id: string;
    customerId: string;
    currencyCode: string;
    nowEpochMs: number;
    address: AddressState;
    lines: readonly OrderLineState[];
  }): Order {
    // Creation factory reuses invariant checks.
    const calculated = totalOf(input.lines).total;

    const order = Order.rehydrate({
      id: input.id,
      customerId: input.customerId,
      version: 0,
      status: "PLACED",
      currencyCode: input.currencyCode,
      createdAtEpochMs: input.nowEpochMs,
      shippedAtEpochMs: null,
      address: input.address,
      lines: input.lines,
      totalMinorUnits: calculated
    });

    // Event recorded only when a new place-order action occurs.
    order.pendingEvents.push({
      kind: "ORDER_PLACED",
      orderId: order.id
    });
    return order;
  }

  get deliveryAddress(): DeliveryAddress {
    return this.addressValue;
  }

  get lines(): ReadonlyArray<OrderLineState> {
    return this.lineValues;
  }

  get domainEvents(): readonly OrderDomainEvent[] {
    return [...this.pendingEvents];
  }

  canStartPacking(): boolean {
    return this.status === "PLACED";
  }

  toState(): OrderState {
    return {
      id: this.id,
      customerId: this.customerId,
      version: this.version,
      status: this.status,
      currencyCode: this.currencyCode,
      createdAtEpochMs: this.createdAtEpochMs,
      shippedAtEpochMs: this.shippedAtEpochMs,
      address: this.addressValue.toState(),
      lines: this.lineValues.map(line => ({ ...line })),
      totalMinorUnits: this.totalMinorUnits
    };
  }
}
```

**Points to observe:**

1. Private constructor prevents adapters from creating an `Order` in an invalid state and mutating fields piecemeal.
2. `rehydrate` preserves **identity, version, timestamps, and historical status**, after verifying all invariants.
3. `place` creates an order at its initial version and is **where creation-behavior events are recorded**; `rehydrate` adds no new events.
4. `totalMinorUnits` is cross-checked against the sum of line items; the total column is not trusted blindly just because the DB returned a number.
5. `Order` knows nothing about SQL, column names, JSON, transactions, or ORMs. It receives an `OrderState` **expressed in domain language**.

**Illustrative limitations:** monetary amounts use JavaScript safe integers; if amounts exceed this limit or need decimal precision per currency, use `bigint` or an appropriate decimal library with an explicit serialization contract. The "2-character country code" and "SHIPPED status requires timestamp" rules are **example conventions**, not automatically applicable to every business.

## 6. SQL Row Is Not `OrderState`, and Certainly Not the Entity

An infrastructure schema might look like:

```sql
CREATE TABLE orders (
  order_id            TEXT PRIMARY KEY,
  customer_id         TEXT NOT NULL,
  version             BIGINT NOT NULL,
  state_code          CHAR(1) NOT NULL,
  currency_code       CHAR(3) NOT NULL,
  created_at_epoch_ms BIGINT NOT NULL,
  shipped_at_epoch_ms BIGINT NULL,
  ship_address_line1  TEXT NOT NULL,
  ship_city           TEXT NOT NULL,
  ship_postal_code    TEXT NOT NULL,
  ship_country_code   CHAR(2) NOT NULL,
  total_minor_units   BIGINT NOT NULL
);

CREATE TABLE order_lines (
  order_id         TEXT NOT NULL REFERENCES orders(order_id),
  line_no          INTEGER NOT NULL,
  sku              TEXT NOT NULL,
  quantity         INTEGER NOT NULL,
  unit_price_minor BIGINT NOT NULL,
  PRIMARY KEY (order_id, line_no)
);
```

This is an **example schema**, without complete indexes, business constraints, transactions, or deletion policies. Note that `state_code='S'` does not appear in the domain: the domain uses `SHIPPED`.

Objects returned by ORMs/drivers can have inconsistent runtime types:

- `BIGINT` may be returned by drivers as `bigint`, `string`, or `number` depending on configuration.
- Timestamps may be returned as `Date` or `string`, requiring an explicit timezone contract.
- Nullable columns return `null`, not an arbitrary `0`.
- `CHAR` may be padded or handled differently across drivers; a confirmed normalization rule is needed.
- Legacy schemas may have unknown enums or pre-migration data.
- Multi-table queries can yield duplicate, missing, or out-of-order rows.

Therefore, at the adapter boundary, treat DB payloads as **untrusted data to be validated**, rather than assuming ORM type annotations prove the data is valid.

## 7. Writing a Deliberately Decoding Persistence Mapper

### 7.1. Defining Row DTOs Outside the Domain

```typescript
// adapters/sql/OrderSnapshotMapper.ts
import {
  Order,
  type OrderLineState,
  type OrderState,
  type OrderStatus
} from "../../domain/orders/Order";
import { InvalidDomainState }
  from "../../domain/orders/DeliveryAddress";

// Raw values can vary by driver, configuration, and legacy data.
export type RawOrderHead = Readonly<{
  order_id: unknown;
  customer_id: unknown;
  version: unknown;
  state_code: unknown;
  currency_code: unknown;
  created_at_epoch_ms: unknown;
  shipped_at_epoch_ms: unknown;
  ship_address_line1: unknown;
  ship_city: unknown;
  ship_postal_code: unknown;
  ship_country_code: unknown;
  total_minor_units: unknown;
}>;

export type RawOrderLine = Readonly<{
  line_no: unknown;
  sku: unknown;
  quantity: unknown;
  unit_price_minor: unknown;
}>;

export class InvalidStoredOrderSnapshot extends Error {
  constructor(public readonly reason: string) {
    super("INVALID_STORED_ORDER_SNAPSHOT");
    this.name = "InvalidStoredOrderSnapshot";
  }
}
```

`RawOrderHead` and `RawOrderLine` are **adapter types**, not types passed into use cases. Using `unknown` emphasizes that incoming data must be validated at runtime, even when a driver offers a generic `query<T>()` method.

### 7.2. Decoders for Strings, Integers, and Status Codes

```typescript
// adapters/sql/OrderSnapshotMapper.ts (continued)
function invalid(field: string): never {
  throw new InvalidStoredOrderSnapshot(field);
}

function textField(value: unknown, field: string): string {
  if (typeof value !== "string") invalid(field);
  return value;
}

function safeInt(value: unknown, field: string): number {
  if (typeof value === "number" && Number.isSafeInteger(value)) {
    return value;
  }

  if (typeof value === "bigint" &&
      value >= BigInt(Number.MIN_SAFE_INTEGER) &&
      value <= BigInt(Number.MAX_SAFE_INTEGER)) {
    return Number(value);
  }

  if (typeof value === "string" &&
      /^-?(0|[1-9][0-9]*)$/.test(value)) {
    const parsed = Number(value);
    if (Number.isSafeInteger(parsed)) return parsed;
  }

  return invalid(field);
}

function optionalInt(
  value: unknown,
  field: string
): number | null {
  return value === null ? null : safeInt(value, field);
}

const STATUS_CODES: Readonly<Record<string, OrderStatus>> = {
  P: "PLACED",
  K: "PACKING",
  S: "SHIPPED",
  X: "CANCELLED"
};

function orderStatus(value: unknown): OrderStatus {
  const code = textField(value, "state_code");
  const status = STATUS_CODES[code];
  if (!status) return invalid("state_code");
  return status;
}
```

**Do not convert `null` to `0`, empty string to `PLACED`, or unknown codes to `CANCELLED`.** "Make-it-run" coercions can silently corrupt policy deep inside the application.

`safeInt` accepts only integers representable accurately within `Number.MAX_SAFE_INTEGER`, rejecting decimals, non-finite values, non-conforming strings, and oversized numbers. This is a technical choice compatible with the example domain; for larger amounts, design a different domain type before changing the decoder.

**Regarding time:** the example stores epoch milliseconds for transparent conversion. If the DB uses `TIMESTAMP WITHOUT TIME ZONE`, the source timezone must be specified by schema/contract rather than guessing the server's local timezone. If using ISO 8601, require an explicit offset or `Z` and write round-trip tests.

### 7.3. Building Ordered Line Lists and Detecting Broken Relations

```typescript
// adapters/sql/OrderSnapshotMapper.ts (continued)
function decodeLines(
  rows: readonly RawOrderLine[]
): readonly OrderLineState[] {
  const parsed = rows.map(row => ({
    lineNo: safeInt(row.line_no, "line_no"),
    sku: textField(row.sku, "sku"),
    quantity: safeInt(row.quantity, "quantity"),
    unitPriceMinor: safeInt(
      row.unit_price_minor, "unit_price_minor"
    )
  }));

  // SQL does not guarantee ordering without ORDER BY.
  // After sorting, detect duplicate positions and gaps.
  parsed.sort((a, b) => a.lineNo - b.lineNo);
  parsed.forEach((row, index) => {
    if (row.lineNo !== index + 1) {
      invalid("order_lines_sequence");
    }
  });

  return parsed.map(row => ({
    sku: row.sku,
    quantity: row.quantity,
    unitPriceMinor: row.unitPriceMinor
  }));
}
```

`line_no` here is an infrastructure detail used to preserve ordering. Domain `OrderLineState` does not need to know the `line_no` column because order is already represented by array position. Even if line ordering is **not** a domain rule, the mapper should produce a deterministic order for consistent testing and serialization without inventing business semantics.

If `rows` is empty because a query missed the related table, the domain factory will reject it per R3. Never synthesize a "default product" line to mask a loading bug.

### 7.4. Converting Raw Rows to `OrderState` and Invoking the Domain Factory

```typescript
// adapters/sql/OrderSnapshotMapper.ts (continued)
export function restoreOrder(
  head: RawOrderHead,
  rawLines: readonly RawOrderLine[]
): Order {
  try {
    const state: OrderState = {
      id: textField(head.order_id, "order_id"),
      customerId: textField(head.customer_id, "customer_id"),
      version: safeInt(head.version, "version"),
      status: orderStatus(head.state_code),
      currencyCode: textField(
        head.currency_code, "currency_code"
      ),
      createdAtEpochMs: safeInt(
        head.created_at_epoch_ms, "created_at_epoch_ms"
      ),
      shippedAtEpochMs: optionalInt(
        head.shipped_at_epoch_ms, "shipped_at_epoch_ms"
      ),
      address: {
        line1: textField(
          head.ship_address_line1, "ship_address_line1"
        ),
        city: textField(head.ship_city, "ship_city"),
        postalCode: textField(
          head.ship_postal_code, "ship_postal_code"
        ),
        countryCode: textField(
          head.ship_country_code, "ship_country_code"
        )
      },
      lines: decodeLines(rawLines),
      totalMinorUnits: safeInt(
        head.total_minor_units, "total_minor_units"
      )
    };

    // The ONLY path turning a snapshot into a usable entity.
    return Order.rehydrate(state);
  } catch (error: unknown) {
    if (error instanceof InvalidStoredOrderSnapshot) {
      throw error;
    }
    if (error instanceof InvalidDomainState) {
      throw new InvalidStoredOrderSnapshot(
        "DOMAIN_INVARIANT_VIOLATION"
      );
    }
    throw error; // Do not mask unexpected programming bugs.
  }
}
```

**Two layers of defense:**

1. **Adapter decoder** handles DB language and types: `S → SHIPPED`, `"325000" → 325000`, nulls, line positions.
2. **Domain `rehydrate`** protects business invariants: status–timestamp relationship, non-empty lines, matching total, valid ID/version.

The mapper **does not need** to know why `SHIPPED` requires a timestamp; it simply supplies enough decoded data for the domain to validate. If mappers duplicate all rules, policy gets fragmented across adapters.

## 8. Repository Adapter Must Read a Consistent Snapshot

Suppose the adapter runs two queries:

```sql
SELECT * FROM orders WHERE order_id = $1;
SELECT * FROM order_lines WHERE order_id = $1 ORDER BY line_no;
```

If another thread updates the order and lines **between the two queries**, the result may be a newer-version header paired with older-version lines. Then `totalMinorUnits` mismatches, or worse, numbers happen to match while failing to reflect a single consistent business state.

To rehydrate aggregates reliably, specify the **read consistency level** and its enforcement mechanism: read within an appropriate snapshot transaction (e.g., a `REPEATABLE READ` transaction per DB semantics), a single query returning a consistent graph, or an explicit snapshot/version mechanism. **Two sequential `SELECT` statements under `READ COMMITTED` do not automatically observe the same snapshot.**

### 8.1. Application Output Port Returns Only Valid Entities

```typescript
// application/orders/OrderRepository.ts
import type { Order } from "../../domain/orders/Order";

export class OrderDataIntegrityFailure extends Error {
  constructor() {
    super("ORDER_DATA_INTEGRITY_FAILURE");
    this.name = "OrderDataIntegrityFailure";
  }
}

export interface OrderRepository {
  // null: no order exists with that ID.
  // Order: rehydrated and satisfies current invariants.
  // OrderDataIntegrityFailure: data exists but is invalid.
  getById(orderId: string): Promise<Order | null>;
}
```

This is an **inner contract**. It mentions no `RawOrderHead`, `SELECT`, or ORM entity. `OrderDataIntegrityFailure` carries a neutral technical meaning: the application did not receive a trustworthy aggregate to process. It is **not** `ORDER_NOT_FOUND` and not a customer address input error.

### 8.2. Infrastructure Read Gateway with Transaction/Snapshot

```typescript
// adapters/sql/OrderRowsGateway.ts
import type {
  RawOrderHead,
  RawOrderLine
} from "./OrderSnapshotMapper";

export interface OrderRowsTransaction {
  loadHead(orderId: string): Promise<RawOrderHead | null>;
  loadLines(orderId: string): Promise<readonly RawOrderLine[]>;
}

export interface OrderRowsGateway {
  // Implementation must ensure head and lines share a snapshot.
  // Can use appropriate DB transaction isolation.
  withConsistentSnapshot<T>(
    action: (tx: OrderRowsTransaction) => Promise<T>
  ): Promise<T>;
}
```

`OrderRowsGateway` is an **internal SQL-layer** abstraction, not an application port. It can be implemented with a driver/ORM and is allowed to know about transactions and connections. Application receives only `OrderRepository`.

### 8.3. SQL Adapter Combines Reading Data and Translating Errors

```typescript
// adapters/sql/SqlOrderRepository.ts
import type { Order }
  from "../../domain/orders/Order";
import {
  type OrderRepository,
  OrderDataIntegrityFailure
} from "../../application/orders/OrderRepository";
import type { OrderRowsGateway }
  from "./OrderRowsGateway";
import {
  restoreOrder,
  InvalidStoredOrderSnapshot
} from "./OrderSnapshotMapper";

export class SqlOrderRepository implements OrderRepository {
  constructor(private readonly gateway: OrderRowsGateway) {}

  async getById(orderId: string): Promise<Order | null> {
    const snapshot = await this.gateway.withConsistentSnapshot(
      async tx => {
        const head = await tx.loadHead(orderId);
        if (!head) return null;

        const lines = await tx.loadLines(orderId);
        return { head, lines };
      }
    );

    if (!snapshot) return null;

    try {
      return restoreOrder(snapshot.head, snapshot.lines);
    } catch (error: unknown) {
      if (error instanceof InvalidStoredOrderSnapshot) {
        // Do not expose DB/mapper types to application.
        throw new OrderDataIntegrityFailure();
      }
      throw error;
    }
  }
}
```

When `loadHead` returns `null`, the repository returns `null` without **fabricating a fake entity**. When a header exists but lines are missing or an enum is unknown, the mapper raises a data error; the adapter translates it into a neutral error for the inside. When the driver loses connection, that is a **different operational failure**, requiring its own taxonomy/adapter mapping—never turn it into `OrderDataIntegrityFailure` or `null` without confirming the actual cause.

**Write atomicity** is an additional concern: when multiple rows of the same aggregate are updated, every write path must follow matching transaction and versioning rules. Protecting read snapshots alone does not guarantee written data stays valid.

## 9. Use Case Sees `Order`, Never `Row`

```typescript
// application/orders/GetDeliveryAddress.ts
import {
  type OrderRepository
} from "./OrderRepository";
import type { AddressState }
  from "../../domain/orders/DeliveryAddress";

export type GetDeliveryAddressResult =
  | {
      kind: "FOUND";
      address: AddressState;
      version: number;
      editable: boolean;
    }
  | { kind: "ORDER_NOT_FOUND" };

export class GetDeliveryAddress {
  constructor(private readonly orders: OrderRepository) {}

  async execute(input: {
    orderId: string;
    actorCustomerId: string;
  }): Promise<GetDeliveryAddressResult> {
    if (!input.orderId.trim() || !input.actorCustomerId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const order = await this.orders.getById(input.orderId);

    // Do not disclose orders belonging to other customers.
    if (!order || order.customerId !== input.actorCustomerId) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    return {
      kind: "FOUND",
      address: order.deliveryAddress.toState(),
      version: order.version,
      editable: order.status === "PLACED"
    };
  }
}
```

This use case cannot "accidentally" receive an `Order` marked `SHIPPED` without a shipment timestamp, because **the repository guarantees validated rehydration**. If corrupt data is encountered, `OrderDataIntegrityFailure` must be handled at the error boundary/observability layer as an internal error for investigation—**not** turned into `ORDER_NOT_FOUND` to quietly hide the data.

**Regarding security:** the repository returns the order by ID, while the use case checks the actor. In multi-tenant environments, the read contract should include tenant scope and enforcement in the query/adapter; never rely solely on "hard-to-guess" IDs.

### Why Not Return the ORM Model from the Repository?

If `getById()` returns `PrismaOrder` or `JpaOrderEntity`, the use case becomes tied to nullable properties, lazy proxies, entity manager state, and DB enums. When changing ORMs or splitting tables, business policy must change with it.

Returning an `Order` from a validating rehydration factory means the use case speaks **domain language**. Writing a few extra mapper functions is an intentional cost to separate change boundaries.

## 10. Rehydration Must Not Replay Domain Events or Side Effects

Imagine `Order.place()` emits an `ORDER_PLACED` event to trigger emails, audits, or outbox entries. If the persistence adapter called `Order.place()` on every `SELECT` and then overwrote `id`/`status`, every order view could re-emit **the order-placed event**. That is a critical bug.

```mermaid
sequenceDiagram
    participant UC as GetDeliveryAddress
    participant Repo as SqlOrderRepository
    participant Mapper as OrderSnapshotMapper
    participant Domain as Order.rehydrate
    UC->>Repo: getById("O-17")
    Repo->>Repo: Read consistent head + lines
    Repo->>Mapper: restoreOrder(head, lines)
    Mapper->>Domain: rehydrate(validated state)
    Domain-->>Mapper: Order, pendingEvents = []
    Mapper-->>Repo: Order
    Repo-->>UC: Order
    Note over UC,Domain: Does not call Order.place and does not publish events
```

### Distinguishing Easily Confused Operations

| Action | Is it a new business behavior? | May emit new domain events? |
| --- | --- | --- |
| `Order.place(input)` | Yes, places a new order | Yes, if policy specifies |
| `Order.rehydrate(state)` | No, rebuilds an existing state | **No** |
| `Order.markShipped(at)` | Yes, transitions state per rules | Yes, if executed validly |
| ORM load/caching | No | **No** |
| Event replay in an event-sourced model | Reconstructs state from historical events | Does not re-publish outbound events as new events |
| Historical migration/repair | Controlled data action | May have separate audit, not treated automatically as new business action |

In **event sourcing**, rehydration typically applies past events to rebuild state. Crucially, **replaying history must not create new outbound events** or re-send emails/payouts. If domain code shares an event-handling method, distinguish "apply historical event" mode from "decide new event" mode.

## 11. Nulls, Enums, Money, and Time Are Four Major Sources of Bugs

### 11.1. Null and Missing Values

Suppose `ship_postal_code` is nullable in a legacy schema. Real systems must decide:

- Does the domain truly allow having no postal code?
- If yes, should the value object represent `null` or an empty string? What is the difference?
- If no, is that historical data requiring migration, or a corrupt record?
- Are all new write paths guaranteed never to write null again?

**Do not coerce `null` to an empty string just so `rehydrate` succeeds.** If there is a historical conversion policy (e.g., carriers accept addresses without postal codes), describe it as a tested migration rather than a hidden fallback in the mapper.

### 11.2. Historical Enums and Unknown States

```typescript
// Avoid:
const status = STATUS_CODES[raw] ?? "PLACED";
```

If `raw="R"` is a `RETURNED` status from a newer version, that line turns a returned order into a newly placed order. The safe approach is to **reject unsupported enums**, upgrade the version/model if it is a valid state, or execute a controlled migration.

For legacy states with valid semantic equivalents, use a **version- or schema-specific** mapper; for example, `legacyState='W'` maps to `PACKING` only once confirmed by the business. Every mapping needs tests with historical data.

### 11.3. Money and Imprecise Arithmetic

Do not call `parseFloat("123.45")`, multiply by `100`, and assume every currency has two decimal places. In the example, **integer minor units** are stored to compare totals. If using `DECIMAL` in SQL, use a decimal value object/library or converter that guarantees no unintended rounding.

`Number.isSafeInteger` cannot save you if multiplication or addition overflows **before the check** and loses precision; thus `totalOf` checks both products and running sums. For large amounts or multi-tier taxes/discounts, use `bigint` or an explicit-scale decimal type and serialize over JSON in a defined format.

### 11.4. Timestamps, Time Zones, Calendars, and DST

- An `Instant` / epoch milliseconds represents an **absolute point in time**.
- A `LocalDate` like `"2026-12-10"` represents a **calendar date**, with no inherent time of day or timezone.
- `TIMESTAMP WITHOUT TIME ZONE` is insufficient to infer UTC unless mandated by schema convention.
- If business policy requires "14 calendar days in Vietnam," you cannot blindly substitute "14 × 24 UTC hours" in every context.
- Never call `new Date()` inside a mapper to fill in a corrupt timestamp; doing so creates **fabricated business history**.

Time types should be chosen for domain meaning, while the persistence adapter converts units and offsets accurately.

## 12. Aggregate Integrity: Child Collections, Relationships, and Lazy Loading

An entity with child parts must be reconstituted **completely according to aggregate boundaries**. For `Order`, line items are assumed to be a mandatory part of the aggregate.

### Risks of Partial Loading

1. ORM lazy-loads line items after the transaction ends → session error or data read from a different point in time.
2. Mapper calls `Order.rehydrate` before loading lines → domain sees an empty array and reports corruption.
3. `JOIN` query duplicates line items because another table was joined → total amount gets multiplied.
4. Missing foreign key / deleted row → order lacks mandatory details.
5. Some rows are read from a lagging replica while header comes from primary → inconsistent snapshot.
6. Child relations are loaded in non-deterministic order → position/serialization logic varies.

**The repository must define which aggregate is returned**, and the adapter must load and map all corresponding parts. If only a few fields are needed to render a list, use a separate **query/read model port** rather than returning an incomplete domain `Order`.

### Key Distinction: Aggregate vs Read Projection

| Scenario | What to Return | Why |
| --- | --- | --- |
| Change address based on status, version, ownership | Rehydrated `Order` with invariants | Use case needs domain behavior |
| Display list of order IDs and totals | `OrderSummary` / read projection | No need to load all lines and all behaviors |
| Monthly revenue report | Read model / report projection | Aggregate is too heavy and ill-suited for analytics |
| Prepare shipment confirmation | Aggregate or domain snapshot matching transaction | Needs state transition policy and concurrency control |
| Full-text order search | Search projection | Consistency and lag need their own contract |

**Do not use a "half-baked Order domain" to optimize queries.** A class named `Order` that is missing essential invariant fields is a source of subtle bugs. Instead, design a DTO/read model with bounded meaning and keep it out of mutating use cases.

## 13. Identity, Version, and Concurrency During Rehydration

Rehydration must preserve the entity's **identity** and **version**. If a mapper assigns a new ID or resets `version` to `0`, all optimistic concurrency checks in the use case can be rendered useless.

Suppose two actors read `Order O-17, version 4`:

```mermaid
sequenceDiagram
    participant A as Customer A
    participant B as Warehouse Staff
    participant DB as Order repository
    A->>DB: getById(O-17)
    DB-->>A: Order version=4, PLACED
    B->>DB: Transition PACKING with expectedVersion=4
    DB-->>B: Saved version=5
    A->>DB: Change address with expectedVersion=4
    DB-->>A: VERSION_CONFLICT
```

The mapper must not produce an object with `version=0` just because a creation factory defaults it that way. On update, the output port must use **conditional update / compare-and-swap** or an equivalent transaction.

### Sample Write Contract

```typescript
// application/orders/OrderWritePort.ts
import type { Order } from "../../domain/orders/Order";

export type SaveOrderResult =
  | { kind: "SAVED"; newVersion: number }
  | { kind: "VERSION_CONFLICT" }
  | { kind: "ORDER_NOT_FOUND" };

export interface OrderWritePort {
  saveIfVersionMatches(input: {
    order: Order;
    expectedVersion: number;
  }): Promise<SaveOrderResult>;
}
```

`OrderWritePort` states only what the application needs; the SQL adapter can execute `UPDATE ... WHERE version = :expectedVersion` inside a transaction. **Rehydrating the right version is necessary, not sufficient**, to prevent lost updates. Write atomicity must be tested against the real adapter.

### Important Caveats

- `SAVED` must specify whether it means **committed or merely accepted**.
- `VERSION_CONFLICT` differs from a timeout where it is unknown whether the transaction committed.
- If multiple write paths mutate the same aggregate, all must obey the same version/transaction convention.
- `Order.toState()` only exports a snapshot; it does not persist to the database.
- If an entity has mutable child collections, saving must manage deletions, insertions, and totals within the same consistency boundary.

## 14. Why Not Arbitrarily "Relax" Invariants for Legacy Data?

A common conflict when introducing architecture into an older system:

> "Legacy data has many orders missing addresses; if `rehydrate` validates strictly, the admin page will break. Can we let `rehydrate` skip validation so every record loads?"

That approach renders the **domain untrustworthy** and pushes null/invalid-state handling onto every use case. Instead, **classify the source of incompatibility** and make explicit decisions:

| Case | Approach |
| --- | --- |
| Data truly corrupted by a bug | Quarantine/repair via an audited process, do not hide in mapper |
| Legacy schema lacked a field | Verified migration/backfill, or explicit versioned mapper |
| New rule does not apply retroactively | Model **valid historical states** rather than forcing old records into new rules without basis |
| Admin UI needs to display broken data for repair | Create an **admin read projection** for inspection rather than pretending it is a valid aggregate |
| Legacy enum code has equivalent meaning | Versioned conversion with compatibility tests, backed by business sign-off |
| Data comes from an untrusted external system | Anti-Corruption Layer and staging/validation before entering the domain |

### A Safe Migration Pipeline

1. **Quantify** records by deviation type without exposing sensitive data.
2. **Confirm** with business owners which records are historically valid.
3. **Define explicit conversion rules** for each category, including records that cannot be auto-repaired.
4. **Write testable, reconcilable migrations/backfills** on a data copy.
5. **Add database constraints** where appropriate to block new bad data.
6. **Run contract/integration tests** with both legacy and new data.
7. **Deploy in compatible stages**, with rollback and error monitoring.
8. **Keep `rehydrate` strict against the agreed model**, rather than defaulting to no checks.

**Versioned entity/domain models** or distinct state types can exist to express business evolution; that requires deliberate design rather than adding an `if (legacy) return anything` branch.

## 15. Testing the Mapper with Valid and Corrupt Data

The Vitest examples below invoke `restoreOrder` directly without requiring a database. They verify **mapping and invariants at the boundary**, though they do not prove database transactions or snapshots are correct.

### 15.1. Valid Fixture and Corrupt Data Cases

```typescript
// tests/OrderSnapshotMapper.test.ts
import { describe, expect, it } from "vitest";
import {
  restoreOrder,
  InvalidStoredOrderSnapshot,
  type RawOrderHead,
  type RawOrderLine
} from "../adapters/sql/OrderSnapshotMapper";

const validHead: RawOrderHead = {
  order_id: "O-17",
  customer_id: "C-9",
  version: "4",
  state_code: "P",
  currency_code: "VND",
  created_at_epoch_ms: "1796832000000",
  shipped_at_epoch_ms: null,
  ship_address_line1: "12 Nguyen Hue",
  ship_city: "Ho Chi Minh City",
  ship_postal_code: "",
  ship_country_code: "VN",
  total_minor_units: "325000"
};

const validLines: readonly RawOrderLine[] = [
  {
    line_no: 2,
    sku: "BOOK-B",
    quantity: 1,
    unit_price_minor: "25000"
  },
  {
    line_no: 1,
    sku: "BOOK-A",
    quantity: "2",
    unit_price_minor: "150000"
  }
];

describe("restoreOrder", () => {
  it("rehydrates a valid Order and preserves ID/version/status", () => {
    const order = restoreOrder(validHead, validLines);
    expect(order.id).toBe("O-17");
    expect(order.version).toBe(4);
    expect(order.status).toBe("PLACED");
    expect(order.totalMinorUnits).toBe(325000);
    expect(order.lines.map(x => x.sku))
      .toEqual(["BOOK-A", "BOOK-B"]);
    expect(order.deliveryAddress.countryCode).toBe("VN");
    expect(order.domainEvents).toEqual([]);
  });

  it("rejects unrecognized DB status codes", () => {
    expect(() => restoreOrder(
      { ...validHead, state_code: "?" }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("does not default timestamp when SHIPPED", () => {
    expect(() => restoreOrder(
      { ...validHead, state_code: "S" }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("rejects DB total differing from line sum", () => {
    expect(() => restoreOrder(
      { ...validHead, total_minor_units: "999" }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("rejects incomplete line item sets", () => {
    expect(() => restoreOrder(validHead, []))
      .toThrow(InvalidStoredOrderSnapshot);
  });

  it("rejects duplicate line positions", () => {
    expect(() => restoreOrder(validHead, [
      validLines[0],
      { ...validLines[1], line_no: 2 }
    ])).toThrow(InvalidStoredOrderSnapshot);
  });

  it("does not coerce null address to empty string", () => {
    expect(() => restoreOrder(
      { ...validHead, ship_city: null }, validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });

  it("does not round large integers past safe range", () => {
    expect(() => restoreOrder(
      { ...validHead, total_minor_units: "9007199254740993" },
      validLines
    )).toThrow(InvalidStoredOrderSnapshot);
  });
});
```

These fixtures use illustrative data; they do not prove real records have accurate delivery dates. To keep tests independent of local timezones, timestamps are represented as **epoch milliseconds** and checked as integers.

### 15.2. Verifying Creation Emits an Event While Rehydration Does Not

```typescript
// tests/OrderFactories.test.ts
import { expect, it } from "vitest";
import { Order }
  from "../domain/orders/Order";

const draft = {
  id: "O-19",
  customerId: "C-9",
  currencyCode: "VND",
  nowEpochMs: 1796832000000,
  address: {
    line1: "12 Nguyen Hue",
    city: "Ho Chi Minh City",
    postalCode: "",
    countryCode: "VN"
  },
  lines: [
    { sku: "BOOK-A", quantity: 1, unitPriceMinor: 150000 }
  ]
};

it("emits domain event only when actually placing an order", () => {
  const created = Order.place(draft);
  expect(created.domainEvents).toEqual([
    { kind: "ORDER_PLACED", orderId: "O-19" }
  ]);

  const restored = Order.rehydrate(created.toState());
  expect(restored.domainEvents).toEqual([]);
  expect(restored.id).toBe(created.id);
  expect(restored.version).toBe(0);
  expect(restored.totalMinorUnits).toBe(150000);
});
```

This test prevents refactors from accidentally swapping `Order.rehydrate` with `Order.place` and emitting duplicate events. Actually **publishing** events belongs to the application layer/output port/outbox per a separate contract, not automatically when reading a getter on the entity.

### 15.3. Repository Separates Not Found from Corrupt Data

```typescript
// tests/SqlOrderRepository.test.ts
import { expect, it } from "vitest";
import { SqlOrderRepository }
  from "../adapters/sql/SqlOrderRepository";
import type {
  OrderRowsGateway,
  OrderRowsTransaction
} from "../adapters/sql/OrderRowsGateway";
import { OrderDataIntegrityFailure }
  from "../application/orders/OrderRepository";

function fakeGateway(
  head: unknown | null,
  lines: readonly unknown[]
): OrderRowsGateway {
  return {
    async withConsistentSnapshot<T>(
      action: (tx: OrderRowsTransaction) => Promise<T>
    ): Promise<T> {
      return action({
        async loadHead() {
          return head as Awaited<
            ReturnType<OrderRowsTransaction["loadHead"]>
          >;
        },
        async loadLines() {
          return lines as Awaited<
            ReturnType<OrderRowsTransaction["loadLines"]>
          >;
        }
      });
    }
  };
}

it("not found: returns null", async () => {
  const repo = new SqlOrderRepository(fakeGateway(null, []));
  expect(await repo.getById("O-missing")).toBeNull();
});

it("header present but missing lines: throws integrity failure", async () => {
  const repo = new SqlOrderRepository(fakeGateway({
    order_id: "O-17",
    customer_id: "C-9",
    version: 4,
    state_code: "P",
    currency_code: "VND",
    created_at_epoch_ms: 1796832000000,
    shipped_at_epoch_ms: null,
    ship_address_line1: "12 Nguyen Hue",
    ship_city: "Ho Chi Minh City",
    ship_postal_code: "",
    ship_country_code: "VN",
    total_minor_units: 325000
  }, []));

  await expect(repo.getById("O-17"))
    .rejects.toBeInstanceOf(OrderDataIntegrityFailure);
});
```

The fake gateway here tests **error-classification paths**. It does not verify consistent-snapshot transaction behavior; the `withConsistentSnapshot` contract must be tested separately against the real implementation.

## 16. Integration Testing: What Fakes Cannot Prove

A mapper test suite can achieve 100% coverage while the SQL adapter still fails due to duplicate `JOIN` rows, insufficient transaction isolation, data changing between two `SELECT`s, or `version` not incrementing on writes.

Integration test categories to consider:

| Scenario | How to Trigger | Observation to Prove |
| --- | --- | --- |
| **Round-trip** | Create valid order, save, reload | ID/status/address/lines/total/version retain meaning |
| **Invalid data** | Seed `S` order with `shipped_at=NULL` | Adapter throws `OrderDataIntegrityFailure`, returns no entity |
| **Missing lines** | Seed header with no lines | Repository does not return a fake-valid order |
| **Duplicate/gapped line positions** | Seed bad `line_no` values | Mapper/repository rejects cleanly |
| **Decimal/`BigInt` data** | Seed very large money or wrong units | No precision loss or rejected per contract |
| **Consistent read snapshot** | Thread B updates header + lines in tx while A reads | A gets either old **or** new snapshot, never mixed |
| **Lost update** | Two writers use the same `expectedVersion` | No silent overwrite; clear conflict |
| **Driver/ORM swap** | Run same fixtures against new adapter | Enum/null/timestamp/`BigInt` mapping equivalent |
| **Legacy migration** | Load data from old schema | Only confirmed mappings accepted |
| **Fault injection** | Drop connection between write and ack | Never claim "guaranteed rollback" without evidence |
| **Authorization/tenant** | Read ID belonging to another tenant | No data leaked outside allowed scope |

**Crucial point:** an in-process test using fakes cannot prove database isolation under concurrency. You must test real infrastructure, real transactions, and where needed, multiple independent connections/workers.

### Testing Read Snapshots Across Two Transactions

Outline:

```text
Transaction A:
  BEGIN at appropriate isolation.
  SELECT orders O-17 (version=4).
  [pause to simulate interleaving]

Transaction B:
  BEGIN.
  UPDATE orders O-17 (version=5, new total_minor_units).
  UPDATE order_lines O-17 matching new total.
  COMMIT.

Transaction A:
  SELECT order_lines O-17.
  Verify header and lines belong to one consistent snapshot.
  COMMIT.
```

If an adapter promises `withConsistentSnapshot` yet reads under `READ COMMITTED` with two statements and no extra safeguards, tests can catch the inconsistency. Understand the isolation semantics of the database in use rather than guessing from ORM API names.

## 17. Differences Between ORM Entities and Domain Entities

Frameworks such as JPA/Hibernate, Entity Framework, or TypeORM can instantiate objects from rows via reflection, proxies, special constructors, or custom hydration. **Successfully instantiating an object does not prove domain invariants are protected.**

### Two Common Strategies

**A. Separate persistence model and domain model (typically clearest boundaries):**

```text
OrderJpaEntity / OrderRecord / ORM Model
                |
                v
        OrderSnapshotMapper
                |
                v
         Order.rehydrate()
                |
                v
          Domain Order
```

Pros: domain has no ORM annotations, easy to test independently; schema can evolve. Cost: requires mappers and identity/version synchronization rules.

**B. Single object serving as both persistence and domain:**

Can reduce mapping in small applications, but tends to couple the domain to annotations, lazy loading, ORM constructors, and transaction specifics. If chosen, prove that every load path runs validation and disallows half-initialized objects—**do not rely solely on compilation succeeding**.

### Pitfalls to Know

- ORMs can instantiate entities **without calling public constructors**, so constructor validation might not execute.
- Lazy proxies can cause domain methods to read unloaded collections or fail after session closure.
- ORM dirty checking can write "accidental" changes when a mapper mutates properties.
- ORM cascades can insert/delete children outside intended boundaries.
- Getters called during serialization can trigger queries, causing N+1 or transaction errors.
- Annotations and relationship metadata leaking onto entities can violate the Dependency Rule.
- `AfterLoad` lifecycle hooks can help validate, but cannot replace **multi-table read consistency contracts** and must never emit business events on read.

Keeping ORM objects in the outer layer lets the mapper build domain objects explicitly via invariant-enforcing factories and use the persistence adapter to save state per port contract.

## 18. Error Handling, Observability, and Safety When Data Is Bad

A production system must distinguish at least:

| Source | Example | Representation in Application |
| --- | --- | --- |
| **Not found** | No row for order ID | `null`, `ORDER_NOT_FOUND` |
| **Invalid data** | Unknown enum, missing lines, wrong total | `OrderDataIntegrityFailure` |
| **Storage unavailable** | DB timeout before reading | Neutral operational error with retry policy |
| **Unexpected bug** | Unclassified mapper programming error | Generic exception and error boundary |
| **Unknown write outcome** | Lost ACK after `COMMIT` | Separate unknown outcome, never mixed with read errors |
| **Unauthorized view** | Actor/tenant lacks permission | Checked authorization policy, avoid leaking existence |

### Observability When Rehydration Fails

The adapter should log **minimal, safe** diagnostics:

- Adapter name, read location, stable error code such as `ORDER_TOTAL_MISMATCH` or `UNKNOWN_STATUS`.
- Correlation ID/trace, schema version if applicable, count of failing records, and migration progress.
- An order identifier handled per security policy (hashed/pseudonymized if needed).
- Never log customer addresses, tokens, passwords, or raw full rows to public logs.
- Never mutate DB data directly inside `GET` or when the mapper throws just to "self-heal."

A corrupt record may require **quarantine/repair** with auditing and administrative permissions; that is a separate workflow, not a hidden side effect of `getById`.

### Surfacing Errors to HTTP

An HTTP controller can return 500 with a generic error code to clients on an integrity failure while internal telemetry logs `OrderDataIntegrityFailure`. Do not turn it into 404 because "the UI doesn't know how to display it"; doing so masks technical causes and skews error metrics and reconciliation.

For sensitive data, returning 404 instead of 403 can be a separate security decision, **completely distinct** from turning corrupt data into "not found."

## 19. Step-by-Step Refactoring from Table-Coupled Entities to Mappers

Suppose a system currently uses:

```typescript
// Organization that couples domain to ORM
class OrderService {
  async getOrder(id: string) {
    return orm.orders.findUnique({
      where: { order_id: id },
      include: { lines: true }
    });
  }
}
```

A step-by-step path:

1. **Inventory use cases that truly need the `Order` aggregate**, separating screens that only need read projections.
2. **Confirm current invariants** with domain experts: identity, status, timestamps, total, lines, address, version.
3. **Write domain value objects/entities** free of ORM types; build `Order.rehydrate` validating full state.
4. **Create the `OrderRepository` output port** inside according to use case needs, specifying `null` vs invalid data.
5. **Move ORM models into infrastructure**; extract `RawOrderHead`, `RawOrderLine`, and `OrderSnapshotMapper`.
6. **Ensure full aggregate reads within a consistent snapshot**, keeping lazy proxies and transactions out of the domain.
7. **Write mapper and entity factory unit tests** covering valid records, nulls, unknown enums, overflow, missing lines, total mismatches, and non-replayed events.
8. **Write integration/contract tests against a real DB** checking row mapping, isolation, lazy loading, concurrency, and schema migrations.
9. **Wire adapters at the composition root**; use cases must not import the ORM.
10. **Migrate callers one by one** away from returning raw ORM models while maintaining observability and deployment rollback safety.
11. **Fix historical data via audited migrations** when incompatibilities appear, without inserting silent defaults.
12. **Close off uncontrolled write paths** or add appropriate DB constraints so data cannot continue degrading.

You do not need to change the database before cleaning up boundaries. A new SQL adapter can still work against the legacy schema while use cases and domain gain independent models and contracts.

## 20. Anti-Patterns to Catch Early

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| `Object.assign(new Order(), row)` | Bypasses constructors/invariants, leaks DB columns | Mapper → state → `rehydrate` factory |
| Using creation factory to load old orders | Resets ID/version, replays events | Separate `place` and `rehydrate` |
| `status = known[raw] ?? "PLACED"` | Turns unknown state into wrong business state | Reject unknown enums, migration/versioned mapper |
| `total = row.total ?? 0` | Hides missing data, risks wrong money | Missing data → failure; ruled calculation/reconciliation |
| Treating every read exception as `NOT_FOUND` | Masks DB outages, corruption, and bugs | Error taxonomy matching true meaning |
| Building domain `Order` without lines to optimize query | Half-valid object used for write commands | Dedicated read projection |
| Loading header and lines from different snapshots | Inconsistent aggregate | Snapshot transaction / consistent read |
| Returning raw `PrismaOrder` from repository port | Domain/application locked to ORM/schema | Mapper and neutral output port |
| Using floats for money then rounding | Total drift, precision loss | Minor units/decimal with explicit scale |
| Turning `null` timestamp into `Date.now()` | Fabricates business history | Keep null, validate, or purposeful migration |
| Skipping duplicate or ordering checks on lines | Doubled totals / broken relations | Validate positions, keys, and counts |
| Ignoring `version` during `rehydrate` | Overwrites concurrent changes | Preserve version and conditional writes |
| ORM hook emits events on every load | Duplicate notifications / outbox | Never emit new events on rehydrate |
| Mapper repairs rows during `GET` | Untraceable side effects | Separate audited repair workflow |
| Testing only happy fixtures | Legacy/bad-state data breaks in production | Negative tests, migration fixtures, DB integration |
| Domain imports mapper/DB DTOs | Violates Dependency Rule | Outer adapter depends on domain, not vice versa |

## 21. Checklist Before Marking a Mapper/Repository Complete

| Question | Passing Criterion |
| --- | --- |
| Through what path is the entity constructed? | `rehydrate` factory checks invariants, never bypasses constructor |
| Are creation and rehydration separated? | `rehydrate` emits no domain events or side effects |
| Does the snapshot keep identity/status/version? | Never resets ID/version or supplies defaults |
| Are DB types decoded safely? | Enums, nulls, `BigInt`/decimal, timestamps checked explicitly |
| Are domain value objects built validly? | Addresses, money, dates cannot exist half-valid |
| Is the child entity collection complete? | No aggregate built missing mandatory parts |
| Are cross-field relationships checked? | Total matches lines; `SHIPPED` has timestamp |
| Is a consistent read snapshot guaranteed? | Header + child rows reflect the same state per contract |
| Is `NOT_FOUND` distinct from corrupt data? | Distinct outcomes/errors, proper logging |
| Are read projections used for simple queries? | No aggregate rehydration just to render a list |
| Do domain/application import DB/ORM? | No; all mapping lives in adapters |
| Are write paths version-protected? | CAS/transaction, no silent overwrites |
| How is legacy data handled? | Migration/versioned mapping decided and tested |
| Do tests cover failure cases? | Null, unknown enum, missing lines, overflow, repeated events |
| Are integration tests present? | Read consistency, driver mapping, concurrency proven |
| Are errors and sensitive data managed? | No raw PII logged, no silent mutation during `GET` |

## 22. Practice Exercises

**Exercise A — Distinguishing two factories.** A `Payment` entity has `Payment.create()` generating a new ID and emitting `PaymentCreated`. The repository currently calls `create()` when reading existing rows. Explain the identity, event, and transaction bugs; design `Payment.rehydrate` with no side effects while still validating state.

**Exercise B — Detecting contradictory data.** An order has `state_code='S'` but `shipped_at_epoch_ms=NULL`; the stored total is 350,000 while its two line items sum to 325,000. Classify the mapper/domain errors, and decide whether to return null, set defaults, or run a migration.

**Exercise C — Decimals and currencies.** The database returns `total_amount = '123.45'` with `currency_code='JPY'`. Why can't you multiply by 100 to obtain minor units? Propose a type converter and currency-aware round-trip tests.

**Exercise D — Snapshot reads.** Thread A reads order header version 7, then Thread B updates all line items and header to version 8; Thread A continues reading lines. Draw a sequence diagram proving the risk, and compare snapshot transactions with a single consistent graph query.

**Exercise E — Legacy data.** Historically status `W` meant "packing," whereas the new schema only uses `P/K/S/X`. Propose a versioned mapper or migration, and explain why unknown codes must not all map to `PLACED`.

**Exercise F — ORM lazy loading.** A repository returns an ORM `Order` object with a `lines` lazy proxy, and the use case calls `order.total()` after the connection closes. Design a mapping boundary preventing lazy-loading failures and N+1 queries.

**Exercise G — Event replay.** Write a test ensuring loading an order 100 times does not emit `ORDER_PLACED` 100 times. If using event sourcing, how do you distinguish applying historical events from deciding new events?

**Exercise H — Read models.** A history screen needs order ID, status, and total for 50 orders; must it rehydrate 50 aggregates? Design `OrderSummaryReader.listForCustomer(...)` with explicit consistency and pagination.

**Exercise I — Error taxonomy.** A repository catches every exception and returns `null`. Replace it with three outcomes: row not found, row exists but corrupt, database unavailable. Specify what the HTTP adapter should display and what telemetry should record.

**Exercise J — Safe migration.** 20,000 legacy orders are missing country codes. Plan quantification, domain rule confirmation, audited backfill, adding constraints, and testing historical data without fabricating addresses.

### Self-Check Questions

1. How does rehydrating an entity differ from creating a new entity?
2. Why can an object instantiated successfully by an ORM still be invalid in the domain?
3. Why shouldn't `Order.rehydrate` call `Order.place` in a way that emits events?
4. Where is the boundary between `RawOrderHead` and `OrderState`?
5. How should unrecognized status codes be handled?
6. When a header exists but lines are missing, is that `ORDER_NOT_FOUND`?
7. Why must a mapper not use the current time to replace `shipped_at=NULL`?
8. Why can reading an aggregate across two `READ COMMITTED` queries be inconsistent?
9. When should you use a read projection instead of a fully rehydrated domain entity?
10. Why must `version` be preserved during rehydration?
11. Can tests using fakes prove database transaction snapshot isolation?
12. When changing ORMs or databases, which repository guarantees must remain intact?
13. If a new rule conflicts with historically valid data, where should that be resolved?
14. Why is `OrderDataIntegrityFailure` different from a user input validation error?

## 23. Conclusion

**Rehydrating an entity from stored data is a domain-boundary protection operation**, not merely copying columns into fields. The mapper is responsible for converting types, enums, nulls, money, timestamps, and relationships from persistence language into a **domain snapshot**; the `rehydrate` factory ensures the entity satisfies invariants before any use case uses it. Reading data is **not** a creation action, so it must never assign new identities, reset versions, or emit domain events as if a business transaction just occurred.

When repositories return only valid entities, distinguish `NOT_FOUND` from corrupt data, read aggregates under consistent snapshots, and maintain import directions per the **Dependency Rule**, the application does not have to know about ORMs or schemas or defend against half-valid states. Combining domain, mapper, real-adapter, and historical-data migration tests enables swapping databases/frameworks and refactoring systems **without silently breaking business correctness**.
