# Avoiding Shared Response State That Causes Cross-Request Data Leakage

An employee opens their monthly payslip page. At the same time, another employee opens their own payslip on the same server. Both are logged into their own accounts, the input adapter authenticated each, and the use case verified view permissions. However, both requests share a **singleton presenter** that saves the result into a `currentViewModel` property. All it takes is a single asynchronous operation yielding between `present()` and `render()` for request A to receive **request B's view model**—including salary figures, employee IDs, or private information.

This is **cross-request data leakage**. It does not necessarily stem from missing authentication, SQL injection, or a specific framework. Its cause can simply be **private per-request response state stored in an object whose lifetime outlives the request**, or a mutable reference reused across calls.

In **Clean Architecture**, the presenter belongs to the **Interface Adapters** ring and turns an **application output DTO** into a **view model**. It must not store "the latest result" in a shared location, make access control decisions on its own, or retain references to `Request`, `Response`, or entity/ORM proxies. Entities and use cases hold policy; input/output boundaries define contracts; adapters handle protocols and data conversion; the composition root wires component lifecycles. The **Dependency Rule** lets you swap UI technologies without pushing presentation into the core, while avoiding shared mutable state ensures results go to the **right user, right request, and right tenant**.

This lesson belongs to the **Presenter** chapter of the Clean Architecture module. After studying it, you will be able to:

- Identify singleton presenters, static fields, module variables, caches, and response objects shared at the wrong scope.
- Explain why **single-threaded JavaScript** still suffers logical race conditions whenever `await` lets requests interleave.
- Distinguish **authorization in the use case** from **data isolation in presentation**, avoiding over-reliance on either alone.
- Design **stateless presenters**: accept a result and presentation context, return a **fresh view model**, and hold no per-request state.
- Use **request scope** properly when a framework or output boundary requires a stateful presenter.
- Prevent leaks across async rendering, SSR, streaming, locales, loggers, caches, mutable objects, and background jobs.
- Write **deterministic concurrency tests**, non-leakage tests, boundary tests, and dependency-graph tests.
- Refactor code using `present()` + `getViewModel()` into a safe contract without altering business policy.

## 1. Root Cause of the Bug: Mismatched Lifetimes Between Private Data and Objects

A multi-user system typically handles at least three categories of data:

| Category | Examples | Allowed Lifetime |
| --- | --- | --- |
| **Shared configuration** | Immutable multi-language label maps, request-free formatters, supported status codes. | Safe to share application-wide if truly immutable/stateless. |
| **Per-request business data** | Payslip, employee name, monetary amounts, actor permissions, tenant ID, database query results. | Only the authorized request/operation. |
| **Per-request display data** | Payslip view model, error messages, formatted currency strings, viewer time zone. | Only the rendering flow of that specific request. |

Leakage occurs when data from the second or third category is stored inside an object of the first category, such as a singleton presenter:

~~~ts
// Wrong: each user's result is written into a field on a singleton.
class UnsafePayslipPresenter {
  private lastViewModel: PayslipViewModel | null = null;

  present(output: GetPayslipResult): void {
    this.lastViewModel = mapToViewModel(output);
  }

  viewModel(): PayslipViewModel | null {
    return this.lastViewModel;
  }
}

// Instantiated once at bootstrap:
const sharedPresenter = new UnsafePayslipPresenter();
~~~

Each request calls `sharedPresenter.present(output)`, then reads `viewModel()`. Those two calls look like a pair, yet they are **not an atomic operation**. If request B calls `present()` while A is awaiting another operation, B overwrites the property, and A can mistakenly receive B's result.

### 1.1. Consequences Go Far Beyond Visual Glitches

A misrouted response can expose salaries, invoices, transaction histories, customer profiles, order statuses, or other private records. This is a **security and tenant-isolation incident**, not a cosmetic bug.

Impact can also appear when:

- Response A carries B's success message, leading user A to believe their own action succeeded.
- Page A renders B's invoice code or action links, leading to follow-up access failures.
- SSR mistakenly writes B's rendered HTML into a cache and serves it to multiple users.
- Logs or metrics record another request's email, account number, token, or view model.
- A background job sharing a presenter with HTTP outputs the previous job's data.

**Never conclude "the use case already authenticated the user, so the presenter cannot leak".** An output DTO that passed authorization can still be delivered to the wrong request after the use case returns.

### 1.2. Avoid Two Extreme Conclusions

Not **every singleton** is dangerous: a singleton holding immutable translation tables, pure formatting functions, or thread-safe connection clients can be completely appropriate. What is dangerous is **user/request-specific mutable state** placed in a shared lifetime.

Conversely, creating a new presenter per request **is not automatically safe** if that presenter writes into module variables, static fields, un-scoped caches, or returns a single mutable object reused across renders.

## 2. How Does the Bug Trigger When Async Operations Interleave?

Consider a controller using a shared presenter:

~~~ts
// Pseudocode: do not use as a real endpoint.
async function handlePayslipRequest(
  request: VerifiedRequest,
  response: HttpResponse,
): Promise<void> {
  const output = await getPayslip.execute({
    payslipId: request.params.id,
    actor: request.verifiedActor,
  });

  sharedPresenter.present(output);
  await loadPublicTemplateAssets(); // Yields control to other requests.
  response.json(sharedPresenter.viewModel());
}
~~~

Execution steps can interleave like this:

| Time | Request A (Employee A) | Request B (Employee B) | `sharedPresenter.lastViewModel` |
| --- | --- | --- | --- |
| t1 | Use case returns A's payslip. | — | `null` |
| t2 | Calls `present(A)`. | — | **A** |
| t3 | `await loadPublicTemplateAssets()`. | — | A |
| t4 | — | Use case returns B's payslip. | A |
| t5 | — | Calls `present(B)`. | **B** |
| t6 | Resumes and calls `viewModel()`. | — | **B** |
| t7 | Response A sends B's data. | Response B may still look fine. | B |

You do not need two OS threads writing to the same memory word simultaneously. The simple order **A writes → B writes → A reads** is enough. Node.js and other event loops allow request handlers to interleave around `await`, callbacks, or rendering phases.

### 2.1. Controlled Reproduction Code

~~~ts
import { strict as assert } from "node:assert";

type Preview = Readonly<{ ownerId: string; netVnd: string }>;

class UnsafePresenter {
  private current: Preview | null = null;

  present(input: Preview): void {
    this.current = input;
  }

  getViewModel(): Preview {
    if (this.current === null) throw new Error("Not presented yet");
    return this.current;
  }
}

const presenter = new UnsafePresenter();
let releaseA!: () => void;
const holdA = new Promise<void>((resolve) => {
  releaseA = resolve;
});

const requestA = async (): Promise<Preview> => {
  presenter.present({ ownerId: "A", netVnd: "20000000" });
  await holdA;
  return presenter.getViewModel();
};

const requestB = async (): Promise<Preview> => {
  presenter.present({ ownerId: "B", netVnd: "35000000" });
  return presenter.getViewModel();
};

const pendingA = requestA(); // Wrote A, now waiting.
const resultB = await requestB(); // Overwrites same field with B.
releaseA(); // A resumes after B.
const resultA = await pendingA;

assert.equal(resultB.ownerId, "B");
assert.equal(resultA.ownerId, "B"); // DATA LEAK: A receives B.
~~~

The example uses a *deferred promise* to control exact ordering rather than `sleep(10)` or hoping "the test runs fast enough". Seeing `A receives B` does not prove every production request leaks; it proves **a valid schedule causes leakage**.

### 2.2. Mutable Fields Are Not the Only Culprit

Similar patterns also fail:

~~~ts
// Every request shares one result object.
const sharedResponse = { ownerId: "", amountText: "" };

function present(output: { ownerId: string; amountText: string }) {
  sharedResponse.ownerId = output.ownerId;
  sharedResponse.amountText = output.amountText;
  return sharedResponse; // Same reference.
}
~~~

Even if `present(A)` returns before `present(B)` runs, if A holds a **reference** to `sharedResponse` and serializes it later, it can serialize data overwritten by B. Having no `await` inside the presenter **is not enough** if the returned object is shared and mutable.

## 3. Clean Architecture Boundaries Do Not Automatically Eliminate Lifetime Risks

Putting interfaces in the right layers is necessary, yet insufficient on its own to guarantee request isolation.

