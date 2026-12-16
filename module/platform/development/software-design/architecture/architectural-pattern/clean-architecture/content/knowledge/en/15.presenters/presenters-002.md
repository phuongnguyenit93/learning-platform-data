# Distinguishing Output Model from View Model and Response DTO

In Clean Architecture, a Use Case might return the result **"the learner is enrolled in course X, has completed 3/8 lessons, and paid fee Y"**. However, that result does not necessarily have to match the data rendered by the web UI or the JSON exposed by an HTTP API.

Three concepts frequently conflated are:

- **Output Model (Use Case output model):** expresses the outcome of the application goal in terms stable to the business domain.
- **View Model (display-oriented model):** prepares data so a screen or UI component can render easily, including labels, formatting, visual states, and accessibility information.
- **Response DTO (response data transfer object):** the data shape published across a protocol or external contract, such as version 1 of a REST API JSON payload.

**They may carry the same underlying information while serving different responsibilities.** Mixing them up forces the Use Case to know HTTP statuses, locales, CSS, or UI SDKs; or causes the API contract to break accidentally whenever a screen design changes.

This lesson belongs to the **Presenter** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The overall module objective is to apply Clean Architecture according to the **Dependency Rule** to separate Entities and Use Cases from UI, databases, and frameworks; and to design boundaries, adapters, composition roots, and dependency tests so the system is easier to evolve.

**Lesson objectives:** define ownership and responsibilities for each model; design Presenters that do not leak presentation details into the core; choose data conversions at the right boundaries; test data interfaces; and evaluate when models must be separated versus when types can be shared.

## 1. Three Models, Three Different Questions

| Model | Question It Answers | Typically Owned By | Example |
| --- | --- | --- | --- |
| **Use Case Output Model** | "What outcome did the Use Case just achieve, and what data must be exposed to the caller?" | Application | `status: "ACTIVE"`, `completedLessons: 3`, `feeMinorUnits: 450000` |
| **View Model** | "What does the screen need to render and interact properly?" | Presenter / UI adapter | `statusText: "Active"`, `progressText: "3/8 lessons"`, `showCancelButton: true` |
| **Response DTO** | "What structure and format does the API or protocol expose to external consumers?" | HTTP / GraphQL / message output adapter | `status: "active"`, `enrolledAt: "2026-01-01T00:00:00.000Z"` |
| **Domain Model** *(for comparison)* | "Which states are valid and which rules govern the lifecycle?" | Domain | `Enrollment` entity, `canCancel()` method |
| **Request DTO / Use Case Input** *(for comparison)* | "What is the protocol input; what does the Use Case need to fulfill its goal?" | Input adapter / application | `req.params.id` → `GetEnrollmentInput.enrollmentId` |

Even if all three layers use `string` or include `enrollmentId`, they still have different **reasons to change**:

- The business adds a suspended status → the Domain or Output Model may have to change.
- A UI designer wants to display `"In progress"` instead of `"Active"` → the View Model or copy catalog changes.
- API v2 renames `enrolledAt` to `enrollmentDateTime` → the v2 Response DTO changes, without forcing the Use Case to change.
- The database renames a timestamp column → the persistence adapter changes, without forcing all three outputs to change.

**Principle:** a data model should change together with the **responsibility it serves**, not be dragged along by unrelated changes in outer rings.

## 2. Distinguishing Them via a Boundary Diagram

~~~mermaid
flowchart LR
    IN["HTTP / CLI / UI Input Adapter"] --> UC["GetEnrollmentSummary<br/>Use Case"]
    UC --> DOM["Enrollment Entity<br/>Domain Model"]
    UC --> OUT["EnrollmentSummaryOutput<br/>Application"]
    OUT --> WEB["Web Presenter"]
    OUT --> API["HTTP Presenter"]
    WEB --> VM["ReceiptViewModel<br/>UI-ready"]
    API --> DTO["EnrollmentResponseDto<br/>API contract"]
    VM --> UI["Screen / Component"]
    DTO --> CLIENT["REST Client"]
~~~

The diagram illustrates **data flow**. To uphold the Dependency Rule:

- Use Cases and Domain **do not import** `ReceiptViewModel`, `EnrollmentResponseDto`, HTML/CSS, HTTP frameworks, or locale formatters.
- Outer-ring Web Presenters and HTTP Presenters **are allowed to know** the application's output types.
- A screen can consume the View Model directly; a REST API sends the Response DTO through an appropriate serializer.
- A Use Case can be invoked from two adapters without having two interpretations of enrollment rules.

A **Presenter** does not have to be a class named `Presenter`. It can be a mapper function, a converter class, or an object implementing an output boundary. Its job is to **transform the application result into the shape a consumer needs**.

## 3. Output Model: The Language of an Application Outcome

A Use Case Output Model typically expresses:

1. Whether the goal succeeded or was rejected and how.
2. What information the caller needs to continue the workflow or present the outcome.
3. Data that retains its meaning when replacing HTTP with CLI, mobile, or another entry point.
4. No information that the calling actor is unauthorized to see.

Example:

~~~typescript
// application/GetEnrollmentSummary.ts
export type EnrollmentSummaryOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  status: "ACTIVE" | "CANCELLED";
  completedLessons: number;
  totalLessons: number;
  feeMinorUnits: number;
  feeCurrency: "VND" | "USD";
  enrolledAtEpochMs: number;
  allowedActions: ReadonlyArray<"CANCEL">;
}>;

export type GetEnrollmentSummaryResult =
  | Readonly<{ kind: "SUCCESS"; output: EnrollmentSummaryOutput }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "FORBIDDEN" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;
~~~

`feeMinorUnits` is the amount in agreed minor units, not a formatted string. `enrolledAtEpochMs` is an instant measured from Unix epoch (milliseconds), not a date-time sentence in the user's language. `status` is the domain state the operation must distinguish, not a color or icon name.

**An output can represent a failure instead of success data.** In the example, `GetEnrollmentSummaryResult` is the outcome of the operation, while `EnrollmentSummaryOutput` is the payload on success. This distinction lets the presenter map errors to UI messages or HTTP statuses without forcing the Use Case to return code `404` or the string `"Not found"`.

### What Should Not Appear in an Output Model

~~~typescript
// ANTI-PATTERN: application output containing presentation/transport details.
type BadEnrollmentOutput = {
  html: string;
  cssClass: "text-green-500" | "text-red-500";
  toastMessageVi: string;
  httpStatusCode: number;
  expressResponse: unknown;
  prismaEnrollment: unknown;
};
~~~

These fields have reasons to change outside business responsibilities: CSS design, language, framework, and database. They belong in adapters if actually needed.

**This does not mean output must be artificially minimal.** If multiple consumers need progress info or cancellation eligibility, the output can expose that data under a clear application contract. However, it should not dictate how to draw a button or format money.

## 4. View Model: Data Prepared for a Screen

