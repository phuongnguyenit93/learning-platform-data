# Keeping User Messages, Localization, and Debug Details at the Right Boundaries

## 1. One Error Has Many Expressions, Yet Should Have Only One Meaning

When a learner tries to enroll in a closed course, the system needs to do three distinct things:

1. **Application policy** determines that the operation is rejected because the course is not accepting enrollments.
2. **The interface** expresses the outcome in clear wording in the user's language.
3. **Operations systems** record enough technical information for developers to find the root cause when an unexpected error occurs.

These three concerns should not be mixed into a single `Error.message` string. If the use case throws `new Error("Course is closed")`, the core now contains display language. If the API returns `error.stack` directly, the system may leak file paths, SQL statements, service names, or sensitive data. If the UI infers behavior from exception text, changing wording can break logic.

In Clean Architecture, **the core describes the error outcome and meaning; the presentation adapter chooses how to phrase it; logging/observability in outer layers retains diagnostic details**. Stable error codes bridge boundaries without forcing them to share the same message text.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish expected business outcomes from unexpected exceptions.
2. Represent application errors using stable data types instead of message strings.
3. Localize messages in the UI or presentation adapter.
4. Return safe error codes to clients without exposing stack traces.
5. Write structured logs with correlation/request IDs and sensitive-data controls.
6. Test use cases, HTTP mapping, translations, and unexpected error handling independently.

## 2. Classify Errors Before Deciding How to Handle Them

Not every unsuccessful situation is an exception. Classify by meaning and where it can be handled:

| Category | Example | Typical Appropriate Representation |
| --- | --- | --- |
| **Invalid input** | Missing `courseId`, malformed date | Adapter returns 400 with coded field issues |
| **Expected business outcome** | Course closed, already enrolled | Use case returns typed result/failure |
| **Unauthorized** | Actor lacks permission to enroll | Security/application boundary returns 401/403 per policy |
| **Resource not found** | Course not found | Typed result or defined application error |
| **Recognized infrastructure failure** | Database temporarily unreachable | Adapter/error boundary classifies; typically returns 503 or 500 |
| **Unexpected error / programming defect** | Unexpected null, violated invariant, bug | Exception goes to centralized error handler; log diagnostics, return generic error |

A useful rule: **if the situation is a normal branch the use case must decide on, represent it as a typed result**. Reserve exceptions for flows that cannot continue normally or technical errors requiring boundary handling.

For example, "course is closed" is a business condition that occurs in day-to-day operations. There is no need to capture a stack trace every time a learner encounters it. Conversely, a reset database connection is a technical error; the use case must not pretend the course does not exist.

## 3. Separate the Three Kinds of Error Information

| Information | Purpose | Example | Owner |
| --- | --- | --- | --- |
| **Error kind/code** | Machines and application layers understand the same meaning | `COURSE_CLOSED` | Application contract |
| **User-facing message** | Helps users understand and know the next step | "Enrollment for this course is closed." | UI/presentation and translation catalog |
| **Diagnostic detail** | Find root cause, reproduce, and fix bugs | Exception class, stack, dependency, trace ID | Logging/observability in outer layers |

Never use a prose message as an error identifier. Wording can change, be translated, or be shortened; codes must stay stable for clients to process.

~~~mermaid
flowchart TD
  Request["HTTP request"] --> Adapter["Inbound adapter<br/>parse/authenticate"]
  Adapter --> UC["Use case"]
  UC --> Result{"Outcome"}
  Result -->|"Business failure"| Code["Typed failure code"]
  Result -->|"Success"| Success["Success response"]
  Result -->|"Unexpected exception"| Handler["Central error handler"]
  Code --> Mapper["HTTP/presentation mapper"]
  Mapper --> UI["UI translates code by locale"]
  Handler --> Log["Structured diagnostic log<br/>requestId + exception"]
  Handler --> Safe["Generic safe error response"]
~~~

The diagram shows two distinct paths: expected business errors follow typed results; unexpected exceptions go to the centralized error handler. Neither puts debug details into user-facing text.

## 4. Core Returns Failure Codes, Not Translated Sentences

Consider the course enrollment use case. The core needs to express "not found," "course not accepting enrollments," and "already enrolled":

~~~ts
// src/core/application/register-enrollment.ts
export type RegisterFailure =
  | { kind: "course_not_found" }
  | { kind: "enrollment_closed" }
  | { kind: "already_enrolled" };