~~~mermaid
flowchart TB
  subgraph OUT["Outer Ring: interface adapters / infrastructure"]
    HTTP["HTTP Controller"]
    PRES["Payslip Presenter"]
    VIEW["View / JSON"]
    SQL["SQL Payslip Reader"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["GetPayslipInputBoundary"]
    UC["GetPayslip Interactor"]
    PORT["PayslipReader Port"]
    OUTPUT["GetPayslipResult DTO"]
  end
  subgraph DOMAIN["Domain"]
    PAY["Payslip + Money Rules"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> PAY
  UC --> PORT
  UC --> OUTPUT
  SQL -. "implements" .-> PORT
  PRES --> OUTPUT
  HTTP --> PRES
  PRES --> VIEW
  ROOT --> HTTP
  ROOT --> UC
  ROOT --> SQL
  ROOT --> PRES
~~~

This is a simplified **dependency/implementation graph** for the use-case-returns-output-DTO pattern. The use case **does not import** the concrete presenter; the outer-ring presenter depends on the inner output DTO type. The composition root may know both to wire them together. At runtime, the controller calls the use case and then the presenter.

**The safety issue is not the arrow between use case and presenter**, but **data ownership scope**:

- `GetPayslipResult` must only be used within the response flow of the authorized request.
- The presenter must never retain `GetPayslipResult` or `PayslipViewModel` in singleton state.
- Each invocation's view model must be a **fresh, independent** value, or any shared data must be immutable and free of private info.
- The controller must only deliver the view model built from **that specific request's output**.

### 3.1. Separating Three Responsibilities

| Component | Security / Policy Responsibility | Should Never Do |
| --- | --- | --- |
| **Input/auth adapter** | Verify token/session, construct trusted actor/tenant. | Trust client-supplied `employeeId` as identity. |
| **Use case/domain** | Verify actor can view the payslip and compute accurate amounts. | Return another tenant's data, rely on CSS to restrict access. |
| **Presenter** | Convert the exact output into a view model for the **same call**. | Read `lastResponse`, store private data in global variables. |
| **View/HTTP adapter** | Serialize/render the right model, set safe headers/caching. | Use another request's view model or unescaped raw HTML. |

If the use case skips permission checks, a stateless presenter can still display unauthorized data. If the use case checks permissions properly yet the presenter shares state, data can still reach the wrong person. **Two layers of defense solve two distinct problems**.

## 4. Data Contracts: Input, Output, and View Model Must Not Be Conflated

In this example, a person may only view their own payslip within one tenant. Input can include:

~~~ts
// application/get-payslip-contract.ts
export type VerifiedActor = Readonly<{
  tenantId: string;
  employeeId: string;
}>;

export type GetPayslipInput = Readonly<{
  payslipId: string;
  actor: VerifiedActor;
}>;

export type GetPayslipResult =
  | Readonly<{
      ok: true;
      payslipId: string;
      period: string;          // YYYY-MM
      status: "PAID" | "PENDING";
      grossVnd: string;        // Non-negative integer VND.
      deductionVnd: string;    // Non-negative integer VND.
      netVnd: string;          // Non-negative integer VND.
      paidAtEpochMs: number | null;
    }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "NOT_FOUND";
    }>;

export interface GetPayslipInputBoundary {
  execute(input: GetPayslipInput): Promise<GetPayslipResult>;
}
~~~

The output DTO carries application facts such as VND amounts, pay period, status, and payment timestamp. It has **not yet** chosen language labels, icons, colors, or HTML layout. Specifically, it must never contain:

- HTTP framework `Request`/`Response` or session/cookie metadata.
- ORM proxies exposing the whole HR table and bank relations.
- Unvalidated SDK responses or access tokens.
- A previous request's view model, global variables, or references to a mutable presenter.

The web channel's view model can be:

~~~ts
// presentation/payslip-view-model.ts
export type PayslipViewModel =
  | Readonly<{
      kind: "ready";
      reference: string;
      title: string;
      periodText: string;
      grossText: string;
      deductionsText: string;
      netText: string;
      statusText: string;
      statusTone: "neutral" | "success";
      paymentDateText: string | null;
    }>
  | Readonly<{
      kind: "error";
      title: string;
      message: string;
      errorCode: "INVALID_INPUT" | "NOT_FOUND";
    }>;
~~~

Formatted strings are built strictly for the **presentation channel**. Never use `netText` as payment data, never use `statusTone` for authorization conditions, and never attach unnecessary personal data "just in case the frontend wants it".

### 4.1. Labels and Languages May Be Shared; Per-User Results May Not

An immutable text map like:

~~~ts
const labels = Object.freeze({
  "vi-VN": Object.freeze({
    payslip: "Phiếu lương",
    paid: "Đã thanh toán",
    pending: "Chờ thanh toán",
  }),
  "en-US": Object.freeze({
    payslip: "Payslip",
    paid: "Paid",
    pending: "Pending",
  }),
});
~~~

can be safely shared because it **contains no per-user data** and is never mutated across requests. However, do not store `currentLocale = "vi-VN"` on a singleton and let requests overwrite it. User A's and B's locales are **per-invocation context**, even when the label dictionary is shared.

## 5. Domain: Guarding Monetary Data and Payslip Invariants

Before thinking about the presenter, ensure inner-ring data has clear semantics. A `Payslip` entity holds only necessary business data; it knows nothing of HTTP, templates, or presenters.

Teaching assumptions:

1. Each payslip has `id`, `tenantId`, `employeeId`, and period `YYYY-MM`.
2. Gross pay and deductions are **non-negative integer VND**; deductions do not exceed gross pay.
3. `netVnd = grossVnd - deductionsVnd` is a domain operation; the presenter never recalculates it.
4. `PAID` must have a valid payment timestamp; `PENDING` has none.
5. View-access rule in this lesson: the actor must match both `tenantId` **and** `employeeId` of the payslip.
6. No payroll updates, payouts, or notifications happen in this read use case.

~~~ts
// domain/payslip.ts
export type PayslipStatus = "PAID" | "PENDING";

export type PayslipSnapshot = Readonly<{
  id: string;
  tenantId: string;
  employeeId: string;
  period: string;
  grossVnd: bigint;
  deductionVnd: bigint;
  status: PayslipStatus;
  paidAtEpochMs: number | null;
}>;

export class InvalidPayslip extends Error {}

export class Payslip {
  private constructor(private readonly data: PayslipSnapshot) {}

  static restore(data: PayslipSnapshot): Payslip {
    const isNonempty = (v: unknown): v is string =>
      typeof v === "string" && v.trim().length > 0;
    const isEpochMs = (v: unknown): v is number =>
      typeof v === "number" && Number.isSafeInteger(v) &&
      v >= 0 && v <= 8_640_000_000_000_000;

    if (!data ||
        !isNonempty(data.id) ||
        !isNonempty(data.tenantId) ||
        !isNonempty(data.employeeId) ||
        typeof data.period !== "string" ||
        !/^\d{4}-(0[1-9]|1[0-2])$/.test(data.period) ||
        typeof data.grossVnd !== "bigint" ||
        typeof data.deductionVnd !== "bigint" ||
        data.grossVnd < 0n ||
        data.deductionVnd < 0n ||
        data.deductionVnd > data.grossVnd ||
        (data.status !== "PAID" && data.status !== "PENDING") ||
        (data.status === "PAID" && !isEpochMs(data.paidAtEpochMs)) ||
        (data.status === "PENDING" && data.paidAtEpochMs !== null)) {
      throw new InvalidPayslip("Invalid payslip data");
    }

    return new Payslip(Object.freeze({ ...data }));
  }

  get id(): string { return this.data.id; }
  get tenantId(): string { return this.data.tenantId; }
  get employeeId(): string { return this.data.employeeId; }
  get period(): string { return this.data.period; }
  get grossVnd(): bigint { return this.data.grossVnd; }
  get deductionVnd(): bigint { return this.data.deductionVnd; }
  get status(): PayslipStatus { return this.data.status; }
  get paidAtEpochMs(): number | null { return this.data.paidAtEpochMs; }

  get netVnd(): bigint {
    return this.data.grossVnd - this.data.deductionVnd;
  }
}
~~~

`Payslip.netVnd` is a **business value**, not a viewer string. A real system may involve taxes, allowances, rounding rules, or insurance deductions; those belong in entities, domain services, or Value Objects with rule tests—**never pushed into the presenter**.

### 5.1. Do Not Pass Deep Objects or ORM Proxies as Domain Input

The persistence adapter reads database rows, converts monetary fields to `bigint`, validates status, and calls `Payslip.restore(snapshot)`. Never pass a raw `PrismaModel`, `Sequelize.Model`, or lazy-loaded relation across the port. That separation prevents the presenter from holding onto a proxy and triggering queries after the use case finishes.

## 6. Use Case Returns Data for the Right Actor Without Sharing Responses

Application defines an output port to read payslips:

~~~ts
// application/payslip-ports.ts
import type { Payslip } from "../domain/payslip";

export interface PayslipReader {
  findByIdForTenant(
    payslipId: string,
    tenantId: string,
  ): Promise<Payslip | null>;
}
~~~

Interactor:

~~~ts
// application/get-payslip.ts
import type {
  GetPayslipInput, GetPayslipResult,
  GetPayslipInputBoundary,
} from "./get-payslip-contract";
import type { PayslipReader } from "./payslip-ports";

export class GetPayslip implements GetPayslipInputBoundary {
  constructor(private readonly slips: PayslipReader) {}

  async execute(input: GetPayslipInput): Promise<GetPayslipResult> {
    if (!input ||
        typeof input.payslipId !== "string" ||
        !input.payslipId.trim() ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.employeeId !== "string" ||
        !input.actor.employeeId.trim()) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const slip = await this.slips.findByIdForTenant(
      input.payslipId,
      input.actor.tenantId,
    );
    if (slip === null ||
        slip.tenantId !== input.actor.tenantId ||
        slip.employeeId !== input.actor.employeeId) {
      // Do not reveal the ID of a payslip belonging to another employee/tenant.
      return { ok: false, code: "NOT_FOUND" };
    }

    // Create a brand-new output object containing only allowlisted fields.
    return {
      ok: true,
      payslipId: slip.id,
      period: slip.period,
      status: slip.status,
      grossVnd: slip.grossVnd.toString(),
      deductionVnd: slip.deductionVnd.toString(),
      netVnd: slip.netVnd.toString(),
      paidAtEpochMs: slip.paidAtEpochMs,
    };
  }
}
~~~

This is **a read use case requiring no mutable instance state**. The `slips` field from the constructor is a contracted shared dependency; it holds no `currentUser` or `lastResult`. Every `execute()` invocation constructs its own result based on the actor passed with that request.

**Crucial note:** `VerifiedActor` is a **provenance contract**, not a TypeScript type that authenticates itself. The HTTP adapter must construct the actor from a verified session/token; never trust `req.body.employeeId` or `req.query.tenantId` for permissions. The use case still checks owner/tenant after reading so that adding a CLI or worker cannot bypass policy.

### 6.1. Read Port Filters by Tenant, Yet the Use Case Still Verifies

`findByIdForTenant` can query `WHERE tenant_id = :tenant AND id = :id` to limit cross-tenant access. Application still confirms `slip.tenantId` and `employeeId` to uphold the business contract. If an adapter has a mapping bug and returns another tenant's record, the use case still rejects it.

This is **defense in depth**, not a reason to push presenter-sharing logic into the repository. Never replace application-level owner checks with "the frontend only links to the right URL" or "the cache already filtered it".

## 7. Stateless Presenter: Each Call Returns a Fresh View Model

A safe presenter prefers the signature:

~~~ts
present(
  output: GetPayslipResult,
  options: PresentationOptions,
): PayslipViewModel
~~~

It has no `setCurrentUser()`, `setResult()`, `getLastViewModel()`, or `reset()`. **The same inputs** yield **the same output** within the same formatting environment, completely independent of prior or subsequent requests.

### 7.1. Presentation Options Are Parameters, Not State

~~~ts
// presentation/payslip-presenter.ts
import type {
  GetPayslipResult,
} from "../application/get-payslip-contract";
import type { PayslipViewModel } from "./payslip-view-model";

export type PresentationLocale = "vi-VN" | "en-US";
export type PresentationOptions = Readonly<{
  locale: PresentationLocale;
  timeZone: "Asia/Ho_Chi_Minh" | "UTC";
}>;

const dictionary = Object.freeze({
  "vi-VN": Object.freeze({
    payslip: "Phiếu lương",
    gross: "Tổng thu nhập",
    deduction: "Khấu trừ",
    net: "Thực nhận",
    paid: "Đã thanh toán",
    pending: "Chờ thanh toán",
    paidAt: "Thanh toán lúc",
    missingTitle: "Không tìm thấy phiếu lương",
    missingMessage: "Không có phiếu lương phù hợp để hiển thị.",
    invalidTitle: "Yêu cầu không hợp lệ",
    invalidMessage: "Hãy kiểm tra mã phiếu lương.",
  }),
  "en-US": Object.freeze({
    payslip: "Payslip",
    gross: "Gross pay",
    deduction: "Deductions",
    net: "Net pay",
    paid: "Paid",
    pending: "Pending payment",
    paidAt: "Paid at",
    missingTitle: "Payslip not found",
    missingMessage: "No matching payslip is available.",
    invalidTitle: "Invalid request",
    invalidMessage: "Check the payslip reference.",
  }),
});

function formatVnd(value: string, locale: PresentationLocale): string {
  if (!/^(0|[1-9]\d*)$/.test(value)) {
    throw new TypeError("Invalid monetary amount in application output");
  }
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0,
  }).format(BigInt(value));
}

