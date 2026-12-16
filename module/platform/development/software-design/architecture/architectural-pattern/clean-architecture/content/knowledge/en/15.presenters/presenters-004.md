# Formatting Time, Currency, Labels, and Messages by Display Context

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business truth** in entities/use cases from **user-facing representation** decided by the presenter.
2. Design response models and presentation contexts with explicit language, locale region, time zone, detail level, and publication permissions.
3. Format **dates and times** using IANA time zones and locales without mutating the underlying instant; distinguish instants, calendar dates, offsets, and business time rules.
4. Format **currency** according to units, precision, and display rules, avoiding monetary loss from rounding or unsuitable numeric types.
5. Map **status codes, labels, and messages** from the response model to the view model consistently, with localization support and control over exposed data.
6. Test presenters independently of HTTP servers, databases, and frameworks, keeping dependencies pointing inward under the **Dependency Rule** of Clean Architecture.

## 1. The Presenter Turns Business Results into What Users See

In Clean Architecture, entities and use cases answer business questions:

- Is an order currently **`AWAITING_PAYMENT`** or **`PAID`**?
- What is the total determined to be in **VND**?
- At **what point on the timeline** was the order created?
- Is access allowed? Did the use case succeed or fail, and with which reason code?

Users, however, need a representation tailored to their context:

- **`vi-VN`**, time zone **`Asia/Ho_Chi_Minh`**: label `"Chờ thanh toán"`, amount formatted by Vietnamese conventions, timestamp in the viewer's local time.
- **`en-US`**, time zone **`America/Los_Angeles`**: label `"Awaiting payment"`, currency and time formatted for that locale.
- **Compact UI:** only needs the total amount, status label, and short timestamp.
- **Detailed UI:** adds full date/time, time zone, helpful hints, or explanatory context.

The **Presenter** sits in the interface adapters ring and converts the **application's response model** into a **view model or transport response**. It may be implemented as a class implementing an output boundary or as a pure data-transformation function invoked by the controller after the use case returns.

Formatting is a **technical responsibility that shapes user experience**, not a place to re-evaluate business policy. A presenter must never query the database to check whether an order has been paid, change order status, or recalculate amounts using business rules absent from the use case.

### Distinguishing Four Layers of Data

| Data Layer | Example | Who Owns It? | Should It Vary by Locale? |
| --- | --- | --- | --- |
| **Domain value** | `MoneyVnd(2500000)`, status `AWAITING_PAYMENT` | Domain | Does not change meaning or value |
| **Application response model** | Order ID, UTC timestamp, `Money`, status, error code | Use case / application | Usually no |
| **Presentation context** | `vi-VN`, `Asia/Ho_Chi_Minh`, compact mode | Transport layer / verified user preferences | Yes |
| **View model / HTTP DTO** | `"2.500.000 ₫"`, `"Chờ thanh toán"`, local time | Presenter / interface adapter | Yes, per display contract |

Class names are only suggestions. A small application can use plain data types instead of creating many classes, as long as ownership boundaries and dependency directions are not inverted.

## 2. Why Not Format Inside Entities or Use Cases?

Consider the following methods:

~~~typescript
// Intentionally weak design example.
class Order {
  totalVnd = 2500000;
  status = "AWAITING_PAYMENT";

  displayTotal(): string {
    return this.totalVnd.toLocaleString("vi-VN") + " ₫";
  }

  displayStatus(): string {
    return this.status === "AWAITING_PAYMENT"
      ? "Chờ thanh toán"
      : "Đã thanh toán";
  }
}
~~~

This design couples `Order` to the language and labeling choices of a single UI. If a mobile app needs English, an email needs a short format, or the product updates copy, the domain may have to be edited and redeployed purely for display changes. Worse, the `else` branch above labels every other state as `"Đã thanh toán"`, including `CANCELLED`.

These decisions should be separated:

- **Domain:** which statuses exist, which state transitions are valid, and what units and invariants money has.
- **Use case:** which results are published to the caller, who is authorized to see which data, and what application error codes apply.
- **Presenter:** how status codes are labeled, how currency and time are formatted, and which explanatory text fits the permitted context.
- **Controller/transport adapter:** how locale, time zone, and channel are selected and validated; where HTTP statuses, JSON, and headers are constructed.

### The Change Test

If changing the **display language** forces edits to `Order` or `OrderRepository`, the boundary is likely misplaced. If changing the **free-shipping threshold** only touches a translation file, business logic is also misplaced. A good presenter keeps these two axes of change independent.

## 3. Running Scenario: Presenting Order Detail Results

Consider the **`ShowOrderDetail`** use case. In this example, the authoritative record contains:

- Order ID **`O-17`**.
- Total amount **`2.500.000 VND`**.
- Creation instant **`2026-01-15T02:30:00.000Z`** (UTC).
- Status **`AWAITING_PAYMENT`**.

Assume the use case has verified that the order exists and the requester has permission to view it. The presenter receives the application result and **never** fetches additional data or makes access decisions on its own.

~~~text
Business facts:
orderId = O-17
total = 2500000 VND
createdAt = 2026-01-15T02:30:00.000Z
status = AWAITING_PAYMENT

Context A:
locale = vi-VN
timeZone = Asia/Ho_Chi_Minh
view = detail

Context B:
locale = en-US
timeZone = America/Los_Angeles
view = compact
~~~

The exact same UTC instant corresponds to **09:30 on 15/01/2026** in Ho Chi Minh City and **18:30 on 14/01/2026** in Los Angeles (the sample date falls in California standard time). Two different local calendar dates **do not mean the order data changed**.