A View Model answers: **"What display data and presentation states does the component need to render without knowing business rules or complex formatting?"**

For example, an enrollment detail screen might need:

~~~typescript
// adapters/web/ReceiptViewModel.ts
export type ReceiptViewModel = Readonly<{
  heading: string;
  statusText: string;
  statusTone: "positive" | "muted";
  progressText: string;
  progressPercent: number;
  progressAriaLabel: string;
  feeText: string;
  enrolledAtText: string;
  showCancelButton: boolean;
  cancelButtonLabel: string;
}>;
~~~

This is a **screen-oriented model**, not a model for calculating enrollment rules. Several fields are derived purely for presentation:

- `progressText`: `"3/8 bài học"`.
- `progressPercent`: `37.5` to feed a progress bar when the total is greater than `0`.
- `statusTone`: visual semantic group `"positive"` / `"muted"`; the UI chooses the actual colors.
- `feeText`: fee formatted according to locale and currency.
- `enrolledAtText`: date/time in the viewer's time zone.
- `progressAriaLabel`: accessibility string for the progress bar.

**A View Model is not a new Entity.** It does not persist business state, start transactions, or decide on its own whether an enrollment can be cancelled. `showCancelButton` merely reflects the **permission/action published by the Use Case**; the server must re-verify conditions and permissions when it receives an actual cancellation command.

### View Model vs. UI Component

A View Model is **display data or presentation state**. The component performs rendering and handles interaction. A View Model keeps the component from duplicating logic:

~~~typescript
// Conceptual example:
const heading = viewModel.heading;
const statusLabel = viewModel.statusText;
const canShowCancel = viewModel.showCancelButton;
~~~

A View Model does not require a specific class structure or an MVVM framework. Whether in React, Vue, Angular, server-side templates, or a CLI TUI, it remains a presentation data model.

## 5. Response DTO: The Contract Seen by External Clients

A Response DTO belongs to **API protocol and versioning**. It is designed for external consumers, not necessarily for one specific screen.

For example, HTTP API v1 defines this contract:

~~~json
{
  "enrollmentId": "enr-42",
  "course": {
    "id": "course-arch",
    "title": "Clean Architecture"
  },
  "state": "active",
  "progress": {
    "completed": 3,
    "total": 8
  },
  "fee": {
    "amountMinor": 450000,
    "currency": "VND"
  },
  "enrolledAt": "2026-01-01T00:00:00.000Z",
  "allowedActions": ["cancel"]
}
~~~

This contract reflects API-level decisions:

- `state` is lowercase instead of the domain's uppercase enum.
- `course` is a nested object instead of two top-level fields.
- `enrolledAt` is formatted as ISO 8601 UTC rather than a locale-specific date/time.
- `fee` passes integer minor units and currency rather than the string `"450.000 ₫"`.
- `allowedActions` expresses application-determined capabilities, not decoration for one button.

**A Response DTO can be consumed by many kinds of clients.** Mobile may want Vietnamese dates, while an English web app wants a different time zone; one Response DTO can serve both because it carries neutral data at the API contract level.

Another API, such as a BFF (*Backend for Frontend*), may intentionally deliver data tailored to a specific screen. In that case, the Response DTO and View Model can share the same shape. The decision is driven by consumer scope and versioning commitments, not a rigid rule that two layers must always differ.

## 6. Running Example: Viewing an Enrollment Summary

We build the **GetEnrollmentSummary** read flow. A logged-in learner wants to view their own enrollment details. Simple rules in this example:

- Only the learner who owns the Enrollment may view it.
- Enrollment has status `ACTIVE` or `CANCELLED`.
- Progress is non-negative and does not exceed total lessons.
- The learner can only request cancellation while the Enrollment is `ACTIVE`.
- Application output contains no unnecessary personal data.
- The web screen can format by language/time zone; the REST API returns a version-stable contract.

~~~mermaid
sequenceDiagram
    participant Client
    participant Controller as HTTP Controller
    participant UseCase as GetEnrollmentSummary
    participant Store as Repository Port
    participant Domain as Enrollment
    participant Presenter as Presenter
    Client->>Controller: GET /enrollments/enr-42
    Controller->>UseCase: execute(enrollmentId, actorId)
    UseCase->>Store: findById(enrollmentId)
    Store-->>UseCase: Enrollment
    UseCase->>Domain: canBeViewedBy / canCancel
    Domain-->>UseCase: Domain decisions
    UseCase-->>Controller: GetEnrollmentSummaryResult
    Controller->>Presenter: map(result)
    Presenter-->>Controller: Response DTO or View Model
    Controller-->>Client: HTTP response
~~~

The diagram simplifies runtime call direction. The repository implementation lives in an adapter; the inside only knows the port. In this example the Presenter is called after the Use Case returns a result, though a later section also examines another style: **the Use Case calling an Output Boundary owned by the application**.

## 7. Domain Model Holds State and Invariants

~~~typescript
// domain/Enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "CANCELLED";
export type Currency = "VND" | "USD";

export class Enrollment {
  constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private readonly state: EnrollmentStatus,
    readonly completedLessons: number,
    readonly totalLessons: number,
    readonly feeMinorUnits: number,
    readonly feeCurrency: Currency,
    readonly enrolledAtEpochMs: number
  ) {
    if (![id, learnerId, courseId].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }

    if (state !== "ACTIVE" && state !== "CANCELLED") {
      throw new Error("INVALID_ENROLLMENT_STATUS");
    }

    if (!Number.isSafeInteger(totalLessons) || totalLessons < 0 ||
        !Number.isSafeInteger(completedLessons) ||
        completedLessons < 0 ||
        completedLessons > totalLessons) {
      throw new Error("INVALID_PROGRESS");
    }

    if (!Number.isSafeInteger(feeMinorUnits) ||
        feeMinorUnits < 0 ||
        (feeCurrency !== "VND" && feeCurrency !== "USD")) {
      throw new Error("INVALID_FEE");
    }

    if (!Number.isSafeInteger(enrolledAtEpochMs) ||
        enrolledAtEpochMs < 0) {
      throw new Error("INVALID_ENROLLED_AT");
    }
  }

  currentStatus(): EnrollmentStatus {
    return this.state;
  }

  canBeViewedBy(actorId: string): boolean {
    // Example policy: only the owning learner may view.
    return actorId === this.learnerId;
  }

  canCancel(): boolean {
    return this.state === "ACTIVE";
  }
}
~~~

Here the **Domain Model does not contain** `statusText`, CSS classes, HTTP status codes, or currency formatting. The domain is solely responsible for valid state and Enrollment-level decisions.

The example uses two currencies for illustration; a real system must clearly define minor units, numeric ranges, taxes, and money storage according to product policy. Likewise, an "owner can view" rule may require more complex authorization domain policies, which is still no reason to move authorization logic into the Presenter.

## 8. Use Case Produces Output Model After Checking Permissions

