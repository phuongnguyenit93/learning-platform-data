# Presenting Success, Errors, and Empty Results Consistently to Users

## 1. What Problem Does a Presenter Solve?

A learner opens the **Learning Progress** page for a course. The data returned by the use case might show that the learner has completed 4 of 8 lessons, or has not completed any lessons yet. Sometimes the course ID does not exist; sometimes the learner lacks permission to view it; sometimes the progress service is temporarily disconnected.

If controllers or UI components independently decide how to interpret each outcome, the system quickly produces contradictory messages:

- The web page displays "No progress yet" on a database timeout, while the mobile app displays "An error occurred".
- One API returns 404 for a nonexistent course while another channel returns an empty list.
- Success with zero items is displayed as a "Data not found" error.
- An operation waiting to issue a certificate is announced as "Certificate is ready".
- Internal errors leak raw stack traces or SQL messages onto the screen.

In Clean Architecture, a **presenter** is an interface adapter responsible for transforming **the result of a use case** into a **view model or clear representation for a user-facing channel**. The presenter unifies structure, wording, formatting, statuses, and appropriate actions; it **does not decide on behalf of** the domain or use case whether a learner is enrolled or eligible for a certificate.

> **Principle:** The use case states *what happened in business terms*; the presenter states *how the user should see it*. A valid empty state is not an error, and a data-retrieval failure must never masquerade as an empty state.

### 1.1. Where Does This Lesson Sit?

The Clean Architecture module separates policy from UI, databases, and frameworks under the **Dependency Rule**. In the **Presenter** chapter, the key skills to master are:

1. Defining an **output model** supplied by the use case without coupling to HTTP, HTML, or component frameworks.
2. Designing a **view model** explicit enough for success, empty results, not found, access denied, and technical errors.
3. Separating **mapping/presentation** from **business rules and orchestration**.
4. Standardizing labels, localization, loading/pending states, messages, and next actions.
5. Testing the presenter independently with fixed input models; testing the controller and renderer separately.

A presenter can be a class, a pure function, or an implementation of an output boundary. **Not every page needs a `Presenter` class**; what matters is a clear boundary of responsibility and the ability to change presentation without editing the domain.

## 2. Distinguishing Data, Business Outcomes, and Display States

Three kinds of data are commonly mixed up:

| Level | Example | Owner |
| --- | --- | --- |
| **Domain/application facts** | Course has 8 lessons, learner completed 4, which learner owns the enrollment | Domain/use case; accessed via ports |
| **Use-case output** | `FOUND` with list of completed lessons; `NOT_FOUND`; `FORBIDDEN` | Application |
| **View model** | Heading "Your learning progress", "Completed 4/8 lessons", display rows or empty state | Presenter in interface adapters |
| **Transport/component** | HTTP 200/404, JSON fields, HTML components, icons, CSS classes, ARIA attributes | Controller/serializer/UI renderer |

The use case can return an outcome rich enough for the presenter to distinguish scenarios without attaching Vietnamese sentences or HTTP status codes.

### 2.1. Do Not Use a Single `null` for Every Case

Consider outcomes that look superficially similar:

| Scenario | Correct Meaning | Appropriate Representation |
| --- | --- | --- |
| Enrollment exists, no lessons completed yet | **Success, with an empty content list** | Contextual empty state with a way to start learning |
| Enrollment ID does not exist | **Resource not found** | Not-found message, optionally returning to a list |
| Resource exists but caller lacks permission | **Access denied** | Safe access-denied message; may conceal existence |
| Database or progress API timed out | **Could not fetch data** | Error state, retry if safe; never claim empty |
| Request accepted but job is still running | **Asynchronous business processing** | Pending state with tracking ID/real status, never claim completed |
| UI has not received API response yet | **UI loading** | Loading/skeleton/progress indicator; not an application outcome yet |

An empty list is a **valid value** when the use case confirms the resource exists and the query succeeded. It is not equivalent to `NOT_FOUND` or `UNAVAILABLE`.

### 2.2. Error Categories Must Be Distinguished at the Source

- **Expected business rejections:** enrollment closed, ineligible, limit exceeded; the use case states the reason or appropriate outcome code.
- **Not found / unauthorized:** depends on resource-hiding policy and security boundaries; the presenter never infers permissions itself.
- **Temporary technical failures:** timeouts, failing APIs, unavailable data stores; report accurately as unable to load/complete.
- **Data corruption or programming bugs:** broken schema, violated invariants, unexpected exceptions; never show stack traces; handle centrally with telemetry.

The presenter should only transform **outcomes defined by application/adapters**. It must never catch an arbitrary exception, guess "the learner has no progress", and return an empty state.

## 3. Two Ways to Place a Presenter While Keeping the Dependency Rule

### 3.1. Approach A — Use Case Returns Result; Presenter Maps Result to View Model

```mermaid
flowchart LR
    USER["User"] --> HTTP["HTTP controller"]
    HTTP --> INPUT["Input port<br/>ViewLearningProgress"]
    UC["Use-case interactor"] --> INPUT
    UC --> DOMAIN["Domain model / policy"]
    UC --> READER["Output port<br/>ProgressReader"]
    DB["SQL/API adapter"] --> READER
    HTTP --> PRES["ProgressPresenter"]
    PRES --> VM["ProgressViewModel"]
    VM --> UI["UI renderer / JSON"]
    ROOT["Composition root"] --> HTTP
    ROOT --> UC
    ROOT --> DB
    ROOT --> PRES
```

The diagram shows **source-code dependency direction**. The controller invokes the use case through an input port, receives the result, calls the presenter to build the view model, and the HTTP/UI adapter renders it. The presenter imports the application result type; the application **never imports the presenter, UI framework, or HTTP DTOs**.

This approach works smoothly when the use case returns `Promise<Result>`, serves multiple UI adapters, or when the presenter is a simple mapping function.

### 3.2. Approach B — Use Case Calls an Application-Defined Output Boundary

A Clean Architecture variant declares an **output boundary** in application so the interactor pushes the result to the presenter:

```ts
// progress/application/ports/progress-output-boundary.ts
import { type ViewProgressResult } from "../view-progress";

export interface ProgressOutputBoundary {
  present(result: ViewProgressResult): Promise<void> | void;
}

// Presenter in interface adapters IMPLEMENTS this boundary.
// Use case depends on the application-side interface,
// never importing a Presenter class or React component.
```

In Approach B, the interactor is injected with an output boundary, calls `present(result)`, and the outer presenter builds the view model. It fits well when you want the interactor completely decoupled from how results are returned, or when following a project's controller–interactor–presenter convention.

**There is no need to use both just to satisfy a textbook diagram.** Returning a result while also invoking a presenter creates two potentially conflicting output channels and makes the design harder to follow. This lesson uses **Approach A** for the running example and shows how to switch to B when truly needed.

### 3.3. Presenter and Outbound Gateway Port Are Not Synonyms

Clean Architecture literature may use "output port/boundary" for the presenter interface; in Ports and Adapters, "output port" also refers to a repository or external API gateway. Name them clearly as `ProgressOutputBoundary` (presenter) and `ProgressReader` (gateway). One presents outcomes; the other supplies data.

