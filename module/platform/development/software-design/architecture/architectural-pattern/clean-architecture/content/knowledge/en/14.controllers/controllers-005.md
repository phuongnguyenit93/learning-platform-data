# Translating Application Results and Errors into Status Codes or Protocol Responses

A use case in Clean Architecture should return **business-meaningful results** such as “enrollment request accepted,” “class is full,” or “unable to verify whether the request was recorded.” Meanwhile, an HTTP application must return a **status code, headers, and a response body**; a gRPC application returns a status and message; a GraphQL resolver returns `data` or `errors`. Bridging these two worlds is the **responsibility of the Controller/Input Adapter and response converter (Presenter or Response Mapper)**, not the responsibility of entities or databases.

For example, the `RequestEnrollment` use case returns `{ kind: "OFFERING_FULL" }`. The HTTP adapter can translate that into `409 Conflict` along with error code `OFFERING_FULL` for the client to handle. If application returns `{ kind: "CREATED", enrollmentId, status: "PENDING" }`, the HTTP adapter can return `201 Created`. Yet `PENDING` still means **awaiting confirmation**—it must never be displayed as “officially admitted into the class” merely because HTTP returned 201.

This lesson belongs to the **Controllers** chapter of the Clean Architecture module. The goal is to design a **clear, consistent, and testable** mapping from application results/errors to protocol responses while upholding the **Dependency Rule**: entities, use cases, and input/output boundaries remain independent of HTTP, ORMs, frameworks, and external services. Learners will build lean controllers, pure presenters, error mapping tables, handling for timeout/commit-unknown scenarios, and boundary test suites.

## 1. Why Should Use Cases Not Return HTTP Status Codes Directly?

Consider application code like this:

```typescript
// Design approach incompatible with protocol independence
async function requestEnrollment(): Promise<{ statusCode: number }> {
  // ...
  return { statusCode: 409 };
}
```

This snippet brings **HTTP 409** terminology into the application policy layer. When the use case is invoked from a CLI or message consumer, `409` is no longer the natural language of that caller. Furthermore, it fails to state **whether the conflict occurred because the class is full, closed, already enrolled, or an idempotency key was misused**.

A design that is easier to change:

```typescript
type EnrollmentResult =
  | { kind: "CREATED"; enrollmentId: string }
  | { kind: "ALREADY_ENROLLED"; enrollmentId: string }
  | { kind: "OFFERING_FULL" }
  | { kind: "OFFERING_CLOSED" };
```

The use case cares only about **what happened in business terms**. The HTTP presenter chooses 201, 200, or 409, while a CLI presenter can print a message and return an exit code matching command-line conventions.

### Assigning Roles Properly Across a Request Flow

```mermaid
flowchart LR
    Client["HTTP client"] --> Http["HTTP framework/router"]
    Http --> Controller["Controller / Input Adapter"]
    Controller --> Input["RequestEnrollment input port"]
    Input --> UseCase["RequestEnrollment use case"]
    UseCase --> Domain["Enrollment / Domain Policy"]
    UseCase --> Output["EnrollmentWritePort"]
    SQL["SQL adapter"] --> Output
    SQL --> Storage["Database"]
    UseCase --> Result["ApplicationResult"]
    Result --> Presenter["HTTP Presenter"]
    Presenter --> Http
    Root["Composition root"] --> Controller
    Root --> UseCase
    Root --> SQL
    Root --> Presenter
```

The diagram above combines **data/call flow** to explain responsibilities; do not interpret every arrow as an import direction.

**Source code dependency directions to keep in mind:**

- `domain` does not import HTTP, databases, presenters, or output adapters.
- `application` defines input/output contracts and depends only on domain and inner interfaces.
- `controller` and `presenter` on the outside import **application contracts**.
- `SQL adapter` on the outside implements the output port; application does not import the SQL adapter.
- **Composition root** is allowed to reference both inner and outer layers to configure and wire implementations.

At runtime, the use case may call the SQL adapter through the output port; that **does not** mean the use case has a source code dependency on the SQL adapter.

### Must Controller and Presenter Be Separate Classes?

No. For small APIs, the controller can call a **pure presenter function** right after the use case. For complex interfaces or multiple channels, a dedicated presenter class makes testing and changing response formats easier. What must be protected is the **responsibility boundary**, not class count.

## 2. First Distinguish Categories of Results and Errors

If application has only `success` and `error` branches, adapters easily misassign semantics. A helpful classification:

| Category | Application Example | Meaning | Response Responsibility |
| --- | --- | --- | --- |
| **Goal completed successfully** | `CREATED` | A new request was recorded per contract | Return success, describing actual state |
| **Goal already achieved previously** | `ALREADY_ENROLLED` | Learner already has an active enrollment | Return existing ID or conflict per contract |
| **Expected business rejection** | `OFFERING_FULL`, `OFFERING_CLOSED` | System deliberately decided to reject | Appropriate 4xx status and stable business code |
| **Unauthorized** | `ACCESS_DENIED` | Caller is authenticated but not permitted | 403 or existence-concealing policy with 404 |
| **Protocol-invalid input** | Missing header, malformed JSON | Could not build a valid command | Controller/input middleware returns 400 |
| **Dependency failure** | `SERVICE_UNAVAILABLE` | Could not complete request per port guarantee | Usually 503; never disguise as a business error |
| **Unknown commit outcome** | `OUTCOME_UNKNOWN` | Write may have succeeded or may not have | Response clearly states unverified outcome; supports safe reconciliation/retry |
| **Unexpected exception** | Bug, unhandled corrupt data | Not a normal business branch | Error boundary logs safely; generic 500 response |

**Business rejection** differs from **infrastructure failure**. “The class is full” is a deterministic decision; “connection dropped after sending COMMIT” has not proven the operation failed. Never catch every exception and return `OFFERING_FULL`, `400`, or `500` as if no state change could have occurred.

### Are Errors Returned as Values or Exceptions?

Two common strategies exist:

1. **Discriminated result/union:** expected conditions (full class, ineligible, idempotency conflict) are named variants. Easy to exhaustively check every branch in the presenter.
2. **Explicitly typed exceptions:** some systems throw application exceptions with stable codes for expected errors and handle them at an error boundary. These must be kept distinct from arbitrary driver exceptions.

The examples below prefer **discriminated unions** for expected results and reserve unexpected exceptions for the general error boundary. What matters is keeping the contract consistent; never mix both styles so that the same error sometimes returns a result and sometimes throws `SQLException` to the controller.