export type RegisterResult =
  | { ok: true; enrollmentId: string }
  | { ok: false; failure: RegisterFailure };

export interface CourseReader {
  findById(courseId: string): Promise<{
    id: string;
    status: "draft" | "open" | "closed";
  } | null>;
}

export interface EnrollmentWriter {
  create(input: {
    courseId: string;
    learnerId: string;
  }): Promise<
    | { kind: "created"; enrollmentId: string }
    | { kind: "already_exists" }
  >;
}

export class RegisterEnrollment {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(command: {
    courseId: string;
    learnerId: string;
  }): Promise<RegisterResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) {
      return { ok: false, failure: { kind: "course_not_found" } };
    }
    if (course.status !== "open") {
      return { ok: false, failure: { kind: "enrollment_closed" } };
    }

    const outcome = await this.enrollments.create(command);
    if (outcome.kind === "already_exists") {
      return { ok: false, failure: { kind: "already_enrolled" } };
    }
    return { ok: true, enrollmentId: outcome.enrollmentId };
  }
}
~~~

The adapter returns the ID of the newly created enrollment; if a unique constraint matching the `courseId + learnerId` pair is violated, the adapter can map it accurately to `already_exists`. Crucially, the core returns a **failure kind**, not a display sentence or an i18n library key.

When an operation expects multiple outcomes, a union type lets the compiler require exhaustive handling. Never collapse all failures into `{ ok: false, message: string }`, because callers end up parsing strings again.

### 4.1. Do Not Catch and Convert Every Exception into a Business Failure

Do not write:

~~~ts
try {
  return await repository.create(command);
} catch {
  return { ok: false, failure: { kind: "already_enrolled" } };
}
~~~

If the database has lost connectivity, returning "already enrolled" is wrong. Convert a technical failure into a business result only when the adapter has clear evidence of the cause, such as a unique constraint violation on the `courseId + learnerId` pair. All other errors should remain untouched or be classified deliberately as infrastructure failures.

## 5. Localization Belongs at the Presentation Boundary

The core should not import `i18next`, read `Accept-Language`, call `t("course.closed")`, or store Vietnamese sentences in entities. The same failure code can be presented in multiple languages:

~~~ts
// src/presentation/messages.ts
export type Locale = "vi" | "en";
export type PublicErrorCode =
  | "COURSE_NOT_FOUND"
  | "ENROLLMENT_CLOSED"
  | "ALREADY_ENROLLED"
  | "UNEXPECTED_ERROR";

const messages: Record<
  Locale,
  Record<PublicErrorCode, string>
> = {
  vi: {
    COURSE_NOT_FOUND: "Không tìm thấy khóa học.",
    ENROLLMENT_CLOSED: "Khóa học hiện không nhận đăng ký.",
    ALREADY_ENROLLED: "Bạn đã đăng ký khóa học này.",
    UNEXPECTED_ERROR: "Đã có lỗi xảy ra. Vui lòng thử lại sau.",
  },
  en: {
    COURSE_NOT_FOUND: "The course could not be found.",
    ENROLLMENT_CLOSED: "Enrollment for this course is closed.",
    ALREADY_ENROLLED: "You are already enrolled in this course.",
    UNEXPECTED_ERROR: "Something went wrong. Please try again later.",
  },
};

export function errorMessage(
  code: PublicErrorCode,
  locale: Locale,
): string {
  return messages[locale][code] ?? messages.vi.UNEXPECTED_ERROR;
}
~~~

In this example, the UI/presentation adapter owns the translation catalog. In larger products, the catalog is typically managed by an i18n system supporting pluralization, interpolation, fallback locales, and translation workflows. The principle remains unchanged: **the core does not depend on translation tools**.

### 5.1. Choosing a Locale Safely

The locale can come from account preferences, app settings, or `Accept-Language`. Never pass an arbitrary header string directly as a translation lookup key. Select a locale from a supported list with a fallback:

~~~ts
type Locale = "vi" | "en";

export function chooseLocale(
  preferred: string | undefined,
): Locale {
  const normalized = preferred?.trim().toLowerCase();
  if (normalized === "en" || normalized?.startsWith("en-")) {
    return "en";
  }
  return "vi";
}
~~~

This is simplified for the example. Production code should use an `Accept-Language` parser that understands quality values (`q=`), priority order, and wildcards, while prioritizing the user's saved account locale if the product has that policy.