## 4. Running Scenario: Presenting Course Learning Progress

Assume a learner visits a URL for **their own enrollment**, such as the Clean Architecture course progress page. Confirmed policies for this lesson:

1. Only an authenticated user may request to view their own progress.
2. The use case distinguishes whether the enrollment exists, belongs to another learner, or was retrieved successfully.
3. A successful outcome contains the course title, total required lessons, and list of completed lessons.
4. An empty completed-lessons list is still **a successful outcome** when the enrollment exists.
5. Policy may choose to conceal the existence of an unauthorized enrollment; the presenter must not alter security policy on its own.
6. If the data source is unavailable, the application must never return success with a fake list.
7. Completion times are stored as ISO timestamps; the presenter formats them according to the UI's locale and time zone.

Exam scores, rankings, and certificate issuance are out of scope here. If the product requires those policies, the domain and use case output must be expanded from real requirements rather than invented in the presenter.

### 4.1. Input Port and Application Result Types

```ts
// progress/application/view-progress.ts
export type ViewProgressCommand = Readonly<{
  enrollmentId: string;
  authenticatedLearnerId: string;
}>;

export type CompletedLesson = Readonly<{
  lessonId: string;
  title: string;
  completedAtIso: string; // UTC ISO 8601 per application contract
}>;

export type ProgressSnapshot = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  requiredLessonCount: number;
  completedLessons: readonly CompletedLesson[];
}>;

export type ViewProgressResult =
  | Readonly<{ kind: "FOUND"; progress: ProgressSnapshot }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "FORBIDDEN" }>;

export interface ViewLearningProgress {
  execute(command: ViewProgressCommand): Promise<ViewProgressResult>;
}

export class ProgressReadUnavailableError extends Error {
  constructor() {
    super("Learning progress source temporarily unavailable");
  }
}
```

The use case does not return hardcoded Vietnamese text, badge colors, CSS class names, or HTTP status codes. It returns meaningful data and an outcome union. `completedAtIso` must already be valid per the application contract; the repository adapter is responsible for detecting schema-corrupted data rather than leaving the presenter to guess dates.

**Privacy note:** `FORBIDDEN` is an internal outcome. If the system wants to avoid revealing the existence of an enrollment, the adapter/application can specify returning `NOT_FOUND` for non-owners. The presenter must follow the decided policy and never leak the course title or owner details on a rejected outcome.

### 4.2. Use Case Example Clarifying the Source of Outcomes

```ts
// progress/application/view-progress-interactor.ts
import {
  type ViewLearningProgress,
  type ViewProgressCommand,
  type ViewProgressResult,
  type ProgressSnapshot
} from "./view-progress";

export interface ProgressReader {
  findByEnrollmentId(
    enrollmentId: string
  ): Promise<
    (ProgressSnapshot & Readonly<{ learnerId: string }>) | null
  >;
}

export class ViewProgressInteractor implements ViewLearningProgress {
  constructor(private readonly reader: ProgressReader) {}

  async execute(
    command: ViewProgressCommand
  ): Promise<ViewProgressResult> {
    const record = await this.reader.findByEnrollmentId(
      command.enrollmentId
    );
    if (record === null) return { kind: "NOT_FOUND" };
    if (record.learnerId !== command.authenticatedLearnerId) {
      return { kind: "FORBIDDEN" };
    }
    const { learnerId, ...progress } = record;
    return { kind: "FOUND", progress };
  }
}
```

The example makes the boundary clear: the **use case** reads data, checks learner ownership, and classifies the outcome; the **presenter** never queries the database to "re-check permissions". A database timeout must be translated by the outbound adapter into `ProgressReadUnavailableError` or an appropriate application error; never use `null` for a timeout.

In real applications, access rights may involve tenants, roles, legal guardians, or admin privileges. This simple example illustrates owner-only viewing.

## 5. Designing the View Model from What Users Need to See

A well-structured view model prevents the UI from checking `if (data && data.length)` and guessing among null, empty, and error. We use explicit states:

```ts
// progress/adapters/presenter/progress-view-model.ts
export type ProgressViewModel =
  | Readonly<{
      kind: "content";
      heading: string;
      summary: string;
      rows: readonly Readonly<{
        lessonId: string;
        label: string;
        completedAtLabel: string;
      }>[];
      announcement: string;
    }>
  | Readonly<{
      kind: "empty";
      heading: string;
      description: string;
      action: Readonly<{ label: string; href: string }>;
      announcement: string;
    }>
  | Readonly<{
      kind: "not_found";
      heading: string;
      description: string;
      announcement: string;
    }>
  | Readonly<{
      kind: "forbidden";
      heading: string;
      description: string;
      announcement: string;
    }>
  | Readonly<{
      kind: "temporarily_unavailable";
      heading: string;
      description: string;
      retryable: boolean;
      announcement: string;
    }>;
```

### 5.1. Why Not Return a Single `message: string`?

A bare message string cannot express:

- Whether to render a lesson list or an empty state.
- Whether to render a button to open course content.
- Whether to let the user retry.
- Whether the message should be announced via a screen-reader live region.
- Whether the protocol layer should pick HTTP 404, 403, or 503.

The `kind` field lets the renderer switch by state, while `heading`, `description`, and `summary` provide **displayable content**. The presenter does not need to dictate colors, sizes, or CSS layout; the renderer/design system handles those.

### 5.2. Should a Technical `errorCode` Be Included in the View Model?

You may include a **safe support reference code** supplied by the observability layer, such as a format-validated `supportRef`, for the user to quote when contacting support. Never include stack traces, SQL queries, access tokens, internal paths, or provider details in the view model.

If no controlled support reference exists, it is better to omit the field than to fabricate a fake ID that misleads users into thinking it can be looked up.

### 5.3. Do Not Turn the View Model into a Domain Entity

A `summary` like `"Completed 4/8 lessons"` is a **representation**. Yet deciding whether a module counts as completed must come from the domain/application. The presenter only works from verified facts and formats/counts per contract; it never evaluates passing scores, refunds, or certificate eligibility.

If a progress percentage must be shown, clarify the denominator and rounding policy. The presenter can format a ratio supplied by application; if calculating that ratio involves policy exceptions (weighted lessons, optional modules), compute it in domain/application instead of arbitrarily dividing `completed.length / requiredCount`.

## 6. Consistent Presentation Rules for Every State

| Scenario | Suggested Heading | Content | Appropriate Action | What to Avoid |
| --- | --- | --- | --- | --- |
| **Has progress** | "Your learning progress" | Completed count; list and timestamps | Navigate to course if needed | Showing raw database fields |
| **No completed lessons yet** | "No lessons completed yet" | Course exists, ready to start | "View course content" if route is valid | Calling it a 404 error |
| **Enrollment not found** | "Enrollment not found" | No matching data | Return to user's own list | Exposing DB IDs/paths |
| **Unauthorized to view** | "You cannot view this progress" | Never leak resource name/owner | Return to safe area | Returning someone else's private data |
| **Progress source temporarily down** | "Progress is unavailable" | Temporary nature, no false conclusions | Retry if re-reading is safe | Displaying "No lessons completed yet" |
| **Loading** | "Loading progress" | UI-side request state | Show skeleton or spinner | Concluding empty before response arrives |
| **Processing another request** | "Processing request" | Unfinished business operation | Track status via real ID | Saying "done" right after enqueueing |