## 3. HTTP Mapping Table: From Business Meaning to Status Codes

HTTP status codes have standard semantics, yet **there is no single mapping valid for every domain**. Final decisions must rest on the API's **goal, resource, method, and postconditions**.

| HTTP Status | When Appropriate | What Not to Misinterpret It As |
| --- | --- | --- |
| **200 OK** | Returning read results, successful update with body, or existing resource treated as fulfilled | Returning 200 from every use case call for simplicity |
| **201 Created** | Resource created per contract, often with ID and `Location` if a URI exists | “Just enqueued a message to create later” |
| **202 Accepted** | Accepted for processing, final outcome pending; requires tracking mechanism | Proof that work has definitely finished |
| **204 No Content** | Succeeded with **no response body**, such as some deletes/updates | Sending a JSON body alongside 204 |
| **400 Bad Request** | Invalid syntax/request shape, missing required header, or invalid input format | Class full or partner temporarily down |
| **401 Unauthorized** | Unauthenticated or invalid credentials; usually includes auth scheme challenge | Authenticated user lacking permission (that is usually 403) |
| **403 Forbidden** | Request understood, action disallowed | Every non-existent resource |
| **404 Not Found** | Resource not found; can also conceal existence per security policy | Action rejected due to capacity while the offering still exists |
| **409 Conflict** | Current state conflicts with request: closed, full, key misused | JSON syntax error |
| **412 Precondition Failed** | HTTP precondition such as `If-Match` failed | Every business conflict unrelated to conditional requests |
| **422 Unprocessable Content** | Structurally valid content that cannot be processed under defined semantic conditions | Authentication error or network failure |
| **429 Too Many Requests** | System enforces rate limit/quota on request frequency | Class out of seats per business quota |
| **500 Internal Server Error** | Server failure lacking a modeled outcome; safe fallback response | Guaranteed proof that the transaction rolled back |
| **503 Service Unavailable** | Service temporarily unable to handle request, or unable to confirm contract outcome | Deterministic business outcome like “full” |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely upstream response | Proof that upstream caused no side effects |

### 3.1. 201, 202, and Domain Status Are Three Different Concepts

- `201` means the resource under the HTTP contract **has been created**, not necessarily that the learner **is confirmed in the class**.
- `202` means the request **has been accepted for processing**, and the final outcome is unfinished; if you do not even know whether the command was accepted, do not call it `202`.
- `PENDING`, `CONFIRMED`, and `CANCELLED` are **domain states**, never to be inferred directly from HTTP status codes.

An API creating an `Enrollment` in `PENDING` can return `201` with `status: "PENDING"`. If the system only pushed a command onto a queue, `202` with a tracking URI may be more accurate. The two choices **change application postconditions**, not merely presenter convenience.

### 3.2. 400, 409, and 422

Examples:

- Missing or malformed `offeringId` → 400 because a valid command cannot be built under the transport contract.
- Valid `offeringId` but the offering is currently closed → 409 because resource state disallows the action.
- Learner lacks a policy prerequisite (e.g., hasn't completed an introductory course) → 422 may be chosen if the contract defines **meaningful request content that cannot yet be processed**. 403 or 409 may fit better in other contexts.

HTTP status codes **cannot replace domain error codes**: multiple errors map to 409, yet clients need to distinguish `OFFERING_CLOSED` from `OFFERING_FULL`.

### 3.3. 401, 403, and 404 in Security

When valid credentials are missing, the HTTP adapter normally returns **401**, accompanied by `WWW-Authenticate` when appropriate for the auth scheme (e.g., Bearer). When authenticated but lacking permission, **403** is usually more accurate.

For private resources, an API may deliberately return **404** instead of 403 to avoid confirming resource existence. Concealment policies must be consistent, tested, and avoid leaking information through differing bodies, latencies, or error codes. Controllers must never take an arbitrary `learnerId` from a JSON body and treat it as a trusted identity.

## 4. Do Not Use Protocol Information to Decide Policies

A controller may:

- Parse route, headers, query, and body;
- Verify the authentication middleware output and obtain the principal;
- Validate request size, format, and required fields;
- Construct a command matching the **input port**;
- Call the use case and pass the application result to a presenter;
- Attach correlation IDs and report infrastructure errors through a shared mechanism.

A controller **should not**:

- Query the database itself to check whether an offering has seats left;
- Mutate `Enrollment.status` itself or invoke a payment SDK directly;
- Emit an “enrollment confirmed” domain event just because it returned HTTP 201;
- Change domain result `PENDING` into `CONFIRMED` to make the UI look nicer;
- Import a concrete SQL adapter instead of an application port;
- Return raw ORM exceptions, stack traces, connection strings, or access tokens.

### Three-Layer Verification Table

| Check | Example | Appropriate Layer |
| --- | --- | --- |
| **Transport/shape validation** | Missing `Idempotency-Key` header, route ID exceeds max length, invalid JSON syntax | Controller / middleware |
| **Application validation and authorization** | Is the actor allowed to submit on behalf of another learner? How is the key scoped? | Input boundary/use case and appropriate security policy |
| **Domain invariant** | Offering is open, capacity not exceeded, no duplicate active enrollment | Domain entity/policy and atomic write boundary |

Basic checks can be repeated at the boundary in case the use case is invoked from another channel, but **never copy-paste business rules into the controller**.

## 5. Build the Application Result Contract Before Writing the Presenter

Running example for this lesson: **a learner requests enrollment in a course offering**. Design assumptions:

- Only authenticated users may submit an enrollment request for themselves.
- The offering must exist and be accepting applications; capacity is protected under concurrent requests.
- Each learner may hold at most one active enrollment per offering.
- Success creates a new `Enrollment` in `PENDING`, **not yet officially confirmed**.
- `requestId` is used for idempotency. Re-invoking with **the same key and same input** must replay the original decision; reusing the key with different input must be rejected.
- If upstream loses connection after sending the write request, it may be **unknown whether commit succeeded**. Application must preserve that uncertain state.

These are illustrative assumptions; tuition rules, waitlists, cancellations, and seat hold expirations must be confirmed separately in a real product.

```typescript
// application/enrollments/RequestEnrollmentContract.ts
export type RequestEnrollmentInput = Readonly<{
  offeringId: string;
  learnerId: string;
  requestId: string;
}>;

export type RequestEnrollmentResult =
  | { kind: "CREATED"; enrollmentId: string; status: "PENDING" }
  | {
      kind: "ALREADY_ENROLLED";
      enrollmentId: string;
      status: "PENDING" | "CONFIRMED";
    }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "OFFERING_CLOSED" }
  | { kind: "OFFERING_FULL" }
  | { kind: "LEARNER_NOT_ELIGIBLE" }
  | { kind: "ACCESS_DENIED" }
  | { kind: "IDEMPOTENCY_CONFLICT" }
  | { kind: "SERVICE_UNAVAILABLE" }
  | { kind: "OUTCOME_UNKNOWN"; requestId: string };

export interface RequestEnrollmentInputPort {
  execute(input: RequestEnrollmentInput): Promise<RequestEnrollmentResult>;
}
```

This contract **contains no HTTP status codes**, `Express.Request`, `HttpServletResponse`, SQLSTATE, or ORM entities. Application can receive `CREATED` when the transaction committed per the output port contract, `ALREADY_ENROLLED` when the learner already holds an active enrollment, or `OUTCOME_UNKNOWN` when the write outcome is indeterminate.

**Replay note:** if a command with the same `requestId` previously created an enrollment and is invoked again, the output port may return **the exact `CREATED` outcome with the same ID** per replay contract. `ALREADY_ENROLLED` is for a **different request** that discovers an existing enrollment. This is an explicit semantic choice in this example to keep HTTP responses stable.

## 6. Designing the HTTP Response Model and Structured Error Payloads

An API can use custom JSON or **Problem Details** per RFC 9457 (media type `application/problem+json`). Response payloads must provide clients with a **stable error code**, error meaning, and reconciliation info without leaking infrastructure.

Problem Details example:

```json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "code": "OFFERING_FULL",
  "detail": "The course offering is full.",
  "correlationId": "TRACE-123"
}
```

In this example, `code` and `correlationId` are **application extension fields**; with `type: "about:blank"`, `title` should match the standard meaning of the HTTP status. You can replace `about:blank` with a URI describing the problem type managed by the API once stable documentation exists.

### Error Body Design Principles

1. **Include a stable client code:** `OFFERING_FULL`, `IDEMPOTENCY_CONFLICT`, `OUTCOME_UNKNOWN`.
2. **Keep `detail` safe:** descriptive enough for users without exposing SQL statements, stack traces, secrets, internal hosts, or other users' personal data.
3. **Include a correlation ID:** for operators to correlate logs, without allowing clients to spam unbounded log values via unchecked headers.
4. **Make unknown outcomes explicit:** a timeout during COMMIT does not guarantee the write failed.
5. **Keep framework codes out of domain contracts:** the use case returns a business-meaningful `kind`, while the presenter chooses status/body/headers.
6. **Itemize per-field errors when needed:** `invalidParams` can be added per API contract while filtering out sensitive data.
7. **Maintain versioning/compatibility:** frontends should never have to parse localized prose in `detail` to branch logic.

There is no need to return stack traces or driver exception messages in HTTP bodies for debugging; those belong in **access-controlled internal observability**.

## 7. Writing a Pure Presenter Mapping Every Application Result to HTTP

Code blocks from here on represent **separate files**. They illustrate mapping; do not create extra files outside this Markdown lesson. TypeScript is used without Express/NestJS coupling so frameworks remain swappable.

### 7.1. Unified Response Type and Helpers

```typescript
// adapters/http/HttpResponse.ts
export type HttpResponse = Readonly<{
  status: number;
  headers: Readonly<Record<string, string>>;
  body?: unknown;
}>;

export type ProblemStatus =
  | 400 | 401 | 403 | 404 | 409 | 412
  | 422 | 429 | 500 | 503 | 504;

const titles: Record<ProblemStatus, string> = {
  400: "Bad Request",
  401: "Unauthorized",
  403: "Forbidden",
  404: "Not Found",
  409: "Conflict",
  412: "Precondition Failed",
  422: "Unprocessable Content",
  429: "Too Many Requests",
  500: "Internal Server Error",
  503: "Service Unavailable",
  504: "Gateway Timeout"
};

export function jsonResponse(
  status: number,
  body: unknown,
  extraHeaders: Record<string, string> = {}
): HttpResponse {
  return {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      ...extraHeaders
    },
    body
  };
}

export function problemResponse(
  status: ProblemStatus,
  code: string,
  detail: string,
  correlationId: string,
  extensions: Record<string, string> = {},
  extraHeaders: Record<string, string> = {}
): HttpResponse {
  return {
    status,
    headers: {
      "content-type": "application/problem+json",
      "cache-control": "no-store",
      ...extraHeaders
    },
    body: {
      type: "about:blank",
      title: titles[status],
      status,
      code,
      detail,
      correlationId,
      ...extensions
    }
  };
}
```

`HttpResponse` is a model **owned by the HTTP adapter**, not the domain. `cache-control: no-store` is a safe illustrative choice for responses that may include personal enrollment status; public read endpoints may use different caching policies. The `content-type` header applies only when a body is present; `204` specifically must return a response with no body.

### 7.2. Presenter Maps Results via an Exhaustive `switch`

```typescript
// adapters/http/EnrollmentHttpPresenter.ts
import type { RequestEnrollmentResult }
  from "../../application/enrollments/RequestEnrollmentContract";
import {
  type HttpResponse,
  jsonResponse,
  problemResponse
} from "./HttpResponse";

function assertNever(value: never): never {
  throw new Error("UNHANDLED_APPLICATION_RESULT");
}

export class EnrollmentHttpPresenter {
  present(
    result: RequestEnrollmentResult,
    correlationId: string
  ): HttpResponse {
    switch (result.kind) {
      case "CREATED":
        return jsonResponse(
          201,
          {
            data: {
              enrollmentId: result.enrollmentId,
              status: result.status
            }
          },
          {
            location:
              "/enrollments/" + encodeURIComponent(result.enrollmentId)
          }
        );

      case "ALREADY_ENROLLED":
        return jsonResponse(200, {
          data: {
            enrollmentId: result.enrollmentId,
            status: result.status,
            alreadyEnrolled: true
          }
        });

      case "OFFERING_NOT_FOUND":
        return problemResponse(
          404, "OFFERING_NOT_FOUND",
          "Course offering not found.", correlationId
        );

      case "OFFERING_CLOSED":
        return problemResponse(
          409, "OFFERING_CLOSED",
          "The course offering is not accepting new enrollments.", correlationId
        );

      case "OFFERING_FULL":
        return problemResponse(
          409, "OFFERING_FULL",
          "The course offering is full.", correlationId
        );

      case "LEARNER_NOT_ELIGIBLE":
        return problemResponse(
          422, "LEARNER_NOT_ELIGIBLE",
          "Learner does not meet eligibility requirements.", correlationId
        );

      case "ACCESS_DENIED":
        return problemResponse(
          403, "ACCESS_DENIED",
          "You do not have permission to perform this action.", correlationId
        );

      case "IDEMPOTENCY_CONFLICT":
        return problemResponse(
          409, "IDEMPOTENCY_CONFLICT",
          "Request key was already used with different content.",
          correlationId
        );

      case "SERVICE_UNAVAILABLE":
        return problemResponse(
          503, "SERVICE_UNAVAILABLE",
          "Service cannot process the request right now.",
          correlationId
        );

      case "OUTCOME_UNKNOWN":
        return problemResponse(
          503, "OUTCOME_UNKNOWN",
          "Outcome could not be verified. Look up status or retry with the same request key.",
          correlationId,
          { requestId: result.requestId }
        );

      default:
        return assertNever(result);
    }
  }
}
```

**Why is `assertNever` needed?** When the `RequestEnrollmentResult` union gains a new variant, TypeScript flags the missing branch at `assertNever(result)`. This ensures changes to the application contract **force a review of the presenter**. At runtime, an invalid payload must still be handled by a general error boundary; compile-time exhaustiveness does not replace runtime validation when data crosses from the network or untyped JavaScript.

**`Location` is valid only when the resource URI is actually supported** by the API. If no route exists to retrieve an enrollment, do not fabricate a fake `Location`. Paths shown here are illustrative placeholders.

### 7.3. Separating “HTTP Status Code” from “Application Error Code”

For `OFFERING_FULL` and `OFFERING_CLOSED`, the presenter returns `409` for both. Yet the body preserves two distinct business codes. A frontend can handle them like this:

```typescript
type ErrorEnvelope = {
  status: number;
  code: string;
  detail: string;
  correlationId: string;
};

function recoveryAction(error: ErrorEnvelope): string {
  switch (error.code) {
    case "OFFERING_FULL":
      return "Suggest another course offering or waitlist.";
    case "OFFERING_CLOSED":
      return "Inform the user that registration has closed.";
    case "IDEMPOTENCY_CONFLICT":
      return "Check the request key; do not resend a different payload with the same key.";
    case "OUTCOME_UNKNOWN":
      return "Check enrollment status before creating a new request.";
    default:
      return "Display a generic message with the correlation ID.";
  }
}
```

Never write frontend logic like “if status is 409 then it must be full.” **HTTP status represents the error category**, whereas `code` distinguishes specific business outcomes.

## 8. Controller: Authenticate at the Boundary, Build Command, Then Use Presenter

Illustrative minimal request model owned by the HTTP adapter, importing no specific framework:

```typescript
// adapters/http/EnrollmentHttpRequest.ts
export type EnrollmentHttpRequest = Readonly<{
  params: {
    offeringId?: string;
  };
  // HTTP framework adapter has normalized header names to lowercase.
  headers: {
    "idempotency-key"?: string;
  };
  // Principal provided by trusted authentication middleware.
  principal: { learnerId: string } | null;
  // Correlation ID created/normalized by trusted middleware.
  correlationId: string;
}>;
```

### 8.1. Controller Never Accepts Client-Asserted `learnerId`

```typescript
// adapters/http/RequestEnrollmentController.ts
import type {
  RequestEnrollmentInputPort
} from "../../application/enrollments/RequestEnrollmentContract";
import {
  type HttpResponse,
  problemResponse
} from "./HttpResponse";
import type { EnrollmentHttpRequest }
  from "./EnrollmentHttpRequest";
import { EnrollmentHttpPresenter }
  from "./EnrollmentHttpPresenter";

export interface UnexpectedErrorLogger {
  unexpected(
    error: unknown,
    context: { correlationId: string }
  ): void;
}

const OFFERING_ID = /^[A-Za-z0-9_-]{1,64}$/;
const REQUEST_KEY = /^[A-Za-z0-9_-]{8,128}$/;

export class RequestEnrollmentController {
  constructor(
    private readonly useCase: RequestEnrollmentInputPort,
    private readonly presenter: EnrollmentHttpPresenter,
    private readonly logger: UnexpectedErrorLogger
  ) {}

  async handle(
    request: EnrollmentHttpRequest
  ): Promise<HttpResponse> {
    const correlationId = request.correlationId;

    if (!request.principal) {
      return problemResponse(
        401, "UNAUTHENTICATED",
        "Sign in is required to enroll in a course.", correlationId,
        {}, { "www-authenticate": "Bearer" }
      );
    }

    const offeringId = request.params.offeringId?.trim() ?? "";
    const requestId =
      request.headers["idempotency-key"]?.trim() ?? "";

    if (!OFFERING_ID.test(offeringId)) {
      return problemResponse(
        400, "INVALID_OFFERING_ID",
        "Course offering ID format is invalid.", correlationId
      );
    }

    if (!REQUEST_KEY.test(requestId)) {
      return problemResponse(
        400, "INVALID_IDEMPOTENCY_KEY",
        "Missing or invalid request key format.", correlationId
      );
    }

    try {
      const result = await this.useCase.execute({
        offeringId,
        requestId,
        learnerId: request.principal.learnerId
      });
      return this.presenter.present(result, correlationId);
    } catch (error: unknown) {
      this.logger.unexpected(error, { correlationId });
      return problemResponse(
        500, "INTERNAL_ERROR",
        "Unable to complete request. Please quote the tracking ID when contacting support.",
        correlationId
      );
    }
  }
}
```

The controller handles only **protocol fields, authentication presence, and input structure**; the use case owns detailed authorization/policies and coordination of domain/output ports. If application also has other callers such as a CLI, the input contract must still enforce necessary invariants itself rather than blindly trusting HTTP.

The `OFFERING_ID` and `REQUEST_KEY` regexes are **example conventions**, not universal limits for every API. If using UUIDs, ULIDs, or idempotency keys with other characters, align with clients and documentation before enforcing them.

### 8.2. Why Not Map Every Exception to 400 or 409?

The `try/catch` above is merely a **generic safety net** for unexpected errors. Expected business branches already have explicit result variants; an exception of unknown origin must never be interpreted as “the class is full.” The logger records internal details per data-control policies; the HTTP body contains only `INTERNAL_ERROR` and the correlation ID.

**Important:** 500 does not prove the operation failed to commit. If an output port can lose the response after sending COMMIT, the implementation should classify it as `OUTCOME_UNKNOWN` whenever possible so the use case returns the right result. An unexpected exception still requires investigation/reconciliation by request ID—never let clients automatically generate a new request ID upon seeing 500.

### 8.3. Framework Converts Response Model into Real HTTP Response

Pseudo-code illustration:

```text
HTTP framework route:
  1. Run authentication middleware and assign correlationId.
  2. Read route params and normalized headers.
  3. Call RequestEnrollmentController.handle(incomingRequest).
  4. Set each response header from HttpResponse.
  5. Set status code.
  6. If body is absent: end response.
     If body is present: serialize according to specified content-type.
```

The framework adapter is where `res.status(...)`, `ResponseEntity`, or equivalent APIs live. Never pass raw `res`/`req` into the use case and never make entities import serializers.

## 9. HTTP Exchange Examples: Success, Conflict, and Unknown Error

### 9.1. Request Created Successfully: 201, Yet Status Remains `PENDING`

```http
POST /offerings/O-17/enrollments HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: REQ-2026-001

HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
Location: /enrollments/E-101
Cache-Control: no-store

{
  "data": {
    "enrollmentId": "E-101",
    "status": "PENDING"
  }
}
```

URIs and codes here are illustrative examples, not a live system. `201` confirms **an enrollment request was created**; `status: PENDING` reflects the actual business state. If the client resends the same idempotency key and payload, under the example contract the use case replays the same result/ID without creating `E-102`.

### 9.2. Course Offering Full: 409 and Specific Business Code

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "code": "OFFERING_FULL",
  "detail": "The course offering is full.",
  "correlationId": "TRACE-123"
}
```

If the offering **is closed**, the presenter can still return `409` while setting `code` to `OFFERING_CLOSED`. Clients inspect `code` to display the right explanation rather than guessing from `409` alone.

### 9.3. Unverified Write Outcome: 503, Never Treated as Rollback

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "OUTCOME_UNKNOWN",
  "detail": "Outcome could not be verified. Look up status or retry with the same request key.",
  "correlationId": "TRACE-123",
  "requestId": "REQ-2026-001"
}
```

