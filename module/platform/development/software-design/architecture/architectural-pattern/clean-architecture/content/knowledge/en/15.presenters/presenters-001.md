# The Role of the Presenter in Turning Application Results into Display Data

Imagine an invoice management system with an "Invoice Details" screen. Users need to see the invoice number, total amount, issue date, payment due date, and easy-to-understand statuses such as **"Unpaid"**, **"Paid"**, or **"Overdue"**. The same data may be viewed on a Vietnamese web app, an English mobile app, or exported as text via a CLI.

A hasty design often has the use case directly return HTML, currency strings with the `₫` symbol, date formats like `"10/12/2026"`, or HTTP status codes. This approach makes **application policy depend on presentation**: changing the language, time zone, UI technology, or interface style can force changes to the use case. Conversely, if the frontend has to calculate whether an invoice is overdue on its own, domain logic becomes scattered across every display surface.

A **Presenter** is a component belonging to the **Interface Adapters** layer that receives a result determined by the use case according to a contract, and then **transforms it into a view model or display data suited to a specific channel**. It can select labels, format dates and times, represent currency, generate user-facing messages, and group visual status cues. A presenter **should not make new business decisions**, query a repository on its own, or know ORM/SDK details.

In **Clean Architecture**, the domain owns invariants and operations; the use case coordinates the goal and produces neutral result data; input/output boundaries describe the contract; the presenter converts the output into data serving the view; the controller/adapter receives requests and handles the protocol; and the composition root wires the components together. The **Dependency Rule** ensures inner rings do not import React, Express, template libraries, HTML/CSS, or UI providers.

This lesson belongs to the **Presenter** chapter, with the following objectives:

- Explain what a presenter is and its position between **use case output** and **view/view model**.
- Distinguish **domain model**, **application output DTO**, **view model**, **view**, **controller**, and **serializer**.
- Identify what belongs to **business policy** and what is purely a **presentation decision**.
- Design pure presenters that hold no shared request state, can be invoked from web/CLI, and can be tested independently.
- Practice with the `GetInvoiceDetail` example, integer VND invoices, Vietnamese/English labels, time zones, and error messages.
- Compare two common ways of wiring a presenter: **interactor calling an output boundary** and **controller passing the use case result to a presenter**.
- Handle issues around formatting large monetary amounts, dates/times, i18n, XSS, sensitive data, accessibility, and UI changes.

## 1. Why Do We Need a Presenter Instead of Returning Domain Data Directly?

Suppose the business object contains the following data:

~~~text
invoiceId = "INV-2042"
status = "ISSUED"
amountVnd = 1250000
issuedAtEpochMs = 1796842800000
dueAtEpochMs = 1797706800000
isOverdue = false
~~~

This data is meaningful to the application. However, the user screen also needs:

~~~text
Title: "Hóa đơn INV-2042"
Total amount: "1.250.000 ₫" (according to Vietnamese locale)
Status: "Chưa thanh toán"
Issued date: date/time formatted according to the viewer's time zone
Due date: date/time formatted according to the viewer's time zone
Status display tone: neutral
~~~

Monetary values, statuses, and timestamps do not inherently carry decisions about **which language to write labels in, which separators to use, or which status color hint to pick**. If the use case makes those decisions itself, it becomes coupled to display requirements.

If instead the **view** computes `isOverdue = Date.now() > dueAt`, the UI now owns a domain rule. The web client might use the browser's clock while the CLI uses the server's clock; the two channels could produce different results. The use case/domain must decide **whether it is overdue or not** based on policy and a defined clock source; the presenter only decides **how to state and display** that fact.

### 1.1. Three Representations, Three Reasons to Change

| Representation | Example | Reason to Change |
| --- | --- | --- |
| **Domain state / business fact** | `status = "ISSUED"`, `isOverdue = true`. | Payment rules, overdue cutoff, invoice lifecycle. |
| **Application output DTO** | `{ ok: true, amountVnd: "1250000", ... }`. | Use case data contract, information callers need, application errors. |
| **View model created by presenter** | `{ statusText: "Overdue", statusTone: "warning", amountText: "1.250.000 ₫" }`. | Language, formatting, UI design, readability. |

You do not always need **three separate classes**. A plain immutable object can suffice for a DTO. What matters is that **the three responsibilities are not mixed** and UI changes do not leak back into policy.

### 1.2. A Presenter Is a Boundary with Measurable Benefits

A sound design allows you to:

- Add an English UI **without modifying** `Invoice.isOverdueAt()` or `GetInvoiceDetail`.
- Switch frameworks from React to Vue without changing repositories or the domain.
- Unit test overdue rules with a fake clock, without rendering the DOM.
- Test locales and label rendering using fixed application data, without needing a database.
- Prevent ORM proxies, SDK responses, or sensitive user information from leaking into the view.
- Have one clear place to change label wording, currency formatting, and error display.

## 2. Where the Presenter Sits in Clean Architecture

In a common model, the execution flow is:

~~~mermaid
flowchart LR
    UI["View / UI"]
    CTRL["Input Adapter / Controller"]
    IB["Input Boundary"]
    UC["Use Case / Interactor"]
    DOM["Domain"]
    PORT["Output Port"]
    DB["Persistence Adapter"]
    PRES["Presenter"]
    VM["View Model"]

    UI --> CTRL
    CTRL --> IB
    IB --> UC
    UC --> DOM
    UC --> PORT
    DB -. "implements" .-> PORT
    UC -. "Application result" .-> PRES
    PRES --> VM
    VM --> UI
~~~

**This diagram emphasizes interaction and data flow**; not every arrow should be interpreted as a source-code import direction. From a source-code perspective, `GetInvoiceDetail` only depends on the domain and inner-ring ports; the presenter lives in an outer ring, so it **can import the use case result type**. If the interactor invokes the presenter through an **output boundary interface**, that interface lives on the inside; the use case only knows the interface and does not import the concrete presenter.

### 2.1. Detailed Responsibility Table

| Component | Question It Answers | Should Not Own |
| --- | --- | --- |
| **Entity/Domain** | Is the invoice overdue? Can it be paid? | The string `"Overdue"`, CSS classes, browser-based date formatting. |
| **Use case** | Who is allowed to view the invoice, what must be read, what is the application result/error? | `res.status(404)`, HTML templates, hardcoded locales. |
| **Input controller** | Where does the ID come from, how is the actor authenticated, how is the use case invoked? | Overdue rules, monetary calculations, or label selection. |
| **Presenter** | How do we turn the result into labels, formatted values, and a view model? | Database queries, authorization decisions, recalculating amounts. |
| **View** | How is the view model rendered and how are interactive events emitted? | Calling the ORM directly, duplicating domain rules. |
| **Output adapter** | How is data queried/saved and converted across technical types? | Formatting currency/HTML for user presentation. |
| **Composition root** | How are concrete adapters/presenters wired to the use case? | Payment rules or overdue policies. |

### 2.2. How Presenter, Serializer, and Template Differ

- **Serializer:** converts objects into JSON, protobuf, or another transport format. It may carry no presentation decisions.
- **Presenter:** selects the view model structure and presentation conventions such as labels, visual states, currency/date strings, and error messages.
- **Template/view:** turns the view model into HTML, terminal text, or concrete UI components.
- **Controller:** receives input/protocol requests, forwards them to the use case, and coordinates adapters; for HTTP, it may choose the HTTP status code based on the application result.