Loading is normally managed by UI state, whereas pending can be a **business outcome** of a use case (like a certificate request). Both states may render a spinner, yet their meanings differ: loading means **no response yet**, while pending means **the operation is known to still be in progress**.

### 6.1. Unifying Terminology and Actions

Use a consistent copy/translation set for the same outcome across channels. For example, `"No lessons completed yet"` differs from `"No progress yet"` because the latter can make learners worry that data was lost.

A CTA should only be offered when it is genuinely actionable. Never render `"Start learning"` in a view model where the learner lacks access, or `"Retry"` on a non-idempotent payment action whose commit status is unknown.

### 6.2. Designing for Accessibility

The presenter can return `announcement` for the renderer to feed into `aria-live` or status/alert roles. The renderer must choose the right announcement timing, avoid repeating announcements on re-renders, maintain proper heading hierarchy, and give buttons meaningful accessible names.

Do not embed raw HTML directly into the view model. Return plain text and let the framework escape it in text nodes; if rich text is required, use allowed structured components rather than concatenating HTML strings from external data.

## 7. TypeScript Presenter: Intentional Mapping of Success, Empty, and Error States

We implement a **pure-data** presenter class importing no React, Vue, HTTP frameworks, or SDKs. It accepts only `ViewProgressResult` and a settled presentation context.

### 7.1. Localization and Date Formatting

In a real product, copy is usually managed by an i18n system. The following example uses a small internal table to illustrate that **UI language does not belong in the use case**.

```ts
// progress/adapters/presenter/progress-presenter.ts
import {
  type ViewProgressResult
} from "../../application/view-progress";
import {
  type ProgressViewModel
} from "./progress-view-model";

type SupportedLocale = "vi-VN" | "en-US";

export type PresentationContext = Readonly<{
  locale: SupportedLocale;
  timeZone: string;
}>;

type Copy = Readonly<{
  contentHeading: string;
  emptyHeading: string;
  emptyDescription: string;
  openCourse: string;
  notFoundHeading: string;
  notFoundDescription: string;
  forbiddenHeading: string;
  forbiddenDescription: string;
  unavailableHeading: string;
  unavailableDescription: string;
  progressSummary: (completed: number, total: number) => string;
  completedAt: (dateLabel: string) => string;
}>;

const copies: Readonly<Record<SupportedLocale, Copy>> = {
  "vi-VN": {
    contentHeading: "Tiến độ của bạn",
    emptyHeading: "Chưa có bài nào hoàn thành",
    emptyDescription: "Bạn có thể mở nội dung khóa học để bắt đầu.",
    openCourse: "Xem nội dung khóa học",
    notFoundHeading: "Không tìm thấy lượt học",
    notFoundDescription: "Lượt học có thể không còn khả dụng.",
    forbiddenHeading: "Bạn không thể xem tiến độ này",
    forbiddenDescription: "Vui lòng kiểm tra quyền truy cập của bạn.",
    unavailableHeading: "Chưa tải được tiến độ",
    unavailableDescription: "Dịch vụ đang gặp sự cố tạm thời. Hãy thử lại.",
    progressSummary: (done, total) =>
      "Đã hoàn thành " + done + "/" + total + " bài",
    completedAt: (date) => "Hoàn thành " + date
  },
  "en-US": {
    contentHeading: "Your learning progress",
    emptyHeading: "No lessons completed yet",
    emptyDescription: "Open the course content to get started.",
    openCourse: "View course content",
    notFoundHeading: "Enrollment not found",
    notFoundDescription: "This enrollment may no longer be available.",
    forbiddenHeading: "You cannot view this progress",
    forbiddenDescription: "Please check your access.",
    unavailableHeading: "Progress is unavailable",
    unavailableDescription: "This service is temporarily unavailable. Try again.",
    progressSummary: (done, total) =>
      "Completed " + done + " of " + total + " lessons",
    completedAt: (date) => "Completed " + date
  }
};

function formatCompletionDate(
  isoTimestamp: string,
  context: PresentationContext
): string {
  const instant = new Date(isoTimestamp);
  if (Number.isNaN(instant.getTime())) {
    throw new Error("Invalid completedAtIso in application result");
  }
  return new Intl.DateTimeFormat(context.locale, {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: context.timeZone
  }).format(instant);
}
```

The contract must specify that **timestamps represent real instants** (ISO 8601 with time zone or UTC) and that `context` has a valid `timeZone`. In a real system, locale and time zone must be selected or validated in the inbound/UI adapter; never let an arbitrary time zone string crash rendering. If a timestamp from storage is corrupted, fix it in the retrieval adapter or report a data error—**never substitute a fake current date**.

### 7.2. Mapping from Result to View Model

```ts
// progress/adapters/presenter/progress-presenter.ts (continued)
export class ProgressPresenter {
  present(
    result: ViewProgressResult,
    context: PresentationContext
  ): ProgressViewModel {
    const copy = copies[context.locale];

    switch (result.kind) {
      case "NOT_FOUND":
        return {
          kind: "not_found",
          heading: copy.notFoundHeading,
          description: copy.notFoundDescription,
          announcement: copy.notFoundHeading
        };

      case "FORBIDDEN":
        return {
          kind: "forbidden",
          heading: copy.forbiddenHeading,
          description: copy.forbiddenDescription,
          announcement: copy.forbiddenHeading
        };

      case "FOUND": {
        const progress = result.progress;
        if (progress.completedLessons.length === 0) {
          return {
            kind: "empty",
            heading: copy.emptyHeading,
            description: copy.emptyDescription,
            action: {
              label: copy.openCourse,
              href: "/courses/" + encodeURIComponent(progress.courseId)
            },
            announcement: copy.emptyHeading
          };
        }

        const rows = progress.completedLessons.map((lesson) => ({
          lessonId: lesson.lessonId,
          label: lesson.title,
          completedAtLabel: copy.completedAt(
            formatCompletionDate(lesson.completedAtIso, context)
          )
        }));
        const summary = copy.progressSummary(
          rows.length,
          progress.requiredLessonCount
        );
        return {
          kind: "content",
          heading: copy.contentHeading,
          summary,
          rows,
          announcement: summary
        };
      }

      default:
        return assertNever(result);
    }
  }

  unavailable(context: PresentationContext): ProgressViewModel {
    const copy = copies[context.locale];
    return {
      kind: "temporarily_unavailable",
      heading: copy.unavailableHeading,
      description: copy.unavailableDescription,
      retryable: true,
      announcement: copy.unavailableHeading
    };
  }
}

function assertNever(value: never): never {
  throw new Error("Unhandled progress result: " + JSON.stringify(value));
}
```

Here `assertNever` lets TypeScript enforce exhaustiveness: adding a new variant to `ViewProgressResult` flags this mapping code for update. Each view model variant has its own required fields, reducing the chance of the UI misusing `null` or rendering action buttons for inappropriate states.