If the database **committed but the response was lost**, retrying with the same `requestId`/payload must read back the recorded decision. Retrying with a **new `requestId`** can create a second request or cause hard-to-reconcile conflicts. Therefore, transport errors and business outcomes must be distinguished in both API documentation and frontends.

## 10. HTTP Mapping Is an Adapter Decision That Must Preserve Business Contracts

Several cases require upfront agreement:

### 10.1. Already-Existing Request: 200 or 409?

If `ALREADY_ENROLLED` means “goal already achieved and the system returns the existing enrollment,” then **200 OK** can be reasonable. If business policy views “must not enroll again” as a rejected action, **409 Conflict** may be more accurate. Agree on semantics with domain experts and keep the API consistent.

In the sample code, `ALREADY_ENROLLED` returns 200 with ID and `alreadyEnrolled: true`. **Replaying with the same `requestId`** preserves the original `CREATED`/201 result if the initial request created the resource; do not switch to 200 upon retry merely because the record now exists if the idempotency contract promises replaying the original outcome.

### 10.2. Full Offering Does Not Mean Rate-Limited

`OFFERING_FULL` is a business resource state, making **409** a suitable choice. **429** is reserved for clients sending too many requests under rate-limit/quota policies. Both reflect “limits,” yet **causes and recovery paths differ**.