In a small application, a presenter might just be **a function mapping a result to a JSON response DTO**, or presentation may be simple enough for the controller to handle directly. Do not create an empty Presenter class merely to satisfy a diagram; extract one only when it helps **protect boundaries of change and testability**.

## 3. What Data Crosses the Output Boundary?

A good use case result expresses **what the application knows**, without yet choosing the final display representation:

| Field | Representation in Application Output | Should It Be Pre-formatted in the Use Case? |
| --- | --- | --- |
| Invoice ID | `invoiceId: string` | No translation needed. |
| Total amount | `amountVnd: string` (integer VND) | Do not add grouping separators or the `₫` symbol. |
| Status | `status: "ISSUED" \| "PAID" \| "VOID"` | Do not convert to `"Paid"`. |
| Overdue | `isOverdue: boolean` | **Yes** for the business decision on overdue; do not generate a warning CSS class. |
| Issue/due dates | `issuedAtEpochMs`, `dueAtEpochMs` | Do not convert to `"December 10"`. |
| Payment timestamp | `paidAtEpochMs: number \| null` | Do not prepend `"Paid at..."`. |
| Error | `code: "INVALID_INPUT" \| "NOT_FOUND"` | Do not force the use case to write Vietnamese/English messages. |

### 3.1. Output DTOs Should Not Be Live Entities

Wrong:

~~~ts
// Pushing the entire entity across the presentation boundary:
return { ok: true, invoice: ormInvoice };
~~~

An ORM entity may contain internal fields, lazy relations, or methods that trigger I/O. A domain entity may hold data that the view must not see. An output DTO should **select the fields to expose**, in a form with clearly defined units and serializability.

### 3.2. A View Model Is a Contract with the View, Not with the Database

A view model can contain:

~~~ts
type InvoiceReadyViewModel = Readonly<{
  kind: "ready";
  heading: string;
  amountText: string;
  issuedDateText: string;
  dueDateText: string;
  statusText: string;
  statusTone: "neutral" | "success" | "warning";
  attentionText: string | null;
}>;
~~~

Fields such as `statusTone` are **display hints**, not persisted business statuses. If the color palette changes tomorrow, the presenter/view can be updated without touching `Invoice.status`.

### 3.3. Units and Timestamps Must Be Specified Before Formatting

`amountVnd = "1250000"` must clearly mean **integer VND**, not 1,250,000 cents or 1,250,000 USD. `dueAtEpochMs` must clearly mean **Unix epoch milliseconds**, not seconds or a timezone-less string. A presenter can format data **only when the contract guarantees its semantics**; it should not guess the units returned by a database or SDK.

## 4. Running Example: The Invoice Detail Screen

The following rules are **assumptions for this lesson**, not payment regulations of a specific company:

1. An invoice has an owner, a positive integer total amount in VND, an issue date, and a payment due date.
2. The primary statuses are `ISSUED` (issued/unpaid), `PAID` (paid), and `VOID` (voided).
3. A `PAID` invoice must have a payment timestamp; `ISSUED` and `VOID` do not.
4. An invoice is considered **overdue** when its status is `ISSUED` and the current time is **greater than** `dueAtEpochMs` (at the exact due instant, it is not yet considered overdue).
5. Only the customer who owns the invoice may view its details in this use case. To avoid leaking IDs, nonexistent invoices and invoices belonging to other customers both return `NOT_FOUND`.
6. The application returns dates/times in epoch milliseconds, amounts as **integer strings**, statuses as stable codes, and an overdue flag.
7. The Vietnamese web presenter displays labels/units in `vi-VN` and the `Asia/Ho_Chi_Minh` time zone; another interface may use `en-US` and `UTC`.
8. There are no payment, editing, or email-sending operations in this read use case.

### 4.1. Business vs. Presentation Note

The difference between "on time" and "overdue" is **policy**: changing `>` to `>=` requires updating the domain and tests. The difference between **"Chưa thanh toán"** and **"Unpaid"** is **presentation**: changing the locale must not alter the amount, status, or access permissions.

## 5. Domain and Policy: Compute Truth, Not Labels

The domain can restore an `Invoice` from data already validated by an adapter. Domain concerns such as status, timestamps, and the overdue condition live on the entity:

~~~ts
// domain/invoice.ts
export type InvoiceStatus = "ISSUED" | "PAID" | "VOID";

export type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  amountVnd: bigint;
  status: InvoiceStatus;
  issuedAtEpochMs: number;
  dueAtEpochMs: number;
  paidAtEpochMs: number | null;
}>;

export class InvalidInvoice extends Error {}

export class Invoice {
  private constructor(private readonly data: InvoiceSnapshot) {}

  static restore(input: InvoiceSnapshot): Invoice {
    const maxDateMs = 8_640_000_000_000_000;
    const validInstant = (value: unknown): value is number =>
      typeof value === "number" &&
      Number.isSafeInteger(value) &&
      value >= 0 && value <= maxDateMs;

    if (!input ||
        typeof input.id !== "string" || !input.id.trim() ||
        typeof input.customerId !== "string" || !input.customerId.trim() ||
        typeof input.amountVnd !== "bigint" || input.amountVnd <= 0n ||
        !["ISSUED", "PAID", "VOID"].includes(input.status) ||
        !validInstant(input.issuedAtEpochMs) ||
        !validInstant(input.dueAtEpochMs) ||
        input.dueAtEpochMs < input.issuedAtEpochMs) {
      throw new InvalidInvoice("Invalid invoice snapshot");
    }

    if (input.status === "PAID") {
      if (!validInstant(input.paidAtEpochMs) ||
          input.paidAtEpochMs < input.issuedAtEpochMs) {
        throw new InvalidInvoice("Paid invoice is missing payment timestamp");
      }
    } else if (input.paidAtEpochMs !== null) {
      throw new InvalidInvoice("Unpaid/voided status must not have paidAt");
    }

    // Copy into private data: callers cannot mutate the input object to alter the entity.
    return new Invoice(Object.freeze({ ...input }));
  }

  get id(): string { return this.data.id; }
  get customerId(): string { return this.data.customerId; }
  get amountVnd(): bigint { return this.data.amountVnd; }
  get status(): InvoiceStatus { return this.data.status; }
  get issuedAtEpochMs(): number { return this.data.issuedAtEpochMs; }
  get dueAtEpochMs(): number { return this.data.dueAtEpochMs; }
  get paidAtEpochMs(): number | null { return this.data.paidAtEpochMs; }

  isOverdueAt(nowEpochMs: number): boolean {
    if (!Number.isSafeInteger(nowEpochMs) ||
        nowEpochMs < 0 || nowEpochMs > 8_640_000_000_000_000) {
      throw new InvalidInvoice("Invalid evaluation timestamp");
    }
    return this.data.status === "ISSUED" &&
           nowEpochMs > this.data.dueAtEpochMs;
  }
}
~~~

`Invoice.isOverdueAt()` only returns `true`/`false`, never `"Quá hạn"` or `"Overdue"`. Time zones do not change the comparison of two absolute instants in epoch ms; a time zone only determines how that same instant is displayed.

**Scope limit of this example:** statuses and time data are modeled simply. A real product might compute payment due dates by *local calendar date*, business days, or a contract time zone; in that case the domain needs appropriate data types and rules rather than pushing due-date calculations into the presenter.

### 5.1. Why Use `bigint` for Money?

For integer VND values, `bigint` preserves exact precision for large numbers. JavaScript `number` cannot accurately represent every integer greater than `Number.MAX_SAFE_INTEGER`. The domain can use a `MoneyVnd` Value Object instead of primitive `bigint` to encapsulate operations; this example only needs a valid money field to keep the focus on the presenter.