**Important:** `unavailable()` must never be called for `FOUND` with an empty array. The controller/application classifies **data-reading errors** first; the presenter only presents already-identified errors. Never catch unexpected bugs generically and convert them into "temporarily unavailable" without classification, as doing so hides serious defects.

### 7.3. Did the Presenter Introduce Business Logic?

The condition `progress.completedLessons.length === 0` here is a **display-form** decision: show an empty state rather than a blank table. It does not conclude that the learner *is ineligible for a certificate* or *failed to complete the course*.

If the product has a policy that "a course is complete only when all required lessons meet a minimum score", the use case/domain must supply the confirmed business status. The presenter must never use `rows.length === requiredLessonCount` to issue a certificate on its own. That count could be insufficient when courses have optional lessons, exemptions, or weighted grading.

## 8. HTTP Controller and Renderer Consuming the View Model

### 8.1. Distinguishing HTTP Status from Display State

A view model with `kind = "empty"` can still return HTTP **`200 OK`**: the call succeeded and the resource exists; its list simply has no items yet. `not_found` can map to 404; `forbidden` can map to 403 or 404 depending on anti-enumeration policy; `temporarily_unavailable` can return 503.

```ts
// progress/adapters/http/progress-http-presenter.ts
import { type ProgressViewModel } from
  "../presenter/progress-view-model";

export type HttpProgressResponse = Readonly<{
  statusCode: number;
  body: ProgressViewModel;
}>;

export function asHttpResponse(
  viewModel: ProgressViewModel
): HttpProgressResponse {
  switch (viewModel.kind) {
    case "content":
    case "empty":
      return { statusCode: 200, body: viewModel };
    case "not_found":
      return { statusCode: 404, body: viewModel };
    case "forbidden":
      return { statusCode: 403, body: viewModel };
    case "temporarily_unavailable":
      return { statusCode: 503, body: viewModel };
    default:
      return assertNeverHttpView(viewModel);
  }
}

function assertNeverHttpView(value: never): never {
  throw new Error("Unsupported progress view model: " + JSON.stringify(value));
}
```

This is only an **illustrative HTTP contract**. A data-only JSON API might choose a different payload or return 404 to avoid disclosing resource existence. Either way, mappings must stay consistent: the UI must never receive 200 and assume empty when the backend actually lost connectivity.

### 8.2. Controller Calls the Input Port and Then the Presenter

```ts
// progress/adapters/http/progress-controller.ts
import {
  type ViewLearningProgress,
  ProgressReadUnavailableError
} from "../../application/view-progress";
import {
  ProgressPresenter,
  type PresentationContext
} from "../presenter/progress-presenter";
import {
  asHttpResponse,
  type HttpProgressResponse
} from "./progress-http-presenter";

type ProgressHttpRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  enrollmentId: unknown;
  presentation: PresentationContext;
}>;

export class ProgressController {
  constructor(
    private readonly useCase: ViewLearningProgress,
    private readonly presenter: ProgressPresenter
  ) {}

  async get(request: ProgressHttpRequest): Promise<
    HttpProgressResponse |
    Readonly<{ statusCode: 401 | 400; body: { error: string } }>
  > {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "unauthenticated" } };
    }
    if (
      typeof request.enrollmentId !== "string" ||
      !request.enrollmentId.trim()
    ) {
      return { statusCode: 400, body: { error: "invalid_enrollment_id" } };
    }

    try {
      const result = await this.useCase.execute({
        enrollmentId: request.enrollmentId,
        authenticatedLearnerId: request.principal.learnerId
      });
      return asHttpResponse(
        this.presenter.present(result, request.presentation)
      );
    } catch (error) {
      if (error instanceof ProgressReadUnavailableError) {
        return asHttpResponse(
          this.presenter.unavailable(request.presentation)
        );
      }
      throw error;
    }
  }
}
```

**Note:** the controller in this example has two response groups: `400`/`401` for protocol-boundary failures before running the use case, while business/unreadable outcomes are shaped by the presenter. A larger system may have a dedicated presenter for auth/validation errors or a shared error response builder; there is no need to force every error through the same interface if doing so adds clutter.

Selecting `presentation.locale` and `presentation.timeZone` must happen in the outer layer, e.g., from validated user preferences matched against supported locales/time zones. Never let a caller pass arbitrary strings that cause the presenter to throw unhandled exceptions.

### 8.3. Renderer Keeps UI Logic Without Re-implementing Domain Policy

A web renderer can interpret the view model:

```tsx
// progress/ui/progress-panel.tsx — illustrative component API
function ProgressPanel({ model }: { model: ProgressViewModel }) {
  switch (model.kind) {
    case "content":
      return (
        <section aria-label={model.heading}>
          <h2>{model.heading}</h2>
          <p role="status">{model.summary}</p>
          <ul>
            {model.rows.map((row) => (
              <li key={row.lessonId}>
                {row.label} — {row.completedAtLabel}
              </li>
            ))}
          </ul>
        </section>
      );
    case "empty":
      return (
        <section>
          <h2>{model.heading}</h2>
          <p role="status">{model.description}</p>
          <a href={model.action.href}>{model.action.label}</a>
        </section>
      );
    case "not_found":
    case "forbidden":
      return (
        <section>
          <h2>{model.heading}</h2>
          <p role="alert">{model.description}</p>
        </section>
      );
    case "temporarily_unavailable":
      return (
        <section>
          <h2>{model.heading}</h2>
          <p role="alert">{model.description}</p>
        </section>
      );
  }
}
```

This is illustrative renderer code; a real project needs React/JSX types and framework configuration. The component never recomputes certificate eligibility or queries the database. Lesson data renders as **text nodes** so the framework escapes it; never pass external titles into `dangerouslySetInnerHTML`.

In the example, `retryable: true` is a **hint that retry is possible**, yet a Retry button should only be rendered if wired to an actual reload handler—never create dead buttons. The UI must also manage focus, live-region announcement timing, and loading states while requests are in flight.

### 8.4. UI Error Handling Does Not Always Mirror HTTP

Mobile UIs, CLIs, and emails may need their own representations:

| Application Output | Web View Model | CLI | HTTP API |
| --- | --- | --- | --- |
| `FOUND` with completed lessons | List and summary | Print completed lessons | `200` + data |
| `FOUND` with empty list | Empty state and start CTA | `"No lessons completed yet"` | `200` + empty list |
| `NOT_FOUND` | Not-found page | Enrollment missing message | `404` per contract |
| `FORBIDDEN` | Access-denied message | Safe refusal | `403`/`404` per policy |
| Read unavailable | Temporary error + safe retry | Prompt retry or proper exit code | `503` or service error |

Shared wording policies can be reused across presenters, yet **you do not have to force every channel through one web-specific view model**. Sharing semantic results and translation keys is far cleaner than making a CLI import React props.

## 9. Loading, Pending, and Asynchronous Outcomes

A common UX mistake is showing the same spinner for three distinct situations:

1. The UI is waiting for a page-load request response (**loading**).
2. The application accepted a request and work continues in a background worker (**pending**).
3. The data source failed, yet the UI keeps spinning forever (**failed**).