### 10.3. 412 for Optimistic Concurrency over HTTP

An enrollment update API may require an `If-Match` header carrying an ETag. If the ETag no longer matches the resource version, the adapter can return **412 Precondition Failed**, distinguishing it from `409` for business-rule conflicts unrelated to HTTP conditional headers.

Example:

```http
PATCH /enrollments/E-101 HTTP/1.1
If-Match: "version-3"

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
```

Do not use 412 for every lost update if the API **does not use conditional requests** or matching version contracts; other semantics may call for 409.

### 10.4. 204 Must Truly Have No Response Body

If a `CancelEnrollment` operation succeeds and needs to return no data, the presenter can return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

Do not send `{}` or an error envelope after status 204. If you want to return the new status alongside the ID, **200** with a body is the clearer choice.

### 10.5. 500 and 503 Are Not Mechanically Interchangeable

- `500`: no modeled failure branch covers completing the response; may be a bug or unclassified error.
- `503`: service temporarily unable to process per contract; appropriate for unavailable dependencies or unverified outcomes by design. Returning `Retry-After` should only be done when grounded retry timing is known—never guess arbitrarily.
- `504`: appropriate for gateways/proxies when upstream times out, yet **does not prove side effects did not happen**.

Regardless of HTTP mappings, application must preserve the certainty level of the outcome so clients and support staff can act safely.

## 11. Extending to GraphQL, gRPC, and Message Consumers

The same use case can serve multiple protocols. **Do not embed HTTP status codes into `RequestEnrollmentResult`** simply because HTTP is the first delivery channel.

| Application Result | HTTP Adapter | GraphQL Adapter (One Option) | gRPC Adapter (One Option) |
| --- | --- | --- | --- |
| `CREATED` | 201 + ID/status | Mutation returns created data | Success response with ID/status |
| `OFFERING_FULL` | 409 + `OFFERING_FULL` | Error or typed union with `extensions.code` | `FAILED_PRECONDITION` + domain code in details |
| `OFFERING_NOT_FOUND` | 404 | Error `NOT_FOUND` | `NOT_FOUND` |
| `ACCESS_DENIED` | 403 or 404 per policy | `FORBIDDEN` error or concealment option | `PERMISSION_DENIED` |
| `IDEMPOTENCY_CONFLICT` | 409 | `IDEMPOTENCY_CONFLICT` error | `ALREADY_EXISTS` or `FAILED_PRECONDITION` per contract |
| `SERVICE_UNAVAILABLE` | 503 | `SERVICE_UNAVAILABLE` error | `UNAVAILABLE` |
| `OUTCOME_UNKNOWN` | 503 with specific code | Error with `OUTCOME_UNKNOWN` + request ID | Appropriate status + details stating unknown outcome |

These are **reference mappings**, not universal mandates for every schema/protocol. GraphQL commonly returns HTTP 200 for operations whose `errors` array contains errors; thus GraphQL clients must inspect **structured schema errors** rather than inferring from HTTP status. gRPC must preserve canonical status codes and structured error details.