~~~typescript
// application/GetEnrollmentSummary.ts
import {
  Enrollment, EnrollmentStatus, Currency
} from "../domain/Enrollment";

export type GetEnrollmentSummaryInput = Readonly<{
  enrollmentId: string;
  actorId: string;
}>;

export type EnrollmentSummaryOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  status: EnrollmentStatus;
  completedLessons: number;
  totalLessons: number;
  feeMinorUnits: number;
  feeCurrency: Currency;
  enrolledAtEpochMs: number;
  allowedActions: ReadonlyArray<"CANCEL">;
}>;

export type GetEnrollmentSummaryResult =
  | Readonly<{ kind: "SUCCESS"; output: EnrollmentSummaryOutput }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "FORBIDDEN" }>
  | Readonly<{ kind: "INVALID_INPUT" }>;

export interface EnrollmentReader {
  findById(id: string): Promise<Enrollment | null>;
}

export interface CourseTitleReader {
  findTitleById(courseId: string): Promise<string | null>;
}

export class GetEnrollmentSummary {
  constructor(
    private readonly enrollments: EnrollmentReader,
    private readonly courses: CourseTitleReader
  ) {}

  async execute(
    input: GetEnrollmentSummaryInput
  ): Promise<GetEnrollmentSummaryResult> {
    if (!input.enrollmentId.trim() || !input.actorId.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    const enrollment = await this.enrollments.findById(
      input.enrollmentId
    );

    if (!enrollment) {
      return { kind: "NOT_FOUND" };
    }

    if (!enrollment.canBeViewedBy(input.actorId)) {
      return { kind: "FORBIDDEN" };
    }

    // Load course data only after verifying Enrollment view permission.
    const courseTitle = await this.courses.findTitleById(
      enrollment.courseId
    );

    if (courseTitle === null) {
      return { kind: "NOT_FOUND" };
    }

    const allowedActions: ReadonlyArray<"CANCEL"> =
      enrollment.canCancel() ? ["CANCEL"] : [];

    return {
      kind: "SUCCESS",
      output: {
        enrollmentId: enrollment.id,
        courseId: enrollment.courseId,
        courseTitle,
        status: enrollment.currentStatus(),
        completedLessons: enrollment.completedLessons,
        totalLessons: enrollment.totalLessons,
        feeMinorUnits: enrollment.feeMinorUnits,
        feeCurrency: enrollment.feeCurrency,
        enrolledAtEpochMs: enrollment.enrolledAtEpochMs,
        allowedActions
      }
    };
  }
}
~~~

Points to observe:

1. **Actor ID** comes from the authenticated context of the entry point; never accept another learner ID self-asserted in the request to view an Enrollment.
2. **Permission checks** happen before loading Course info; unauthorized actors never receive Course data.
3. **Output does not expose `learnerId`**, since the consumer only needs the authorized enrollment details.
4. **Allowed actions** originate from domain decisions, not UI colors or states.
5. **The use case does not format money/dates or translate strings**; it returns neutral data.
6. When missing or forbidden, the Use Case returns an **application result**, not an HTTP status.

When an actual cancellation occurs, the cancellation Use Case must re-verify permissions and status at write time; `allowedActions` in the output only supports UX and is **not permanent authorization proof**.

### Does a Read-Only Use Case Need to Load the Full Entity?

Not necessarily. If a query only needs a projection, the application can define a read port returning suitable plain data. This example loads the Entity to illustrate the relationship between Domain Model and Output Model. Choosing between reading a projection or an aggregate should depend on policies to check, performance, and consistency boundaries.

## 9. Presenter for the HTTP Response DTO

An HTTP adapter must protect the public API contract. It takes an **Application Result**, maps branches to HTTP statuses, and transforms data into the published DTO.

~~~typescript
// adapters/http/EnrollmentResponsePresenter.ts
import {
  EnrollmentSummaryOutput,
  GetEnrollmentSummaryResult
} from "../../application/GetEnrollmentSummary";

export type EnrollmentHttpResponseDto = Readonly<{
  enrollmentId: string;
  course: Readonly<{ id: string; title: string }>;
  state: "active" | "cancelled";
  progress: Readonly<{ completed: number; total: number }>;
  fee: Readonly<{ amountMinor: number; currency: "VND" | "USD" }>;
  enrolledAt: string;
  allowedActions: ReadonlyArray<"cancel">;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function unreachable(value: never): never {
  throw new Error("UNRECOGNIZED_ENROLLMENT_STATUS");
}

function toApiState(
  status: EnrollmentSummaryOutput["status"]
): EnrollmentHttpResponseDto["state"] {
  switch (status) {
    case "ACTIVE": return "active";
    case "CANCELLED": return "cancelled";
    default: return unreachable(status);
  }
}

export function toEnrollmentResponseDto(
  output: EnrollmentSummaryOutput
): EnrollmentHttpResponseDto {
  return {
    enrollmentId: output.enrollmentId,
    course: {
      id: output.courseId,
      title: output.courseTitle
    },
    state: toApiState(output.status),
    progress: {
      completed: output.completedLessons,
      total: output.totalLessons
    },
    fee: {
      amountMinor: output.feeMinorUnits,
      currency: output.feeCurrency
    },
    enrolledAt: new Date(output.enrolledAtEpochMs).toISOString(),
    allowedActions: output.allowedActions.map(
      (action): "cancel" =>
        action === "CANCEL" ? "cancel" : unreachable(action)
    )
  };
}

export function presentEnrollmentHttp(
  result: GetEnrollmentSummaryResult
): HttpResponse {
  switch (result.kind) {
    case "SUCCESS":
      return {
        status: 200,
        body: toEnrollmentResponseDto(result.output)
      };

    case "INVALID_INPUT":
      return {
        status: 400,
        body: { code: "INVALID_INPUT" }
      };

    case "NOT_FOUND":
    case "FORBIDDEN":
      // Example maps both to 404 to minimize existence leakage.
      return {
        status: 404,
        body: { code: "ENROLLMENT_NOT_FOUND" }
      };

    default:
      return unreachable(result);
  }
}
~~~

There are **two transformation levels** here:

- `EnrollmentSummaryOutput → EnrollmentHttpResponseDto`: renames fields, reshapes structure, maps enums, formats timestamps, and translates actions to the API contract.
- `GetEnrollmentSummaryResult → HttpResponse`: picks the HTTP status and error body for each application outcome.

Collapsing `NOT_FOUND` and `FORBIDDEN` into `404` is an **illustrative API contract decision to reduce information leakage**. An internal API might choose `403`. The Use Case still keeps the two outcomes distinct so policy and observability retain full semantics.

**Do not** catch arbitrary database or formatter exceptions and map them to `404`. Infrastructure failures, malformed payloads, and broken invariants have different operational handling than "not found".

## 10. Presenter for the Web UI View Model

The Web Presenter takes the same `EnrollmentSummaryOutput` input, with a different goal: **preparing data that components can render directly**.

~~~typescript
// adapters/web/ReceiptViewPresenter.ts
import {
  EnrollmentSummaryOutput
} from "../../application/GetEnrollmentSummary";

export type ReceiptViewModel = Readonly<{
  heading: string;
  statusText: string;
  statusTone: "positive" | "muted";
  progressText: string;
  progressPercent: number;
  progressAriaLabel: string;
  feeText: string;
  enrolledAtText: string;
  showCancelButton: boolean;
  cancelButtonLabel: string;
}>;

export type ReceiptLocale = "vi-VN" | "en-US";

export type PresentationOptions = Readonly<{
  locale: ReceiptLocale;
  timeZone: string;
}>;

function formatFee(
  minorUnits: number,
  currency: "VND" | "USD",
  locale: ReceiptLocale
): string {
  // Scope-limited convention in this example:
  // VND has 0 minor digits, USD has 2 minor digits.
  const divisor = currency === "VND" ? 1 : 100;
  const majorUnits = minorUnits / divisor;

  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency
  }).format(majorUnits);
}