The presenter should help users distinguish **request accepted** from **completed**, instead of forcing everything into `"Success"`.

### 9.1. Example: Requesting Certificate Issuance

Another input port might return:

```ts
export type RequestCertificateResult =
  | Readonly<{
      kind: "ACCEPTED_FOR_PROCESSING";
      requestId: string;
    }>
  | Readonly<{
      kind: "ISSUED";
      certificateId: string;
      downloadUrl: string;
    }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>;
```

The presenter can map it as follows:

| Result | Message to Display | What Is **Not** Promised Yet |
| --- | --- | --- |
| `ACCEPTED_FOR_PROCESSING` | "Request recorded. Your certificate is being processed." with tracking ID | No issued PDF/certificate yet |
| `ISSUED` | "Certificate is ready" and a valid download link | Does not imply email was already sent |
| `NOT_ELIGIBLE` | "You do not yet meet certificate requirements" | Do not turn into a connection error |

The download URL must be validated/controlled in a trusted adapter before entering the UI. Never place a URL from an untrusted payload directly into `href`; unsafe or unauthorized URLs can create security issues.

### 9.2. Pending Can Outlive the HTTP Response

If a worker processes certificates asynchronously, HTTP can return `202 Accepted` with `requestId`. Afterward, the UI needs a status-polling contract, event subscription, or final notification. At every stage, the presenter shows only the **real business state**, never using a fake countdown timer to claim completion.

For side-effecting operations such as payments/refunds, a `"Retry"` button must be governed by an idempotency key and commit state. The presenter should never enable blindly resending a request on network error; when a response is lost after commit, reconcile status rather than creating a duplicate transaction.

## 10. Localization, Time Zones, and Consistent Copywriting

### 10.1. What Data Needs Localization?

A presenter is typically responsible for:

- Selecting messages by translation key and supported locale.
- Formatting dates/times in the user's time zone.
- Formatting numbers, units, and ordering once content is confirmed.
- Selecting singular/plural forms per language instead of concatenating English fragments and translating piecemeal.
- Ensuring identical terminology for the same outcomes across web, mobile, and notifications.

Do not store text like `"Completed on 01/03/2027"` inside a domain entity, because the domain must serve learners in other locales. The domain should hold neutral timestamps and statuses.

### 10.2. Sample Copy Table for Display States

| Content Key | Vietnamese | English |
| --- | --- | --- |
| `progress.ready` | Tiến độ của bạn | Your learning progress |
| `progress.empty.title` | Chưa có bài nào hoàn thành | No lessons completed yet |
| `progress.empty.action` | Xem nội dung khóa học | View course content |
| `progress.notFound` | Không tìm thấy lượt học | Enrollment not found |
| `progress.forbidden` | Bạn không thể xem tiến độ này | You cannot view this progress |
| `progress.unavailable` | Chưa tải được tiến độ | Progress is unavailable |
| `certificate.pending` | Chứng chỉ đang được xử lý | Certificate is being processed |

This table only illustrates the strategy. Production i18n should support plural rules, count parameters, grammatical gender/agreement when needed, and a defined fallback chain. Never hardcode user-generated course titles as translation keys.

### 10.3. Personal Data and Logs

A presenter should avoid:

- Including `learnerId`, email, tokens, or owner details of an enrollment in access-denied messages.
- Printing raw SQL/HTTP provider exception messages in response bodies.
- Sending the entire output model containing sensitive data to analytics just to count error states.
- Varying 404/403 messages in ways that leak sensitive resource existence when an anti-enumeration policy applies.

If a support reference code is needed, generate and manage it in a controlled observability/adapter layer; the presenter only forwards a **safe supplied code**. Never use a stack trace as a "support code".

## 11. Testing the Presenter Independently Using Output Models

The presenter is designed as a nearly pure mapper: pass in a result and presentation context, receive a view model. Tests need no database, HTTP server, React components, or LMS SDK.

### 11.1. Fixed Input Data for Tests

```ts
// progress/adapters/presenter/progress-presenter.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  type ViewProgressResult
} from "../../application/view-progress";
import {
  ProgressPresenter
} from "./progress-presenter";

const vi = {
  locale: "vi-VN",
  timeZone: "UTC"
} as const;

function foundWith(
  completedLessons: readonly Readonly<{
    lessonId: string;
    title: string;
    completedAtIso: string;
  }>[]
): ViewProgressResult {
  return {
    kind: "FOUND",
    progress: {
      enrollmentId: "enr-1",
      courseId: "clean-architecture",
      courseTitle: "Clean Architecture",
      requiredLessonCount: 3,
      completedLessons
    }
  };
}
```

All test inputs are **application output models**. Never substitute SQL rows or HTTP DTOs; that ensures the test verifies strictly the presenter boundary.

### 11.2. Success with Data Must Produce Content Properly

```ts
test("FOUND with completed lessons produces content view model", () => {
  const presenter = new ProgressPresenter();
  const result = presenter.present(
    foundWith([{
      lessonId: "lesson-1",
      title: "Dependency Rule",
      completedAtIso: "2027-03-01T00:00:00Z"
    }]),
    vi
  );

  assert.equal(result.kind, "content");
  if (result.kind !== "content") return;
  assert.equal(result.heading, "Tiến độ của bạn");
  assert.equal(result.summary, "Đã hoàn thành 1/3 bài");
  assert.equal(result.rows.length, 1);
  assert.deepEqual(
    { id: result.rows[0].lessonId, title: result.rows[0].label },
    { id: "lesson-1", title: "Dependency Rule" }
  );
  assert.ok(result.rows[0].completedAtLabel.length > 0);
  assert.equal(result.announcement, result.summary);
});
```

Tests do not need to lock down exact date strings across every `Intl` runtime; test date formatting separately with a fixed locale, time zone, and deterministic environment if the product requires exact formatting. The key lesson is that **date formatting lives in the presenter**, not the domain.

### 11.3. Success with an Empty List Is Not an Error

```ts
test("FOUND with 0 completed lessons produces empty state, not an error", () => {
  const presenter = new ProgressPresenter();
  const result = presenter.present(foundWith([]), vi);

  assert.deepEqual(result, {
    kind: "empty",
    heading: "Chưa có bài nào hoàn thành",
    description: "Bạn có thể mở nội dung khóa học để bắt đầu.",
    action: {
      label: "Xem nội dung khóa học",
      href: "/courses/clean-architecture"
    },
    announcement: "Chưa có bài nào hoàn thành"
  });
});
```

In this state, the resource **truly exists** and the use case succeeded, yet no lessons are completed. It is not `NOT_FOUND`, an authorization error, or `ProgressReadUnavailableError`.

### 11.4. Not Found and Forbidden Must Not Leak Data