The exact appearance of date/time strings and the VND symbol can vary by locale and runtime; do not hand-assemble strings with a rigid template when supporting multiple regions. In code, use **`Intl.DateTimeFormat`** and **`Intl.NumberFormat`** to produce representations from the supplied locale context.

### Architectural Flow

~~~mermaid
flowchart LR
    CLIENT["Web / CLI / Mobile"] --> CTRL["Controller / input adapter"]
    CTRL --> UC["ShowOrderDetail use case"]
    UC --> DOM["Domain value objects"]
    UC --> PORT["OrderReader port"]
    PERSIST["Persistence adapter"] -.->|implements| PORT
    PERSIST --> DB[("Storage")]
    UC --> RESULT["Application result"]
    CTRL --> CTX["Presentation context"]
    RESULT --> PRES["Presenter"]
    CTX --> PRES
    PRES --> VIEW["View model / response DTO"]
    VIEW --> CLIENT
~~~

The primary arrows show **runtime data flow**. Looking at **source-code dependencies**, the controller, presenter, and persistence adapter sit in outer rings and may import application/domain types. Application and domain **do not** import the presenter, controller, UI `Intl` formatters, JSON DTOs, ORM, or database drivers.

## 4. Display Context Is Input Data with Clear Provenance

**Presentation context** is not the same as **business context**. It describes how to view data, not whether a transaction is permitted to occur.

| Attribute | Meaning | Valid Source | What to Avoid |
| --- | --- | --- | --- |
| **`locale`** | Language and formatting conventions | Account preferences or supported choice from `Accept-Language` | Letting locale alter the actual amount or currency |
| **`timeZone`** | Time zone for converting instants to viewer time | User preferences, session config, validated selection | Implicitly using the server's time zone |
| **`density / channel`** | Short vs. detailed strings; web/CLI/email | Route or communication channel context | Passing UI dimensions into the use case |
| **`audience`** | Public vs. internal display context | Permissions verified by application, data publication policy | Trusting a self-asserted role in query parameters |
| **`accessibility needs`** | Screen reader text, meaningful labels | UI settings | Using color/icons alone with no text |
| **`calendar / numbering`** | Calendar and numbering systems if supported | Defined locale policy | Assuming every user shares the same calendar and digits |

Have a **documented default** when user preferences are unknown—for example `vi-VN` and `Asia/Ho_Chi_Minh` for a product operating solely in Vietnam. That is a **product choice**, not an assumption that all Vietnamese speakers live in Vietnam or that everyone in Vietnam wants Vietnam time.

### Context Sources Must Be Controlled

- HTTP **`Accept-Language`** is a client language hint, not proof of country, time zone, or access rights.
- A time zone query parameter may be accepted under a contract, but the IANA time zone name must be validated and bounded; arbitrary strings can cause formatters to throw.
- A self-asserted **`isAdmin`** header or body field cannot authorize viewing sensitive data.
- When a user has stored preferences, define a clear precedence order among saved profile, current selection, and system defaults.

The presenter can accept a **normalized context** from the adapter and focus purely on formatting. Parsing weighted `Accept-Language` headers, validating the principal, and blocking malicious input belong to the transport layer.

## 5. Domain and Response Model: Keep Data Structured, Unformatted

The code examples use TypeScript (ES2020+ for `BigInt`) and standard `Intl` APIs. In real implementations, each block shows its logical file path and should be placed in a project with appropriate build, runtime, and type-checking configuration.

### 5.1. `MoneyVnd` Value Object

In this example, money is stored as **integer VND units** with no fractional cents. The domain guards the value and carries no language metadata:

~~~typescript
// domain/MoneyVnd.ts
export class MoneyVnd {
  constructor(public readonly units: bigint) {
    if (units < 0n) {
      throw new Error("NEGATIVE_MONEY");
    }
    Object.freeze(this);
  }

  plus(other: MoneyVnd): MoneyVnd {
    return new MoneyVnd(this.units + other.units);
  }
}
~~~

`MoneyVnd(2500000n)` is the **monetary truth**, whereas `"2.500.000 ₫"` or an `en-US` representation is a **display form**. Using `BigInt` avoids silently rounding integers beyond JavaScript `Number`'s safe range; never convert `BigInt` to `Number` just to feed a formatter.

When handling multiple currencies, the domain should have a value object carrying both **amount and currency** (with a defined minor-unit/scale convention), instead of letting the presenter infer currency from locale. Locale changes only **how it is displayed**; it **never** turns 100 USD into VND.

### 5.2. Use Case Supplies Data, Not Translations

~~~typescript
// application/ShowOrderDetail.ts
import { MoneyVnd } from "../domain/MoneyVnd";

export type OrderState =
  | "AWAITING_PAYMENT"
  | "PAID"
  | "CANCELLED";

export type OrderSnapshot = Readonly<{
  id: string;
  ownerId: string;
  createdAtEpochMs: number;
  total: MoneyVnd;
  state: OrderState;
}>;

export type ShowOrderInput = Readonly<{
  orderId: string;
  actorId: string;
}>;

export type ShowOrderResult =
  | Readonly<{
      kind: "FOUND";
      data: {
        id: string;
        createdAtEpochMs: number;
        total: MoneyVnd;
        state: OrderState;
      };
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: "ORDER_NOT_FOUND" | "FORBIDDEN";
    }>;

export interface OrderReader {
  findById(id: string): Promise<OrderSnapshot | null>;
}

export interface ShowOrderInputBoundary {
  execute(input: ShowOrderInput): Promise<ShowOrderResult>;
}

export class ShowOrderDetail implements ShowOrderInputBoundary {
  constructor(private readonly orders: OrderReader) {}