### 11.1. Message Consumers Have No “HTTP Response”

For an input adapter reading from a message broker, “ack” means the broker received processing confirmation under specific delivery semantics; it does not automatically mean a business goal succeeded. When exceptions or retries occur:

- Define when to ack, nack, retry, or dead-letter.
- Side effects must be idempotent by event/request ID when redelivery is possible.
- If the business commit succeeds but the ack is lost, the message may be redelivered.
- Do not emit `EnrollmentConfirmed` when the use case only created `PENDING`.

**Business state** remains defined by application/domain, while broker acks and error handling belong to the message adapter.

## 12. Presenting Errors Safely: No Data Leaks and No Outcome Distortion

Error codes and bodies are also a security boundary:

1. **Authentication:** never use `learnerId` from the body as the principal; read from middleware that verified signatures/tokens/sessions.
2. **Authorization:** check resource permissions; consider returning 404 when revealing existence poses a risk.
3. **Logging:** correlation ID, error kind, adapter, and timestamp may be logged; avoid logging tokens, passwords, PII, card numbers, or sensitive request payloads.
4. **Messages:** client-facing `detail` should be brief and never expose SQL queries or internal paths; stack traces belong exclusively in permission-restricted internal channels.
5. **Validation:** report which field failed if safe, without blindly echoing raw input to avoid output injection and info leaks.
6. **Content negotiation and serialization:** responses must carry proper `Content-Type`; error payloads must use consistent formats for safe client parsing.
7. **Caching:** private statuses/enrollments should enforce appropriate cache policies, e.g., `no-store`.
8. **Never lie via HTTP:** 5xx or timeouts must never be described as “definitely not created” without proof.

**A correlation ID is not an idempotency key.** Correlation IDs trace execution chains; idempotency keys identify a side effect that must resist duplicate execution. Never use them interchangeably.

## 13. Testing a Pure Presenter with Vitest

Mapping is a deterministic function with clear inputs, making it ideal for unit tests **requiring no server or database**.

```typescript
// tests/EnrollmentHttpPresenter.test.ts
import { describe, expect, it } from "vitest";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";

describe("EnrollmentHttpPresenter", () => {
  const presenter = new EnrollmentHttpPresenter();
  const traceId = "TRACE-123";

  it("returns 201 and PENDING when application created a request", () => {
    const response = presenter.present({
      kind: "CREATED",
      enrollmentId: "E-101",
      status: "PENDING"
    }, traceId);

    expect(response.status).toBe(201);
    expect(response.headers.location)
      .toBe("/enrollments/E-101");
    expect(response.body).toEqual({
      data: { enrollmentId: "E-101", status: "PENDING" }
    });
  });

  it("maps full and closed offerings both to 409 with distinct codes", () => {
    const full = presenter.present({ kind: "OFFERING_FULL" }, traceId);
    const closed = presenter.present(
      { kind: "OFFERING_CLOSED" }, traceId
    );

    expect(full.status).toBe(409);
    expect(closed.status).toBe(409);
    expect(full.body).toMatchObject({
      code: "OFFERING_FULL",
      status: 409
    });
    expect(closed.body).toMatchObject({
      code: "OFFERING_CLOSED",
      status: 409
    });
  });

  it("does not turn ineligibility into a 500 error", () => {
    const response = presenter.present(
      { kind: "LEARNER_NOT_ELIGIBLE" }, traceId
    );

    expect(response.status).toBe(422);
    expect(response.body).toMatchObject({
      code: "LEARNER_NOT_ELIGIBLE"
    });
  });

  it("does not claim rollback when commit outcome is unknown", () => {
    const response = presenter.present({
      kind: "OUTCOME_UNKNOWN",
      requestId: "REQ-2026-001"
    }, traceId);

    expect(response.status).toBe(503);
    expect(response.headers["content-type"])
      .toBe("application/problem+json");
    expect(response.body).toMatchObject({
      code: "OUTCOME_UNKNOWN",
      requestId: "REQ-2026-001"
    });
  });

  it("does not treat already-existing enrollment as newly created", () => {
    const response = presenter.present({
      kind: "ALREADY_ENROLLED",
      enrollmentId: "E-101",
      status: "CONFIRMED"
    }, traceId);

    expect(response.status).toBe(200);
    expect(response.body).toMatchObject({
      data: { alreadyEnrolled: true, status: "CONFIRMED" }
    });
  });
});
```

These tests verify **how the presenter formats results**, not whether the output port guaranteed atomic transactions or idempotency. Separate tests are needed for the persistence layer.

## 14. Testing the Controller: Skip the Use Case on Invalid Requests

We create a fake input port to verify the controller performs only protocol translation, without requiring PostgreSQL or a real HTTP server.

```typescript
// tests/RequestEnrollmentController.test.ts
import { expect, it } from "vitest";
import { RequestEnrollmentController }
  from "../adapters/http/RequestEnrollmentController";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";
import type {
  RequestEnrollmentInput,
  RequestEnrollmentInputPort
} from "../application/enrollments/RequestEnrollmentContract";

function buildController(port: RequestEnrollmentInputPort) {
  const logged: unknown[] = [];
  const logger = {
    unexpected(error: unknown) {
      logged.push(error);
    }
  };
  return {
    controller: new RequestEnrollmentController(
      port, new EnrollmentHttpPresenter(), logger
    ),
    logged
  };
}

const valid = {
  params: { offeringId: "O-17" },
  headers: { "idempotency-key": "REQ-2026-001" },
  principal: { learnerId: "L-9" },
  correlationId: "TRACE-123"
};

it("passes verified principal instead of client-asserted learnerId",
  async () => {
    let seen: RequestEnrollmentInput | undefined;
    const port: RequestEnrollmentInputPort = {
      async execute(input) {
        seen = input;
        return {
          kind: "CREATED",
          enrollmentId: "E-101",
          status: "PENDING"
        };
      }
    };
    const { controller } = buildController(port);

    const response = await controller.handle(valid);

    expect(seen).toEqual({
      offeringId: "O-17",
      learnerId: "L-9",
      requestId: "REQ-2026-001"
    });
    expect(response.status).toBe(201);
  }
);

it("returns 401 when unauthenticated without calling application", async () => {
  let called = false;
  const port: RequestEnrollmentInputPort = {
    async execute() {
      called = true;
      return { kind: "OFFERING_FULL" };
    }
  };
  const { controller } = buildController(port);

  const response = await controller.handle({
    ...valid, principal: null
  });

  expect(response.status).toBe(401);
  expect(called).toBe(false);
});

it("returns 400 on missing idempotency key without calling application",
  async () => {
    let called = false;
    const port: RequestEnrollmentInputPort = {
      async execute() {
        called = true;
        return { kind: "OFFERING_FULL" };
      }
    };
    const { controller } = buildController(port);

    const response = await controller.handle({
      ...valid, headers: {}
    });

    expect(response.status).toBe(400);
    expect(response.body).toMatchObject({
      code: "INVALID_IDEMPOTENCY_KEY"
    });
    expect(called).toBe(false);
  }
);

it("returns safe 500 on unexpected error and logs internally",
  async () => {
    const port: RequestEnrollmentInputPort = {
      async execute() {
        throw new Error("DB_PRIVATE_CONNECTION_STRING");
      }
    };
    const { controller, logged } = buildController(port);

    const response = await controller.handle(valid);

    expect(response.status).toBe(500);
    expect(response.body).toMatchObject({
      code: "INTERNAL_ERROR",
      correlationId: "TRACE-123"
    });
    expect(JSON.stringify(response.body))
      .not.toContain("DB_PRIVATE_CONNECTION_STRING");
    expect(logged).toHaveLength(1);
  }
);
```