```ts
test("NOT_FOUND produces not-found message without learning CTA", () => {
  const result = new ProgressPresenter().present(
    { kind: "NOT_FOUND" },
    vi
  );
  assert.deepEqual(result, {
    kind: "not_found",
    heading: "Không tìm thấy lượt học",
    description: "Lượt học có thể không còn khả dụng.",
    announcement: "Không tìm thấy lượt học"
  });
});

test("FORBIDDEN carries neither course title nor learner ID", () => {
  const result = new ProgressPresenter().present(
    { kind: "FORBIDDEN" },
    vi
  );
  assert.equal(result.kind, "forbidden");
  assert.equal("action" in result, false);
  assert.equal("rows" in result, false);
  assert.equal(JSON.stringify(result).includes("learner-1"), false);
});
```

Unauthorized does not mean the presenter must expose 403 in every system. If anti-enumeration is needed, the controller/API contract can conceal existence with 404. Both presenter and HTTP mapping tests must stay aligned with the confirmed security decision.

### 11.5. Read Errors Must Produce a Temporary State, Not Empty

```ts
test("temporarily failing progress source presents as unavailable", () => {
  const view = new ProgressPresenter().unavailable(vi);
  assert.deepEqual(view, {
    kind: "temporarily_unavailable",
    heading: "Chưa tải được tiến độ",
    description: "Dịch vụ đang gặp sự cố tạm thời. Hãy thử lại.",
    retryable: true,
    announcement: "Chưa tải được tiến độ"
  });
  assert.equal("rows" in view, false);
});

test("en-US locale receives corresponding copy and summary", () => {
  const result = new ProgressPresenter().present(
    foundWith([{
      lessonId: "lesson-1",
      title: "Dependency Rule",
      completedAtIso: "2027-03-01T00:00:00Z"
    }]),
    { locale: "en-US", timeZone: "UTC" }
  );
  assert.equal(result.kind, "content");
  if (result.kind === "content") {
    assert.equal(result.summary, "Completed 1 of 3 lessons");
  }
});
```

These assertions verify that users receive meaningful states and content without coupling to whether the presenter uses object lookup, `switch`, or private helpers.

### 11.6. Testing the Controller at the Input Port Boundary

Presenter unit tests prove mapping. Yet the controller must also distinguish use-case outcomes from I/O errors. A fake input port proves that:

```ts
// progress/adapters/http/progress-controller.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  type ViewLearningProgress,
  ProgressReadUnavailableError
} from "../../application/view-progress";
import { ProgressPresenter } from "../presenter/progress-presenter";
import { ProgressController } from "./progress-controller";

const context = { locale: "vi-VN", timeZone: "UTC" } as const;

test("controller passes verified facts into input port", async () => {
  const received: unknown[] = [];
  const useCase: ViewLearningProgress = {
    execute: async (command) => {
      received.push(command);
      return { kind: "NOT_FOUND" };
    }
  };
  const response = await new ProgressController(
    useCase,
    new ProgressPresenter()
  ).get({
    principal: { learnerId: "learner-1" },
    enrollmentId: "enr-1",
    presentation: context
  });

  assert.deepEqual(received, [{
    enrollmentId: "enr-1",
    authenticatedLearnerId: "learner-1"
  }]);
  assert.equal(response.statusCode, 404);
});

test("known dependency error is not disguised as an empty list", async () => {
  const useCase: ViewLearningProgress = {
    execute: async () => {
      throw new ProgressReadUnavailableError();
    }
  };
  const response = await new ProgressController(
    useCase,
    new ProgressPresenter()
  ).get({
    principal: { learnerId: "learner-1" },
    enrollmentId: "enr-1",
    presentation: context
  });

  assert.equal(response.statusCode, 503);
  assert.equal(response.body.kind, "temporarily_unavailable");
});
```

Controller tests do not prove that the repository actually catches timeouts properly. An integration/contract test on the progress-reading adapter is needed to verify that timeouts are normalized while missing rows return `null` with proper semantics.

### 11.7. Testing Unexpected Situations

If the application throws a programming error, the presenter and controller must not convert it to `NOT_FOUND`. A test can assert `assert.rejects(controller.get(...), /unexpected/)` when the fake use case throws an unnormalized error. Error middleware then handles the final response without leaking stack traces.

**Key benefit of presenter tests:** swapping the data source, HTTP framework, or entity structure does not break these tests, provided the use case output contract and presentation semantics stay intact.

## 12. Evaluating the Full Path: Unit, Contract, and UI Integration

```mermaid
sequenceDiagram
    participant Browser as Browser/UI
    participant Controller as HTTP Controller
    participant UseCase as ViewLearningProgress
    participant Reader as ProgressReader
    participant Presenter as ProgressPresenter
    Browser->>Controller: GET progress (principal, enrollmentId)
    Controller->>UseCase: execute(command)
    UseCase->>Reader: findByEnrollmentId(id)
    alt Valid read
        Reader-->>UseCase: ProgressSnapshot or null
        UseCase-->>Controller: FOUND / NOT_FOUND / FORBIDDEN
        Controller->>Presenter: present(result, context)
        Presenter-->>Controller: ProgressViewModel
        Controller-->>Browser: 200 / 404 / 403 + body
    else Source temporarily unavailable
        Reader--xUseCase: ProgressReadUnavailableError
        UseCase--xController: Propagate error
        Controller->>Presenter: unavailable(context)
        Presenter-->>Controller: temporarily_unavailable
        Controller-->>Browser: 503 + body
    end
```

| Test Level | What Does It Check? | What Does It Not Prove? |
| --- | --- | --- |
| **Domain unit test** | Progress/eligibility rules are enforced properly | HTTP statuses or copy |
| **Use-case unit test** | Reads data, checks permissions, returns `FOUND`/`NOT_FOUND`/`FORBIDDEN` | CSS/rendering or real SQL |
| **Presenter unit test** | Result + locale → right view model for success/empty/error | Token auth, HTML, live-region events |
| **Controller unit test** | Command, status codes, presenter calls, known errors | Actual registered routes |
| **Adapter contract test** | SQL/API returns valid facts, classifies errors properly | Correct UI focus/ARIA |
| **HTTP integration test** | Middleware, routing, serialization, and real status codes | Good layout across all devices |
| **UI/component test** | Renders empty/error/content properly, focus and CTAs work | Transaction atomicity |

### 12.1. Do Not Lock UI Tests to Volatile Wording Unnecessarily

A semantic test can assert `kind === "empty"` and the presence of a valid CTA. A copywriting or accessibility test should assert exact text/labels. Choose assertions based on the **commitment being protected**: a wording tweak in approved copy may be worth catching, whereas business tests should not shatter over punctuation.

### 12.2. Testing the Same State Across Multiple Channels

If the product has web and mobile, add contract tests ensuring an application result (e.g., `NOT_FOUND`) is presented with the same meaning by both presenters, even with distinct UIs. There is no need to force both to share one component tree; align terminology, error severity, and permitted actions.

### 12.3. Testing Malformed Schemas and Anomalous Data

Do not use the presenter to "rescue" corrupted data. For example:

- Unparseable `completedAtIso`: report a data/retrieval error; never substitute today's date.
- Negative `requiredLessonCount`: violates application/domain contract; never print `"-2 lessons"`.
- Implausibly duplicated IDs in `completedLessons`: needs deduplication rules and a source of truth at the data/domain layer.
- `courseId` containing non-standard characters: CTA paths must encode it and route only to controlled destinations.