  async execute(input: ShowOrderInput): Promise<ShowOrderResult> {
    const order = await this.orders.findById(input.orderId);
    if (!order) {
      return { kind: "REJECTED", reason: "ORDER_NOT_FOUND" };
    }
    if (order.ownerId !== input.actorId) {
      return { kind: "REJECTED", reason: "FORBIDDEN" };
    }

    return {
      kind: "FOUND",
      data: {
        id: order.id,
        createdAtEpochMs: order.createdAtEpochMs,
        total: order.total,
        state: order.state
      }
    };
  }
}
~~~

Deliberate decisions:

1. The use case takes a **verified `actorId`** from the input adapter and decides whether viewing the order is permitted.
2. **`createdAtEpochMs`** is an instant expressed in milliseconds from the UTC Unix epoch, not a localized date/time string.
3. **`total`** remains a `MoneyVnd`, not a string with thousands separators.
4. **`state`** is a business code with stable meaning, independent of translations.
5. The application result **omits `ownerId`** because it does not need to be exposed to the presenter.
6. The use case imports no `Intl`, HTTP status codes, JSON responses, or React/Vue components.

This is a simple read use case; for sensitive data, a production system must enforce authorization, exportable fields, and record consistency per business rules. A presenter must never receive every entity field and decide access rights at the last moment.

## 6. Presenter Formats by Context Without Altering the Result

We use two locales and three time zones **supported in this example**. In an international product, the supported list may be larger, always paired with a clear fallback strategy and verified locale/ICU data in the runtime.

### 6.1. Context and Translated Labels

~~~typescript
// adapters/presentation/PresentationContext.ts
export type DisplayLocale = "vi-VN" | "en-US";
export type DisplayTimeZone =
  | "UTC"
  | "Asia/Ho_Chi_Minh"
  | "America/Los_Angeles";
export type DisplayDensity = "compact" | "detail";

export type PresentationContext = Readonly<{
  locale: DisplayLocale;
  timeZone: DisplayTimeZone;
  density: DisplayDensity;
}>;
~~~

~~~typescript
// adapters/presentation/OrderLabels.ts
import type {
  OrderState
} from "../../application/ShowOrderDetail";
import type { DisplayLocale }
  from "./PresentationContext";

export type PublicErrorCode = "ORDER_NOT_FOUND";

type CopySet = Readonly<{
  status: Readonly<Record<OrderState, string>>;
  hint: Readonly<Record<OrderState, string>>;
  errors: Readonly<Record<PublicErrorCode, string>>;
}>;

export const COPY: Readonly<Record<DisplayLocale, CopySet>> = {
  "vi-VN": {
    status: {
      AWAITING_PAYMENT: "Chờ thanh toán",
      PAID: "Đã thanh toán",
      CANCELLED: "Đã hủy"
    },
    hint: {
      AWAITING_PAYMENT: "Đơn hàng đang chờ hoàn tất thanh toán.",
      PAID: "Khoản thanh toán đã được ghi nhận.",
      CANCELLED: "Đơn hàng này đã được hủy."
    },
    errors: {
      ORDER_NOT_FOUND: "Không tìm thấy đơn hàng."
    }
  },
  "en-US": {
    status: {
      AWAITING_PAYMENT: "Awaiting payment",
      PAID: "Paid",
      CANCELLED: "Cancelled"
    },
    hint: {
      AWAITING_PAYMENT: "This order is awaiting payment.",
      PAID: "Payment has been recorded.",
      CANCELLED: "This order has been cancelled."
    },
    errors: {
      ORDER_NOT_FOUND: "Order not found."
    }
  }
};
~~~

Labels live in a **catalog owned by the presentation layer**, not inside the entity or business enum. Using `Record<OrderState, string>` lets TypeScript remind us to update translations whenever a new status is added (for unknown runtime values from outside, adapter validation is still required).

**A label is not a business decision.** A presenter can explain `"Chờ thanh toán"`, yet it must not infer that this user is **allowed to pay right now** solely from `AWAITING_PAYMENT`. Displaying permitted action buttons must rely on capabilities/permissions supplied by the use case or enforced independently by the endpoint.

### 6.2. Date/Time and VND Formatters

~~~typescript
// adapters/presentation/OrderFormatters.ts
import { MoneyVnd } from "../../domain/MoneyVnd";
import type { PresentationContext }
  from "./PresentationContext";

export function formatOrderTime(
  epochMs: number,
  context: PresentationContext
): string {
  if (!Number.isSafeInteger(epochMs) ||
      !Number.isFinite(new Date(epochMs).getTime())) {
    throw new Error("INVALID_INSTANT");
  }

  const formatter = new Intl.DateTimeFormat(context.locale, {
    timeZone: context.timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23"
  });

  const localized = formatter.format(new Date(epochMs));

  // Detail view explicitly states the time zone to avoid misreading.
  return context.density === "detail"
    ? localized + " (" + context.timeZone + ")"
    : localized;
}

export function formatVnd(
  amount: MoneyVnd,
  context: PresentationContext
): string {
  return new Intl.NumberFormat(context.locale, {
    style: "currency",
    currency: "VND",
    currencyDisplay: "symbol",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0
  }).format(amount.units);
}
~~~

These two functions **do not modify the total amount or timestamp**. They only build display strings. Appending the time zone name in detail view is a simple UX choice; a real UI might use localized time zone labels or offset info.

`Intl.DateTimeFormat` applies time zone rules when converting an instant to a local calendar. `Intl.NumberFormat` formats currency symbols, spacing, and separators according to the locale. **Do not assume exact output strings across every ICU/CLDR environment**; in particular, non-breaking spaces or different currency glyphs may appear depending on locale data.

### 6.3. Presenter Building an HTTP View Model