### 5.2. Translate Only User-Facing Content

A good user message usually:

- States what happened in neutral language.
- Guides the next step when possible.
- Avoids blaming the user or mentioning table names, classes, endpoints, or providers.
- Contains no stack traces, SQL, secrets, tokens, or another person's personal data.

Examples:

| Situation | Appropriate Message | Do Not Display |
| --- | --- | --- |
| Course closed | "Enrollment for this course is closed." | `EnrollmentClosedException at RegisterEnrollment.ts:42` |
| Session expired | "Your session has expired. Please sign in again." | `JWT signature validation failed` |
| Server error | "Something went wrong. Reference ID: req-..." | `ECONNRESET db-prod-02:5432` |
| Invalid data | "Invalid start date." | The entire raw request body submitted by the user |

A "please try again later" message is appropriate only when the operation can be retried safely. For payments or order creation, the UI should state clearly when the status is unknown and encourage checking status before resubmitting if the system lacks idempotency.

## 6. API Returns Stable Codes; UI Decides Wording

An API serving multiple clients can return a compact error envelope:

~~~json
{
  "error": {
    "code": "ENROLLMENT_CLOSED",
    "requestId": "req_01J..."
  }
}
~~~

`code` is a machine-processable contract; `requestId` helps support locate logs. The UI uses its own translation catalog for display. This avoids requiring the server and all clients to ship the same language bundles simultaneously.

If a product needs the API to return a translated message (for example, a thin client or server-rendered email), the presentation adapter can include `message` for the negotiated locale. **Never replace `code` with `message`**; consumers should still branch on `code`.

Example HTTP mapper:

~~~ts
// src/adapters/http/register-error-mapper.ts
import type { RegisterFailure } from
  "../../core/application/register-enrollment";

export type PublicFailure = Readonly<{
  status: number;
  code:
    | "COURSE_NOT_FOUND"
    | "ENROLLMENT_CLOSED"
    | "ALREADY_ENROLLED";
}>;

export function toPublicFailure(
  failure: RegisterFailure,
): PublicFailure {
  switch (failure.kind) {
    case "course_not_found":
      return { status: 404, code: "COURSE_NOT_FOUND" };
    case "enrollment_closed":
      return { status: 409, code: "ENROLLMENT_CLOSED" };
    case "already_enrolled":
      return { status: 409, code: "ALREADY_ENROLLED" };
    default: {
      const exhaustive: never = failure;
      return exhaustive;
    }
  }
}
~~~

The controller invokes the use case and maps failures to statuses/codes. It does not convert failures into translated prose or parse `Error.message`.

### 6.1. Error Responses Are Not a Place for Debug Details

A public response should be restricted to:

- HTTP status and a stable error code.
- Allowlisted field issues for validation errors.
- Request/correlation ID for the user to share with support.
- A safe message if the API is required to return localized messages.

Never return `error.message`, `error.stack`, SQL, table names, internal hostnames, file paths, credentials, request headers, or raw payloads. Likewise, never pass an exception object straight into a JSON serializer.

## 7. Unexpected Exceptions Are Handled Centrally

Expected failures are already returned by the use case as results. Unexpected exceptions reach a **centralized error handler** in the inbound adapter. The handler is responsible for logging and producing a generic response:

~~~ts
// src/adapters/http/error-handler.ts
export interface StructuredLogger {
  error(
    fields: Readonly<Record<string, unknown>>,
    message: string,
  ): void;
}

export type ErrorContext = Readonly<{
  requestId: string;
  routeTemplate: string;
}>;

export type SafeErrorResponse = Readonly<{
  status: 500;
  body: {
    error: {
      code: "UNEXPECTED_ERROR";
      requestId: string;
    };
  };
}>;

export function handleUnexpectedError(
  error: unknown,
  context: ErrorContext,
  logger: StructuredLogger,
): SafeErrorResponse {
  const normalized = error instanceof Error
    ? error
    : new Error("A non-Error value was thrown");

  logger.error(
    {
      err: normalized,
      requestId: context.requestId,
      routeTemplate: context.routeTemplate,
    },
    "Unhandled request failure",
  );

  return {
    status: 500,
    body: {
      error: {
        code: "UNEXPECTED_ERROR",
        requestId: context.requestId,
      },
    },
  };
}
~~~