Fakes verify **identity source, protocol validation, status, body, and error boundaries**. Dedicated tests for authentication middleware must verify that `principal` is derived from valid credentials; controller tests alone cannot prove JWT signature checks or permission policies work properly.

### Additional Scenarios to Test

- `OFFERING_NOT_FOUND` returns 404; `ACCESS_DENIED` returns 403 or 404 per security policy.
- `IDEMPOTENCY_CONFLICT` returns 409 with accurate code/explanation.
- `OUTCOME_UNKNOWN` is not converted into “creation definitely failed”; body enables key-based reconciliation.
- `content-type` and `cache-control` headers are preserved when integrated with a real framework.
- When returning 204, the framework does not serialize JSON or emit a body.
- Protocol headers/codes normalize properly behind reverse proxies or across frameworks.
- Unexpected errors never leak stack traces, SQLSTATE, or other users' data in responses.
- Clients do not branch on localized `detail` text; only `code` is used.

## 15. Integration and Contract Testing: What Unit Tests Cannot Prove

A controller/presenter test can pass while the **SQL adapter misreports postconditions**. If `RequestEnrollment` claims “created” after merely pushing a message to a queue, the presenter dutifully returns `201` according to types, yet the whole system **violates its contract**.

Multiple test levels are needed:

| Level | What Must Be Proven | Example |
| --- | --- | --- |
| **Presenter unit** | Result kind → accurate HTTP status/headers/body | `CREATED` → 201; `FULL` → 409 |
| **Controller unit** | Input parsing, principal, validation, single input port call | Missing key → 400 without calling use case |
| **Use-case test** | Domain/application picks right result and policy | Offering full → `OFFERING_FULL`, no enrollment created |
| **Output adapter contract test** | Transactions/idempotency and operational error handling work | Replay with same key yields one enrollment |
| **HTTP integration test** | Router, middleware, serialization, content-type work | `application/problem+json` is not overwritten |
| **Security test** | Principals cannot be spoofed, no resource leakage | Client cannot enroll on behalf of someone else |
| **E2E test** | Real user goal works end-to-end | Creates `PENDING`, no `CONFIRMED` event emitted yet |
| **Architecture test** | No reverse layer imports | `application/**` does not import HTTP/ORM |

### Testing the Commit-Unknown Incident

A critical test for side-effecting systems:

1. Client sends `requestId = REQ-2026-001`.
2. Database completes the enrollment transaction, but connection drops before the adapter receives the ACK.
3. Output adapter/application returns `OUTCOME_UNKNOWN` instead of `OFFERING_FULL` or a fake rollback.
4. HTTP presenter returns a dedicated error code asking the client to reuse the key, without saying “not enrolled.”
5. Client queries status or retries with **the same key and payload**.
6. Infrastructure replays the recorded decision, returning **the same `enrollmentId`** without creating an extra row or consuming another seat.

This cannot be proven solely with in-process fakes; it requires integration/fault-injection tests against realistic infrastructure matching the chosen transaction/idempotency strategy.

### An Often-Overlooked Bug: Correct Mapping, Wrong Contract

**201 Created** is accurate only when application genuinely confirms the resource was created per contract. If an output adapter only received `202 Accepted` from a partner service, the use case must not map that to `CREATED` without verifying the final decision. Switching from sync to async may require **changing the result contract/use case**, not just changing the HTTP status code.

## 16. When Must the Mapping Table Be Updated?

At least four situations require updates:

1. **New business outcome:** application adds `ENROLLMENT_PERIOD_EXPIRED`; update result union, presenter, API docs, and tests.
2. **Workflow change:** previously `RequestEnrollment` created `PENDING` immediately, now it only enqueues; revisit input/output contracts and 201 vs 202.
3. **Protocol change:** HTTP to gRPC or GraphQL; add new adapters while **never forcing application to return HTTP codes**.
4. **Storage technology change:** PostgreSQL to an external API; verify error semantics, atomicity, and idempotency. If the contract cannot be preserved, clarify policy/behavior changes before rollout.

### Managing API Compatibility

When changing mappings, verify:

- Which `status` or `code` values do frontends currently depend on?
- Do both response shapes need support during a migration period?
- Which error codes are **public contracts** that cannot be changed arbitrarily?
- Do asynchronous results need a dedicated status or lookup endpoint?
- Are dashboards tracking 2xx/4xx/5xx shifts so “fewer errors” isn't faked simply by changing status codes?
- Do contract tests verify security errors don't expose extra details after framework upgrades?

Changing `OFFERING_FULL` from 409 to 200 with `{ success: false }` can break clients and metrics; never do it just to make dashboards “look greener.”

## 17. Common Design Mistakes