~~~typescript
// adapters/http/ShowOrderHttpPresenter.ts
import type {
  ShowOrderResult
} from "../../application/ShowOrderDetail";
import type {
  PresentationContext
} from "../presentation/PresentationContext";
import { COPY } from "../presentation/OrderLabels";
import {
  formatOrderTime, formatVnd
} from "../presentation/OrderFormatters";

export type HttpView = Readonly<{
  status: number;
  body: unknown;
}>;

export class ShowOrderHttpPresenter {
  constructor(
    private readonly context: PresentationContext
  ) {}

  toHttp(result: ShowOrderResult): HttpView {
    const copy = COPY[this.context.locale];

    if (result.kind === "REJECTED") {
      // Do not disclose whether another user's order exists.
      return {
        status: 404,
        body: {
          code: "ORDER_NOT_FOUND",
          message: copy.errors.ORDER_NOT_FOUND
        }
      };
    }

    const order = result.data;
    const amount = {
      value: order.total.units.toString(),
      currency: "VND",
      display: formatVnd(order.total, this.context)
    };

    const when = new Date(order.createdAtEpochMs);
    if (!Number.isFinite(when.getTime())) {
      throw new Error("INVALID_INSTANT");
    }

    return {
      status: 200,
      body: {
        orderId: order.id,
        createdAt: when.toISOString(),
        createdAtDisplay: formatOrderTime(
          order.createdAtEpochMs, this.context
        ),
        total: amount,
        status: {
          code: order.state,
          label: copy.status[order.state]
        },
        hint: this.context.density === "detail"
          ? copy.hint[order.state]
          : null
      }
    };
  }
}
~~~

In this response:

- **`createdAt`** is ISO 8601 UTC for machine consumption and time-zone independence.
- **`createdAtDisplay`** is the human-facing string in the user's locale and time zone.
- **`total.value`** is the integer VND as a string, preserving exact precision across JSON without coercing `BigInt` to JavaScript `Number`.
- **`total.currency`** is the actual currency code of the amount; the presenter never infers it from locale.
- **`total.display`** is the formatted string with symbol and locale-appropriate separators.
- **`status.code`** is the stable code, **`status.label`** is the translation; never reverse this by parsing the label to make business decisions.
- **`hint`** is a context-sensitive note; it grants no permissions and triggers no actions.

`BigInt` cannot be directly serialized by `JSON.stringify` in ordinary JSON structures. Therefore, the presenter **explicitly converts `BigInt` to a string** before returning the body to the HTTP adapter. Never return `MoneyVnd` or a domain object expecting the framework to guess the display format.

**Runtime guard:** if the database returns a status code outside `OrderState`, the data-restoring adapter must catch it rather than letting the presenter emit an `undefined` label. If a real use case can return a new status, update the contract and translations before publishing.

## 7. Controller Selects the Context and Wires the Presenter

A presenter should not directly read cookies, HTTP headers, or a singleton holding `currentUser`. The transport layer / preference-resolving components choose a **normalized `PresentationContext`** and pass it into the presenter.

~~~typescript
// adapters/http/SelectPresentationContext.ts
import type {
  DisplayLocale,
  DisplayTimeZone,
  PresentationContext
} from "../presentation/PresentationContext";

const supportedZones: readonly DisplayTimeZone[] = [
  "Asia/Ho_Chi_Minh",
  "America/Los_Angeles",
  "UTC"
];

export function selectContext(input: {
  preferredLocale?: string;
  preferredTimeZone?: string;
  density?: string;
}): PresentationContext {
  const locale: DisplayLocale =
    input.preferredLocale === "en-US"
      ? "en-US" : "vi-VN";

  const timeZone: DisplayTimeZone =
    supportedZones.includes(
      input.preferredTimeZone as DisplayTimeZone
    )
      ? input.preferredTimeZone as DisplayTimeZone
      : "Asia/Ho_Chi_Minh";

  return {
    locale,
    timeZone,
    density: input.density === "compact"
      ? "compact" : "detail"
  };
}
~~~

This is an **illustrative allowlist**. A global product should support all actually needed IANA time zones and validate them appropriately rather than hardcoding three options. If a user supplies an unrecognized time zone, policy may either return an input error or fall back safely; never silently shift times in a way that misleads users when the contract requires an exact time zone.

~~~typescript
// adapters/http/showOrderHandler.ts
import type {
  ShowOrderInputBoundary
} from "../../application/ShowOrderDetail";
import { selectContext } from "./SelectPresentationContext";
import { ShowOrderHttpPresenter }
  from "./ShowOrderHttpPresenter";

export async function showOrderHandler(
  request: {
    orderId: string;
    authenticatedActorId: string;
    preferredLocale?: string;
    preferredTimeZone?: string;
    density?: string;
  },
  useCase: ShowOrderInputBoundary
) {
  // Router/auth middleware must verify authenticatedActorId.
  const result = await useCase.execute({
    orderId: request.orderId,
    actorId: request.authenticatedActorId
  });

  const context = selectContext({
    preferredLocale: request.preferredLocale,
    preferredTimeZone: request.preferredTimeZone,
    density: request.density
  });

  return new ShowOrderHttpPresenter(context).toHttp(result);
}
~~~

This handler assumes parsing, validation, and authentication already occurred in router/middleware. The locale selection example is intentionally simple: it is **not** a full `Accept-Language` parser with quality values. Real projects should apply precedence among saved preferences, supported header matches, and an agreed fallback strategy.

If responses vary by language via `Accept-Language`, the HTTP layer must manage **`Vary: Accept-Language`** or another caching strategy; when responses depend on user/time zone, prevent shared caches from leaking data. **Personalized display data must never be publicly cached simply because the URL is the same.**