This example returns a generic response while the log keeps the exception object for the logging system to capture the stack. In production, the logger needs an appropriate serializer/redaction configuration; exception messages and stacks can occasionally contain queries, tokens, or provider payloads. Do not log full request bodies or headers by default.

The example handler above returns 500 for unclassified exceptions. If an inbound boundary recognizes a transient dependency error via a safe contract, it can map it to 503; avoid inspecting `error.message` strings to guess error types or importing driver-specific exception classes into the core.

### 7.1. Do Not Catch Exceptions Too Early

There is no need to wrap every line of a use case in `try/catch` just to log and `throw error` again. Doing so duplicates logs and mixes responsibilities. Catch exceptions only where you can:

- Translate a known technical failure into an appropriate result or contract.
- Perform necessary cleanup or compensation.
- Add valuable context without leaking sensitive data.
- Change recovery or retry behavior under an explicit policy.

If there is no specific handling action, let the exception propagate to the centralized handler. In Express 5, errors from async handlers are forwarded to error middleware by the framework; in Express 4, explicit wrappers or promise-rejection forwarding are required. Other frameworks provide equivalent pipelines.

## 8. Structured Logging, Correlation IDs, and Redaction

A useful log needs to show **what happened, in which request, and at which boundary**, without flooding logs with user data.

Example structured log:

~~~json
{
  "level": "error",
  "event": "request.unhandled_failure",
  "requestId": "req_01J...",
  "routeTemplate": "POST /api/courses/:courseId/enrollments",
  "errorName": "DatabaseUnavailableError",
  "dependency": "enrollment-store",
  "traceId": "trace_...",
  "message": "Enrollment persistence failed"
}
~~~

This example omits stack details; real logs can store stacks in an access-controlled logging system. `requestId` should be generated at the edge or server if not already present. If accepting an ID from clients, validate its format and length, and never use arbitrary values as metric labels with unbounded cardinality.

### 8.1. Data That Should Not Be Logged by Default

- `Authorization` headers, cookies, session IDs, access/refresh tokens, API keys.
- Passwords, OTPs, payment details, and secrets.
- Full request/response bodies containing personal data or learner content.
- Identifying data unnecessary for diagnostics.
- Raw SQL with sensitive bind values or raw provider responses.

Prefer logging route templates instead of full URLs if URLs may carry tokens or sensitive parameters; use permitted internal IDs or pseudonymous identifiers when correlation is needed. Configure redaction in both the logger and gateway, yet **never treat redaction as an excuse to log everything**.

### 8.2. Logs, Metrics, and Traces Answer Different Questions

| Tool | Primary Question | Example |
| --- | --- | --- |
| **Log** | What happened in a specific request? | Exception, `requestId`, dependency |
| **Metric** | How frequently is the issue occurring? | 5xx count, latency, timeout rate |
| **Trace** | How do timings and relationships flow across services? | HTTP → use case → database |

Do not put unique request IDs into metric labels because that creates excessive time series. Use bounded labels such as route template, status class, dependency, and environment.

## 9. UI Handles Errors by Code, Not by Exception Text

Clients should maintain a list of known error codes plus a fallback for new or unsupported codes:

Illustrative file `src/ui/error-message.ts`:

~~~ts
// Example in the web/mobile presentation layer.
type UiErrorCode =
  | "COURSE_NOT_FOUND"
  | "ENROLLMENT_CLOSED"
  | "ALREADY_ENROLLED"
  | "UNEXPECTED_ERROR";

const uiMessages = {
  vi: {
    COURSE_NOT_FOUND: "Không tìm thấy khóa học.",
    ENROLLMENT_CLOSED: "Khóa học hiện không nhận đăng ký.",
    ALREADY_ENROLLED: "Bạn đã đăng ký khóa học này.",
    UNEXPECTED_ERROR: "Đã có lỗi xảy ra. Vui lòng thử lại sau.",
  },
  en: {
    COURSE_NOT_FOUND: "The course could not be found.",
    ENROLLMENT_CLOSED: "Enrollment for this course is closed.",
    ALREADY_ENROLLED: "You are already enrolled in this course.",
    UNEXPECTED_ERROR: "Something went wrong. Please try again later.",
  },
} satisfies Record<"vi" | "en", Record<UiErrorCode, string>>;