export function toReceiptViewModel(
  output: EnrollmentSummaryOutput,
  options: PresentationOptions
): ReceiptViewModel {
  const isVietnamese = options.locale === "vi-VN";
  const active = output.status === "ACTIVE";
  const progressPercent = output.totalLessons === 0
    ? 0
    : (output.completedLessons / output.totalLessons) * 100;

  const progressText = isVietnamese
    ? output.completedLessons + "/" +
      output.totalLessons + " bài học"
    : output.completedLessons + "/" +
      output.totalLessons + " lessons";

  const formattedDate = new Intl.DateTimeFormat(options.locale, {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: options.timeZone
  }).format(new Date(output.enrolledAtEpochMs));

  return {
    heading: output.courseTitle,
    statusText: isVietnamese
      ? (active ? "Đang học" : "Đã hủy")
      : (active ? "Active" : "Cancelled"),
    statusTone: active ? "positive" : "muted",
    progressText,
    progressPercent,
    progressAriaLabel: isVietnamese
      ? "Tiến độ: " + progressText
      : "Progress: " + progressText,
    feeText: formatFee(
      output.feeMinorUnits,
      output.feeCurrency,
      options.locale
    ),
    enrolledAtText: formattedDate,
    showCancelButton: output.allowedActions.includes("CANCEL"),
    cancelButtonLabel: isVietnamese
      ? "Hủy ghi danh"
      : "Cancel enrollment"
  };
}
~~~

In this example:

- **Language** and **time zone** are presentation options passed in by the caller.
- `statusTone` helps the screen pick visual styling without forcing the Use Case to know colors.
- `progressPercent` is a calculation for the progress bar and does not alter the completed-lessons policy.
- `showCancelButton` merely reflects the action permission exposed by the Use Case; the browser never decides cancellation authority.
- `feeText` is formatted by currency; application output still retains `feeMinorUnits`.

**Money caveat:** dividing minor units into major units as shown only handles VND/USD and amounts within `Number.isSafeInteger`. For multiple currencies, large values, or accounting needs, use an accurate minor-unit table, decimal/`bigint` types, and an appropriate formatter. Never assume every currency divides by 100.

**Date/time caveat:** the time zone must be a runtime-supported identifier; the adapter can validate or fall back intentionally. Never let the application depend on the server's default time zone to represent an instant.

### A View Model Does Not Have to Be Persisted

A Presenter can build a View Model on every render. There is no need to persist a View Model in the database like an aggregate. When the UI has interactive states (loading, error, editing), a state model can wrap the View Model; those states still belong to **presentation**, not the Domain.

## 11. One Output, Two Very Different Results

Suppose the Use Case returns:

~~~typescript
const output = {
  enrollmentId: "enr-42",
  courseId: "course-arch",
  courseTitle: "Clean Architecture",
  status: "ACTIVE",
  completedLessons: 3,
  totalLessons: 8,
  feeMinorUnits: 450000,
  feeCurrency: "VND",
  enrolledAtEpochMs: 1767225600000,
  allowedActions: ["CANCEL"]
} as const;
~~~

With the HTTP Presenter, the result carries contract data:

~~~json
{
  "enrollmentId": "enr-42",
  "course": {
    "id": "course-arch",
    "title": "Clean Architecture"
  },
  "state": "active",
  "progress": {
    "completed": 3,
    "total": 8
  },
  "fee": {
    "amountMinor": 450000,
    "currency": "VND"
  },
  "enrolledAt": "2026-01-01T00:00:00.000Z",
  "allowedActions": ["cancel"]
}
~~~

With the Web Presenter in the `vi-VN` locale, the user sees corresponding display values:

~~~text
Clean Architecture
Trạng thái: Đang học
Tiến độ: 3/8 bài học
Học phí: 450.000 ₫
Ngày ghi danh: time formatted according to the viewer's time zone
Action button: Hủy ghi danh
~~~

These outputs share the same source yet follow different contracts: an API client can use the ISO timestamp to format locally; the web screen wants labels and accessibility text; the Use Case needs to know none of that.

**Do not treat the UI examples as exact fixed strings.** Spacing, currency separators, and date order depend on the locale, ICU/runtime, and design requirements. Test semantics and stable structures rather than hardcoding every Unicode whitespace character.

## 12. Controller, Presenter, and View Component Do Not Do the Same Job

Even though all live in outer rings, they can be separated to narrow responsibilities:

| Component | Primary Responsibility | Should Not Do |
| --- | --- | --- |
| **Controller / Input Adapter** | Receive request, parse input, verify source, invoke Use Case | Compute business rules or update the DB directly |
| **Use Case / Interactor** | Orchestrate user goal, guard permissions/conditions, build Output | Generate HTML, HTTP status codes, CSS classes |
| **Presenter / Output Adapter** | Transform Output into View Model or Response DTO, map errors for the channel | Grant permissions itself or call repositories to "patch data" |
| **View Component** | Render View Model, capture interaction, emit events/commands | Duplicate Domain policy or trust UI flags as real permissions |
| **Persistence Adapter** | Implement read/write ports, translate rows ↔ Entities | Choose colors, languages, or UI labels |

In small applications, the Controller and Presenter can live in the same file/function if logic is brief and clear. Separating classes is not an end in itself; what must be preserved is that **the Use Case holds no presentation logic and outer code does not break inner invariants**.

### May a Presenter Call a Domain Service?

Normally, a Presenter **only receives results already decided by the Use Case**. If a Presenter has to fetch an `Enrollment` from a repository and compute `canCancel()` itself, responsibilities are misplaced. The Use Case should publish `allowedActions` or a policy-verified capability.

A Presenter may compute **chart numbers, text formatting, and labels** from published data; that is presentation processing, not side-effectful policy.

## 13. Two Ways to Implement an Output Boundary

There are at least two common ways to connect a Use Case with a Presenter. Both can obey the Dependency Rule.