### One Dependency Direction, Many Presentation Surfaces

If a CLI is needed:

~~~typescript
// adapters/cli/OrderCliPresenter.ts
import type {
  ShowOrderResult
} from "../../application/ShowOrderDetail";
import type {
  PresentationContext
} from "../presentation/PresentationContext";
import { COPY } from "../presentation/OrderLabels";
import {
  formatOrderTime, formatVnd
} from "../presentation/OrderFormatters";

export function toCliText(
  result: ShowOrderResult,
  context: PresentationContext
): string {
  if (result.kind === "REJECTED") {
    return COPY[context.locale].errors.ORDER_NOT_FOUND;
  }

  return [
    result.data.id,
    COPY[context.locale].status[result.data.state],
    formatVnd(result.data.total, context),
    formatOrderTime(result.data.createdAtEpochMs, context)
  ].join(" | ");
}
~~~

The same `ShowOrderDetail` use case and pure formatters can serve HTTP and CLI without modifying the domain. Each channel's presenter remains free to choose a different output structure for its medium.

## 8. Time: Instants, Calendar Dates, and Time Zones Are Not Interchangeable

Time is a common source of bugs in presenters. Understand **what the underlying value represents** before formatting it.

### 8.1. An Instant Is a Single Point in Time

An order's `createdAt` is typically an **instant**: a point on the timeline, such as `2026-01-15T02:30:00.000Z`. When the presenter formats it:

~~~text
UTC instant: 2026-01-15T02:30:00.000Z
Asia/Ho_Chi_Minh: 2026-01-15 09:30
America/Los_Angeles: 2026-01-14 18:30
~~~

Preserve the **instant value** in domain/application; displaying it in a time zone does not turn the instant into different data. Nor should the **running server's** time zone be used as a surprising default.

### 8.2. Date-Only Values Are Not Instants

A birth date **`2000-04-20`**, a holiday **`2027-01-01`**, or a local-calendar due date may be a **calendar date**. Forcing it to "midnight UTC" and shifting it to the viewer's time zone can roll the displayed date back to the previous day.

For date-only data, model an explicit calendar date type or domain-validated ISO date string. Convert to an instant only when the **time zone + time-of-day** rule is defined.

### 8.3. An Offset Does Not Replace a Time Zone

An offset such as **`UTC+07:00`** describes a shift at one moment; an IANA time zone such as **`America/Los_Angeles`** captures historical offset changes and daylight saving rules. Do not hardcode `"Los Angeles = UTC-8"` year-round.

For future scheduled appointments, the business rule is sometimes "9:00 AM every Monday in local time". That is a **recurrence rule** that must be modeled carefully, not merely a presenter shifting an instant.

### 8.4. Daylight Saving Time Ambiguity

In some time zones, clocks skip an hour (a local time **never occurs**) or repeat an hour (a local time **occurs twice**). If a client sends `"01:30"` without a date, time zone, offset, or disambiguation rule, the presenter **cannot** pick the right instant on its own.

What to do:

- Place timestamp interpretation rules in the appropriate **input contract / use case**.
- Store underlying data with clear semantics: an instant for past events, local date-time + time zone when policy is local-calendar based.
- The presenter only formats a settled value and never silently alters scheduling policy.

### 8.5. Ensure Enough Context Is Displayed

In detailed UIs for appointments or time-sensitive transactions, display the **time zone or region name** alongside local time. Showing only `"09:30"` can confuse users across regions.

Relative formats like `"5 minutes ago"` depend on the **current time**. If relative time is needed, the presenter should accept an injected clock/`now` or deterministic reference value so tests do not flake on wall-clock time; after a while, the UI also needs a strategy to refresh relative labels.

## 9. Currency: Meaning and Precision Before Display

A presenter may format currency strings by locale, but must never alter:

- The **currency unit** decided by the business.
- The **exact amount** computed by the domain/use case.
- **Business rounding rules** when taxes, discounts, exchange rates, or splits apply.

### 9.1. Locale Is Not Currency

An `en-US` user can perfectly well view an order in **VND**. The presenter should format VND using `en-US` conventions, not convert it to USD. Currency conversion requires **exchange rates and conversion policies** handled by the use case/domain, not separators in a formatter.

| Domain Data | Context | What the Presenter Does | What the Presenter Must Not Do |
| --- | --- | --- | --- |
| `2500000 VND` | `vi-VN` | Format digits and VND symbol per locale | Convert to USD |
| `2500000 VND` | `en-US` | Use `en-US` separators and symbol style | Change the numeric value or currency |
| `19.99 USD` in a cents model | `vi-VN` | Format with valid scale and USD symbol | Read 1999 cents as 1999 USD |
| Refund amount with `PENDING` status | Any locale | Format the published amount | Claim `"refunded"` before confirmation |

### 9.2. Why Avoid `Number` for Large Monetary Values?

JavaScript `Number` guarantees exact integers only between **`Number.MIN_SAFE_INTEGER` and `Number.MAX_SAFE_INTEGER`**. For money stored as integers—especially across JSON or databases—coercing a large integer to `Number` can silently drop digits.

In code:

~~~typescript
// Right: BigInt and decimal string at the JSON boundary.
const exactAmount = 2500000n;
const valueForJson = exactAmount.toString();

// Risk: Number can lose precision for large integers.
const unsafe = Number("9007199254740993");
~~~

If the use case needs to return an exact amount to clients, you can use:

~~~json
{
  "value": "2500000",
  "currency": "VND",
  "display": "..."
}
~~~

The **`display`** field is generated per locale and may vary. The **`value`/`currency`** fields represent the stable machine-readable amount per contract. Never parse `display` back to process payments, compute tax, or persist money.