The application should not coerce the amount to `Number(...)` just to add grouping separators in the view. The presenter can use a formatting API that supports `bigint`, preserving every digit.

## 6. The Use Case Produces a Neutral Application Result

The use case's output ports read the invoice and current time. It knows nothing about HTTP routes, ORM proxies, or templates:

~~~ts
// application/invoice-ports.ts
import type { Invoice } from "../domain/invoice";

export interface InvoiceReader {
  findById(invoiceId: string): Promise<Invoice | null>;
}

export interface Clock {
  nowEpochMs(): number;
}
~~~

Input/output contract for `GetInvoiceDetail`:

~~~ts
// application/get-invoice-detail-contract.ts
import type { InvoiceStatus } from "../domain/invoice";

export type GetInvoiceDetailInput = Readonly<{
  invoiceId: string;
  actor: Readonly<{ customerId: string }>;
}>;

export type GetInvoiceDetailResult =
  | Readonly<{
      ok: true;
      invoiceId: string;
      amountVnd: string;
      currency: "VND";
      status: InvoiceStatus;
      isOverdue: boolean;
      issuedAtEpochMs: number;
      dueAtEpochMs: number;
      paidAtEpochMs: number | null;
    }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "NOT_FOUND";
    }>;

export interface GetInvoiceDetailInputBoundary {
  execute(input: GetInvoiceDetailInput): Promise<GetInvoiceDetailResult>;
}
~~~

Interactor:

~~~ts
// application/get-invoice-detail.ts
import type {
  GetInvoiceDetailInput, GetInvoiceDetailResult,
  GetInvoiceDetailInputBoundary,
} from "./get-invoice-detail-contract";
import type { InvoiceReader, Clock } from "./invoice-ports";

export class GetInvoiceDetail
  implements GetInvoiceDetailInputBoundary {
  constructor(
    private readonly invoices: InvoiceReader,
    private readonly clock: Clock,
  ) {}

  async execute(
    input: GetInvoiceDetailInput,
  ): Promise<GetInvoiceDetailResult> {
    if (!input ||
        typeof input.invoiceId !== "string" ||
        !input.invoiceId.trim() ||
        typeof input.actor?.customerId !== "string" ||
        !input.actor.customerId.trim()) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const invoice = await this.invoices.findById(input.invoiceId);
    if (invoice === null ||
        invoice.customerId !== input.actor.customerId) {
      // Do not reveal another customer's invoice.
      return { ok: false, code: "NOT_FOUND" };
    }

    return {
      ok: true,
      invoiceId: invoice.id,
      amountVnd: invoice.amountVnd.toString(),
      currency: "VND",
      status: invoice.status,
      isOverdue: invoice.isOverdueAt(this.clock.nowEpochMs()),
      issuedAtEpochMs: invoice.issuedAtEpochMs,
      dueAtEpochMs: invoice.dueAtEpochMs,
      paidAtEpochMs: invoice.paidAtEpochMs,
    };
  }
}
~~~

When the use case returns `GetInvoiceDetailResult`:

- **View permission** has already been checked against a trusted actor.
- **Overdue status** has been decided via domain behavior and the timestamp supplied by `Clock`.
- **Money** is passed as an integer string so no digits are lost during serialization.
- **Status** is a stable code without translations.
- **Timestamps** remain in epoch ms, before time-zone display rules are applied.
- **Errors** are application-meaningful codes, not yet turned into `404` or Vietnamese sentences.

**There is no `Intl.NumberFormat`, `DateTimeFormat`, `res.render`, CSS class, or React component in the use case.** The presenter can be replaced completely without touching this class, provided the output contract remains unchanged.

## 7. Design the View Model Before Writing the Presenter

What fields will the view need to render an invoice page? Avoid returning the raw `GetInvoiceDetailResult` and letting every component interpret status codes and format values itself.

A web view model can be a discriminated union:

~~~ts
// presentation/invoice-view-model.ts
export type InvoiceViewModel =
  | Readonly<{
      kind: "ready";
      heading: string;
      invoiceReference: string;
      amountLabel: string;
      amountText: string;
      statusText: string;
      statusTone: "neutral" | "warning" | "success";
      issuedLabel: string;
      issuedDateText: string;
      dueLabel: string;
      dueDateText: string;
      paidDateText: string | null;
      attentionText: string | null;
    }>
  | Readonly<{
      kind: "error";
      heading: string;
      description: string;
      errorCode: "INVALID_INPUT" | "NOT_FOUND";
    }>;
~~~

With this union, the view simply branches on `kind`. It does not need to know what `"ISSUED"` means, how thousands are grouped in VND, or which language to use for error messages.

### 7.1. Why Not Embed Raw HTML in the View Model?

Do not return:

~~~ts
{
  statusHtml: "<span class='red'>Quá hạn</span>",
  amountHtml: "<strong>1.250.000 ₫</strong>"
}
~~~

Putting raw HTML in the output can introduce XSS risks when data contains untrusted strings and couples the presenter to DOM/CSS details. A view model should generally carry **display strings** and **semantic tones/keys**; the template or UI component handles safe HTML rendering. If the application truly needs rich text, there must be a clear sanitization/escaping policy at the appropriate boundary.

### 7.2. Explicit Naming Reduces Duplicated Logic in the View

`amountText` makes clear that it is a formatted string; `amountVnd` makes clear that it is raw application data. `isOverdue` is a domain fact; `attentionText` is a presentation message. `statusTone` is a visual attribute, not a payment status.

Semantically clear names prevent confusion when the frontend team wants to change formatting without requiring the domain team to alter rules.

## 8. Web Presenter: Turning the Application Result into a View Model

We support two locales and two time zones in this example. This is a **presentation allowlist**; a real system may have a broader catalog but must define valid sources and fallbacks.

~~~ts
// presentation/invoice-web-presenter.ts
import type {
  GetInvoiceDetailResult,
} from "../application/get-invoice-detail-contract";
import type { InvoiceViewModel } from "./invoice-view-model";

export type UiLocale = "vi-VN" | "en-US";
export type UiTimeZone = "Asia/Ho_Chi_Minh" | "UTC";

export type InvoicePresentationOptions = Readonly<{
  locale: UiLocale;
  timeZone: UiTimeZone;
}>;

const copy = {
  "vi-VN": {
    invoice: "Hóa đơn",
    amount: "Tổng tiền",
    issued: "Ngày phát hành",
    due: "Hạn thanh toán",
    issuedStatus: "Chưa thanh toán",
    paidStatus: "Đã thanh toán",
    voidStatus: "Đã hủy",
    overdueStatus: "Quá hạn",
    overdueAttention: "Hóa đơn đã quá hạn thanh toán.",
    paidAt: "Đã thanh toán lúc",
    missingTitle: "Không tìm thấy hóa đơn",
    missingText: "Không có hóa đơn phù hợp để hiển thị.",
    invalidTitle: "Yêu cầu không hợp lệ",
    invalidText: "Hãy kiểm tra đường dẫn hóa đơn.",
  },
  "en-US": {
    invoice: "Invoice",
    amount: "Total amount",
    issued: "Issued",
    due: "Due",
    issuedStatus: "Unpaid",
    paidStatus: "Paid",
    voidStatus: "Voided",
    overdueStatus: "Overdue",
    overdueAttention: "This invoice is past its due date.",
    paidAt: "Paid at",
    missingTitle: "Invoice not found",
    missingText: "No matching invoice is available to display.",
    invalidTitle: "Invalid request",
    invalidText: "Check the invoice link and try again.",
  },
} as const;