### Approach A — Use Case Returns Result/Output, Adapter Calls Presenter

This is the approach used throughout the lesson:

~~~typescript
// HTTP adapter — illustrates call direction.
const result = await useCase.execute({
  actorId: authenticatedPrincipal.learnerId,
  enrollmentId: request.params.enrollmentId
});

const httpResponse = presentEnrollmentHttp(result);
return httpResponse;
~~~

**Advantages:** simple, easy to test, no need for stateful Presenters; well suited to REST APIs and single-result Use Cases.

**Note:** the adapter calls the Presenter; **the Use Case does not import the Presenter**. The Use Case simply returns application data.

### Approach B — Use Case Calls an Inner Output Boundary

Some Clean Architecture descriptions place an **Output Port / Output Boundary interface** in the application layer; the outer-ring Presenter implements that interface.

~~~typescript
// application/output/GetEnrollmentOutputBoundary.ts
import {
  GetEnrollmentSummaryResult
} from "../GetEnrollmentSummary";

export interface GetEnrollmentOutputBoundary {
  present(result: GetEnrollmentSummaryResult): void;
}
~~~

The interactor can receive the boundary in its constructor and push the result to it:

~~~typescript
// application/GetEnrollmentInteractorWithBoundary.ts
// Illustrative variant, not meant to be used simultaneously
// with the execute() returning result version in Section 8.
import {
  EnrollmentReader,
  GetEnrollmentSummaryInput,
  GetEnrollmentSummaryResult
} from "./GetEnrollmentSummary";
import {
  GetEnrollmentOutputBoundary
} from "./output/GetEnrollmentOutputBoundary";

export class GetEnrollmentInteractorWithBoundary {
  constructor(
    private readonly reader: EnrollmentReader,
    private readonly output: GetEnrollmentOutputBoundary
  ) {}

  async execute(input: GetEnrollmentSummaryInput): Promise<void> {
    // Read data, apply rules, build result in application.
    const result: GetEnrollmentSummaryResult =
      await this.computeResult(input);

    this.output.present(result);
  }

  private async computeResult(
    _input: GetEnrollmentSummaryInput
  ): Promise<GetEnrollmentSummaryResult> {
    // Illustrative placeholder: production implements policy
    // equivalent to GetEnrollmentSummary in Section 8.
    return { kind: "NOT_FOUND" };
  }
}
~~~

The Presenter implements the inner-owned interface:

~~~typescript
// adapters/http/HttpEnrollmentPresenter.ts
import {
  GetEnrollmentOutputBoundary
} from "../../application/output/GetEnrollmentOutputBoundary";
import {
  GetEnrollmentSummaryResult
} from "../../application/GetEnrollmentSummary";
import {
  HttpResponse,
  presentEnrollmentHttp
} from "./EnrollmentResponsePresenter";

export class HttpEnrollmentPresenter
  implements GetEnrollmentOutputBoundary {
  private response: HttpResponse | null = null;

  present(result: GetEnrollmentSummaryResult): void {
    this.response = presentEnrollmentHttp(result);
  }

  getResponse(): HttpResponse {
    if (this.response === null) {
      throw new Error("PRESENTER_NOT_READY");
    }
    return this.response;
  }
}
~~~

**Import direction remains valid:** the application only knows `GetEnrollmentOutputBoundary`, while `HttpEnrollmentPresenter` knows both that boundary and the HTTP DTO. At runtime, the Use Case invokes an interface implemented outside.

**Caution on Presenter lifecycle:** if the Presenter stores the response in a field, do not share a single instance across concurrent HTTP requests without isolation. You can instantiate a Presenter per request or use the pure result-return model to avoid shared mutable state.

The two approaches are **alternative design choices**, not a requirement to both return a Result and call a Presenter at the same time. Never create two sources of truth for the same outcome.

## 14. Distinguishing an Output Port for Presenters from an Output Port for I/O

In Clean Architecture, the term "output port" is sometimes applied to different contracts:

1. **Use Case Output Boundary:** lets the Use Case hand its result off to a Presenter, e.g., `GetEnrollmentOutputBoundary.present(result)`.
2. **Secondary port for reading/writing data:** capabilities the Use Case needs from outside, e.g., `EnrollmentReader.findById()` or `EnrollmentWriter.save()`.

Both are **inner-defined interfaces** whose implementations can live outside, yet their roles differ.

| Output Boundary to Presenter | Secondary Port to Database/Provider |
| --- | --- |
| Delivers a Use Case result to a presentation mechanism | Supplies data or side effects to the workflow |
| Methods like `present(result)` | Methods like `findById(id)`, `save(entity)` |
| Implementations are usually HTTP/Web/CLI Presenters | Implementations are usually SQL/SDK adapters |
| Can be replaced by a Use Case returning a result | Typically required to invert I/O dependencies |

Granting a Presenter database access merely because both are called "output ports" misunderstands responsibilities. A Presenter should not go fetch missing domain data; design the Output Model to be complete for the goal defined by the Use Case.

## 15. Errors and Display States: Application Decides Meaning, UI Decides Framing

A Use Case might return:

~~~typescript
type GetEnrollmentSummaryResult =
  | { kind: "SUCCESS"; output: EnrollmentSummaryOutput }
  | { kind: "NOT_FOUND" }
  | { kind: "FORBIDDEN" }
  | { kind: "INVALID_INPUT" };
~~~

A Web Presenter can map that into display states:

~~~typescript
// adapters/web/ReceiptScreenPresenter.ts
import {
  GetEnrollmentSummaryResult
} from "../../application/GetEnrollmentSummary";
import {
  ReceiptViewModel,
  PresentationOptions,
  toReceiptViewModel
} from "./ReceiptViewPresenter";

export type ReceiptScreenState =
  | Readonly<{ kind: "READY"; view: ReceiptViewModel }>
  | Readonly<{ kind: "EMPTY"; message: string }>
  | Readonly<{ kind: "ERROR"; message: string }>;

export function presentReceiptScreen(
  result: GetEnrollmentSummaryResult,
  options: PresentationOptions
): ReceiptScreenState {
  const vi = options.locale === "vi-VN";

  switch (result.kind) {
    case "SUCCESS":
      return {
        kind: "READY",
        view: toReceiptViewModel(result.output, options)
      };

    case "NOT_FOUND":
    case "FORBIDDEN":
      return {
        kind: "EMPTY",
        message: vi
          ? "Không tìm thấy thông tin ghi danh."
          : "Enrollment not found."
      };

    case "INVALID_INPUT":
      return {
        kind: "ERROR",
        message: vi
          ? "Yêu cầu không hợp lệ."
          : "Invalid request."
      };

    default: {
      const exhaustive: never = result;
      throw new Error("UNKNOWN_RESULT: " + exhaustive);
    }
  }
}
~~~

**"Not found"** can serve as a shared message for both `NOT_FOUND` and `FORBIDDEN` to avoid revealing resource existence. The Presenter decides how to narrate this to the consumer without changing the Use Case's conclusion.