### 9.3. Rounding Is a Two-Layer Decision

**Business:** is tax rounded per line item or on the subtotal? Does banking round half-up, half-even, or by another rule? Are fees tracked in cents or sub-cents? These decisions affect **real money** and must be defined in the domain/use case.

**Presentation:** how many decimal places does the screen show, and how is the currency symbol placed? The presenter may adjust **visual form**, but must never silently drop fractional value that the business relies on. For example, `MoneyVnd` in this lesson allows only integer VND; the formatter uses zero fraction digits because this model has no fractional part—not because every currency lacks fractions.

For USD/EUR/JPY/KWD and other currencies, handle **minor units and scale** according to the product's canonical model; never assume all currencies have two decimal places. When values are large or have many fractional digits, avoid converting exact amounts to `Number` purely for formatter convenience. Use a tested money/decimal library and an appropriate locale formatter.

## 10. Status Labels and Messages: Stable Codes, Contextual Wording

A business code like **`AWAITING_PAYMENT`** represents a relatively stable concept; a UI label can change with language, channel, and product tone.

~~~text
Business state: AWAITING_PAYMENT
vi-VN label: Chờ thanh toán
en-US label: Awaiting payment

Business state: CANCELLED
vi-VN label: Đã hủy
en-US label: Cancelled
~~~

The presenter should preserve the **stable code** alongside the label whenever the API contract requires client logic; clients must never branch on translated labels:

~~~typescript
// Wrong: using a translated label as a business condition.
if (response.status.label === "Đã thanh toán") {
  // ...
}
~~~

Instead:

~~~typescript
// Right: branching on the contracted code.
if (response.status.code === "PAID") {
  // Use only to pick display style; actions still require authorization.
}
~~~

**In particular:** never use an order status code as the **sole** condition to enable sensitive actions like `"Refund"`, `"Delete order"`, or `"Approve payment"`. The use case/authorization policy should expose appropriate capabilities, and the endpoint must verify permissions itself when the user performs the action.

### 10.1. Messages with Text or Just Error Codes?

Application might return:

~~~text
{ kind: REJECTED, reason: ORDER_NOT_FOUND }
~~~

The presenter maps it to:

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Không tìm thấy đơn hàng."
}
~~~

Switching to `en-US` changes `message` while keeping `code` intact. This lets you revise copy, length, phrasing, and accessibility support without touching business logic.

For parameterized errors such as `"You only have 2 days left to pay"`, the use case should return **typed parameters with explicit units**; the presenter formats and combines them via a translation catalog following the locale's pluralization rules. Avoid manual string concatenation when supporting languages with different word orders.

### 10.2. Do Not Leak Information via Messages

An internal code like `FORBIDDEN` may be presented as `ORDER_NOT_FOUND` to avoid confirming whether someone else's order exists when security policy requires it. However, **whether this user has view permission** must be decided inside the use case or authorization layer, not merely by hiding UI buttons.

Never send stack traces, SQL table names, tokens, private addresses, or provider exception text in public messages. Operational logs/metrics may record distinct error codes, provided sensitive data is redacted and retention policies are followed.

### 10.3. Context and Accessibility

A status communicated solely by **green/red color** or a standalone icon can be hard to understand for some users. The presenter/view model should supply full text or accessibility labels where needed; colors and icons are supplementary UI choices.

Error messages should appear in a consistent language, structured for screen readers, without locking into Vietnamese word order when translated into other languages. For times and currency, screen readers may need spoken-friendly strings separate from visual text; that is a presentation responsibility, not a domain one.

## 11. Testing the Presenter Across a Matrix of Locale, Time Zone, and Outcomes

Presenters usually contain little complex business logic, yet they are prone to **boundary bugs**: wrong time zones, truncated monetary precision, untranslated statuses, leaked fields, or crashes on invalid locale configs.

### 11.1. Testing Deterministic Formatters

~~~typescript
// adapters/presentation/OrderFormatters.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { MoneyVnd } from "../../domain/MoneyVnd";
import {
  formatOrderTime,
  formatVnd
} from "./OrderFormatters";
import type { PresentationContext }
  from "./PresentationContext";

const vietnam: PresentationContext = {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
  density: "detail"
};

test("converts instant to local time without changing underlying data", () => {
  const epochMs = Date.parse("2026-01-15T02:30:00.000Z");
  const rendered = formatOrderTime(epochMs, vietnam);

  assert.match(rendered, /09:30/);
  assert.ok(rendered.includes("Asia/Ho_Chi_Minh"));
  assert.equal(
    new Date(epochMs).toISOString(),
    "2026-01-15T02:30:00.000Z"
  );
});

test("different locale changes display without changing money", () => {
  const money = new MoneyVnd(2_500_000n);
  const vietnamText = formatVnd(money, vietnam);
  const englishText = formatVnd(money, {
    locale: "en-US",
    timeZone: "America/Los_Angeles",
    density: "compact"
  });

  assert.ok(vietnamText.length > 0);
  assert.ok(englishText.length > 0);
  assert.equal(money.units, 2_500_000n);
});

test("invalid instant is rejected", () => {
  assert.throws(
    () => formatOrderTime(Number.NaN, vietnam),
    /INVALID_INSTANT/
  );
});
~~~

These tests intentionally avoid hardcoding the entire currency string including whitespace and symbols, because ICU/CLDR environments can differ. In a **controlled deployment environment**, add snapshot/golden tests for exact display strings committed by the product.

For date/time tests, you can use **`Intl.DateTimeFormat.formatToParts`** or fixtures on a standardized runtime to verify year/month/day/hour parts independently of locale separator ordering. When testing time-zone differences, pick a UTC instant near a day boundary to catch accidental fallback to a default time zone.