| Symptom | Why It Is a Problem | Adjustment |
| --- | --- | --- |
| Use case returns `ResponseEntity` or `res.status(409)` | Core couples to HTTP/framework | Return business-meaningful application result `kind` |
| Controller runs SQL to check available seats | Policies and concurrency scattered in adapter | Use use case/domain and guaranteed output ports |
| All errors return 200 + `success: false` | Violates protocol client expectations, hurts observability | Pick appropriate 4xx/5xx with explicit error codes |
| All exceptions return 400 | Bugs or outages misreported as client errors | Distinguish validation, business, and operational failures |
| All domain errors return 500 | Clients lack recovery paths, monitoring misled | Map result kinds to appropriate status codes |
| `OFFERING_FULL` turned into 429 | Confuses business capacity with rate limiting | Use 409 and specific code in this example |
| Returning 201 when merely enqueueing a message | Promises completed resource creation | Use 202 or update contract with status tracking |
| Returning 204 with a JSON body | Violates No Content semantics | 204 has no body, or use 200 with a body |
| Returning 503 and telling client to use a new request ID | Risks duplicate writes if COMMIT succeeded | Preserve idempotency key / reconcile |
| Presenter swaps `PENDING` to `CONFIRMED` | UI layer falsifies domain outcome | Preserve actual state from result |
| Returning raw SQL exceptions/stack traces | Leaks infrastructure and sensitive info | Error boundary, stable codes, controlled logging |
| Failing to test new union variants | Presenter omits outcome and returns undefined | Exhaustive switch + unit tests |
| Controller reads `learnerId` from JSON body | Risk of identity spoofing | Use authenticated principal and authorization policy |
| API client parses `detail` to branch logic | Strings can change or be localized | Rely on stable `code`/type |
| Using correlation ID as idempotency key | Mixes request tracing with duplicate-effect prevention | Design two separate IDs for distinct purposes |

## 18. Checklist Before Finishing a Controller

1. **Clear result contract:** does each application branch have its own meaning and postconditions?
2. **Complete mapping table:** does every `kind` have an explicit HTTP status, body, and headers?
3. **Accurate success semantics:** are 201/202/204 kept distinct without altering domain states?
4. **Business vs operational:** are expected rejections and infra failures separated, with timeouts never treated as rollbacks?
5. **Valid inputs:** are route/headers/body parsed and validated at the boundary without turning domain logic into controller logic?
6. **Proper auth:** trusted principal; 401/403/404 per policy; no sensitive resource leaks?
7. **Safe error bodies:** stable codes, `detail` free of internals, controlled correlation IDs?
8. **Proper headers:** `Content-Type` for JSON/Problem Details, `Location` when resources have URIs, `Retry-After` only when justified?
9. **Safe client retries:** idempotency key and `OUTCOME_UNKNOWN` guidance preserved?
10. **No reverse imports:** domain/application never import HTTP response types, frameworks, or SQL adapters?
11. **Boundary tests:** controller/presenter unit tests, API integration, security, and real-adapter contract tests?
12. **Synchronized API docs:** response codes, error codes, examples, and versioning match implementation?

A useful litmus test: replace the HTTP controller with a CLI adapter. If you want to keep the use case unchanged, **application outcomes must still make sense without knowing HTTP status codes**.

## 19. Practice Exercises

**Exercise A — Categorizing Status Codes:** For `CREATED`, `OFFERING_FULL`, `OFFERING_CLOSED`, `LEARNER_NOT_ELIGIBLE`, `ACCESS_DENIED`, and `OUTCOME_UNKNOWN`, pick HTTP statuses and bodies with stable codes. Explain choices for 409/422/403/503 based on business assumptions.

**Exercise B — Distinguishing 201 and 202:** Originally the system inserts `Enrollment(PENDING)` directly into the database and returns 201. After refactoring, the controller only pushes a message to a queue and responds before a worker processes it. Propose necessary changes to the application contract, presenter, response body, and API documentation.

**Exercise C — Error Boundary:** A controller catches every exception and returns `400 Bad Request`. Rewrite it into separate branches: protocol validation, business rejection, retryable dependency failure, unknown write outcome, and unexpected exception. Why does 500 not automatically prove rollback?

**Exercise D — Security:** Request body contains `learnerId="L-2"` while the verified principal is `L-1`. Which ID goes into the use case? If delegated enrollment exists, where must permissions be checked? When should you pick 403 versus 404?

**Exercise E — Switching Protocols:** Using the same `RequestEnrollmentResult`, design a GraphQL mutation and a gRPC method. Explain why GraphQL HTTP 200 can still carry errors in `errors`, and why gRPC requires dedicated status/details.

**Exercise F — Failure After Commit:** Network drops right after database commit; the client receives `OUTCOME_UNKNOWN`. Draw a sequence diagram for retrying with the same key/payload, specify an integration test against a real database, and list messages that must never be shown to the client.

**Exercise G — Testing the Presenter:** Add Vitest tests for `IDEMPOTENCY_CONFLICT`, `ACCESS_DENIED`, and `OFFERING_NOT_FOUND`; check status, `content-type`, body `code`, and absence of leaked SQL details.

**Exercise H — Distinguishing 409 and 412:** An endpoint updating an enrollment request uses ETag/`If-Match`. Create one scenario where a stale ETag leads to 412, and another where the ETag matches yet `CANCELLED` status prevents confirmation, leading to 409. Explain clearly how the two errors differ.

### Self-Check Questions

1. Should a use case know HTTP 409? Why or why not?
2. Why can `CREATED` with `PENDING` return 201 without meaning the learner is confirmed in the class?
3. When does 202 differ from 201, and can 202 be returned for an outcome where **acceptance itself is unknown**?
4. Why does 401 differ from 403, and when might 404 be chosen to conceal information?
5. Why does 429 not represent a full course offering?
6. What is the benefit of `assertNever` in a presenter?
7. Which situations require `OUTCOME_UNKNOWN`, and how should clients retry?
8. Why can't controller tests with fakes prove the atomicity of a SQL adapter?
9. How do correlation IDs and idempotency keys differ in purpose and scope?
10. When replacing HTTP with gRPC, which layers should change and which should remain unchanged?

## 20. Conclusion

**Controllers and presenters are translators**, not the place where business outcomes are invented. The use case defines what happened through meaningful results/exceptions; the HTTP adapter decides how to communicate that via **status codes, headers, JSON, or Problem Details**; gRPC, GraphQL, or message broker adapters can use different representations without forcing application to change its domain language.

A sound mapping must preserve **postconditions, access controls, and result certainty**. Never turn `PENDING` into `CONFIRMED`, never turn `OUTCOME_UNKNOWN` into “rolled back,” and never use a single error for every failure. When result contracts, error taxonomies, idempotency, the Dependency Rule, and boundary tests are clearly designed, a system can swap controllers, frameworks, or protocols while **keeping core business policies intact**.