Infrastructure failures (database unavailable, timeout), data semantic errors, or unrepresented programming bugs require a different path: error boundaries, logging/correlation IDs, controlled retries, and generic error messages. Do not convert every exception into `NOT_FOUND` just to keep the UI rendering.

### Loading State Does Not Belong in Use Case Output

`LOADING`, `REFRESHING`, and `RETRYING` usually belong to view state while a request is in flight, rather than a domain state of `Enrollment`. The UI can maintain:

~~~typescript
type AsyncReceiptState =
  | { phase: "LOADING" }
  | { phase: "READY"; view: ReceiptViewModel }
  | { phase: "FAILED"; message: string };
~~~

However, if the business workflow truly has a `PAYMENT_PENDING` or `APPROVAL_PENDING` state, that is a business outcome to model in the domain/application, not merely a UI spinner.

## 16. Localization, Time Zones, and Currency Units: Who Owns What?

Formatting choices normally belong to the Presenter because they depend on how the user views the data:

| Output Model Data | What the Presenter May Produce | Note |
| --- | --- | --- |
| `enrolledAtEpochMs` | `"01/01/2026"`, `"Jan 1, 2026"`, local time | Format only after knowing locale/time zone |
| `feeMinorUnits` + `feeCurrency` | `"450.000 ₫"` or `"₫450,000"` | Minor units/currency must be accurate before formatting |
| `status: ACTIVE` | `"Đang học"`, `"Active"` | Translating a label does not change the status |
| `completedLessons/totalLessons` | `"3/8 lessons"`, `37.5%` progress bar | Handle zero total; UI does not decide "eligible" |
| `allowedActions: ["CANCEL"]` | Show "Cancel enrollment" button | Server re-verifies on actual execution |
| `error: NOT_FOUND` | Text, icon, empty state | Do not turn technical failures into business errors |

**An important boundary rule:** formatting **must not alter monetary or temporal meaning**. The domain and application must specify exact value units. The Presenter only transforms the representation.

### Beware of Time Zones

A local calendar date ("December 10") is **not** a UTC instant. If the business uses a `LocalDate`, the output should represent that value type explicitly rather than forcing it into epoch milliseconds. A Presenter cannot repair lost temporal semantics once the Use Case discards them.

### Beware of Rounding

Display percentages may be rounded for drawing a progress bar, but the system must never use that rounded number to decide whether a learner qualifies for a certificate. Graduation rules must rely on underlying domain data/policies, not the View Model.

## 17. API Versions and Multiple Presentation Channels

One Use Case can serve:

- REST API v1 and v2.
- A responsive web screen.
- A mobile application.
- An internal CLI.
- A CSV export.
- A message consumer/producer.

Depending on the channel, Presenters produce different outputs without **forcing the Use Case to know those formats**.

~~~mermaid
flowchart TB
    UC["GetEnrollmentSummary Use Case"] --> OUT["EnrollmentSummaryOutput"]
    OUT --> WEB["Web Presenter"]
    OUT --> V1["REST v1 Presenter"]
    OUT --> V2["REST v2 Presenter"]
    OUT --> CLI["CLI Presenter"]
    WEB --> VM["View Model"]
    V1 --> D1["Response DTO v1"]
    V2 --> D2["Response DTO v2"]
    CLI --> TXT["Text / table"]
~~~

For example, v1 exposes `state: "active"` while v2 exposes `lifecycle: { code: "ACTIVE" }`. If the result semantics stay the same, add a v2 mapper in the output adapter; **do not add `apiVersion` to the Domain Entity just because the response structure changed**.

A change in **business meaning** is different: if a `SUSPENDED` status is added, the Domain and Use Case Output may need to understand the new state; each versioned adapter must decide a safe representation rather than coercing the new state to `ACTIVE` to preserve an old API.

### View Models per Experience

A dashboard page may only need the course title, status, and completion percentage. A detail page needs the fee, enrollment timestamp, and cancellation eligibility. They can use two different View Models, or two different query Use Cases if the query goals diverge.

**Avoid one gigantic View Model** full of optional fields for every screen. Focusing per screen and reason to change reduces presentation coupling.

## 18. When Can Output Model and Response DTO Be Shared?

Not every project needs a separate class for every layer. A very simple Use Case might return:

~~~typescript
type HealthCheckOutput = Readonly<{
  healthy: boolean;
}>;
~~~

If the HTTP API simply returns `{ "healthy": true }` with no independent versioning or mapping needs, reusing one plain data type can be a pragmatic choice.

**Conditions worth considering for sharing:**

- The contract genuinely shares identical semantics, not just accidental field overlap.
- No HTTP framework, ORM, or UI types exist in the application layer.
- No sensitive data is exposed through reuse.
- No channel-specific formatting (dates, money, enums) or multiple API versions are needed.
- The team accepts that changing that type affects both consumers.

**Explicit separation usually pays off when:**

- The response is a public API with versioning and compatibility policies.
- Different screens have different locales/time zones, labels, and display states.
- One output serves multiple transports or consumers.
- Fields must be hidden/renamed, visibility checked, or private data protected.
- External contracts evolve faster than Use Case policies.

**Do not build mappers just because a diagram has three boxes**, but also do not skip a mapping function by letting the application import `Express.Response` or UI-owned types.

## 19. Common Design Mistakes

| Symptom | Consequence | Remedy |
| --- | --- | --- |
| Use Case returns HTTP status/JSON response | Application coupled to transport | Return neutral Result/Output; HTTP presenter chooses status/body |
| Output Model has `statusColor`/CSS classes | Changing UI forces Use Case edits | Presenter generates display metadata |
| Returning raw Entity/ORM objects to clients | Data leaks, unexpected serialization, coupling | Create explicit output and map to Response DTO |
| Presenter queries repositories to "fill in data" | Workflow and permissions scattered | Use Case/ports decide required data |
| Presenter computes cancel permission from UI fields | Policy bypass or duplication | Domain/Application publish allowed actions |
| REST v1 renames fields to suit one screen | Breaks multiple clients' contracts | Separate View Model and Response DTO per consumer |
| Every screen shares one huge View Model | Optional fields everywhere, cascading edits | View Model per screen/goal |
| Calling `Date.toLocaleString` without time zone | Output varies by server environment | Explicit locale/time zone |
| Formatting Money by dividing by 100 for all currencies | Wrong monetary amounts | Declare minor units/decimal contract; format by currency |
| Presenter turns every error into "not found" | Hides outages and misleads users | Classify domain, application, and infrastructure errors |
| Presenter holds mutable response in a singleton | Cross-request result mixing | Per-request Presenter or pure function |
| Creating dozens of identical DTOs/VMs with no real boundary | Overengineering | Share plain types intentionally when justified |
| Output pushes all formatting to clients and screens duplicate it | Inconsistent display | Shared channel-level Presenters/formatters |