### 11.2. Testing the Presenter with an Application Result

~~~typescript
// adapters/http/ShowOrderHttpPresenter.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { MoneyVnd } from "../../domain/MoneyVnd";
import { ShowOrderHttpPresenter }
  from "./ShowOrderHttpPresenter";

const presenter = new ShowOrderHttpPresenter({
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
  density: "detail"
});

test("returns stable code and Vietnamese label", () => {
  const response = presenter.toHttp({
    kind: "FOUND",
    data: {
      id: "O-17",
      createdAtEpochMs: Date.parse(
        "2026-01-15T02:30:00.000Z"
      ),
      total: new MoneyVnd(2_500_000n),
      state: "AWAITING_PAYMENT"
    }
  });

  assert.equal(response.status, 200);
  assert.deepEqual(
    (response.body as any).status,
    {
      code: "AWAITING_PAYMENT",
      label: "Chờ thanh toán"
    }
  );
  assert.equal(
    (response.body as any).total.value,
    "2500000"
  );
  assert.equal(
    (response.body as any).total.currency,
    "VND"
  );
  assert.equal(
    (response.body as any).createdAt,
    "2026-01-15T02:30:00.000Z"
  );
});

test("does not reveal another user's order", () => {
  const response = presenter.toHttp({
    kind: "REJECTED",
    reason: "FORBIDDEN"
  });

  assert.deepEqual(response, {
    status: 404,
    body: {
      code: "ORDER_NOT_FOUND",
      message: "Không tìm thấy đơn hàng."
    }
  });
});
~~~

The test casts to `any` for brevity because `HttpView.body` is typed as `unknown`; in production code, define a **discriminated DTO type** or type guard for the response to avoid bypassing type checks. Presenter tests need no HTTP server, database connection, or framework context.

### 11.3. Recommended Test Matrix

| Scenario | Expected Outcome | Boundary Tested |
| --- | --- | --- |
| Same instant, `vi-VN` and `America/Los_Angeles` | Local hour/date matches time zone | Time formatter |
| Instant near UTC midnight | Calendar date may differ while ISO UTC stays identical | Time formatter |
| Unsupported time zone | Rejected or safely defaulted per contract before presenter | Context selector |
| Date-only value like birth date | Never shifted to another calendar day | Temporal data contract |
| Very large VND total | No digit loss from `Number` conversion | Money / formatter / DTO |
| Code `AWAITING_PAYMENT` with `vi-VN` | Label `"Chờ thanh toán"` | Localization catalog |
| Code `CANCELLED` with `en-US` | Label `"Cancelled"` | Localization catalog |
| Unknown status from corrupted data | Does not silently render `undefined`/wrong label | Persistence mapping and contract |
| `FORBIDDEN` and `NOT_FOUND` | Does not disclose order existence per policy | Presenter / error mapping |
| `compact` vs. `detail` | Strings/hints match detail level | Presenter context |
| Same data on web and CLI | Same business code, channel-specific format | Presenter adapters |
| Invalid `Accept-Language` header | Graceful fallback without random exceptions | Input adapter / context |
| Response for account A cached for B | No cross-user data leakage | HTTP integration / cache policy |

### 11.4. Unit Tests vs. Integration Tests

**Presenter unit tests** verify mapping from `ShowOrderResult` + `PresentationContext` to the view model. **HTTP integration tests** verify routing, middleware, content negotiation, `Vary`/`Cache-Control` headers, JSON serialization, and auth. **Use case tests** check permissions, statuses, and order lookup. **Repository integration tests** check converting amounts and timestamps between the database and the domain model.

Never rely on a presenter unit test to prove that the database stores money accurately or that users are authenticated. Each boundary needs test evidence matching its own responsibility.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Entity has `getFormattedTotal(locale)` | Domain coupled to UI requirements | Keep structured `Money`, format in presenter |
| Use case returns hardcoded Vietnamese messages | Cannot reuse across languages | Return error codes and meaningful parameters |
| Presenter queries DB for latest status | Logic, permissions, and data scattered | Use case supplies complete response model |
| Formatting every request with server time zone | Users in other zones see wrong date/time | Context supplies explicitly chosen time zone |
| Turning birth date into UTC midnight | Date shifts backward on time zone conversion | Keep date-only values as calendar dates |
| Changing currency based on locale | Monetary amount altered without policy | Currency is domain data; locale only formats |
| Casting `BigInt` to `Number` before formatting | Risk of losing digits | Formatter supporting exact types / proper money library |
| Concatenating translated strings with arbitrary parameters | Hard to adapt grammar, plurals, word order | Typed parameterized localization catalog |
| Checking authorization in presenter by hiding buttons | API can still be called illegitimately | Use case/policy enforces authorization |
| Returning stack traces/SQL errors in messages | Information leakage | Public error codes, controlled logs/traces |
| Branching state transitions on translated labels | Updating translations breaks logic | Use stable status codes |
| Hardcoding one `Intl` snapshot across all environments | Tests fail under different locale data | Standardize ICU/CLDR and test by contract |
| Singleton presenter holding mutable response | Data mixed across concurrent requests | Pure presenter or request scope |

### Do Not Turn the Presenter into a "God Object"

A presenter can contain substantial formatting logic; that is fine when it is **representation** logic. However, if one presenter simultaneously:

1. Calls a payment provider to calculate fees.
2. Checks whether an order is eligible for a refund.
3. Updates the database.
4. Translates messages into three languages.
5. Builds the JSON response.

then at least the first three responsibilities are in the wrong place. Translating messages, shaping JSON, and formatting money/dates are presentation tasks; fetching data and mutating state must flow through use cases and appropriate output ports.