function formatVnd(amountVnd: string, locale: UiLocale): string {
  // Application contract: non-negative integer string without grouping separators.
  if (!/^(0|[1-9][0-9]*)$/.test(amountVnd)) {
    throw new TypeError("Invalid application output money");
  }
  // Intl.NumberFormat supports bigint; do not coerce with Number(amountVnd).
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0,
  }).format(BigInt(amountVnd));
}

function dateFormatter(options: InvoicePresentationOptions) {
  return new Intl.DateTimeFormat(options.locale, {
    timeZone: options.timeZone,
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export class InvoiceWebPresenter {
  present(
    output: GetInvoiceDetailResult,
    options: InvoicePresentationOptions,
  ): InvoiceViewModel {
    // Options values must come from validated preferences/routes.
    if (!Object.prototype.hasOwnProperty.call(copy, options.locale) ||
        (options.timeZone !== "Asia/Ho_Chi_Minh" &&
         options.timeZone !== "UTC")) {
      throw new TypeError("Invalid presentation options");
    }
    const text = copy[options.locale];

    if (!output.ok) {
      if (output.code === "NOT_FOUND") {
        return {
          kind: "error",
          heading: text.missingTitle,
          description: text.missingText,
          errorCode: output.code,
        };
      }
      return {
        kind: "error",
        heading: text.invalidTitle,
        description: text.invalidText,
        errorCode: output.code,
      };
    }

    const fmtDate = dateFormatter(options);
    const statusText = output.isOverdue
      ? text.overdueStatus
      : output.status === "PAID"
        ? text.paidStatus
        : output.status === "VOID"
          ? text.voidStatus
          : text.issuedStatus;

    const statusTone = output.isOverdue
      ? "warning" as const
      : output.status === "PAID"
        ? "success" as const
        : "neutral" as const;

    const paidDateText = output.paidAtEpochMs === null
      ? null
      : text.paidAt + ": " +
        fmtDate.format(new Date(output.paidAtEpochMs));

    return {
      kind: "ready",
      heading: text.invoice + " " + output.invoiceId,
      invoiceReference: output.invoiceId,
      amountLabel: text.amount,
      amountText: formatVnd(output.amountVnd, options.locale),
      statusText,
      statusTone,
      issuedLabel: text.issued,
      issuedDateText: fmtDate.format(new Date(output.issuedAtEpochMs)),
      dueLabel: text.due,
      dueDateText: fmtDate.format(new Date(output.dueAtEpochMs)),
      paidDateText,
      attentionText: output.isOverdue ? text.overdueAttention : null,
    };
  }
}
~~~

### 8.1. What Is This Presenter Responsible For?

- Selecting translations based on a validated locale.
- Formatting **integer VND** and dates/times according to the display time zone.
- Turning `status` and `isOverdue` into a label, status tone, and attention message.
- Placing success/failure results into an **easy-to-render view model**.
- Never calling the database, clock, SDK, or mutating invoice state.

**Method purity:** the same `output` and `options` will produce the same view model values within the same configured locale/Intl environment. It does not depend on `Date.now()` or hidden mutable state. For date/money string snapshot tests to remain stable across environments, pin the locale, time zone, and ICU data/version at an appropriate test level.

### 8.2. Issues with Status Conditions and the Overdue Flag

The presenter uses `output.isOverdue` to choose the **"Overdue"** label instead of **"Unpaid"**. It **does not inspect** the due date itself or decide whether a `PAID` invoice can be overdue. The application guarantees the business truth. If someone replaces the `isOverdue` flag with `new Date() > dueAt` inside the presenter, policy becomes dependent on the display clock and can drift from the use case.

The `warning` or `success` tone belongs to presentation. If the UI uses that tone to **enable paying or voiding**, that is a design flaw: action permissions must be decided by a use case/authorization policy and re-verified on execution, not inferred from CSS classes or labels.

### 8.3. Formatting Techniques Should Not Lose Precision

`Intl.NumberFormat` can format `bigint` directly. Do not use:

~~~ts
// Risk of precision loss when the total amount is very large.
const amountText = Number(output.amountVnd).toLocaleString("vi-VN");
~~~

When using `Number(...)`, values beyond the safe integer range may be rounded before formatting. Monetary data must be normalized at the application boundary, and the presenter may only change the **visible representation**, not the numeric value itself.

## 9. Connecting the HTTP Controller, Presenter, and View

In the **use-case-returns-output-DTO** model, the controller calls the interactor, passes the result to the presenter, and hands the view model to the template. The use case does not need to know the concrete presenter.

~~~ts
// infrastructure/http/invoice-detail-route.ts (illustrative code)
import type {
  GetInvoiceDetailInputBoundary,
} from "../../application/get-invoice-detail-contract";
import {
  InvoiceWebPresenter,
  type UiLocale,
} from "../../presentation/invoice-web-presenter";

export function registerInvoiceDetailRoute(
  router: Router,
  useCase: GetInvoiceDetailInputBoundary,
  presenter: InvoiceWebPresenter,
): void {
  router.get(
    "/invoices/:invoiceId",
    requireAuthenticatedCustomer,
    async (req, res, next) => {
      try {
        const output = await useCase.execute({
          invoiceId: req.params.invoiceId,
          // Middleware has already authenticated the session/token.
          actor: { customerId: req.auth.customerId },
        });

        const locale: UiLocale =
          req.userPreferences?.locale === "en-US"
            ? "en-US" : "vi-VN";

        const vm = presenter.present(output, {
          locale,
          timeZone: "Asia/Ho_Chi_Minh",
        });

        const httpStatus = output.ok ? 200 :
          output.code === "NOT_FOUND" ? 404 : 400;

        // Template must escape text values by default.
        res.status(httpStatus).render("invoices/detail", { vm });
      } catch (error) {
        next(error); // Handle unexpected adapter/DB errors at the outermost layer.
      }
    },
  );
}
~~~

`Router`, `requireAuthenticatedCustomer`, `req.auth`, and `res.render` are hypothetical HTTP framework components; this is an example of **how wiring works**. A real HTTP adapter must authenticate and enforce access control before or inside the use case; `req.auth.customerId` must never come from a client-supplied body.

**A boundary to keep clear:** the controller maps application errors to **HTTP status codes** (404/400). The presenter maps those same errors to **viewer-facing headings and descriptions**. The two mappings serve different purposes and avoid forcing the application to depend on HTTP.

### 9.1. The View Receives a Display-Ready Model

An illustrative Nunjucks/EJS-style template:

~~~html
<!-- Conceptual code; template engine must escape dynamic text. -->
<article aria-labelledby="invoice-title">
  <h1 id="invoice-title"><!-- vm.heading (escaped) --></h1>
  <p><!-- vm.amountLabel -->: <!-- vm.amountText --></p>
  <p role="status"><!-- vm.statusText --></p>
  <p><!-- vm.issuedLabel -->: <!-- vm.issuedDateText --></p>
  <p><!-- vm.dueLabel -->: <!-- vm.dueDateText --></p>
  <!-- If vm.attentionText is not null, render the attention notice. -->
</article>
~~~

The view decides DOM order and CSS, but **never computes** amounts, time zones, or overdue policy. Do not concatenate HTML from `vm.heading` and insert it via `innerHTML`; the renderer must escape dynamic data or use safe text-node/component framework APIs.

### 9.2. A View Model Is Not Input Data for Updating the Domain

The formatted string `"1.250.000 ₫"` **should not** be sent back as the amount for a payment command. When a user acts, the controller builds a **new input DTO** with validated values/IDs; the payment use case must read the price/conditions from a trusted source and re-check policy.

A view model can become stale after rendering. That is a normal property of display data, not proof that application policy was committed at click time.

## 10. Same Output DTO, Multiple Presenters per Channel

With the same `GetInvoiceDetailResult`, a CLI can present plain text lines instead of a web view model. No text-building code needs to live in the use case.

~~~ts
// presentation/invoice-cli-presenter.ts
import type {
  GetInvoiceDetailResult,
} from "../application/get-invoice-detail-contract";

export class InvoiceCliPresenter {
  present(output: GetInvoiceDetailResult): string {
    if (!output.ok) {
      return output.code === "NOT_FOUND"
        ? "Invoice not found"
        : "Invalid invoice input";
    }

    // CLI uses a machine-readable format, without HTML/CSS strings.
    return [
      "Invoice: " + output.invoiceId,
      "Amount (VND): " + output.amountVnd,
      "Status: " + output.status,
      "Overdue: " + (output.isOverdue ? "yes" : "no"),
      "Due (epoch ms): " + output.dueAtEpochMs,
    ].join("\n");
  }
}
~~~

The CLI presenter intentionally prioritizes **tool readability**: keeping integer VND as a string and the due date in epoch ms. A human-facing CLI could use `Intl.NumberFormat` and `DateTimeFormat` just like the web, or reuse presentation formatters; that choice still does not touch the use case.

| Channel | What the Presenter May Produce | What Must Stay Invariant |
| --- | --- | --- |
| Vietnamese Web | View model with Vietnamese labels, VND formatting, HCMC dates. | View permission, underlying amount, overdue condition. |
| English Mobile | View model or response resource with English labels, user's time zone. | Same application output facts. |
| CLI/batch report | Plain text, CSV lines, or easily serializable objects. | Same meaning of status and amount. |
| Public JSON API | Stable resource DTO per API contract, possibly **without human formatting**. | Do not expose ORM/domain objects; same data semantics. |
| Unit test | No presenter needed or a fake presenter used. | Domain/application tested independently. |

**A presenter does not require a graphical UI.** Any step that converts an application result into a form consumed by a caller can play the role of presenter. However, do not label every mechanical serializer a separate Presenter class that must exist on its own; weigh the reasons to change.

### 10.1. Avoid a Single "Universal Presenter"

A `UniversalPresenter` class with hundreds of branches like `if (channel === "web")`, `if (channel === "cli")`, `if (language === "en")`, and `if (format === "csv")` usually has too many reasons to change.

You can split presenters by consumer and share **pure presentation-layer helpers** such as `MoneyVnd` formatting, translation lookup, or date normalization. Do not put these helpers into the domain if they only serve display formatting.

## 11. Two Valid Ways to Wire a Presenter in Clean Architecture

In real documentation and codebases, you will encounter two variants that both satisfy the Dependency Rule when arranged properly.

### 11.1. Variant A — Use Case Returns Output DTO, Adapter Calls Presenter

~~~text
HTTP/CLI Adapter
      |
      v
Input Boundary.execute(input)
      |
      v
GetInvoiceDetailResult
      |
      v
Web/CLI Presenter.present(output)
      |
      v
View Model / Text / API Resource
~~~

This is the variant used in the TypeScript example above. The controller depends on the input boundary and a concrete outer-ring presenter; the interactor **does not import the presenter**. It is simple and convenient for promises/async flows and multiple calling channels.

### 11.2. Variant B — Use Case Calls an Output Boundary / Presenter Interface

In the classic Clean Architecture diagram, the interactor can call an **output boundary** declared by the inner ring, while the outer-ring presenter implements that interface:

~~~ts
// application/get-invoice-output-boundary.ts
import type {
  GetInvoiceDetailResult,
} from "./get-invoice-detail-contract";

export interface InvoiceOutputBoundary {
  present(output: GetInvoiceDetailResult): void | Promise<void>;
}

// presentation/web-invoice-output-presenter.ts (sketch)
class WebInvoiceOutputPresenter implements InvoiceOutputBoundary {
  constructor(
    private readonly render: (vm: InvoiceViewModel) => void,
    private readonly mapper: InvoiceWebPresenter,
    private readonly options: InvoicePresentationOptions,
  ) {}

  present(output: GetInvoiceDetailResult): void {
    this.render(this.mapper.present(output, this.options));
  }
}
~~~

The interactor is then configured with `InvoiceOutputBoundary` and calls `await outputBoundary.present(result)` upon completion. **The interactor's import still points to an application-owned interface**, never importing `WebInvoiceOutputPresenter`. The composition root instantiates the concrete presenter and passes it through the boundary.

The main difference is **who initiates calling the presenter**:

| Aspect | Variant A: Return DTO | Variant B: Output Boundary |
| --- | --- | --- |
| Does the interactor return data directly? | Yes. | Possibly not; calls the `present` interface. |
| Who invokes the presenter? | Input adapter/controller. | Interactor via the output boundary. |
| Does the interactor import the concrete presenter? | No. | No; only imports the output interface. |
| Best suited for | Async CRUD/queries, APIs, lean web apps. | Explicit output boundary architectures, multi-step presenter pipelines. |
| Common pitfall | Controller gets bloated with formatting logic if presenter isn't extracted. | Presenter holds mutable response state in a singleton; request lifecycle coupling. |

**Both can be clean.** Do not conclude a project is wrong just because the presenter is not invoked directly by the interactor. The core requirement is **source-code dependencies pointing in the right direction and policy staying out of the presentation layer**.

### 11.3. Be Careful with Stateful Presenters

If a presenter holds:

~~~ts
class MutableInvoicePresenter {
  currentViewModel: InvoiceViewModel | null = null;
  present(output: GetInvoiceDetailResult) {
    this.currentViewModel = mapper.present(output, options);
  }
}
~~~

and the DI container registers it as a **singleton** across concurrent requests, results can overwrite each other across users. Safer alternatives are:

- A **pure, stateless** presenter that returns the view model (preferred when suitable).
- Or a presenter/render callback created **per request**, with an explicit lifecycle.
- Or using an immutable/response-scoped mechanism appropriate to the framework, without storing personal data in global variables.

The issue here is **adapter lifecycle and concurrency**, not an invoice invariant. Do not invent arbitrary state in a presenter merely to mimic a diagram.

## 12. Formatting, i18n, and Accessibility Belong to Presentation

### 12.1. Currency and Precision

Distinguish between:

- **Raw amount:** `1250000` VND, usable in domain calculations.
- **Machine-readable string:** `"1250000"`, preserving digits across JSON.
- **Human-readable string:** has grouping separators, symbol placement, and spacing dependent on locale.

In the example code, `formatVnd` uses `Intl.NumberFormat` with `bigint` to avoid losing precision. The rendered output may contain **non-breaking spaces** or different currency symbols depending on the runtime's locale data. **Do not use display strings as calculation inputs or business comparison keys.**

### 12.2. Dates, Times, and Time Zones

Epoch milliseconds denote an absolute point in time. A viewer in Vietnam and a viewer in UTC may see different dates/hours, yet it is still the **same instant**.

~~~ts
const instant = new Date(1_800_000_000_000);
const vn = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  dateStyle: "medium",
  timeStyle: "short",
}).format(instant);

const utc = new Intl.DateTimeFormat("en-US", {
  timeZone: "UTC",
  dateStyle: "medium",
  timeStyle: "short",
}).format(instant);
~~~

The presenter needs a **controlled time zone source** (validated user preferences, organization contract, or transaction locality). Do not infer payment deadline policies from the browser's time zone if the domain defines them differently.

If business policy says **"due at the end of December 15 Vietnam time"**, model that deadline in the domain first and convert it to the appropriate instant. Do not leave each presenter to decide what "end of day" (`23:59:59`) means in which time zone.

### 12.3. Localization

The use case returns the code `"PAID"`, and the presenter picks `"Đã thanh toán"` or `"Paid"`. Do not persist translated labels as database statuses. In larger systems, the presenter can use a presentation-owned translation catalog or an appropriate localization service; changing a translation does not alter policy.

Messages with dynamic parameters should use standard i18n interpolation and safe escaping, avoiding HTML concatenation from user data. Pluralization can live in presentation; the rules that compute the **count** beforehand still belong to domain/application.

### 12.4. Accessibility: Color Must Not Be the Only Cue

`statusTone = "warning"` helps the UI pick styling, but **is not enough** to convey "Overdue" to users who cannot distinguish colors. The view needs to render text labels, structured headings, and—where appropriate—ARIA attributes/roles for status announcements.

The presenter can supply `statusText` or `accessibleStatusLabel`; the view decides ARIA roles and keyboard focus based on semantics. Do not force the domain to know `aria-live`, CSS classes, or icons.

## 13. A Presenter Must Not Invent Additional Business Decisions

### 13.1. Wrong Example: Checking Overdue Status from Browser Time

~~~ts
// Do not decide overdue policy in presentation.
const overdue = Date.now() > output.dueAtEpochMs;
const statusText = overdue ? "Quá hạn" : "Chưa thanh toán";
~~~

When the application result already provides `isOverdue`, the presenter must use that fact. If policy changes so an invoice is only overdue after one business day, the app/domain updates and the presenter continues displaying correctly from the same flag.

### 13.2. Wrong Example: Presenter Deciding Authorization

~~~ts
// Unsafe if the UI relies solely on this condition to grant permission.
const canCancel = output.status === "ISSUED";
~~~

Void/cancellation permission can also depend on the actor, payment state, deadlines, contracts, and other policies. If the view needs a Cancel button, the use case should expose **policy-driven capabilities** or an appropriate authorization/read model; the presenter only maps the result to button labels/states. And the cancellation use case **must re-verify permissions at execution time**, even if the UI hid the button.

### 13.3. Wrong Example: Presenter Accessing a Repository to Enrich Data

~~~ts
class InvoicePresenterWithDb {
  async present(output: GetInvoiceDetailResult) {
    const customer = await db.customers.findOne(...);
    // ...
  }
}
~~~

Here the presenter triggers I/O and a new data-reading flow outside the use case's control. If the view needs the customer name, consider expanding the read use case/output contract with proper authorization and data sources. An adapter may support presentation-level mappers or localization lookups when justified, but **do not turn the presenter into a hidden application service**.

### 13.4. Wrong Example: Building Error Strings with Infrastructure Details

Do not display:

~~~ts
return {
  heading: error.stack,
  description: databaseError.query + " / " + sdkError.rawResponse,
};
~~~

SQL details, tokens, stack traces, and raw responses must be handled and logged safely in outer error handling. The presenter should only display messages conforming to the application contract without leaking private data.

## 14. Testing the Presenter Independently of Database, HTTP, and Domain Policy

Because a presenter is ideally a pure mapping function, it can be tested with **fixed output DTOs**. This test is separate from use case and domain tests.

### 14.1. Testing Status-to-Label and Tone Mapping

~~~ts
// presentation/invoice-web-presenter.test.ts
import { strict as assert } from "node:assert";
import { InvoiceWebPresenter } from "./invoice-web-presenter";
import type {
  GetInvoiceDetailResult,
} from "../application/get-invoice-detail-contract";

const presenter = new InvoiceWebPresenter();
const paid: GetInvoiceDetailResult = {
  ok: true,
  invoiceId: "INV-2042",
  amountVnd: "1250000",
  currency: "VND",
  status: "PAID",
  isOverdue: false,
  issuedAtEpochMs: 1_800_000_000_000,
  dueAtEpochMs: 1_800_864_000_000,
  paidAtEpochMs: 1_800_100_000_000,
};

const vi = presenter.present(paid, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
assert.equal(vi.kind, "ready");
if (vi.kind === "ready") {
  assert.equal(vi.statusText, "Đã thanh toán");
  assert.equal(vi.statusTone, "success");
  assert.equal(vi.attentionText, null);
  assert.ok(vi.amountText.length > 0);
  assert.ok(vi.dueDateText.length > 0);
}

const en = presenter.present(paid, {
  locale: "en-US",
  timeZone: "UTC",
});
assert.equal(en.kind, "ready");
if (en.kind === "ready") {
  assert.equal(en.statusText, "Paid");
  assert.ok(en.amountText.includes("1,250,000"));
}

const overdue: GetInvoiceDetailResult = {
  ...paid, status: "ISSUED", isOverdue: true, paidAtEpochMs: null,
};
const vmOverdue = presenter.present(overdue, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
assert.equal(vmOverdue.kind, "ready");
if (vmOverdue.kind === "ready") {
  assert.equal(vmOverdue.statusText, "Quá hạn");
  assert.equal(vmOverdue.statusTone, "warning");
  assert.ok(vmOverdue.attentionText !== null);
}
~~~

This test does not instantiate `Invoice` and does not call `InvoiceReader`. It only verifies **presentation mapping**. Currency/date strings can vary in whitespace or symbols depending on ICU data; tests should control the runtime or assert semantic properties, avoiding snapshots that are overly brittle across environments.

### 14.2. Testing Error Display Without Data Leaks

~~~ts
const missing = presenter.present(
  { ok: false, code: "NOT_FOUND" },
  { locale: "vi-VN", timeZone: "UTC" },
);

assert.deepEqual(missing, {
  kind: "error",
  heading: "Không tìm thấy hóa đơn",
  description: "Không có hóa đơn phù hợp để hiển thị.",
  errorCode: "NOT_FOUND",
});
~~~

There is no need to pass database exception details into the presenter. For infrastructure exceptions, an HTTP error handler can return a generic error page; that is **not** the use case's `NOT_FOUND` result.

### 14.3. Testing Overdue Policy in the Domain, Not the Presenter

~~~ts
// domain/invoice.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Invoice } from "./invoice";

const invoice = Invoice.restore({
  id: "INV-2042",
  customerId: "C-1",
  amountVnd: 1_250_000n,
  status: "ISSUED",
  issuedAtEpochMs: 1_000,
  dueAtEpochMs: 10_000,
  paidAtEpochMs: null,
});

assert.equal(invoice.isOverdueAt(9_999), false);
assert.equal(invoice.isOverdueAt(10_000), false);
assert.equal(invoice.isOverdueAt(10_001), true);
~~~

If the policy changes, this test changes; the presenter test ("flag `true` shows warning") remains intact. That is proof of **separating reasons to change**.

### 14.4. Unit Testing the Use Case with Fake Ports

~~~ts
// application/get-invoice-detail.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Invoice } from "../domain/invoice";
import { GetInvoiceDetail } from "./get-invoice-detail";

let reads = 0;
const reader = {
  async findById() {
    reads += 1;
    return Invoice.restore({
      id: "INV-2042",
      customerId: "C-1",
      amountVnd: 1_250_000n,
      status: "ISSUED",
      issuedAtEpochMs: 1_000,
      dueAtEpochMs: 10_000,
      paidAtEpochMs: null,
    });
  },
};

const useCase = new GetInvoiceDetail(
  reader, { nowEpochMs: () => 10_001 },
);

const result = await useCase.execute({
  invoiceId: "INV-2042",
  actor: { customerId: "C-1" },
});
assert.equal(result.ok, true);
if (result.ok) {
  assert.equal(result.amountVnd, "1250000");
  assert.equal(result.isOverdue, true);
  assert.equal(result.status, "ISSUED");
}

const other = await useCase.execute({
  invoiceId: "INV-2042",
  actor: { customerId: "C-2" },
});
assert.deepEqual(other, { ok: false, code: "NOT_FOUND" });
assert.equal(reads, 2);
~~~

The fake proves the use case enforces permissions and applies domain policy using `Clock`; it does not prove the SQL reader restores data accurately or that the HTTP route protects the session. Those require separate **adapter/integration tests**.

## 15. Boundary-Based Testing Matrix

| Requirement | Owner | Appropriate Test |
| --- | --- | --- |
| An `ISSUED` invoice past its due date is considered overdue. | Domain `Invoice`. | Unit test boundary timestamps `due-1`, `due`, `due+1`. |
| Actor only sees their own invoices. | Application/use case. | Fake reader, testing nonexistent and unauthorized results. |
| Exported total amount does not lose digits. | Domain/application output contract. | Test large `bigint` values and string DTO `amountVnd`. |
| `isOverdue=true` displays "Overdue". | Presenter. | Isolated mapping unit test. |
| Vietnamese/English labels switch by locale. | Presenter/i18n. | Unit test both locales and controlled fallback. |
| Dates reflect the time zone, without mixing seconds/ms. | Port/adapter + presenter. | Epoch source contract test, presenter date-format test. |
| Integer VND is formatted with the right unit. | Presenter. | Test `Intl.NumberFormat` with large integers, without `Number` coercion. |
| `NOT_FOUND` error shows a neutral message. | Presenter. | Error view model unit test. |
| Application errors map to HTTP statuses. | HTTP adapter. | Controller test with fake input boundary. |
| Page does not inject dynamic data as raw HTML. | View/template. | Component/template security test. |
| Database/SDK exceptions are not leaked to customers. | Error handler/adapter. | HTTP integration test for infrastructure failures. |
| Stateless presenter does not mix data across requests. | Presenter and DI lifecycle. | Concurrent request/adapter test if mutable state exists. |
| Domain/application do not import presentation/framework. | Architecture boundary. | Static dependency rule/lint check. |

### 15.1. Testing Adapters with a Fake Input Boundary

Suppose the HTTP controller receives a fake `GetInvoiceDetailInputBoundary` that always returns:

~~~ts
const fakeBoundary: GetInvoiceDetailInputBoundary = {
  async execute(input) {
    assert.equal(input.invoiceId, "INV-2042");
    assert.equal(input.actor.customerId, "C-1");
    return { ok: false, code: "NOT_FOUND" };
  },
};
~~~

The controller test verifies the ID, authenticated actor, `404` status, and that the template receives `kind="error"`. There is no need to re-test overdue conditions in the HTTP route. If using the classic output boundary model, you can swap the presenter for a fake to verify the interactor calls `present` with the right result.

### 15.2. Snapshot Tests Are Useful but Need Guardrails

View model snapshots help detect unintended changes in labels and field order. However, `Intl` formatting can vary with locale data or runtime versions. Therefore:

- Pin the locale and time zone in tests.
- Use a consistent runtime/ICU version for critical snapshots.
- Assert semantic properties (`statusTone`, `errorCode`, no lost monetary digits) independently of snapshots.
- Keep policy tests in the domain so snapshots do not break when unrelated logic changes.

## 16. Common Pitfalls When Designing Presenters

### 16.1. Use Case Returning HTML or CSS

~~~ts
class GetInvoiceDetail {
  execute() {
    return "<div class='warning'>Quá hạn</div>";
  }
}
~~~

The use case is now bound to the UI and cannot easily be reused for a CLI or JSON API. Return an output DTO with status codes and business facts; let the presenter build the view model and the view render markup.

### 16.2. Presenter Deciding Overdue Policy

`Date.now() > dueAt` inside a presenter may use a different clock than the application and diverge from rules involving business days or grace periods. Only render the already-decided `isOverdue` flag or domain status.

### 16.3. View Directly Reading Entities, Repositories, or SDK Responses

The view is forced to understand the ORM schema, lazy loading, and domain logic, making it hard to change the database or UI. Pass the necessary data through an output DTO and presenter; never pass raw external technology objects through as-is.

### 16.4. Presenter Mixing in Controller Responsibilities

A presenter asked to accept `req`, authenticate the session, read `res`, and run SQL queries to figure out what to display has become another orchestration layer—hard to test and with multiple reasons to change. Keep HTTP request/response handling in the appropriate input/output adapters.

### 16.5. Presenter Keeping a Global Cache of User View Models

A singleton presenter with a `lastResult` or `currentCustomerView` field can cause cross-request data leaks under concurrency. Use stateless transformations or request-scoped state; if caching is genuinely needed, enforce authorization, scoped keys, TTLs, and security policies.

### 16.6. Mapping Application Errors to HTTP 200 by Default

A presenter can produce a nicely formatted error view model, but the HTTP adapter still needs to return an appropriate status code. `NOT_FOUND` is a meaningful application error; returning 200 error pages for everything can break caching, monitoring, and client behavior. **Formatting a message** and **choosing an HTTP status** are two coordinated decisions that should not be conflated.

### 16.7. Using Formatted Strings for Monetary Calculations

`"1.250.000 ₫"` or `"$1,250.00"` is **presentation** data. Using it in domain math or locale-dependent round-trip parsing is error-prone. Keep integer VND or a Value Object, and generate display strings only at render time.

### 16.8. Leaking Sensitive Information Through the View Model

Returning the full `InvoiceSnapshot`, `customerEmail`, `internalNotes`, and `paymentToken` and telling the frontend "just don't display them" does not protect the data: they remain in responses, devtools, and logs. The use case/output contract must expose only permitted data; the presenter should neither accept nor forward unnecessary fields.

### 16.9. Presenter with Too Many Interface-Specific Branches

A huge presenter managing web, email, PDF, CLI, and every locale accumulates many reasons to change. Split by consumer and keep pure formatting helpers in presentation; do not duplicate business policy across presenters.

### 16.10. Forcing a Presenter Class for Every Endpoint

If an endpoint only returns a machine-readable health code with no presentation differences, a simple mapping in the HTTP adapter may suffice. Do not create a `FooPresenter` that merely turns `{ id }` into `{ id }` without providing a distinct contract or independent reason to change.

## 17. Step-by-Step Refactoring of a Use Case That Formats UI Directly

Suppose an existing `GetInvoice` looks like this:

~~~ts
// Legacy code: policy and presentation mixed together.
async function getInvoiceForPage(id: string) {
  const invoice = await db.invoice.findUnique({ where: { id } });
  return {
    amount: Number(invoice.amount_vnd).toLocaleString("vi-VN") + " ₫",
    status: Date.now() > invoice.due_at ? "Quá hạn" : "Chưa thanh toán",
  };
}
~~~

Controllable refactoring steps:

1. **Document the application goal:** view invoice details, who may view them, and which fields may be exposed.
2. **List the mixed rules and formats:** permissions, overdue check, VND amount, language labels, and time zone.
3. **Move business rules into the domain:** `Invoice.isOverdueAt(clock)`, status validation, and related invariants.
4. **Define neutral input/output DTOs:** integer money string, coded status, epoch timestamps, application error codes.
5. **Move I/O behind output ports:** `InvoiceReader` and `Clock`, with the SQL adapter mapping units and precision accurately.
6. **Write a framework-independent interactor:** check the actor, load the invoice, compute domain facts, and return the result.
7. **Define the view model around UI needs:** labels, formatted money/dates, semantic tone, and messages.
8. **Write a pure presenter:** use `Intl`/localization without reading the clock or database directly.
9. **Slim down the controller:** parse the URL, extract the verified actor, call the input boundary, call the presenter, and render.
10. **Split tests by owner:** domain/clock boundaries, use case/fake reader, presenter/locale, HTTP/template.
11. **Check security and concurrency:** output contains no sensitive fields; presenter holds no cross-request state.
12. **Remove the old formatting path:** prevent one page from using use-case labels while another uses the presenter.

**Refactoring** should preserve agreed policies and contracts. If you simultaneously change the definition of "overdue" or currency units, separate that into a distinct business change with its own tests and migrations.

## 18. Practice Exercises

### Exercise A — Classifying Responsibilities

A system performs the following tasks: verifying permission to view an invoice, computing `isOverdue`, formatting VND, mapping `NOT_FOUND` to HTTP 404, choosing the text "Overdue", and rendering a pay button.

**Task:** Classify each into domain, use case, presenter, controller, and view.

**Hint:** The domain computes overdue status; the use case checks view permission; the presenter formats money/chooses labels; the HTTP adapter chooses 404; the view renders the button based on an application-supplied capability and still requires re-verification when the user executes the action.

### Exercise B — Two Locales, One Policy

The web app uses Vietnamese/HCMC time zone; the CLI uses English/UTC. Both screens must display the same monetary amount and the same business outcome.

**Task:** Identify which fields stay constant in the output DTO and which fields differ in the view model.

**Hint:** `amountVnd`, `status`, `isOverdue`, and epoch timestamps stay constant; `amountText`, `dueDateText`, `statusText`, and `attentionText` can vary by locale/time zone. Do not create a separate use case just to switch languages.

### Exercise C — Large Monetary Precision

An invoice has `amountVnd = "9007199254740993"`, exceeding JavaScript's safe integer limit.

**Task:** Explain why `Number(amountVnd).toLocaleString()` is risky and propose how to format it.

**Hint:** Coercing to `number` can lose digits. Keep the integer string, parse with `BigInt` after format validation, and use `Intl.NumberFormat(locale, { currency:"VND", style:"currency" }).format(bigint)` or an appropriate decimal formatter. Never use formatted display values for payments.

### Exercise D — A Screen Computing Overdue Status on Its Own

Screen A uses `isOverdue` from the use case; Screen B computes `Date.now() >= dueAtEpochMs` on its own.

**Task:** Point out two potential sources of divergence.

**Hint:** `>` differs from `>=` at the exact due instant; the browser's clock differs from a trusted clock. If the domain adds a grace period or business-day rule, Screen B diverges even further. Both should rely on the same business fact supplied by the domain/application.

### Exercise E — Presenter and HTTP 404

The presenter returns the view model `{ kind: "error", heading: "Không tìm thấy hóa đơn" }`. The controller always returns `200` because the template rendered successfully.

**Task:** Distinguish the two outcomes and propose the proper mapping.

**Hint:** Technically succeeding at rendering a template does not alter the use case's outcome. The controller maps `NOT_FOUND` to HTTP 404, while the presenter supplies human-readable content. Never let display text determine the HTTP status.

### Exercise F — Singleton Presenter Mixing Requests

A presenter has a shared `currentViewModel` property; requests from customer A and customer B arrive concurrently. A mistakenly receives B's view model.

**Task:** State the root cause and two ways to fix it.

**Hint:** Request-specific mutable state on a singleton causes race conditions and cross-user leakage. Use a pure `present(output, options): ViewModel` method, or scope the presenter per request with an explicit lifecycle. Do not cache private information globally without isolation.

### Exercise G — When a Separate Presenter Is Unnecessary

An internal API only returns `{ healthy: true }` and has no display requirements. The team proposes adding a `HealthCheckPresenter` that simply returns the exact input object.

**Task:** Evaluate the benefit of this class.

**Hint:** It may be unnecessary. A very simple mapping in the adapter is sufficient when there is no meaningful presentation boundary. Clean Architecture is not measured by class count.

### Exercise H — Building an Accessible View Model

A design indicates `isOverdue = true` using only a red dot, with no label.

**Task:** Fix the view model and view responsibilities to support users who cannot distinguish colors.

**Hint:** The presenter supplies `statusText="Overdue"`, `statusTone="warning"`, and a meaningful message; the view renders the text, headings/roles/ARIA attributes where appropriate. The domain does not need to know colors or ARIA attributes.

## 19. Presenter Review Checklist

- [ ] The presenter receives a **contracted application result**, not an ORM proxy or HTTP request.
- [ ] Domain/use cases do not import concrete presenters, React/Vue, HTML, CSS, or UI formatters.
- [ ] Output DTOs distinguish **business facts** from **presentation text**.
- [ ] Authorization, monetary, status, and overdue rules are decided in the domain/application.
- [ ] The presenter only selects labels, formatting, view model structure, and semantic visual cues.
- [ ] Money has explicit units and precision; formatting does not coerce large `bigint` values to `number`.
- [ ] Timestamps have explicit units (epoch ms) and selected/validated time zones.
- [ ] Locales and translations are managed in presentation, without storing labels as database statuses.
- [ ] HTTP statuses/headers and authentication live in the appropriate input/output adapters.
- [ ] View models do not contain live entities, raw SDK responses, or unnecessary sensitive data.
- [ ] Views render strings with safe escaping, without arbitrary raw HTML injection.
- [ ] Status is never conveyed by color alone; text labels and accessible info are provided.
- [ ] Presenters are pure/stateless or strictly request-scoped, never mixing data across users.
- [ ] Tests cover status mapping, errors, locales, time zones, large amounts, and null fields.
- [ ] Domain tests verify policy independently; use case tests use fake ports; presenter tests need no DB/server.
- [ ] Both presenter wiring variants (returning DTO or output boundary) preserve the Dependency Rule.
- [ ] A new display channel can be added without modifying core domain rules.
- [ ] No pointless presenters are created for purely mechanical conversions lacking an independent reason to change.

## Conclusion

**A presenter turns application results into display-ready data**: choosing labels, formatting currency and dates/times, selecting messages, and shaping view models suited to web, CLI, or mobile channels. It establishes a **boundary of change** between business policy and how humans observe the outcome.

In Clean Architecture, the **entity/domain** decides whether an invoice is overdue, the **use case** enforces access control and builds a neutral output DTO, the **presenter** transforms those facts into a view model, the **controller/view** handles protocol and rendering, and the **composition root** wires concrete implementations together. With the **Dependency Rule**, the UI can change language, framework, and formatting without forcing changes to business calculations or policies.

What matters is not always having a class named `Presenter`, but ensuring that **domain data does not turn into HTML, business decisions do not drift into the UI, and every layer depends in the right direction**. Making the three boundaries **application output → presenter → view** explicit yields a system that is both easy to test and easy to adapt in presentation while preserving business truth.