## 20. Testing Use Case and Presenter Independently

Being able to **test the Use Case without building a UI** and **test the Presenter without running the Use Case or DB** is a good boundary litmus test.

### 20.1. Testing That the Use Case Does Not Return Unauthorized Data

~~~typescript
// tests/GetEnrollmentSummary.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Enrollment } from "../domain/Enrollment";
import { GetEnrollmentSummary } from "../application/GetEnrollmentSummary";

function sampleEnrollment() {
  return new Enrollment(
    "enr-42", "learner-1", "course-arch",
    "ACTIVE", 3, 8, 450000, "VND", 1767225600000
  );
}

test("different learner actor receives no output", async () => {
  let courseLookupCount = 0;

  const useCase = new GetEnrollmentSummary(
    { findById: async () => sampleEnrollment() },
    {
      findTitleById: async () => {
        courseLookupCount++;
        return "Clean Architecture";
      }
    }
  );

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    actorId: "learner-other"
  });

  assert.deepEqual(result, { kind: "FORBIDDEN" });
  assert.equal(courseLookupCount, 0);
});

test("Use Case builds output without learnerId", async () => {
  const useCase = new GetEnrollmentSummary(
    { findById: async () => sampleEnrollment() },
    { findTitleById: async () => "Clean Architecture" }
  );

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    actorId: "learner-1"
  });

  assert.equal(result.kind, "SUCCESS");
  if (result.kind === "SUCCESS") {
    assert.equal(result.output.status, "ACTIVE");
    assert.equal(result.output.completedLessons, 3);
    assert.deepEqual(result.output.allowedActions, ["CANCEL"]);
    assert.equal("learnerId" in result.output, false);
  }
});
~~~

These tests focus on **Use Case permissions and data**; there are no HTTP statuses, `Intl.NumberFormat`, or real databases. This separates policy bugs from presentation bugs.

### 20.2. Testing That the HTTP Presenter Maps the Contract Properly

~~~typescript
// tests/EnrollmentResponsePresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  presentEnrollmentHttp
} from "../adapters/http/EnrollmentResponsePresenter";

test("HTTP Presenter returns proper DTO and ISO date", () => {
  const result = presentEnrollmentHttp({
    kind: "SUCCESS",
    output: {
      enrollmentId: "enr-42",
      courseId: "course-arch",
      courseTitle: "Clean Architecture",
      status: "ACTIVE",
      completedLessons: 3,
      totalLessons: 8,
      feeMinorUnits: 450000,
      feeCurrency: "VND",
      enrolledAtEpochMs: 1767225600000,
      allowedActions: ["CANCEL"]
    }
  });

  assert.equal(result.status, 200);
  assert.deepEqual(result.body, {
    enrollmentId: "enr-42",
    course: {
      id: "course-arch",
      title: "Clean Architecture"
    },
    state: "active",
    progress: { completed: 3, total: 8 },
    fee: { amountMinor: 450000, currency: "VND" },
    enrolledAt: "2026-01-01T00:00:00.000Z",
    allowedActions: ["cancel"]
  });
});

test("HTTP Presenter hides FORBIDDEN vs NOT_FOUND difference", () => {
  assert.deepEqual(
    presentEnrollmentHttp({ kind: "FORBIDDEN" }),
    presentEnrollmentHttp({ kind: "NOT_FOUND" })
  );
});
~~~

HTTP DTO tests should protect **committed field names, statuses, and formats**. If API versions exist, run contract tests per version rather than only checking internal objects.

### 20.3. Testing the Web Presenter for Language and Display Readiness

~~~typescript
// tests/ReceiptViewPresenter.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  toReceiptViewModel
} from "../adapters/web/ReceiptViewPresenter";

test("vi-VN generates correct labels and action visibility", () => {
  const view = toReceiptViewModel({
    enrollmentId: "enr-42",
    courseId: "course-arch",
    courseTitle: "Clean Architecture",
    status: "ACTIVE",
    completedLessons: 3,
    totalLessons: 8,
    feeMinorUnits: 450000,
    feeCurrency: "VND",
    enrolledAtEpochMs: 1767225600000,
    allowedActions: ["CANCEL"]
  }, {
    locale: "vi-VN",
    timeZone: "Asia/Ho_Chi_Minh"
  });

  assert.equal(view.heading, "Clean Architecture");
  assert.equal(view.statusText, "Đang học");
  assert.equal(view.progressText, "3/8 bài học");
  assert.equal(view.progressPercent, 37.5);
  assert.equal(view.showCancelButton, true);
  assert.equal(view.cancelButtonLabel, "Hủy ghi danh");
  assert.ok(view.feeText.length > 0);
  assert.ok(view.enrolledAtText.length > 0);
});
~~~

Why not assert the entire date/currency string? Because formatting can vary slightly across ICU versions and Unicode whitespace characters. If the product requires byte-exact strings, use snapshot/golden tests or a formatter with a stable contract and pinned runtime environment.

### 20.4. Testing Exhaustive Handling of Business Status Changes

When the Domain adds `SUSPENDED`, TypeScript should flag enum mappings that use `never`. At runtime, contract fixture tests should also verify that unrecognized statuses **are not coerced into `ACTIVE`**.

A Presenter may display an unsupported status via a safe error branch, but should never guess `"SUSPENDED means ACTIVE"` just to avoid updating the UI.

## 21. Architecture Tests and Integration Failures

Mapper unit tests only prove mapping with sample data. To protect Clean Architecture across refactors, combine:

| Test Type | What It Protects |
| --- | --- |
| **Use Case unit test** | Permissions, policy, selection of exposed output data |
| **Presenter unit test** | Labels, formatting, field selection, error mapping |
| **Response contract test** | JSON schema, enums, API version compatibility |
| **Component/UI test** | Proper View Model rendering, accessibility, interactions |
| **Integration test** | HTTP endpoint uses proper parsers, authentication, serialization |
| **Architecture test** | Domain/Application do not import adapters/HTTP/UI frameworks |

A conceptual import check:

~~~text
domain/
  allowed: domain/
  forbidden: application/, adapters/, ui/, http/, orm/

application/
  allowed: application/, domain/
  forbidden: adapters/, ui/, http/, orm/

adapters/http/
  allowed: application/, domain/, HTTP contract

adapters/web/
  allowed: application/, presentation-local types

main/
  allowed: application/, adapters/, frameworks/
~~~

This can be enforced with a linter, `dependency-cruiser`, ArchUnit, or an equivalent language tool. Folder names alone do not enforce import direction; rules and code reviews are required.

## 22. Refactoring When a Use Case Returns UI Data Directly

Consider legacy code:

~~~typescript
// ANTI-PATTERN: policy and presentation mixed together.
async function getEnrollment(request: Express.Request) {
  const row = await prisma.enrollment.findUnique(/* ... */);

  return {
    status: row.status === "ACTIVE" ? "Đang học" : "Đã hủy",
    statusClassName: "text-green-500",
    joinedAt: new Date(row.enrolledAt).toLocaleDateString(),
    amountText: row.amount.toLocaleString("vi-VN") + " ₫"
  };
}
~~~