## 13. When Is an Output Boundary Interface Needed?

Classic Clean Architecture often describes an **interactor calling an output boundary interface** implemented by the presenter. For example:

~~~typescript
// application/ShowOrderOutputBoundary.ts
import type { ShowOrderResult } from "./ShowOrderDetail";

export interface ShowOrderOutputBoundary {
  present(result: ShowOrderResult): void;
}
~~~

The interactor can receive this interface in its constructor and call `present` upon completion. An adapter implements the interface, using the presentation context to produce a view model. **Imports** still point from adapter to application; the interactor knows only the interface.

Yet this is **not the only valid path**. In a straightforward use case, the interactor returns a **pure application result** and the controller calls the presenter afterward, as in our main example. This still honors the Dependency Rule. Choose an interface when it brings real value: multiple presenters, complex output interactions, codebase conventions, or spy-based testing needs.

**Do not confuse a presenter's output boundary with an outbound gateway port** calling an external service. `ShippingRateGateway` supplies rates so the use case can decide; `ShowOrderOutputBoundary` receives an already-decided result for presentation. Sharing the word "output" does not give them the same responsibility.

### Dividing Work Between Presenter and UI Components

The presenter can return a **view model** containing formatted amounts, status labels, and messages. UI components handle layout, fonts, colors, icons, interactions, accessibility behavior, and responsive layout. In client-rendered apps, formatting can happen in a frontend presenter/view-model mapper instead of the backend; still keep the boundary separate from use case/domain.

If a public API serves many clients, decide whether to return both **machine-readable data** and **display data**, or only machine-readable data for clients to format themselves. That choice depends on authorization contracts, caching, locales, and translation synchronization across clients; no single answer fits every system.

## 14. Process for Designing a Presenter for a New Feature

1. **Clarify business facts:** raw amounts, currency, statuses, timestamps, and what data the use case may expose.
2. **Define the application result:** meaningful types, stable error codes, free of HTTP DTOs or localized strings unless required by policy.
3. **Lock down the presentation context:** locale, time zone, display density/channel, precedence, and fallbacks; identify trusted preference sources.
4. **Pick dedicated formatters:** dates/times, money, quantities, percentages; use APIs/libraries preserving required precision and locale rules.
5. **Create a label/message catalog:** map business codes to translations, controlling changes and handling unsupported codes.
6. **Build the view model:** pick exposed fields, stable codes, and display strings; avoid serializing entities directly.
7. **Protect data/transport:** omit sensitive fields, prevent HTML injection in renderers, configure caching/`Vary` properly.
8. **Wire the presenter in interface adapters / composition root:** never import it into the domain. If stateful, scope it to the request.
9. **Test:** locale/time-zone matrix, exact money values, errors and translations, HTTP mapping, integration with real runtime/ICU.
10. **Verify independent changeability:** try changing language, time zone, web to CLI, and API shape; confirm business rules need no edits.

## 15. Practice Exercise: Presenting an Invoice and Payment Due Date

An invoice management app needs to display:

~~~text
invoiceId: INV-204
amountMinorUnits: 129999 (in cents)
currency: USD
issuedAt: 2026-03-08T06:30:00.000Z
dueDate: 2026-03-31 (calendar date)
status: PAYMENT_PENDING
~~~

User A selects `en-US` / `America/Los_Angeles` on a detailed UI. User B selects `vi-VN` / `Asia/Ho_Chi_Minh` on a compact mobile UI.

**Tasks:**

1. Identify which data belongs to domain facts, application result, presentation context, and view model.
2. Explain why **`issuedAt`** must shift by time zone, whereas **`dueDate`** may need to remain a calendar date without shifting across UTC midnight.
3. Design a `Money` value object holding `amountMinorUnits` and `currency`; specify how to format USD **at the right scale** without dropping cents.
4. Design a presenter returning `statusCode = PAYMENT_PENDING` alongside English/Vietnamese labels; do not use the label to decide whether the user may pay.
5. Propose messages for `INVOICE_NOT_FOUND`, `PAYMENT_PENDING`, and `PROVIDER_UNAVAILABLE` without leaking technical details.
6. List test cases covering local day boundaries, daylight saving time in Los Angeles, decimal currency amounts, and untranslated statuses.
7. If the backend returns display strings based on `Accept-Language`, propose appropriate caching and `Vary` rules to avoid serving the wrong language or leaking invoices between two users.

### Reference Solution Outline

**`Money`** holds `129999` USD cents as an exact value, equivalent to **`1299.99 USD`** before formatting; formatting never needs to—and must not—alter the monetary amount. **`issuedAt`** is an instant: format it in the viewer's time zone. **`dueDate`** is a calendar date; do not convert time zones if policy refers purely to a calendar date. **`PAYMENT_PENDING`** is a business-meaningful code; the presenter generates `"Pending payment"` or `"Chờ thanh toán"` depending on locale.

The application provides the invoice ID, monetary value with unit/scale, `issuedAt`, `dueDate`, and status after verifying access. The presenter builds a distinct view model per context. The HTTP adapter enforces authentication, per-user/per-language caching, HTTP statuses, and appropriate public payloads. Whether the user is allowed to execute a payment is a separate business question, never inferred solely from translated labels or statuses.

## Key Takeaways

**A presenter transforms business data and outcomes into a viewer-appropriate representation; it creates no new business truth.** The domain owns monetary values, timestamps, and statuses; the use case decides access rights and outcomes; the presenter selects language, time zone, separators, labels, and contextual messages. Keeping **machine-readable values and display strings separate**, formatting accurately, and controlling exposed data lets a system change UI, locale, time zone, or framework without rewriting business policy—true to the **Dependency Rule** of Clean Architecture.