These bugs must be tested where invariants and data contracts live. The presenter should still avoid building dangerous HTML or URLs, yet it cannot replace schema validation at the source.

## 13. Subtle Empty Scenarios in Real Products

### 13.1. Empty List After Applying Filters

Suppose a course list screen has an `"In progress"` filter. The use case finds 20 courses total, yet 0 match the status filter. If the presenter displays `"You have not enrolled in any courses"`, that is wrong; the accurate message is **`"No courses match your filter"`**.

Two kinds of emptiness must be distinguished:

- **Empty collection:** genuinely zero items exist within the user's permitted scope.
- **No filter matches:** data may exist, yet the search/filter criteria match nothing.

The use case / query result must supply enough semantics to tell them apart; the presenter should not guess from `items.length === 0` without knowing whether a filter was active.

### 13.2. An Empty Next Page Does Not Mean the Whole List Is Empty

A request for page 4 might return 0 items because data changed concurrently, while pages 1–3 still have items. The presenter should use pagination metadata (cursor, reliable total, presence of a previous page) to show `"No more results"` or navigate back to a valid page, rather than concluding the user has no data.

Never infer pagination business conditions from a fixed page size if the backend uses cursors or data mutates concurrently.

### 13.3. Stale-While-Revalidate and Cached Data

The UI may retain previously loaded data when a refresh fails. That state is neither `"empty"` nor `"fully loaded"`. If the product permits displaying stale data:

1. Label it **"Showing previously loaded data"** with an appropriate timestamp.
2. Never present it as newly confirmed current information.
3. Never use stale data as the basis for financial or permission-sensitive actions that require server re-verification.
4. Provide a safe way to retry loading.

The presenter can build a `stale_content` view model when the application/UI contract defines that state. Never read hidden caches secretly or override the use case's source of truth.

### 13.4. Partial Success, Partial Failure

A dashboard loads progress, certificates, and session schedules independently. Two sections succeed; one fails. If the presenter collapses the whole dashboard into `"System error"`, the user loses access to data that loaded fine; if it collapses into total `"Success"`, it hides the error.

An appropriate design uses **per-section view models**, each with its own content/empty/error state. Application/query composition decides which sections are independent versus all-or-nothing; the presenter merely expresses that outcome. Never show partial success if business policy requires all data to be present before making a decision.

## 14. Anti-Patterns When Presenting States

| Anti-Pattern | Real-World Consequence | Fix |
| --- | --- | --- |
| Using `items.length === 0` for both disconnects and empty data | Users think they finished zero lessons during outages | Separate results for empty, unavailable, and not found |
| Presenter decides whether learner qualifies to graduate | Policy leaks outward and can conflict with use case | Domain decides; presenter only formats |
| Use case returns Vietnamese sentences and CSS classes | Changing locale/framework forces application policy edits | Return neutral results; presenter formats |
| Returning `null` for both forbidden and not found | Impossible to enforce clear security/messaging policy | Meaningful results; conceal resources per policy |
| Displaying every exception as `"Server error"` with stack trace | Data leakage, poor supportability, bad UX | Safe messages and controlled correlation IDs |
| Returning success right after enqueueing PDF generation | Users believe certificate is already issued | Distinguish `pending` from `issued` |
| Showing a Retry button on every error | Can trigger duplicate payments/refunds | Enable retry only when workflow safety is guaranteed |
| UI infers 404 from an empty array | HTTP contract and UI disagree | Rely on application status and explicit mapping |
| Hardcoding locale/time zone inside domain entity | Data displays wrongly in other channels/countries | Store instants/statuses; format in presenter |
| Presenter accepts `Express.Response` or runs SQL for extra fields | Coupling to HTTP/persistence, hard to unit test | Pass a complete output model as input |
| Rendering raw HTML from lesson titles | XSS risk, unnecessary for plain copy | Plain text, escaped by renderer |
| Showing 403 errors with another owner's name/ID | Leaks private resources | Generic copy, enforce anti-enumeration policy |
| One view model with 30 nullable fields toggled by state | UI renders wrong fields, hard to check exhaustiveness | Discriminated union with per-variant fields |
| Catching all errors in presenter and returning empty | Hides bugs and blinds observability | Classify errors before presenter; separate telemetry |
| Testing presenter solely via screenshots | Hard to pinpoint mapping bugs, slow/brittle tests | Unit test result → view model; test layout separately |

### 14.1. "No Data" May Still Need an Action

A helpful empty state usually answers three questions:

1. **What is missing right now?** E.g., no completed lessons, no certificates, no matching filter results.
2. **Why is that?** State only verified causes; never invent reasons.
3. **What should the user do next?** View course content, adjust filters, return to a list, or take no action.

Not every empty state needs a CTA; if no valid action exists, a clear message is better than a fake button. The presenter should supply actions backed by real product capabilities, while the renderer performs navigation through a trusted router.

### 14.2. Do Not Collapse States Just to Reduce Branches

Lumping `NOT_FOUND`, `FORBIDDEN`, and `UNAVAILABLE` into `ERROR` reduces UI branches at the cost of losing vital semantics. If API/security policy dictates that 403 and 404 share the same user-facing copy, they may render identical wording; yet the **internal contract must keep enough detail** for authorization, logging, metrics, and testing.

## 15. Step-by-Step Process for Designing a Consistent Presenter

**Step 1 — Enumerate meaningful use case outcomes.** Write out `FOUND`, `NOT_FOUND`, `FORBIDDEN`, and normalized errors explicitly. Do not start from an empty JSON body.

**Step 2 — Map outcomes to display states.** For each outcome, specify heading, description, severity, CTA, accessibility announcement, and HTTP status if web-based.

**Step 3 — Separate loading from business outcomes.** Loading belongs to UI request lifecycle; pending/accepted is a real workflow state when the application models one.

**Step 4 — Define a strongly typed view model.** Use a discriminated union so each state has its own list, action, or retry flag. Avoid 20 arbitrary optional fields.

**Step 5 — Build a pure-mapping presenter.** Accept a complete result/context and return the view model; make no database calls and write no grading rules.

**Step 6 — Standardize locale/time zone and copy.** Use controlled translation resources, proper units, and messages free of technical leaks.

**Step 7 — Build channel-specific renderers/controllers.** HTTP statuses, JSON, CSS, component trees, focus, and ARIA live in the UI/transport layer. CLI and mobile can use their own presenters.

**Step 8 — Write unit tests for every state.** Data-rich success, valid empty, not found, forbidden, dependency failure, alternate locales, and anomalous input.

**Step 9 — Add integration and contract tests.** Verify real adapter outputs, HTTP mapping, authentication, HTML text escaping, navigation, and UI accessibility.

**Step 10 — Review UI replaceability.** If switching HTTP JSON to mobile or swapping frontend frameworks leaves domain/use cases untouched, the boundary is doing its job. When business policy changes, update the result contract intentionally and keep mappings exhaustive.

## 16. Practice Exercise: Presenter for Certificate Requests

A learning platform lets learners request a certificate. The backend has three business outcomes:

- `ACCEPTED_FOR_PROCESSING`: request durably recorded and waiting for a worker to generate the PDF.
- `ALREADY_ISSUED`: certificate already exists and its details can be opened.
- `NOT_ELIGIBLE`: learner has not yet met requirements.

Additionally, `CertificateServiceUnavailableError` represents a normalized connection failure. When the learner clicks submit initially, the UI shows a loading state; after receiving `ACCEPTED_FOR_PROCESSING`, it must show a genuine pending state—neither spinning forever nor announcing `"Certificate issued"`.

### 16.1. Exercise Tasks

1. Design a `CertificateViewModel` union with `pending`, `issued`, `not_eligible`, and `temporarily_unavailable` states.
2. Specify Vietnamese copy for each state along with screen-reader announcement text.
3. Return `requestId` for `pending`, but expose a download link only when the result confirms the certificate is issued.
4. Map HTTP statuses `202`, `200`, `409` (or `422` per contract), and `503` without letting the use case import HTTP constants.
5. Write presenter unit tests confirming `ACCEPTED_FOR_PROCESSING` has **no** download link and `ALREADY_ISSUED` is **never** labeled pending.
6. Propose how to handle connection loss after submission before receiving a response, avoiding blindly repeating an action whose commit state is uncertain.
7. Identify which tests validate the download URL and which tests verify that duplicate webhook/worker deliveries are handled safely.

### 16.2. Reference Solution Outline

```ts
// certificates/adapters/presenter/certificate-presenter.ts
export type CertificateResult =
  | Readonly<{
      kind: "ACCEPTED_FOR_PROCESSING";
      requestId: string;
    }>
  | Readonly<{
      kind: "ALREADY_ISSUED";
      certificateId: string;
    }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>;

export type CertificateViewModel =
  | Readonly<{
      kind: "pending";
      heading: string;
      requestId: string;
    }>
  | Readonly<{
      kind: "issued";
      heading: string;
      certificateId: string;
      detailsHref: string;
    }>
  | Readonly<{ kind: "not_eligible"; heading: string }>
  | Readonly<{
      kind: "temporarily_unavailable";
      heading: string;
    }>;

export function presentCertificate(
  result: CertificateResult
): CertificateViewModel {
  switch (result.kind) {
    case "ACCEPTED_FOR_PROCESSING":
      return {
        kind: "pending",
        heading: "Yêu cầu đã được ghi nhận và đang xử lý",
        requestId: result.requestId
      };
    case "ALREADY_ISSUED":
      return {
        kind: "issued",
        heading: "Chứng chỉ đã được phát hành",
        certificateId: result.certificateId,
        detailsHref:
          "/certificates/" + encodeURIComponent(result.certificateId)
      };
    case "NOT_ELIGIBLE":
      return {
        kind: "not_eligible",
        heading: "Bạn chưa đáp ứng điều kiện cấp chứng chỉ"
      };
    default:
      return assertNeverCertificate(result);
  }
}

function assertNeverCertificate(value: never): never {
  throw new Error("Unknown certificate result: " + JSON.stringify(value));
}
```

This code illustrates presenter design; in a real project, `CertificateResult` belongs in application and should be **imported** into the presenter file rather than redefined inside the adapter. Here they are placed together for continuous reading. `detailsHref` is an **application-controlled internal route**, not an arbitrary URL sent by a provider. Authorization when opening the certificate must still be enforced on the server.

### 16.3. Key Tests for the Exercise

```ts
import { strict as assert } from "node:assert";
import { test } from "node:test";

test("pending does not generate a link as if issued", () => {
  const view = presentCertificate({
    kind: "ACCEPTED_FOR_PROCESSING",
    requestId: "req-42"
  });
  assert.deepEqual(view, {
    kind: "pending",
    heading: "Yêu cầu đã được ghi nhận và đang xử lý",
    requestId: "req-42"
  });
  assert.equal("detailsHref" in view, false);
});

test("issued opens only a valid certificate detail route", () => {
  const view = presentCertificate({
    kind: "ALREADY_ISSUED",
    certificateId: "cert-123"
  });
  assert.equal(view.kind, "issued");
  if (view.kind === "issued") {
    assert.equal(view.detailsHref, "/certificates/cert-123");
  }
});
```

When a recognized service failure occurs, the controller or error presenter builds `temporarily_unavailable`; never call `presentCertificate({kind:"NOT_ELIGIBLE"})` to mask the outage. Once the worker finishes generating the PDF, status can be queried via the real request ID. If the initial response was lost, the client should query status/receipt or submit with an idempotency key per contract rather than blindly issuing an uncontrolled new request.

## 17. Pre-Finalization Presenter Checklist

- **Semantics:** Are data-rich success, valid empty, not found, forbidden, and unavailable clearly distinguished?
- **Source of truth:** Does the presenter only express use-case results without altering business facts or thresholds?
- **Loading/Pending:** Are in-flight UI request loading states separated from accepted-but-unfinished business operations?
- **View model:** Does it use a `kind` discriminant and per-variant fields rather than one object full of `null`s?
- **Copy:** Is wording clear to learners and consistent across channels?
- **Empty CTA:** Does it offer a valid next action when genuinely available, without dead buttons or unsafe actions?
- **Security:** Are tokens, stack traces, SQL queries, and details of forbidden resources omitted from the view?
- **Localization:** Are locale, numbers, dates, and time zones handled at the presentation boundary rather than hardcoded in the domain?
- **Accessibility:** Are headings, action labels, live announcements, error alerts, and focus checked by the renderer?
- **HTTP contract:** Do valid empty states return success codes, and are dependency errors separated from 404?
- **Idempotency:** Are retries on write actions governed by workflow/idempotency rather than enabled blindly by the presenter?
- **Testing:** Are unit tests for every variant, adapter contract tests, HTTP integration tests, and UI accessibility tests clearly separated?
- **Dependency Rule:** Do domain/application avoid importing frameworks, Presenter classes, or view components?
- **Extensibility:** Does adding a new result trigger type-check/test signals to update the presenter instead of silently falling into the wrong branch?

## 18. Summary

In Clean Architecture, a **presenter** translates use-case results into observable, actionable language for users. A good presenter does far more than "format JSON" or "pick alert colors": it establishes consistency across **success, valid empty lists, not found, forbidden, temporary outages, and in-progress states**.

The use case and domain decide business truth; outbound adapters supply accurate facts; the presenter constructs semantic view models; controllers and renderers handle HTTP/HTML/CLI delivery and UI interaction. Keeping dependencies pointing inward toward inner contracts lets you swap frameworks, UI designs, or data providers without duplicating or skewing policy.

When testing, feed deterministic results into the presenter and inspect the view model: **`FOUND` with an empty list must differ from `NOT_FOUND`; a timeout must differ from zero completed lessons; `PENDING` must differ from `ISSUED`**. When those distinctions are protected by types, tests, and clear messaging, users see trustworthy states rather than an ambiguous "blank" page.

Final self-review question: **"Looking solely at the result returned by the use case, can the presenter construct a display state that is accurate, safe, easy to understand, offers appropriate actions, and never re-decides business policy?"**