export function messageForApiError(
  code: string,
  locale: "vi" | "en",
): string {
  if (Object.prototype.hasOwnProperty.call(uiMessages[locale], code)) {
    return uiMessages[locale][code as UiErrorCode];
  }
  return uiMessages[locale].UNEXPECTED_ERROR;
}
~~~

In a real application, `code` coming over the network must be parsed from `unknown`, not cast blindly. If the API returns a new code an older client does not recognize, the UI still shows the fallback instead of rendering blank or crashing.

A React component can render:

~~~tsx
function EnrollmentError({
  code,
  locale,
}: {
  code: string;
  locale: "vi" | "en";
}) {
  return (
    <div role="alert">
      <p>{messageForApiError(code, locale)}</p>
      {code === "UNEXPECTED_ERROR" && (
        <p>Please provide the request ID to support.</p>
      )}
    </div>
  );
}
~~~

Never render stack traces or server `error.message` values. If the UI needs to suggest a next action (sign in again, pick another course, retry), decide based on typed codes/metadata rather than matching translated text.

## 10. Testing: Keep Codes Stable and Prevent Debug Leaks

### 10.1. Unit Testing Use Cases Independently of Locale

~~~ts
import { describe, expect, it } from "vitest";
import { RegisterEnrollment } from
  "../src/core/application/register-enrollment";

describe("RegisterEnrollment", () => {
  it("returns typed failure when course is closed", async () => {
    const useCase = new RegisterEnrollment(
      {
        async findById() {
          return { id: "CLEAN-101", status: "closed" as const };
        },
      },
      {
        async create() {
          return {
            kind: "created" as const,
            enrollmentId: "enr-1",
          };
        },
      },
    );

    await expect(useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    })).resolves.toEqual({
      ok: false,
      failure: { kind: "enrollment_closed" },
    });
  });
});
~~~

The test verifies only the application decision; there is no need to initialize a translation catalog or HTTP framework.

### 10.2. Testing Mapping and Localization

~~~ts
import { describe, expect, it } from "vitest";
import { errorMessage } from "../src/presentation/messages";
import { messageForApiError } from "../src/ui/error-message";
import { toPublicFailure } from
  "../src/adapters/http/register-error-mapper";

describe("error presentation", () => {
  it("keeps HTTP mapping stable for enrollment_closed", () => {
    expect(toPublicFailure({ kind: "enrollment_closed" })).toEqual({
      status: 409,
      code: "ENROLLMENT_CLOSED",
    });
  });

  it("translates the same code by locale", () => {
    expect(errorMessage("ENROLLMENT_CLOSED", "vi"))
      .toBe("Khóa học hiện không nhận đăng ký.");
    expect(errorMessage("ENROLLMENT_CLOSED", "en"))
      .toBe("Enrollment for this course is closed.");
  });

  it("uses generic message when client encounters unknown code", () => {
    expect(messageForApiError("NEW_SERVER_ERROR", "vi"))
      .toBe("Đã có lỗi xảy ra. Vui lòng thử lại sau.");
  });
});
~~~

If the translation catalog is managed by an i18n library, equivalent tests can check keys and fallback locales instead of importing a plain object directly.

### 10.3. Testing That Unexpected Exceptions Do Not Leak Stacks in Responses

~~~ts
import { describe, expect, it, vi } from "vitest";
import { handleUnexpectedError } from
  "../src/adapters/http/error-handler";

describe("handleUnexpectedError", () => {
  it("logs internal error but returns safe response", () => {
    const logger = { error: vi.fn() };
    const internalError = new Error("SQL password=secret-value");

    const response = handleUnexpectedError(
      internalError,
      {
        requestId: "req-123",
        routeTemplate: "POST /api/courses/:courseId/enrollments",
      },
      logger,
    );

    expect(response).toEqual({
      status: 500,
      body: {
        error: {
          code: "UNEXPECTED_ERROR",
          requestId: "req-123",
        },
      },
    });

    const serializedResponse = JSON.stringify(response);
    expect(serializedResponse).not.toContain("SQL password");
    expect(serializedResponse).not.toContain("secret-value");
    expect(serializedResponse).not.toContain("stack");
    expect(logger.error).toHaveBeenCalledTimes(1);
  });
});
~~~

This test proves the response contains no exception details. It does not prove the logger redacts every secret; test the logger's serializer/redaction configuration separately with sample data, and verify access controls and retention on the logging system.