This code is coupled simultaneously to HTTP, ORM, policy, language, and CSS. Adding a mobile API, swapping the ORM, or changing languages all require editing this same function.

Incremental refactoring path:

1. **Lock down the current contract with tests**: status labels, fields, errors, and sensitive cases.
2. **Move queries behind a repository port and persistence adapter**: Use Case stops importing the ORM.
3. **Move permissions and business decisions into the Entity/Use Case**: fetch only data the actor is allowed to view.
4. **Define a neutral Output Model**: status, lesson counts, amounts, and timestamps in meaningful forms.
5. **Create a Web Presenter**: put labels, money, time, and tone into the View Model.
6. **Create an API Response DTO** if a channel/contract needs a different shape; preserve independent versioning.
7. **Move locale/time-zone formatting into adapters**, avoiding implicit server defaults.
8. **Test each boundary** and add architecture tests to prevent reverse imports from creeping back.

~~~mermaid
flowchart TD
    LEGACY["Single function mixing HTTP + ORM + UI + business logic"] --> SPLIT["Separate responsibilities"]
    SPLIT --> DOMAIN["Entity / Policy"]
    SPLIT --> UC["Use Case + Output"]
    SPLIT --> REP["Persistence Adapter"]
    UC --> WEB["Web Presenter → View Model"]
    UC --> API["HTTP Presenter → Response DTO"]
~~~

You do not have to restructure the entire application at once. Each clearly separated boundary enables independent testing and reduces the ripple effect of future changes.

## 23. Applied Scenarios

**A.** The Use Case returns `status: "ACTIVE"` and the Vietnamese screen wants to display `"Đang học"`. Should the Output Model be changed to a Vietnamese string?

**Answer:** No, if the string is purely a display label. The Web Presenter uses the locale to produce `statusText`; the Use Case keeps an application-meaningful status code.

**B.** The public REST API uses ISO 8601 `enrolledAt`, while mobile wants to display `"Yesterday, 08:30"`. Where should that conversion happen?

**Hint:** The API continues supplying the timestamp per contract; the mobile/Web Presenter creates relative labels using locale, time zone, and clock. If the API is a mobile-specific BFF, its response DTO may resemble a View Model, but it must declare a clear contract.

**C.** The Output Model has `allowedActions: []`, yet the UI wants to show the cancel button because `status` is `ACTIVE`. Should the UI enable it anyway?

**Answer:** No. An empty action list means the Use Case did not grant that capability in the current snapshot. The UI must not duplicate policy; the server's cancel command still verifies permission at execution time.

**D.** To save time, a controller returns the full ORM object with all fields. Why is that dangerous?

**Answer:** It can leak sensitive data, couple the API to database schemas, trigger unexpected proxy/lazy-loading serialization, and cause ORM changes to break clients. Build explicit Output and Response DTOs instead.

**E.** In a Health Check that only returns `{ healthy: true }`, do we need three separate classes for Output, View Model, and Response DTO?

**Answer:** Not necessarily. When semantics match and no coupling boundary is harmed, sharing a plain type is fine. Split when ownership or reasons to change diverge.

**F.** A Presenter formats money by dividing by `100` for every currency. What is the problem?

**Answer:** Currencies have different minor-unit scales, and the domain may use its own units. The Presenter must rely on an explicit minor-unit/decimal contract rather than guessing.

**G.** A Presenter calls a repository to fetch the learner's email because the Use Case Output lacks it. How should this be handled?

**Hint:** If the consumer is genuinely authorized to see the email, design the Use Case and access control to supply it; the Presenter must not fetch sensitive data on its own and bypass policy.

**H.** The Use Case returns `FORBIDDEN`, and the HTTP Presenter returns `404`. Has the Presenter "overridden" a business decision?

**Answer:** No, if that is the HTTP API's publication policy to avoid leaking resource existence. The Use Case preserves the `FORBIDDEN` branch; the adapter chooses the safe consumer representation.

**I.** Two HTTP requests share one singleton Presenter with a `lastResponse` field. Is there a risk?

**Answer:** Yes. Concurrent requests can overwrite each other's results. Use a pure presenter or per-request instances, unless explicit synchronization and isolation are engineered.

**J.** API v2 changes JSON from `courseId` to `course: { id }`. Does the Domain Entity need to change?

**Answer:** No, if business rules have not changed. Update the v2 Response DTO/mapper and verify consumer contracts without making domain code aware of API versions.

## 24. Code Review Checklist

- [ ] **Use Case Output**, **View Model**, **Response DTO**, and **Domain Model** are clearly distinguished.
- [ ] Output Model contains application-meaningful data and outcomes, free of HTTP/UI/ORM types.
- [ ] View Model holds display data, formatting, and UI states without self-granting authorization logic.
- [ ] Response DTO follows an approved/versioned contract and never implicitly dumps the whole Entity.
- [ ] Presenter sits on the side allowed to know Output Model and target types, preserving dependency direction.
- [ ] Sensitive data is filtered before exposure, with inner actor/permission checks.
- [ ] `showButton` or UI flags are never used in place of server-side authorization checks.
- [ ] Locale, time zone, currency, and rounding follow explicit contracts, not arbitrary server defaults.
- [ ] Business errors, not-found, forbidden, and infrastructure failures are not conflated.
- [ ] No shared mutable Presenter state across multiple requests without isolation.
- [ ] Shared Output/Response types are used **intentionally** without creating wrong import directions.
- [ ] Use Case tests run independently of UI, Presenter tests run independently of DB, and APIs have contract tests.
- [ ] Architecture tests or review rules prevent inside-out imports.

## 25. Summary

**Output Model, View Model, and Response DTO are not three names for the same object.** They answer different questions:

- **Output Model**: what the Use Case achieved and what data it exposes under the application contract.
- **View Model**: what labels, formatting, visual states, and interaction cues a screen needs.
- **Response DTO**: the exact fields and formats an API/transport sends to external consumers.
- **Presenter**: where application data is converted into a presentation-channel model, living in an outer ring or implementing an inner-defined Output Boundary.
- **Domain Model**: the owner of business invariants and decisions; unaware of CSS, HTTP statuses, or JSON schemas.

Under the **Dependency Rule**, a Presenter may depend on the Use Case Output Model; the Use Case should not import a Presenter or UI framework. Small applications may share plain types when semantics and ownership genuinely align. However, once API versioning, multiple interfaces, data privacy, localization, or locale formatting come into play, distinct boundaries make change much safer.

Before designing return data, ask: **"Is this the result the application wants to publish, data ready for a specific screen, or the response contract of a protocol?"** Answering that clearly keeps the Presenter in its transformation role instead of pulling business policy into the UI or pushing display details into the core.