function formatEpochMs(
  epochMs: number,
  options: PresentationOptions,
): string {
  if (!Number.isSafeInteger(epochMs) ||
      epochMs < 0 || epochMs > 8_640_000_000_000_000) {
    throw new TypeError("Invalid timestamp in application output");
  }
  return new Intl.DateTimeFormat(options.locale, {
    timeZone: options.timeZone,
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(epochMs));
}

export class PayslipPresenter {
  present(
    output: GetPayslipResult,
    options: PresentationOptions,
  ): PayslipViewModel {
    if ((options.locale !== "vi-VN" && options.locale !== "en-US") ||
        (options.timeZone !== "Asia/Ho_Chi_Minh" &&
         options.timeZone !== "UTC")) {
      throw new TypeError("Unsupported presentation options");
    }

    const t = dictionary[options.locale];
    if (!output.ok) {
      if (output.code === "NOT_FOUND") {
        return {
          kind: "error",
          title: t.missingTitle,
          message: t.missingMessage,
          errorCode: "NOT_FOUND",
        };
      }
      return {
        kind: "error",
        title: t.invalidTitle,
        message: t.invalidMessage,
        errorCode: "INVALID_INPUT",
      };
    }

    return {
      kind: "ready",
      reference: output.payslipId,
      title: t.payslip + " " + output.period,
      periodText: output.period,
      grossText: formatVnd(output.grossVnd, options.locale),
      deductionsText: formatVnd(output.deductionVnd, options.locale),
      netText: formatVnd(output.netVnd, options.locale),
      statusText: output.status === "PAID" ? t.paid : t.pending,
      statusTone: output.status === "PAID" ? "success" : "neutral",
      paymentDateText: output.paidAtEpochMs === null
        ? null
        : t.paidAt + ": " +
          formatEpochMs(output.paidAtEpochMs, options),
    };
  }
}
~~~

**Safety properties:** `PayslipPresenter` has zero mutable fields. `dictionary` holds shared data that is frozen/immutable. Locale and time zone are passed **per invocation**, never saved to `this.locale`. A brand-new `PayslipViewModel` is constructed for every result; no reused object is mutated and returned.

### 7.2. Should the View Model Be Passed Through `Object.freeze`?

For flat data made solely of strings, numbers, booleans, and `null`, TypeScript's `Readonly` prevents accidental edits in TypeScript code. `Object.freeze(viewModel)` adds **shallow** runtime protection, yet it is no substitute for avoiding shared mutable references. If a view model holds nested objects or arrays, outer `Object.freeze` does not freeze inner elements.

A practical approach: **allocate a fresh object per request**, keep fields primitive/immutable, and never mutate after creation. When nested data is needed, copy intentionally and use immutable conventions or deep-freeze in tests, mindful of performance.

### 7.3. May a Presenter Be a Singleton?

**Yes**, provided the presenter is **stateless**: it holds no employee info, output DTO, request, active locale, user-specific renderer instance, or temporary view model in mutable fields. A stateless singleton saves allocations and keeps DI clean.

What is unsafe is assuming **"singleton presenter" permits "singleton response state"**. Dependencies may live application-wide, while **per-request data must flow strictly through parameters and return values**, never through shared fields.

## 8. Controller Renders Only the View Model Belonging to the Same Request

When the use case returns an output DTO, the input adapter/controller invokes the presenter right inside the local scope of that request:

~~~ts
// infrastructure/http/payslip-route.ts (illustrative code)
import type {
  GetPayslipInputBoundary,
} from "../../application/get-payslip-contract";
import {
  PayslipPresenter,
  type PresentationLocale,
} from "../../presentation/payslip-presenter";

export function registerPayslipRoute(
  router: Router,
  useCase: GetPayslipInputBoundary,
  presenter: PayslipPresenter,
): void {
  router.get(
    "/payslips/:payslipId",
    requireAuthenticatedEmployee,
    async (req, res, next) => {
      try {
        // These values belong exclusively to the current request's callback.
        const output = await useCase.execute({
          payslipId: req.params.payslipId,
          actor: {
            tenantId: req.auth.tenantId,
            employeeId: req.auth.employeeId,
          },
        });

        const locale: PresentationLocale =
          req.verifiedPreferences?.locale === "en-US"
            ? "en-US" : "vi-VN";

        // Stateless presenter: result sits in local variable "vm".
        const vm = presenter.present(output, {
          locale,
          timeZone: "Asia/Ho_Chi_Minh",
        });
        const status = output.ok ? 200 :
          output.code === "NOT_FOUND" ? 404 : 400;

        // Template engine must escape all dynamic text by default.
        res.status(status).render("payslip/detail", { vm });
      } catch (error) {
        next(error);
      }
    },
  );
}
~~~

`Router`, `requireAuthenticatedEmployee`, `req.auth`, and `render` are illustrative outer-ring APIs. The crucial invariant is that **`vm` is built from the `output` of the exact same callback**, never read from `presenter.lastResult` or a global store.

The HTTP adapter still needs appropriate caching policies, response headers, and error handling. For sensitive records like payslips, configure responses so they are **never cached publicly or dumped unredacted into logs**—for example, setting `Cache-Control: no-store` per system policy. `no-store` does not replace authorization, yet it closes another leakage vector.

### 8.1. Do Not Store Request State via Singleton Setters

Wrong:

~~~ts
presenter.setLocale(req.verifiedPreferences.locale);
presenter.setEmployee(req.auth.employeeId);
presenter.present(output);
res.render("payslip", { vm: presenter.getViewModel() });
~~~

Because the setters write into the same shared presenter, another request can interleave and overwrite the locale, actor, or result. Even if the result itself was not swapped, request A could receive B's English labels or wrong time zone.

Better:

~~~ts
const vm = presenter.present(output, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
res.render("payslip", { vm });
~~~

The presenter does not need to know the actor or tenant to authorize anything; the use case already did that. If the view needs a viewer label, **pass only fields explicitly permitted by application**, never the whole authentication object.

## 9. Request Scope and Dependency Injection: Which Lifetimes Are Safe?

Many DI containers provide common lifetimes:

| Lifetime | Characteristic | Safe for Presenter? | Risk |
| --- | --- | --- | --- |
| **Singleton / application-scoped** | One instance reused across many requests. | **Yes**, if stateless and its dependencies hold no per-request data. | Mutable `currentResult`/`currentActor` leaks across requests. |
| **Request-scoped** | A fresh instance per HTTP request. | Yes, when a stateful presenter is required per request. | Jobs/CLIs lack HTTP scope; leaks if object escapes into a singleton/cache. |
| **Transient** | New instance created on each resolve. | Yes, though **not automatically** equivalent to per-request. | Instance can get captured by a singleton; DI overhead/tracking risks. |
| **Manual per-operation** | Fresh instance/closure created for each operation. | Yes, especially with classic output boundaries. | Must drop references afterward and prevent accidental reuse. |

In small web apps, a **stateless presenter** is usually simpler and more robust than relying entirely on request scope. Request scope is a valid tool when a framework mandates a stateful output boundary, provided you understand how the container resolves and captures dependencies.

### 9.1. Transient Does Not Help If Captured by a Singleton

~~~ts
// Registered as "transient" yet held inside a singleton service:
class SharedHandler {
  constructor(private readonly presenter: StatefulPresenter) {}
}
~~~

If `SharedHandler` is constructed once, the presenter injected once lives as long as that handler. Naming a registration `"transient"` does not guarantee a **fresh instance per request**.

### 9.2. Request-Scoped Still Leaks If Written to a Module Variable

~~~ts
let latestVm: PayslipViewModel | null = null;

function renderWithinRequestScope(vm: PayslipViewModel) {
  latestVm = vm; // Escapes request data into module scope.
}
~~~

The presenter's DI lifetime no longer matters if code stores personal data in an application-wide variable. Trace **the entire lifetime of data and references**, not just DI decorators.

### 9.3. Separating Immutable Dependencies from Per-Request State

A **stateless** locale formatter can be shared. Context such as locale, time zone, permissions, and salary data must travel **with the call**. If using a per-request render callback, the callback can capture that request's `res`, but never store that callback in a singleton after the request completes.

## 10. Classic Output Boundary: Avoiding Stateful Singleton Presenters

A Clean Architecture variant has the interactor invoke an **output boundary interface** defined by application and implemented by an outer presenter. When using this style, design lifetimes explicitly.

### 10.1. Output Boundary Contract

~~~ts
// application/payslip-output-boundary.ts
import type {
  GetPayslipResult,
} from "./get-payslip-contract";

export interface PayslipOutputBoundary {
  present(output: GetPayslipResult): void | Promise<void>;
}
~~~

**The interactor imports only this interface** when configured to call `await boundary.present(result)`. It never imports `HttpPayslipPresenter`. The key question then becomes how the composition root binds a presenter to **one specific request**.

### 10.2. Unsafe Pattern

~~~ts
// Do not do this: singleton presenter holding mutable response.
class UnsafeHttpOutputPresenter implements PayslipOutputBoundary {
  private response: HttpResponse | null = null;

  setResponse(res: HttpResponse): void {
    this.response = res;
  }

  present(output: GetPayslipResult): void {
    this.response?.json(mapToViewModel(output));
  }
}
~~~

Request A calls `setResponse(resA)`, then the use case `await`s a database read. Request B calls `setResponse(resB)`. When A's use case finishes, the presenter writes **A's data into `resB`**. This is an even more dangerous variant: not only are view models mixed, **the response destination itself is hijacked**.

### 10.3. Safe Pattern: Per-Invocation Boundary / Closure

~~~ts
// presentation/create-request-payslip-output.ts (illustrative code)
import type {
  PayslipOutputBoundary,
} from "../application/payslip-output-boundary";
import type {
  GetPayslipResult,
} from "../application/get-payslip-contract";
import type { PayslipViewModel } from "./payslip-view-model";
import {
  PayslipPresenter, type PresentationOptions,
} from "./payslip-presenter";

export function createRequestPayslipOutput(
  presenter: PayslipPresenter,
  options: PresentationOptions,
  deliver: (output: GetPayslipResult, vm: PayslipViewModel) => void,
): PayslipOutputBoundary {
  return {
    present(output) {
      const vm = presenter.present(output, options);
      deliver(output, vm);
    },
  };
}
~~~

In this illustration, `deliver` is created **inside request scope** so it closes over the right `res`. The interactor/output boundary is bound per invocation, never reusing a mutable singleton. `present()` processes the output once without writing to shared fields.

A typing note: if async rendering is added, the callback can return `Promise<void>` and the output boundary must `await` it per contract. If the client disconnects, inspect `AbortSignal`/stream lifecycle in the outer layer and never let a singleton presenter hold expired callbacks.

### 10.4. Do Not Re-engineer the Entire Interactor Unnecessarily

When the use case returns an output DTO as in Sections 6–8, the simplest path is **having the controller call a pure presenter**. Pick the classic output boundary only when it brings concrete value to the system (such as presenter callbacks, output pipelines, or consistency with existing architecture). Both are valid when the **Dependency Rule** and **request isolation** hold.

## 11. Sequence Diagram: From Shared Bug to Isolated Data

~~~mermaid
sequenceDiagram
  participant A as Request A
  participant B as Request B
  participant U as GetPayslip Use Case
  participant P as Stateless Presenter
  participant RA as Response A
  participant RB as Response B
  A->>U: execute(A, verified actor A)
  B->>U: execute(B, verified actor B)
  U-->>B: outputB
  B->>P: present(outputB, optionsB)
  P-->>B: vmB (fresh object)
  B->>RB: render(vmB)
  U-->>A: outputA
  A->>P: present(outputA, optionsA)
  P-->>A: vmA (fresh object)
  A->>RA: render(vmA)
~~~

Even when the two calls interleave, `vmA` and `vmB` live in **separate local variables** and are **distinct objects**. The presenter has no `current` field to overwrite. An accompanying invariant: the presenter must never return reused mutable nested references or cache private user data without keyed authorization.

### 11.1. Think in Terms of References, Not Just Variable Names

Two differently named variables `vmA` and `vmB` can still point to the same object:

~~~ts
const vmA = sharedReusableObject;
const vmB = sharedReusableObject;
// vmA === vmB => true.
~~~

Conversely, a stateless singleton presenter can safely be invoked by many requests:

~~~ts
const vmA = presenter.present(outputA, optionsA);
const vmB = presenter.present(outputB, optionsB);
// vmA !== vmB with separately allocated objects.
~~~

**Safety lies in data ownership and mutability**, not necessarily in allocating a new presenter class for every request.

## 12. Caches and Shared Helpers: Share the Right Things with the Right Keys

Some subtle presenter leaks hide not in a `currentViewModel` field, but in **caches** or seemingly harmless helpers:

~~~ts
// Wrong: fixed key causes later requests to read the previous request's response.
const cachedPayslip = new Map<string, PayslipViewModel>();

function cacheViewModel(vm: PayslipViewModel): PayslipViewModel {
  cachedPayslip.set("latest", vm);
  return cachedPayslip.get("latest")!;
}
~~~

Even if a cache belongs to a single route, all users hit that route. If the cache holds sensitive results and the key fails to encode the full **access scope**, data can be served to the wrong person.

### 12.1. Classify Data Before Caching

| Item to Cache | Safe to Share? | Conditions |
| --- | --- | --- |
| Immutable i18n label dictionary. | Usually yes. | Contains no personal data; never mutated during requests. |
| Formatters without mutable user state. | Yes. | Locale/time zone are arguments or formatters are keyed accurately. |
| Compiled static templates. | Usually yes. | Template contains no already-rendered user data. |
| SSR HTML containing employee name and salary. | **Never cache publicly.** | If private caching is truly required, enforce proven auth, keys, and invalidation. |
| `GetPayslipResult` or `PayslipViewModel`. | **Do not globally cache by default.** | Cache only with explicit need, partitioned by actor/tenant/permission, TTL, and security controls. |
| Identity data in `req.auth`. | No. | Keep inside request context; never store in singletons. |

A proper private cache key might need `tenantId`, `actorId`, `resourceId`, language, data version, and **current permissions**. Yet **putting enough fields in the key does not automatically guarantee safety**: permissions can be revoked, resource ownership can change, invalidation can lag, or data may be too sensitive to store at all. For payslips, **never caching personal responses in a shared cache** by default is simpler and safer.

### 12.2. HTTP Caching Is a Separate Boundary

Caches exist outside application code too: proxies, CDNs, browsers, service workers, and SSR layers all cache. For salary data, the HTTP adapter must apply suitable headers, for instance:

~~~ts
// HTTP adapter: example headers for sensitive responses.
res.setHeader("Cache-Control", "no-store");
res.setHeader("Vary", "Accept-Language");
~~~

`no-store` instructs caches not to store the payload; also consider any additional headers required by your infrastructure and organization policy. `Vary` does not isolate data per user on its own and never replaces `no-store`. When behind a CDN or reverse proxy, verify real configuration and write integration tests covering response delivery.

**Never place HTTP cache policies in the domain**: that is an adapter/operations responsibility. The use case still decides who may read; caches must never bypass permissions.

### 12.3. Helpers Holding `currentLocale` Also Leak Context

Wrong:

~~~ts
class SharedMoneyFormatter {
  private locale: "vi-VN" | "en-US" = "vi-VN";

  setLocale(locale: "vi-VN" | "en-US") {
    this.locale = locale;
  }

  format(amount: bigint) {
    return new Intl.NumberFormat(this.locale).format(amount);
  }
}
~~~

If the formatter is a singleton, A calls `setLocale("vi-VN")`, then B calls `setLocale("en-US")` before A formats—so A gets B's locale. That may not leak B's salary figure, yet it still **leaks context across requests**. Fix it:

~~~ts
class MoneyFormatter {
  format(
    amount: bigint,
    locale: "vi-VN" | "en-US",
  ): string {
    return new Intl.NumberFormat(locale, {
      style: "currency", currency: "VND",
      maximumFractionDigits: 0,
    }).format(amount);
  }
}
~~~

A cache of formatters keyed by locale can make sense **provided each formatter is read-only when used** and holds no user data; there is no need to store "current locale" on the formatter.

## 13. Leakage Hotspots Beyond Ordinary Controllers

### 13.1. Server-Side Rendering (SSR)

SSR typically serves many requests inside one process. If a template assembler, state manager, or presenter module has a variable like:

~~~ts
// Wrong: module-scoped object used to accumulate SSR view model.
const serverPageState = { currentPayslip: null as unknown };

export function preparePage(payslip: PayslipViewModel) {
  serverPageState.currentPayslip = payslip;
  return serverPageState;
}
~~~

one request can render data overwritten by another request, or the SSR framework can serialize stale state into HTML hydration payloads. **Module scope is not request scope.**

Construct **a fresh page context per render**, storing no user-specific objects in module state. If the framework provides an SSR request context, verify that it genuinely isolates requests rather than wrapping a mutable global store behind a singleton facade.

### 13.2. Async Formatters, Localization Services, and Callbacks

A presenter might need async I/O to load localization resources:

~~~ts
// Unsafe if "currentOutput" is a singleton field.
async function presentAsync(output: GetPayslipResult) {
  this.currentOutput = output;
  const translations = await loadTranslations();
  return mapWithTranslations(this.currentOutput, translations);
}
~~~

While `await loadTranslations()` suspends, another request can overwrite `currentOutput`. The right way is keeping `output` in an **invocation-local parameter/variable** and passing it straight to the mapper:

~~~ts
async function presentAsync(
  output: GetPayslipResult,
  locale: "vi-VN" | "en-US",
): Promise<PayslipViewModel> {
  const translations = await loadTranslations(locale);
  return mapWithTranslations(output, translations);
}
~~~

This is illustrative code; `loadTranslations` and `mapWithTranslations` are assumed to be implemented in the presentation layer. **Cached translation resources** can be shared per locale when immutable; **user outputs** stay local variables.

### 13.3. Streaming and Server-Sent Events

With streaming HTML or SSE, a response outlives a normal HTTP request; multiple streams emit chunks concurrently. A presenter storing `this.response = res` and writing chunks from callbacks easily writes to the wrong stream if reused.

Use **a dedicated stream writer or callback per connection**, with explicit lifecycle, cancellation, and cleanup. Multi-user events must be authorization-filtered **before emission**; the presenter must never act as a tenant router based on a global `currentTenant` variable.

### 13.4. Background Jobs and Asynchronous Events

Workers processing multiple jobs in one process face the exact same hazard as HTTP. If a notification email presenter saves `lastRecipient`/`lastBody` or global template context, job B can send an email built from job A. Use a pure contract instead:

~~~ts
type MessageRenderInput = Readonly<{
  recipientId: string;
  payload: Readonly<{ reference: string; messageCode: string }>;
}>;

function renderNotification(
  input: MessageRenderInput,
): Readonly<{ subject: string; body: string }> {
  return {
    subject: "Thông báo " + input.payload.reference,
    body: "Mã nội dung: " + input.payload.messageCode,
  };
}
~~~

Recipients and eligibility must be determined by the use case / notification policy from trusted data. The renderer never reads "most recent recipient" or caches sent messages in a mutable singleton.

### 13.5. GraphQL Resolvers, WebSockets, and UI Server Components

A resolver or WebSocket handler can call the same presenter many times within one connection or across subscriptions. Each **operation/subscription** needs an independent context; an authenticated connection does not imply every requested resource is authorized.

Frameworks may offer request-scoped contexts, yet do not treat them as an implicit shield for **module variables, caches, and callbacks**. Audit lifetimes and where user data gets captured.

## 14. Security Boundaries: Access Control, Data Minimization, and Errors

A stateless presenter is an **isolation measure**, not an authentication engine. To prevent leaks, maintain independent layers of defense:

1. **Authentication:** HTTP/CLI/workers have a verified actor and never accept self-asserted identity from caller input.
2. **Authorization:** use cases verify resource- and tenant-level permissions rather than relying solely on role checks in controllers.
3. **Data minimization:** output DTOs contain only fields the caller needs and is permitted to see; never pass raw entities/ORM models.
4. **Request isolation:** results, options, presenter callbacks, and view models have bounded lifetimes.
5. **Secure rendering:** escape dynamic data, never build raw HTML from untrusted strings, and avoid unsafe DOM insertion.
6. **Secure caching/delivery:** sensitive responses are never publicly cached; headers and CDN/proxy layers are verified.
7. **Logging/observability:** log only error codes, controlled request/correlation IDs, and safe metadata; never log full payslips.
8. **Error handling:** never expose stack traces, raw SQL, access tokens, or another request's data to clients.

### 14.1. The "Do Not Leak Existence" Principle

In `GetPayslip`, both a nonexistent ID and another employee's payslip return `NOT_FOUND`. This limits ID-guessing enumeration of other people's resources. The presenter turns `NOT_FOUND` into a neutral message.

Returning the same application code does not close every side channel (timing, logs, caches, payload sizes), yet it prevents **direct existence disclosure**. If HR admins are allowed to view other people's payslips, build a **dedicated use case and permission policy**, never a bypass flag like `showAny=true` in the presenter.

### 14.2. Do Not Pass the Full Auth/Request Context into the Presenter

Wrong:

~~~ts
const vm = presenter.present(output, req); // Passing the entire request.
~~~

This couples the presenter to the framework and exposes cookies, headers, sessions, tokens, and unneeded data. The right contract:

~~~ts
const vm = presenter.present(output, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
~~~

If some actor display info is needed (like the viewer's name), the use case or an appropriate application output must **decide which fields to expose**. The presenter never queries the employee repository from `req.auth`.

### 14.3. Do Not Share References to Sensitive Objects

Marking a type `readonly` in TypeScript does not stop JavaScript from mutating objects at runtime. When results contain arrays:

~~~ts
type Rows = readonly { id: string; amountVnd: string }[];

function presentRows(rows: Rows) {
  // Never return a mutable array reused across requests.
  return rows.map((row) => ({
    reference: row.id,
    amountText: row.amountVnd,
  }));
}
~~~

When mapping to a view model, allocate new objects/arrays carrying only allowed fields. If caching nested objects, analyze reference sharing and invalidation carefully; shallow `Object.freeze` does not protect the whole tree.

### 14.4. Incident Severity Does Not Depend on UI "Flashing for a Split Second"

A response carrying someone else's data can be cached by browsers, read by extensions, recorded in logs, screenshotted, or persisted by API consumers. Once discovered, handle it as a **data breach incident**—following organizational response procedures, access containment, and impact assessment—not merely patching a label and closing the ticket.

## 15. Deterministic Concurrency Testing, Not Luck

Testing is not about "firing lots of requests and hoping to catch a leak". Race conditions can be rare, so **control execution order** using barriers or deferred promises.

### 15.1. Testing the Bad Interleaving to Prove the Bug

The code in Section 2.1 demonstrates `present(A) → present(B) → get(A)`. Turn it into a regression test during refactoring:

~~~ts
// Test simulating the old shared presenter, asserting expected safe behavior.
const pendingA = requestA();
const resultB = await requestB();
releaseA();
const resultA = await pendingA;

// Under the old design, this assertion FAILS (exposing the bug).
assert.equal(resultA.ownerId, "A");
assert.equal(resultB.ownerId, "B");
~~~

In a real suite, put this alongside `UnsafePresenter`, `requestA`, and `requestB` from Section 2.1 and run it **before fixing** so you see it fail. After switching to a stateless presenter, the test passes and **no longer relies on `getLastViewModel()`**.

### 15.2. Testing a Stateless Presenter with Distinct Inputs

~~~ts
// presentation/payslip-presenter.test.ts
import { strict as assert } from "node:assert";
import { PayslipPresenter } from "./payslip-presenter";
import type {
  GetPayslipResult,
} from "../application/get-payslip-contract";

const makePaid = (
  id: string,
  netVnd: string,
): GetPayslipResult => ({
  ok: true,
  payslipId: id,
  period: "2026-11",
  status: "PAID",
  grossVnd: netVnd,
  deductionVnd: "0",
  netVnd,
  paidAtEpochMs: 1_800_000_000_000,
});

const sharedPresenter = new PayslipPresenter(); // Stateless singleton.
const options = {
  locale: "vi-VN" as const,
  timeZone: "Asia/Ho_Chi_Minh" as const,
};

const vmA = sharedPresenter.present(makePaid("SLIP-A", "20000000"), options);
const vmB = sharedPresenter.present(makePaid("SLIP-B", "35000000"), options);

assert.notStrictEqual(vmA, vmB); // Two independent objects.
assert.equal(vmA.kind, "ready");
assert.equal(vmB.kind, "ready");
if (vmA.kind === "ready" && vmB.kind === "ready") {
  assert.equal(vmA.reference, "SLIP-A");
  assert.equal(vmB.reference, "SLIP-B");
  assert.notEqual(vmA.netText, vmB.netText);
  assert.equal(vmA.reference, "SLIP-A"); // B did not alter A.
}
~~~

Because `present()` here is synchronous, calling it back-to-back checks **no shared result object is reused**. For an async presenter, add tests that interleave across `await`. With nested data, mutate/modify B's output (where permissible) and assert A remains unaffected.

### 15.3. Async Test with Barriers and Concurrent Requests

The next example **reuses** `PayslipPresenter` and `makePaid` defined in Section 15.2; if split into a separate test file, import or declare them there.

~~~ts
// Simulates async translation loading with deterministic ordering.
import { strict as assert } from "node:assert";

let unblockA!: () => void;
const holdA = new Promise<void>((resolve) => {
  unblockA = resolve;
});

const presenter = new PayslipPresenter();
const optionsA = {
  locale: "vi-VN" as const,
  timeZone: "Asia/Ho_Chi_Minh" as const,
};
const optionsB = {
  locale: "en-US" as const,
  timeZone: "UTC" as const,
};

async function renderA() {
  const outputA = makePaid("SLIP-A", "20000000");
  await holdA; // A pauses before mapping.
  return presenter.present(outputA, optionsA);
}

async function renderB() {
  const outputB = makePaid("SLIP-B", "35000000");
  return presenter.present(outputB, optionsB);
}

const pending = renderA();
const readyB = await renderB();
unblockA();
const readyA = await pending;

assert.equal(readyA.kind, "ready");
assert.equal(readyB.kind, "ready");
if (readyA.kind === "ready" && readyB.kind === "ready") {
  assert.equal(readyA.reference, "SLIP-A");
  assert.equal(readyB.reference, "SLIP-B");
  assert.notEqual(readyA.netText, readyB.netText);
}
~~~

This tests **output and options isolation**. With a genuinely async presenter, place the barrier inside its dependency (e.g., translation loader) to force the schedule `A starts → B finishes → A resumes` and assert A's output does not pick up B's context. Never rely on random delays or running a test a million times hoping to trigger a race.

### 15.4. Testing That View Model Objects Are Not Reused

The check below continues using `presenter`, `options`, and `makePaid` from the test examples above.

A useful invariant:

~~~ts
const vm1 = presenter.present(makePaid("SLIP-1", "12345"), options);
const vm2 = presenter.present(makePaid("SLIP-2", "67890"), options);

assert.notStrictEqual(vm1, vm2);
assert.equal(vm1.kind, "ready");
if (vm1.kind === "ready") {
  assert.equal(vm1.reference, "SLIP-1");
}
~~~

If a presenter returns the same mutable object and overwrites its fields across calls, this test catches it. Note that **not every reuse of immutable objects is wrong** (for instance, a public error view model holding zero private data could be shared). For **sensitive results**, allocate fresh objects to reduce risk and simplify verification.

## 16. Boundary-Based Testing Matrix

| Behavior to Prove | Owner | How to Test |
| --- | --- | --- |
| User A cannot view User B's payslip. | Use case / authorization. | Fake reader returns slip B; result is `NOT_FOUND`. |
| Tenant A cannot read Tenant B's slip. | Application + persistence port. | Unit test guarding tenant; integration test checking SQL filtering. |
| Gross, deduction, net math is exact. | Domain `Payslip`. | Unit tests for small/large values, negatives, deductions > gross. |
| Presenter has no `lastViewModel`. | Presentation design. | Code review and reference-non-sharing test. |
| Interleaved requests never mix outputs. | Controller / presenter lifecycle. | Deterministic concurrency test with barriers. |
| Locale A does not affect locale B. | Presenter + formatting helpers. | Interleaved `vi-VN` and `en-US` tests. |
| Presenter never mutates input DTO. | Presenter. | Deep-freeze input in tests, assert no side effects. |
| View model has no tokens, accounts, or raw DTOs. | Output boundary / presenter. | Key allowlist and serialized-response assertions. |
| HTTP never reads actor from request body. | HTTP auth adapter. | Middleware/route tests with spoofed actor fields. |
| Salary data is never publicly cached. | HTTP / proxy / CDN. | Integration tests checking headers and edge/cache config. |
| Output boundary presenter is created per request. | Composition root / DI. | Concurrency integration test with two independent responses. |
| View uses safe escaping. | Template / UI adapter. | Security/component tests with strings containing special chars. |
| Interactor imports no presenter, ORM, or HTTP. | Architecture boundary. | Static import graph / lint rules. |
| Private data is never logged in full. | Observability adapter. | Log redaction tests and trace payload audits. |
| WebSockets/workers never use `lastRecipient`. | Worker / presenter lifecycle. | Interleaved messages/connections and duplicate delivery tests. |

### 16.1. Unit Testing the Use Case with a Fake Repository

~~~ts
// application/get-payslip.test.ts (illustrative)
import { strict as assert } from "node:assert";
import { Payslip } from "../domain/payslip";
import { GetPayslip } from "./get-payslip";
import type { PayslipReader } from "./payslip-ports";

let reads = 0;
const reader: PayslipReader = {
  async findByIdForTenant() {
    reads += 1;
    return Payslip.restore({
      id: "SLIP-B",
      tenantId: "TENANT-B",
      employeeId: "EMP-B",
      period: "2026-11",
      grossVnd: 30_000_000n,
      deductionVnd: 5_000_000n,
      status: "PAID",
      paidAtEpochMs: 1_800_000_000_000,
    });
  },
};

const useCase = new GetPayslip(reader);
const result = await useCase.execute({
  payslipId: "SLIP-B",
  actor: { tenantId: "TENANT-A", employeeId: "EMP-A" },
});

assert.deepEqual(result, { ok: false, code: "NOT_FOUND" });
assert.equal(reads, 1);
~~~

The fake intentionally returns another tenant's payslip to prove the use case **does not blindly trust** the port. However, it does not prove the SQL adapter filters tenants properly; write an integration test against a real database with two tenants and two distinct payslip IDs.

### 16.2. Testing the HTTP Adapter Isolated from the Use Case

Give the controller a fake `GetPayslipInputBoundary` that simply asserts `actor.tenantId`, `actor.employeeId`, and `payslipId`, or returns `NOT_FOUND`. Controller tests should verify:

- Actor comes from verified middleware; body/query cannot escalate permissions.
- Request A gets output A on `resA`, and request B gets output B on `resB`, even when fake DB reads finish out of order.
- `Cache-Control: no-store` or the required cache policy is applied.
- Error results map to proper statuses without leaking stack traces.
- The presenter receives the locale/time zone of the **same request**, not global state.

These tests **do not replace** domain salary unit tests or use-case authorization tests. Each layer proves its own contract.

### 16.3. Do Not Rely Solely on Sequential Integration Tests

If every test sends request A, awaits completion, and then sends request B, a mutable singleton can look completely fine. Add **overlapping** tests with barriers placed:

1. After A receives its output but before A renders.
2. While A awaits translation/template loading.
3. While A is streaming and B overwrites the current response.
4. When request A aborts while async callbacks still hold references.

Just **two requests** with a controlled schedule are enough to catch many cross-request bugs. Fuzz or stress tests can supplement them, never replace deterministic tests.

## 17. Diagnosing an Existing Codebase with Shared Presenters

A review can start by mapping **who owns what**, then searching the codebase to locate risk hotspots. Signals to inspect:

| Signal | Diagnostic Question | Remediation |
| --- | --- | --- |
| `static currentViewModel` or `module.exports.lastResponse`. | Could it hold the previous request's data? | Remove state or move to local variables. |
| `present(input)` returns `void` and `getViewModel()` is called later. | Can the same instance serve multiple requests? | Return view model directly or use request-scoped boundary. |
| `presenter.setUser()/setLocale()/setResponse()`. | Who resets it? Are there `await`s between set and use? | Pass context as parameters, not shared setters. |
| DI registers `singleton` for a stateful presenter. | Does its lifetime exceed the HTTP request/operation? | Make stateless or allocate per operation. |
| `const state = {...}` outside the handler. | Is that object overwritten on each request? | Initialize state inside the handler. |
| Cache key uses only route or resource ID. | Does it include permissions/tenant/locale/version? | Avoid caching private data by default; design explicit policy. |
| Singleton SSR store hydrated from shared state. | Can request B alter A's state before serialization? | Request-local store, never global user state. |
| Async callback reads `this.currentUser`. | Can another request change the field before callback runs? | Capture immutable data in per-invocation closure. |
| Stream writer stored on a singleton field. | Could a chunk go to the wrong client? | Per-connection writer/context. |
| Logging full `output`, `vm`, or `req`. | Does it contain salaries, tokens, or PII? | Data minimization and redaction. |

### 17.1. Inspect Both Dependency Graph and Object Lifetimes

A codebase can obey the Dependency Rule in its imports yet still leak through shared state. Inspect two distinct graphs:

- **Source dependency graph:** do domain/application depend on presentation or frameworks?
- **Ownership/lifetime graph:** what retains references to outputs, view models, requests, and responses? How long does that instance live? Can multiple operations access it?

Fixing import direction does not fix lifetimes. Adding request scope does not fix business authorization. Solve each boundary according to its true nature.

### 17.2. Prioritize "Shared Mutable + Sensitive + Async"

When triaging a review, start wherever all three meet:

1. Shared mutable fields or caches.
2. Results containing private, sensitive, or tenant-specific data.
3. `await`, callbacks, streaming, or concurrent work between write and read.

That combination poses high risk for B overwriting A. Still, do not overlook **synchronous reference aliasing**: a shared object mutated before serialization can leak even without an `await` inside the presenter.

### 17.3. Observe Without Creating New Data Leaks

When investigating incidents, log **`requestId`**, error codes, and permitted/masked/hashed identifiers per policy. Never dump entire payslips or view models into logs to "prove" a bug. Control access, retention, tracing, error reporting, and third-party telemetry pipelines.

## 18. Step-by-Step Refactoring from a Stateful Presenter to Request Isolation

A safe migration path for a live system:

1. **Identify sensitive data** in outputs/view models and authorized recipients. Capture authorization rules in tests.
2. **Map lifetimes** of controllers, interactors, presenters, caches, renderers, and callbacks; flag singletons and static/module scope.
3. **Write a deterministic reproduction test** for `A writes → B writes → A reads` using barriers. Confirm it fails before editing.
4. **Separate output contracts** from HTTP/ORM/SDK; return meaningful application DTOs free of unnecessary sensitive data.
5. **Move permission/money/status policies into domain/use cases** if they currently live in the presenter; avoid mixing business rule changes with the refactor.
6. **Change the presenter API** from `present(output): void` + `getViewModel()` to `present(output, options): ViewModel`.
7. **Delete per-request mutable fields** such as `this.current`, `this.actor`, `this.locale`, and `this.response`; retain immutable shared config if needed.
8. **Ensure each call creates its own view model** and never returns references to reused objects. Audit nested arrays/objects.
9. **Simplify the controller**: `const output = await useCase.execute(input)`; `const vm = presenter.present(output, options)`; render `vm` from a local variable.
10. **If a stateful classic output boundary is mandatory**, construct the presenter boundary/closure per request and never capture it in a singleton.
11. **Audit SSR, workers, streams, caches, and async callbacks** to ensure none retain stale state or wrong responses.
12. **Run unit, concurrency, integration, and architecture tests**, verifying money accuracy, permissions, locales, and headers/caching.
13. **Audit logging, tracing, and error handling** so sensitive data is not leaked through another channel.
14. **Remove old APIs** and alternate rendering paths so no route keeps using `lastViewModel`.

### 18.1. Before-and-After Comparison

| Before Refactor | After Refactor | Value |
| --- | --- | --- |
| `presenter.present(A); presenter.getViewModel()` | `const vmA = presenter.present(A, optionsA)` | No shared "current" state needed. |
| Singleton `presenter.setResponse(res)` | `render(vm, res)` inside request or per-request closure | Right response destination. |
| `presenter.setLocale(locale)` | `present(output, {locale, timeZone})` | No mixed locale context. |
| `cachedVm["latest"]` | No default caching of sensitive data | Prevents delivering others' data. |
| Fixing overdue/money rules in presenter | Domain/use case decides, presenter only formats | Consistent policy across all channels. |
| Sequential test A then B | Barrier-interleaved test checking A and B | Deterministic race reproduction. |

### 18.2. Do Not Use a Global Mutex as a Default Fix

One might consider putting a global lock around `present()` and `getViewModel()`. Yet if the lock spans `await`/rendering, it serializes every request into a queue, creating bottlenecks and deadlock/reentrancy hazards—and it still fails to protect shared references or caches elsewhere.

**Eliminating shared mutable per-request state is nearly always better than locking it.** Synchronization makes sense only for genuinely unavoidable shared resources designed and measured as a distinct capability.

### 18.3. Do Not Just Flip a DI Scope and Ignore the Code

Changing `@Singleton` to `@RequestScoped` reduces risk, yet you must still verify:

- Is `Presenter.current` stored in a static or module variable?
- Is a request-scoped object cached or retained by reference after the response ends?
- Do CLIs, workers, and WebSockets have equivalent scopes?
- Does any code bypass DI and reuse an instance differently?

The ultimate goal is **private data owned by the right operation**, not merely applying an annotation.

## 19. Practice Exercises

### Exercise A — Reproducing a Cross-Request Leak

A `ReportPresenter` has `lastVm` and two methods `present(report)` and `getVm()`. The HTTP handler calls `present`, then `await renderAssets()`, and then calls `getVm`.

**Task:** Write an A/B execution schedule proving A can receive B's data.

**Hint:** A calls `present(A)` → A waits → B calls `present(B)` → A resumes and reads `lastVm=B`. Use a deferred promise instead of `sleep` so the test is deterministic.

### Exercise B — Is a Stateless Singleton Safe?

`MoneyFormatter` has no mutable fields, takes `format(amount, locale)`, and returns a fresh string. `PayslipPresenter` also only has `present(output, options): ViewModel` and caches no responses.

**Task:** Do we need to instantiate both classes anew for every request?

**Hint:** Not required. Stateless instances may be shared if inputs/outputs are not shared mutably and internal dependencies hold no user state.

### Exercise C — Captured Transient

The DI container registers `StatefulPresenter` as transient, yet injects it once into a singleton `ReportController` at bootstrap.

**Task:** Explain why transient does not guarantee isolation.

**Hint:** The instance is created once when the singleton controller is built and lives as long as that controller. Use a stateless presenter or genuinely resolve the presenter per request/operation.

### Exercise D — Right Actor, Wrong Response

Use case A checks permissions accurately and returns A's payslip. The controller calls `sharedPresenter.setResponse(resA)`, then awaits the database. B calls `setResponse(resB)`. A finishes and the presenter writes A's data to `resB`.

**Task:** Which layer owns this bug, and how do you fix it?

**Hint:** This is a response-routing/lifetime bug in the presenter/adapter, not a domain calculation error. Use a request-scoped output boundary or per-request closure; even better when appropriate, have the use case return a DTO and let the controller render locally.

### Exercise E — Is Caching by Resource ID Enough?

An SSR cache does `cache[payslipId] = html`, ignoring tenant/actor and lacking invalidation when permissions change.

**Task:** Why is this risky even when every payslip has a unique ID?

**Hint:** A resource ID does not prove the caller is authorized; caching can bypass the use case. For salary data, prefer `no-store`; if private caching is required, enforce complete permission keys, invalidation, and CDN/proxy integration tests.

### Exercise F — Labels and Multilingual Context

A singleton presenter stores `currentLocale`. A chooses `vi-VN`, B chooses `en-US`; A's output subsequently renders in English.

**Task:** Classify the severity of this bug and refactor the API.

**Hint:** This is context leakage via shared mutable state; it might not expose B's private data yet proves isolation is broken. Switch to `present(output, { locale, timeZone })`; immutable dictionaries may remain shared.

### Exercise G — Can Deep Freeze Cure a Singleton Leak?

A presenter builds `Object.freeze({ rows: sharedRows })`, yet `sharedRows` gets items pushed/removed by another request.

**Task:** Explain what happens.

**Hint:** `Object.freeze` on the outer object is shallow; nested arrays remain mutable. Copy data intentionally, manage ownership, keep view models immutable, and never share per-user collections.

### Exercise H — When Only Sequential Tests Exist

The current suite runs 300 HTTP tests sequentially and all pass. In production, occasionally A's payslip is returned to B.

**Task:** Propose stronger tests.

**Hint:** Run two requests concurrently, place a barrier controlling callbacks between `present` and `render`, finish B before A, and assert response destinations. Add tests for singleton/request scopes, SSR caching, streaming, and logging if applicable.

### Exercise I — Presenter Must Not Re-select the Owner

The use case returns a permission-checked `GetPayslipResult`. The presenter also receives `req.query.employeeId` and queries the repository to fetch employee info so it displays "for the right person".

**Task:** Identify two problems.

**Hint:** The presenter is executing business workflows/I/O outside its contract and trusting client-supplied data. The use case/application must decide what content is published; the presenter only maps the right request's output.

### Exercise J — Incident Response After Finding a Leak

A fix removed `lastViewModel`, yet misrouted responses already happened in production. The team plans to close the ticket because the code is patched.

**Task:** What else must be checked?

**Hint:** Assess the scope of exposed responses per organizational process, inspect caches/CDNs/logs/telemetry for retained data, verify concurrency regression tests and access controls, and execute incident response and notification steps per policy/law. Never treat the code patch as the entire remediation.

## 20. Multi-Request Presenter Safety Review Checklist

- [ ] The presenter has no `currentUser`, `currentResponse`, `lastOutput`, `lastViewModel`, or similar shared mutable state.
- [ ] Calling `present(output, options)` returns an isolated view model independent of request order.
- [ ] Options like locale/time zone/format are passed per invocation, never set via singleton setters.
- [ ] Sensitive view models across requests never share the same mutable object reference.
- [ ] Nested arrays and objects are copied/protected properly; `Readonly`/`freeze` is not mistaken for deep isolation.
- [ ] Singletons hold only safe-to-share dependencies/configs/formatters; inner dependencies hold no user data.
- [ ] If a stateful presenter is required, it has genuine request/operation scope and is never captured in a singleton.
- [ ] Classic output boundaries never attach one request's `res` or callback onto a shared presenter.
- [ ] Input adapters build actors strictly from verified auth sources, never from self-asserted body/query fields.
- [ ] Use cases verify permissions by actor, tenant, and resource; never delegate authorization to presenters.
- [ ] Output DTOs contain only allowed fields, with no ORM proxies, tokens, or raw SDK responses.
- [ ] Presenters never calculate money, permissions, statuses, due dates, or other domain policies.
- [ ] Controllers render only the view model built from the **same request's** output in a local variable.
- [ ] SSR, template engines, streaming, WebSockets, and workers use isolated contexts/lifecycles.
- [ ] Caches/SSR/CDNs never serve private content to other users; sensitive data uses `no-store` appropriately.
- [ ] Renderers/templates escape dynamic data and never insert uncontrolled raw HTML.
- [ ] Loggers/telemetry/error handlers never log payslip outputs, sessions, or tokens.
- [ ] Concurrency tests use barriers to reproduce A/B interleaving rather than sequential runs or random sleeps.
- [ ] Domain/application authorization tests and adapter cache/header/DI lifecycle tests exist.
- [ ] Architecture tests keep dependencies pointing inward; domain/application never import concrete presentation frameworks.
- [ ] After refactoring, `setResult`/`getLastResult` APIs and old rendering paths are removed.
- [ ] Incident response procedures exist if another user's data was ever emitted.

## Conclusion

**Cross-request data leakage is an ownership and lifetime bug, not merely a display glitch.** A presenter can sit in the right Interface Adapters ring and satisfy the Dependency Rule while still being unsafe if it is a singleton with a mutable `lastViewModel`, retains the most recent request's `Response`, shares mutable objects, or caches private data without authorization keys.

The preferred design is a **stateless presenter**: each call accepts an **application output DTO** already authorized by the use case along with a **dedicated presentation context**, and returns a **fresh view model**. When the architecture requires a stateful output boundary, create the boundary and response callback **per request/operation**, control lifecycles carefully, and avoid retaining references longer than needed.

In Clean Architecture, the **domain** protects money and invariants, the **use case** protects permissions/tenants and application goals, the **presenter** transforms data into display structures, the **controller/view** delivers data to the right user, and the **composition root** manages wiring and lifetimes. Combined with deterministic concurrency tests, cache/SSR/logging controls, and data minimization, the system prevents cross-user leaks while preserving the freedom to swap frameworks, databases, or presentation without touching business policy.