### 10.4. Integration Testing Across the HTTP Boundary

Testing the real endpoint should verify:

- Business failures return the expected status and public error code.
- `Accept-Language`/locale or UI locale yields the expected message if the server handles translation.
- Repository exceptions return 500/503 per policy, include a request ID, and contain no stack trace.
- Logs include correlation ID and exception class, without authorization headers or sensitive bodies.
- Clients encountering unknown new codes still show a fallback.

Do not test only the mapper function. Middleware, async error forwarding, response serializers, and logging plugins can alter runtime behavior.

## 11. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using prose `Error.message` as an error code | Rewording or translating breaks clients | Use typed failures / public codes |
| Core contains Vietnamese/English sentences | Domain depends on presentation and locale | Translate in UI/presentation |
| Using exceptions for every business outcome | Hard-to-read control flow, noisy logs | Use result unions for expected failures |
| Catching every exception and returning "not found" | Masks database/network errors as wrong outcomes | Classify and convert only with evidence |
| Returning stack traces to clients | Leaks internal structure and sensitive data | Generic response + request ID |
| Logging full requests | May store tokens, PII, and private content | Structured logging, allowlists, and redaction |
| Translating errors in repositories | Persistence adapter knows UI language | Return typed technical/application outcomes |
| UI matching messages to pick actions | Translation changes break logic | Rely on stable error codes |
| Logging the same exception at every layer | Duplicate records, harder investigation | Log at a boundary with sufficient context |
| Testing only messages in one language | Leaves codes/statuses and fallbacks unprotected | Test codes, mappings, locales, and unknown codes |

## 12. Error-Design Workflow for a Use Case

1. **List expected outcomes:** which business conditions can occur normally?
2. **Define typed results/failures:** use union types or result objects, never messages for logic.
3. **Reserve exceptions for the unexpected:** infrastructure failures, programming defects, and uncontinuable states.
4. **Map at the inbound adapter:** application failure → HTTP status/public code; exception → centralized handler.
5. **Choose where localization lives:** UI client or presentation adapter, with locale allowlist and fallback.
6. **Define safe responses:** code, filtered field issues, request ID, and message if needed.
7. **Write structured logs:** exception, route template, request/trace ID, dependency; redact sensitive data.
8. **Test the boundaries:** use cases, mappers, translations, unexpected handler, and HTTP integration.

### Review Checklist

- Does the core return error semantics instead of prose messages?
- Are expected business failures unnecessarily using exceptions?
- Are database/network failures disguised as business errors?
- Are error codes stable and documented for consumers?
- Does the UI translate according to supported locales with a fallback for new codes?
- Do responses strip stacks, SQL, paths, hostnames, and secrets?
- Do logs include useful request/correlation IDs and route templates?
- Does the logger apply redaction and enforce access/retention limits?
- Are tokens, passwords, payment data, and raw bodies kept out of logs?
- Are expected failures, localization, unexpected exceptions, and non-leaking responses all tested?

## 13. Applied Exercises

**Scenario A — Course is closed:** The use case returns `enrollment_closed`. Design the HTTP status code, Vietnamese/English messages, and UI behavior without putting translation strings in the core.

**Scenario B — Database timeout:** The repository throws a connection failure. Why not return `course_not_found`? What information should be logged and what should the public response contain?

**Scenario C — Client sees a new error code:** An older mobile app does not yet know `ENROLLMENT_REQUIRES_APPROVAL`. Design a fallback so the UI does not crash and still preserves the request ID.

**Scenario D — Secret appears in an exception message:** An SDK embeds a token inside an error. How can you reduce the risk of the secret entering logs and ensure it never appears in responses?

**Hints:** (A) stable failure code, 409, and translation catalog; (B) preserve infrastructure failure, controlled logging, and generic 500/503 response; (C) unknown code → generic message, never infer from message text; (D) configure redaction/serializers, filter context, and never serialize raw exceptions into responses.

## 14. Conclusion

**User messages, error codes, and debug details serve three different purposes.** Domain/use cases should describe business outcomes using stable data types; UI/presentation adapters translate those codes into locale-appropriate sentences; centralized error handlers record unexpected exceptions with correlation IDs and return safe responses.

Maintaining this boundary allows changing copy, adding languages, or swapping frameworks without touching business policies. At the same time, clients get a stable error contract to handle, and engineering teams get useful logs for investigation without exposing internal details to users.
