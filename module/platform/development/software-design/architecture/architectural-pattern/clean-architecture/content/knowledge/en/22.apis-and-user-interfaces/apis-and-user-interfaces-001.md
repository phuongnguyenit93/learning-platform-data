# Designing APIs from Customer Needs and Mapping Them to Application Capabilities

## 1. Start from the job the user needs to accomplish

A learning platform may provide screens for a course catalog, course details, enrollment, schedule, and enrollment history. If API design begins by turning every screen into an endpoint, the API easily gets locked into one specific interface. When a mobile app, a partner integration, or a new automated workflow arrives, the same business logic may end up being reimplemented in multiple places.

**An API is a contract between a consumer and an application capability.** A consumer can be a web UI, a mobile app, a partner system, or another service. A good contract expresses what the consumer wants to do, the data to exchange, the allowed permissions, and the possible outcomes.

In **Clean Architecture**, an API usually enters through an inbound adapter such as an HTTP controller or a GraphQL resolver. The adapter translates the external protocol into an Application Use Case input. The Use Case orchestrates business policy and invokes the required output ports. The Domain protects invariants. Source code dependencies still point inward in accordance with the **Dependency Rule**.

Running example throughout this lesson: an authenticated learner wants to enroll in a course, view enrollment status, and cancel an enrollment while still permitted. We will go from this need to the HTTP contract, Use Case, DTOs, presenter, and tests.

### Learning outcomes

After this lesson, learners can:

1. Elicit actors, goals, journeys, and acceptance criteria before designing endpoints.
2. Map customer needs to Application capabilities and choose appropriate API boundaries.
3. Distinguish between a public API contract, HTTP DTOs, Application input/output models, and Domain Entities.
4. Intentionally design endpoints, methods, status codes, pagination, versioning, and idempotency.
5. Transform requests into Use Case inputs, obtain identity from the authentication boundary, and never trust self-asserted client data.
6. Return allowlisted response DTOs, map errors consistently, and avoid leaking internal details.
7. Test the Application, HTTP adapter, contract, authorization, and integration against real dependencies.

## 2. Discover needs before naming endpoints

Do not start by asking “how many APIs do we need?”. Identify:

- **Who** is using it? A learner, instructor, support staff, or partner system?
- **What do they want to accomplish?** Search courses, enroll, view status, cancel, or fetch history?
- **What conditions must hold?** Seats available, course open, learner eligible, cancellation deadline not yet passed?
- **What data is allowed to be viewed/modified?** Tenant scope, actor permissions, and sensitive data.
- **What outcomes and errors can occur?** Success, duplicate enrollment, course full, not found, insufficient permissions, or temporary dependency failure?
- **What level of responsiveness does the consumer need?** Immediate synchronous response, asynchronous processing acceptance, or a subsequent event?

### 2.1. Use journeys and acceptance criteria

| Actor and goal | Action | Acceptance criteria |
| --- | --- | --- |
| Learner finds a suitable course | View open courses list | Results are paginated; only published courses are shown |
| Learner enrolls in a course | Submit an enrollment request | Only one enrollment is created per learner/course; capacity is not exceeded |
| Learner checks enrollment | View an Enrollment | Only data belonging to the authenticated tenant and account is visible |
| Learner cancels enrollment | Request cancellation | Only cancel if status and deadline permit |
| Partner system synchronizes | Query changes | Stable identifiers, pagination, or an appropriate sync mechanism |

Acceptance criteria help uncover non-functional requirements and failure scenarios before locking in the contract. For example, “no duplicate enrollment” is not merely a UI error message; it is an invariant that both the Application and the database must enforce together.

### 2.2. Distinguish customer, consumer, and user

- **Customer** is the person or organization receiving value from the product.
- **User/actor** is the person performing an action with a specific identity/permissions.
- **API consumer** is the technical component calling the API on behalf of the customer’s user or system.

A partner API may be called by a partner’s backend on behalf of many learners. Do not assume every request comes from a browser or an end user. The contract needs to define **caller identity**, **actor context**, and **authorization scope** separately when needed.

## 3. Mapping needs to Application capabilities

A customer need does not necessarily correspond to one endpoint, and one endpoint does not necessarily correspond to exactly one internal Use Case. The API is the external contract; an Application Use Case is the internal unit that orchestrates behavior.

| Need | API capability that can be exposed | Application capability |
| --- | --- | --- |
| View open courses | GET /v1/courses | ListOpenCourses |
| Enroll in a course | POST /v1/enrollments | RegisterLearner |
| View an enrollment | GET /v1/enrollments/{id} | ViewEnrollment |
| Cancel an enrollment | POST /v1/enrollments/{id}/cancellation | CancelEnrollment |

When two endpoints require the same policy, they can share a Domain policy or an appropriate part of an Application service. Do not lump unrelated actions into a single catch-all Use Case just because they appear on the same screen.

### 3.1. Separate needs from UI presentation

A “Course Overview” screen may need the course title, schedule, instructor, enrollment status, and available seats. That does not mean you must create a Domain Use Case named `RenderCourseDashboard` containing all query logic for that screen.

There are two options:

- Resource/business-oriented API capabilities that multiple consumers can compose.
- **Read/query capabilities** or a Backend-for-Frontend (BFF) when an interface genuinely needs to aggregate data from multiple sources and has specific presentation needs.

A BFF can tailor payloads for web/mobile, but rules such as enrollment eligibility, seat capacity, and cancellation rights still belong in Application/Domain. The BFF must not become a second place where business policies are enforced.

## 4. Placing the API at the right Clean Architecture boundary

The convention **A → B** in the diagram means **source code A depends on B**.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks and Interface Adapters"]
    CLIENT["Web / Mobile / Partner"]
    HTTP["HTTP Controller"]
    DTO["Request / Response DTO"]
    PRES["Presenter / Error Mapper"]
    DB["Database Adapter"]
  end
  subgraph APP["Application"]
    UC["RegisterLearner Use Case"]
    PORT["EnrollmentRepository Port"]
    INPUT["RegisterEnrollment Input"]
    OUTPUT["RegisterEnrollment Output"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["Enrollment Policy"]
    ENTITY["Enrollment Entity"]
  end
  CLIENT --> HTTP
  HTTP --> DTO
  HTTP --> UC
  HTTP --> PRES
  UC --> INPUT
  UC --> OUTPUT
  UC --> PORT
  UC --> POLICY
  POLICY --> ENTITY
  DB --> PORT
~~~

Execution flows from the client through the controller to the Use Case, but source code dependency direction does not reverse: the controller imports the Application contract; the database adapter implements the inner port. **The Domain does not import HTTP status codes, Express Request/Response, JSON schemas, or an OpenAPI generator.**

### 4.1. Responsibilities of each component

| Component | Responsibility |
| --- | --- |
| HTTP Controller | Read the request, extract the authenticated actor, validate input shape, and invoke the Use Case |
| Request DTO/schema | Define the external data structure and syntactic validation |
| Application Use Case | Orchestrate the action and application policies |
| Domain | Protect invariants and business rules |
| Output model | Express the result the Application needs to publish to the adapter |
| Presenter/Response DTO | Select API fields, formatting, and field names |
| Error mapper | Translate meaningful errors into a stable HTTP contract |
| Composition Root | Wire controllers, Use Cases, adapters, and configuration |

A controller should be thin, but not “have zero logic”: parsing, syntactic validation, protocol mapping, and the authorization boundary are legitimate responsibilities of an inbound adapter. What does not belong in a controller are **business decisions** such as computing remaining seats or confirming an Enrollment directly.

## 5. Designing a REST contract from user actions

An intuitive REST API typically represents a **resource** as a noun, uses HTTP methods to indicate the kind of operation, and uses status codes to describe the outcome.

| Need | Method and path | Meaning |
| --- | --- | --- |
| Search courses | GET /v1/courses?status=OPEN&limit=20 | Read a list |
| Enroll in a course | POST /v1/enrollments | Create an Enrollment |
| View an enrollment | GET /v1/enrollments/{enrollmentId} | Read an Enrollment within scope |
| Cancel an enrollment | POST /v1/enrollments/{enrollmentId}/cancellation | Perform a policy-governed cancellation action |

Do not name URLs after class names such as `/v1/RegisterLearnerUseCase` or `/v1/PrismaEnrollment`. Such names expose implementation structure and couple the public contract to internal refactoring.

### 5.1. Request/response example

Enroll in a course:

~~~http
POST /v1/enrollments
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7f0d...client-generated-key
~~~

~~~json
{
  "courseId": "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201"
}
~~~

Response on creation:

~~~http
HTTP/1.1 201 Created
Location: /v1/enrollments/8d84f...
Content-Type: application/json
~~~

~~~json
{
  "enrollmentId": "8d84f...",
  "courseId": "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201",
  "status": "PENDING",
  "createdAt": "2026-12-10T08:30:00.000Z"
}
~~~

**Do not put `tenantId` or `learnerId` in the body just so the server knows who is calling.** Those two values must come from the authenticated identity context. If an administrator is permitted to enroll on someone else’s behalf, that is a separate capability and permission, with a clearly designed contract and authorization policy.

### 5.2. When to use POST, PUT, PATCH?

- **POST** typically creates a resource or executes a command that does not have full-resource replacement semantics.
- **PUT** typically replaces the representation at a known URI and has idempotent semantics.
- **PATCH** modifies part of a representation; handling of missing fields, null values, and validation must be clearly defined.

A business action such as canceling an enrollment can be represented as `POST /enrollments/{id}/cancellation` if it is a conditional command with a distinct business outcome. You can also use `PATCH` on status if the contract truly defines direct status updates. Choose one consistent approach, and avoid letting clients freely write `status: CANCELLED` when state transitions must go through policy.

### 5.3. Do not design endpoints for every internal operation

There is no need for an endpoint per repository method or per column. `findByTenantAndLearner` is a query detail; the external need is “view my enrollments”. The API should express a meaningful capability, while the adapter can change how it queries without changing the contract.

## 6. Request DTO differs from Application Input and Domain Entity

These three data types may contain some similar fields, but they serve three different boundaries:

| Type | Example fields | Who owns it? |
| --- | --- | --- |
| HTTP Request DTO | courseId | Inbound API adapter |
| Application Input | courseId, tenantId, learnerId, idempotencyKey | Application |
| Domain Entity | id, courseId, learnerId, status, state transition behavior | Domain |

The Request DTO reflects the external contract. The Application Input reflects the data the Use Case needs to perform the work. The Domain Entity protects state and invariants. Do not pass raw `req` or ORM records across boundaries.

### 6.1. Validation at the right layer

- **Syntax/shape:** valid JSON, required fields, well-formed UUID, length limits. Typically checked in the inbound adapter.
- **Application semantics:** whether the actor is permitted to execute the capability, whether the resource belongs to the tenant. Application and authorization policy collaborate.
- **Business invariants:** seats available, course open, state allows transition. Protected by Domain and Application.
- **Storage integrity:** unique constraints, foreign keys, transactions. Database adapter/database additionally protects against concurrency.

Validation in the controller does not replace validation in the Domain or constraints in the database. A client can bypass the UI and call the API directly.

### 6.2. Example controller transforming a request into Use Case input

~~~ts
// src/adapters/http/register-enrollment-controller.ts
import { z } from "zod";

const RegisterEnrollmentRequest = z.object({
  courseId: z.string().uuid(),
}).strict();

type AuthenticatedActor = Readonly<{
  tenantId: string;
  learnerId: string;
}>;

type RegisterLearner = {
  execute(input: {
    tenantId: string;
    learnerId: string;
    courseId: string;
    idempotencyKey: string | null;
  }): Promise<{
    enrollmentId: string;
    courseId: string;
    status: "PENDING";
    createdAt: string;
    replayed: boolean;
  }>;
};

export function registerEnrollmentController(
  useCase: RegisterLearner,
) {
  return async (req: any, res: any, next: (error: unknown) => void) => {
    try {
      const body = RegisterEnrollmentRequest.parse(req.body);
      const actor = res.locals.actor as AuthenticatedActor;

      const result = await useCase.execute({
        tenantId: actor.tenantId,
        learnerId: actor.learnerId,
        courseId: body.courseId,
        idempotencyKey: req.get("Idempotency-Key") ?? null,
      });

      res.status(result.replayed ? 200 : 201)
        .location("/v1/enrollments/" + encodeURIComponent(result.enrollmentId))
        .json({
          enrollmentId: result.enrollmentId,
          courseId: result.courseId,
          status: result.status,
          createdAt: result.createdAt,
        });
    } catch (error) {
      next(error);
    }
  };
}
~~~

The example assumes authentication middleware has verified the token and attached `res.locals.actor`. In production, you must validate the actor at runtime rather than relying on a TypeScript cast to verify identity. `req`/`res` appear only in the adapter; the Use Case receives a plain object.

**`IdempotencyKey` is part of the Application input** when duplicate-prevention behavior is a Use Case guarantee. The HTTP adapter extracts it from the header and passes it in; the Use Case does not need to know the header name.

## 7. Application Use Case expresses a capability

A Use Case does not need to know HTTP methods, URLs, JSON, or status codes. For example:

~~~ts
// src/application/register-learner.ts
export type RegisterLearnerInput = Readonly<{
  tenantId: string;
  learnerId: string;
  courseId: string;
  idempotencyKey: string | null;
}>;

export type RegisterLearnerOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING";
  createdAt: string;
  replayed: boolean;
}>;

export interface RegisterLearner {
  execute(input: RegisterLearnerInput): Promise<RegisterLearnerOutput>;
}
~~~

The actual implementation will use Repository/transaction ports, Domain Entities, and policies to create an Enrollment safely. The snippet above defines the **Application input/output contract**; it does not require the API response to match the output model identically.

### 7.1. Do not return a Domain Entity directly

A Domain Entity may contain:

- Value Objects, methods, and invariants.
- Internal data used for business decisions.
- Fields that must not be exposed publicly.

If a controller serializes an Entity directly, Domain changes can unintentionally alter the API. Return an Application Output or a Presenter DTO with an **allowlist of exposed fields**. This is also an opportunity to avoid leaking `tenantId`, `learnerId`, audit metadata, or persistence versions.

### 7.2. One API may coordinate multiple Use Cases

An HTTP request may need a dedicated Application capability to read aggregated data. Do not call multiple Use Cases sequentially from the controller and decide the business flow there. If there is a multi-step business workflow, create an orchestrating Use Case; if it is purely an aggregated screen, create an appropriate query/read capability.

## 8. Presenter and Response DTO keep the public contract stable

A Presenter maps an Application Output into an external representation:

~~~ts
// src/adapters/http/enrollment-presenter.ts
export type EnrollmentResponse = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  createdAt: string;
}>;

export function toEnrollmentResponse(input: {
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED";
  createdAt: string;
}): EnrollmentResponse {
  return {
    enrollmentId: input.enrollmentId,
    courseId: input.courseId,
    status: input.status,
    createdAt: input.createdAt,
  };
}
~~~

A Presenter can:

- Rename internal fields to consumer-friendly contract names.
- Choose formats for timestamps, money, and enums.
- Hide internal/sensitive fields.
- Add links or pagination metadata.
- Maintain compatibility with older clients when internal output models change.

**Do not put business policy in the Presenter.** For example, a Presenter must not change `PENDING` to `CONFIRMED` just because the UI wants to display “enrolled”.

### 8.1. Do not use a response DTO as a database model

The database may store `created_at`, `version`, `tenant_id`, `learner_id`, and audit columns. The public API may return only `enrollmentId`, `courseId`, `status`, and `createdAt`. This difference is intentional; there is no need for the API to mirror the database schema.

## 9. API errors are part of the contract

Consumers need to know how an error can be handled. Do not return raw exceptions, stack traces, SQL errors, or SDK messages in public responses.

| Situation | HTTP status that can be used | What should the consumer do? |
| --- | ---: | --- |
| Malformed JSON / invalid field | 400 | Fix the request |
| Unauthenticated | 401 | Log in or refresh the token |
| Authenticated but unauthorized | 403 | Do not retry the unauthorized action |
| Not found within allowed scope | 404 | Check the resource/route |
| Current state conflicts with action | 409 | Reload state and decide |
| Rate limit exceeded | 429 | Wait per Retry-After if present |
| Required dependency temporarily unavailable | 503 | Bounded retry according to contract |

Some systems choose **422** for syntactically valid content that cannot be processed semantically. What matters is that the API documentation chooses a consistent convention that clients can rely on.

### 9.1. Problem Details example

You can use the Problem Details format per RFC 9457:

~~~json
{
  "type": "https://api.example.com/problems/course-full",
  "title": "Unable to enroll in course",
  "status": 409,
  "detail": "The course currently has no seats remaining.",
  "instance": "/v1/enrollments",
  "code": "COURSE_FULL"
}
~~~

`type`, `title`, `status`, `detail`, and `instance` are Problem Details fields; `code` is an extension published by the API. Do not include class names, stack traces, internal SQL constraints, or another actor’s information in `detail`.

### 9.2. Error mapper lives in the inbound adapter

~~~ts
// src/adapters/http/http-error-mapper.ts
type ApplicationError =
  | { code: "COURSE_FULL" }
  | { code: "DEPENDENCY_UNAVAILABLE" };

export function toHttpProblem(error: ApplicationError) {
  if (error.code === "COURSE_FULL") {
    return {
      status: 409,
      body: {
        type: "https://api.example.com/problems/course-full",
        title: "Unable to enroll in course",
        status: 409,
        code: "COURSE_FULL",
      },
    };
  }

  return {
    status: 503,
    body: {
      type: "https://api.example.com/problems/dependency-unavailable",
      title: "Service temporarily unavailable",
      status: 503,
      code: "DEPENDENCY_UNAVAILABLE",
    },
  };
}
~~~

This snippet illustrates the idea only. In a real system, use structured error types/codes; have middleware handling validation, authentication, authorization, and logging; and return 500 with a correlation ID for unrecognized errors. Never write sensitive information into the response.

## 10. Idempotency, retries, and concurrent updates

A client may resend a `POST` due to packet loss or timeout even though the server already created the Enrollment. If each retry creates a new enrollment or deducts another seat, the API is unsafe over unreliable networks.

### 10.1. Idempotency key

For creation operations with side effects, the API can support an `Idempotency-Key` header. The contract needs to specify:

- Which tenant/actor and capability scope the key applies to.
- Same key, same request: return the recorded result.
- Same key with a different payload: return a conflict error.
- How long the key is durably stored.
- How the result and business state change are atomically committed.

A header by itself does not make a request idempotent. Application/persistence must store and check the key using a concurrency-safe mechanism. If replay is not supported, publish clear semantics rather than accepting the header and ignoring it.

### 10.2. Idempotency does not replace invariants

Two clients can send two different keys for the same learner and course. A unique constraint on the **business key** is still needed to prevent duplicate enrollment. An idempotency key handles a client resending the same command; a unique constraint enforces the business rule across multiple commands.

### 10.3. Versioning and concurrency

When an API allows updating a resource, version/ETag and `If-Match` can be used to prevent a client from overwriting newer state with stale data. If the precondition does not match, return **412 Precondition Failed** per the contract. If a business conflict is not tied to an HTTP conditional request, `409` may be more appropriate.

Do not let the client send a version and blindly trust it; the adapter/database must perform the conditional update atomically.

## 11. Pagination, filtering, and sorting are part of the public contract

A list API should publish:

- Which filters are supported and their valid data types.
- The default order and allowed sort values.
- The maximum `limit`.
- How the consumer advances to the next page.
- Behavior when data changes while the consumer is paginating.

Example:

~~~http
GET /v1/enrollments?status=CONFIRMED&limit=20&cursor=eyJ...
~~~

~~~json
{
  "items": [
    {
      "enrollmentId": "enr-101",
      "courseId": "course-8",
      "status": "CONFIRMED"
    }
  ],
  "page": {
    "nextCursor": "eyJ...",
    "hasMore": true
  }
}
~~~

A cursor should be **opaque** to the client and tied to the necessary sort/filter. Use a stable ordering, such as `createdAt DESC, id DESC`, to avoid duplicates or skipped items when multiple records share the same timestamp. Do not let clients pass arbitrary SQL column names or expressions for sorting.

Offset pagination can be suitable for small datasets or jump-to-page UI, but its cost and stability degrade when data is large or changing continuously. Choose based on consumer behavior rather than defaulting to one style for every API.

## 12. Versioning and compatible changes

A public API is a contract where clients may deploy more slowly than the server. An internal change should not automatically break consumers.

### 12.1. Usually compatible when

- Adding an optional response field that older clients can ignore.
- Adding a new endpoint.
- Adding an optional query filter with a safe default.
- Adding a new error code if clients have a fallback branch for unknown errors.

### 12.2. Potentially breaking when

- Removing or renaming a field.
- Changing the data type or meaning of a field.
- Changing an enum in a way older clients cannot understand.
- Changing status codes or operation semantics.
- Changing authorization or pagination conditions without publishing it.
- Turning an optional field into a required field in an existing request.

You can version by path (`/v1`, `/v2`) or by media type/header. Choose a strategy suited to your consumer ecosystem, and publish support windows and a deprecation process. **You do not need a new version for every internal change**; design compatible contracts first.

### 12.3. Contracts and OpenAPI

OpenAPI/schemas are machine-readable documentation of endpoints, requests, responses, security schemes, status codes, and examples. You should:

- Generate from a reviewed contract or verify the contract against the implementation.
- Publish required/optional fields, nullability, formats, enums, and limits.
- Document errors and authorization, not just the happy path.
- Diff schemas in CI to detect breaking changes.
- Generate client SDKs if appropriate, but never let generated client models become Domain Entities.

## 13. APIs and user interfaces: same capability, different presentation

A web UI may need a list, total amount, and status to render a screen; a mobile app may need a smaller payload; a partner API needs paging and a stable contract. Consumers can use the same Application capabilities with separate adapters/presenters.

### 13.1. When is a BFF needed?

A BFF is appropriate when:

- Web and mobile have different aggregation or payload optimization needs.
- The UI needs to combine multiple services/read models to reduce round trips.
- An interface needs its own contract without complicating the public partner API.

A BFF should focus on **composition, formatting, and communication**. Rules such as “only cancel before the deadline” must still reside in the Use Case/Domain so all interfaces obey the same policy.

### 13.2. Do not let the API mirror the component tree

Component names such as `EnrollmentCard`, `CourseHeader`, or `DashboardTab` are not always API resources/capabilities. If endpoints are structured around UI layout, changing layout can force API changes. Design around **tasks, resources, and stable contracts**; add a BFF when the benefit is truly clear.

## 14. Security is part of API design

An API must assume callers can bypass the UI and send arbitrary requests.

- **Authentication:** verify tokens/sessions/API credentials at the inbound boundary.
- **Authorization:** check whether the actor has permission for the exact resource and action.
- **Tenant isolation:** scope queries by tenant; never trust a client-supplied `tenantId`.
- **Object-level access:** verify learner/resource ownership, not just general roles.
- **Input validation:** limit body size, ID formats, string lengths, filters, and pagination.
- **Mass assignment:** accept only allowlisted fields; do not spread the entire request body into an entity or ORM update.
- **Rate limiting:** protect login, search, and abuse-prone commands.
- **Data minimization:** responses contain only fields the consumer needs and is permitted to see.
- **Transport/secrets:** use TLS and never write tokens/secrets to logs.

An API with well-named endpoints but lacking object/tenant authorization can still allow users to read other users’ Enrollments.

## 15. Testing by boundary

No single test type proves every part of an API. Place each assertion at the layer that can prove it.

| Test type | What does it verify? | What does it typically substitute? |
| --- | --- | --- |
| Domain unit | Invariants and state transitions | Does not substitute Domain policy |
| Application unit | Use Case calls ports and handles results/errors | Fakes outbound ports |
| Controller/HTTP adapter test | Parsing, auth context, status, response mapping | Stubs Use Case or uses real Application depending on goal |
| Contract test | Request/response/schema and published semantics | Can run against real adapter and consumer contract |
| Database/Gateway integration | SQL, transactions, timeouts, response validation | Uses test DB/stub server or sandbox |
| E2E | Flow across HTTP, auth, Use Case, and dependencies | Isolated integration environment |
| Architecture test | Import dependency direction | Does not substitute behavioral tests |

### 15.1. Application unit test with fake port

~~~ts
import { it, expect } from "vitest";

type RegisterInput = {
  tenantId: string;
  learnerId: string;
  courseId: string;
  idempotencyKey: string | null;
};

type RegisterOutput = {
  enrollmentId: string;
  courseId: string;
  status: "PENDING";
  createdAt: string;
  replayed: boolean;
};

interface RegistrationTransaction {
  registerAtomically(input: RegisterInput): Promise<RegisterOutput>;
}

class RegisterLearnerUseCase {
  constructor(private readonly transaction: RegistrationTransaction) {}

  execute(input: RegisterInput) {
    return this.transaction.registerAtomically(input);
  }
}

it("passes the right actor and course into the transaction port", async () => {
  const calls: RegisterInput[] = [];
  const useCase = new RegisterLearnerUseCase({
    registerAtomically: async (command) => {
      calls.push(command);
      return {
        enrollmentId: "enr-1",
        courseId: "course-1",
        status: "PENDING",
        createdAt: "2026-12-10T08:30:00.000Z",
        replayed: false,
      };
    },
  });

  await useCase.execute({
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "request-1",
  });

  expect(calls).toEqual([{
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "request-1",
  }]);
});
~~~

This is a **minimal example** of a Use Case with a transaction port; in a real project, tests should import the actual Use Case instead of defining an illustrative class inline. The test verifies orchestration; it does not prove that the database enforces unique constraints.

### 15.2. HTTP adapter test verifying DTO and status

~~~ts
import { it, expect, vi } from "vitest";
import request from "supertest";
import express from "express";
import { registerEnrollmentController } from
  "../src/adapters/http/register-enrollment-controller";

it("translates a valid request into input and returns 201", async () => {
  const execute = vi.fn().mockResolvedValue({
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "PENDING",
    createdAt: "2026-12-10T08:30:00.000Z",
    replayed: false,
  });
  const app = express();
  app.use(express.json());
  app.use((_req, res, next) => {
    // Test-only authentication stub; do not use in production.
    res.locals.actor = {
      tenantId: "school-1",
      learnerId: "learner-1",
    };
    next();
  });
  app.post(
    "/v1/enrollments",
    registerEnrollmentController({ execute }),
  );

  const response = await request(app)
    .post("/v1/enrollments")
    .set("Idempotency-Key", "request-1")
    .send({ courseId: "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201" });

  expect(response.status).toBe(201);
  expect(response.body).toEqual({
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "PENDING",
    createdAt: "2026-12-10T08:30:00.000Z",
  });
  expect(execute).toHaveBeenCalledWith({
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "4b3f6e1a-9f80-4e2a-a02d-3a9b19e3c201",
    idempotencyKey: "request-1",
  });
});
~~~

Because this test stubs the authentication context, it **does not prove real token verification**. It checks that the adapter forwards authenticated data to the Use Case and builds a response conforming to the contract.

### 15.3. Validation test ensuring invalid input does not call the Use Case

~~~ts
it("rejects an invalid courseId before calling the Use Case", async () => {
  const execute = vi.fn();
  const app = express();
  app.use(express.json());
  app.use((_req, res, next) => {
    res.locals.actor = {
      tenantId: "school-1",
      learnerId: "learner-1",
    };
    next();
  });
  app.post(
    "/v1/enrollments",
    registerEnrollmentController({ execute }),
  );
  app.use((error: unknown, _req: unknown, res: any, _next: unknown) => {
    res.status(400).json({ code: "INVALID_REQUEST" });
  });

  const response = await request(app)
    .post("/v1/enrollments")
    .send({ courseId: "not-a-uuid" });

  expect(response.status).toBe(400);
  expect(execute).not.toHaveBeenCalled();
});
~~~

### 15.4. Mandatory integration tests for data and concurrency

For course enrollment, test against a real test database to verify:

- Two requests for the same learner/course do not create two Enrollments.
- When two learners race for the last seat, only one is enrolled.
- Another tenant cannot read the resource.
- Unique constraints and transaction rollbacks work on the deployed database engine.
- Idempotency key replay returns consistent results without deducting a seat a second time.

Do not use an in-memory fake to claim you have tested PostgreSQL ACID properties, locking, or constraints.

## 16. Common anti-patterns in API design

| Mistake | Problem | Remedy |
| --- | --- | --- |
| Naming endpoints after Use Case/class names | Public contract depends on internal code | Name after resources/capabilities |
| Using the request body as a Domain Entity | Clients can send internal fields or unauthorized states | Allowlisted Request DTO and mapping |
| Trusting `tenantId`/`learnerId` from the client | Risk of cross-tenant/object access | Obtain actor from verified auth context |
| Controller computes seat count and writes to DB | Bypasses policies and concurrency controls | Use Case/Domain + transaction adapter |
| Returning ORM rows or Domain Entities directly | Leaks fields, couples API to persistence/domain | Presenter/Response DTO |
| Returning 200 with `success=false` for every error | Hard for clients to retry and cache with proper semantics | Consistent HTTP status and error contract |
| Retrying POST without idempotency | Can cause duplicate side effects | Idempotency contract + persistence |
| Adding a required field to an existing request | Breaking change for older clients | Versioning or compatible design |
| API mirrors the UI component tree | UI changes force API changes | Stable resources/capabilities, BFF when needed |
| Testing only the happy path | Misses auth, conflicts, timeouts, validation errors | Boundary-based test matrix |

## 17. A reviewable API design process

1. **Document actors and jobs:** who calls, on whose behalf, goal, and context.
2. **Write acceptance criteria:** success, rejection, errors, and data permissions.
3. **Identify Application capabilities:** which actions need orchestration and which policies apply.
4. **Choose resources/operations:** method, path, query, request/response, and status codes.
5. **Design data boundaries:** Request DTO, Application input/output, Domain model, and presenter.
6. **Define security:** authentication, authorization, tenant/object scoping, rate limits, and allowed response data.
7. **Define reliability:** idempotency, pagination, concurrency, timeouts, and retries.
8. **Publish the contract:** OpenAPI, examples, error schemas, compatibility/deprecation.
9. **Write layered tests:** unit, HTTP adapter, contract, integration, security, and architecture.
10. **Review with consumers:** confirm consumers can complete their jobs without understanding application internals.

## 18. API and UI boundary review checklist

- [ ] API originates from clear actors, customer journeys, and acceptance criteria.
- [ ] Endpoints represent stable resources/capabilities, not classes or UI components.
- [ ] HTTP controller acts as an inbound adapter translating requests into Application input.
- [ ] Request DTOs are allowlisted and validated at runtime.
- [ ] Actor/tenant come from a verified authentication boundary; self-asserted client data is never trusted.
- [ ] Application/Domain do not import HTTP frameworks, JSON schemas, or status codes.
- [ ] Business rules do not live in controllers, BFFs, or presenters.
- [ ] Response DTOs expose only permitted fields, never raw ORM/Domain objects.
- [ ] Error contract has stable statuses/codes and does not leak stack traces/SQL/secrets.
- [ ] Clear semantics exist for pagination, sorting, idempotency, and concurrency where needed.
- [ ] Breaking changes are managed via versioning/deprecation and contract checks.
- [ ] OpenAPI documents errors, security, and input/output limits as well.
- [ ] Appropriate unit, adapter, contract, and integration tests cover each guarantee.
- [ ] Tenant/object authorization and non-leakage between actors are tested.

## 19. Practical exercise

A learning platform has web and mobile interfaces. Learners want to browse courses, enroll, view status, and cancel before the deadline. The system currently has a single endpoint that accepts the entire form:

~~~json
{
  "action": "register",
  "learnerId": "learner-1",
  "tenantId": "school-1",
  "courseId": "course-1",
  "status": "CONFIRMED",
  "availableSeats": 0
}
~~~

**Requirements:**

1. Analyze actors, consumers, goals, and acceptance criteria for the four journeys.
2. Identify which fields the client must not decide or send as a source of truth; explain why.
3. Design the API capabilities for listing courses, registering, viewing an enrollment, and canceling.
4. Separate Request DTO, Application Input/Output, Domain Entity, and Response DTO.
5. Write a controller that passes the authenticated actor and request DTO into the Use Case input.
6. Design error mapping for invalid input, unauthenticated, forbidden, not found, course full, duplicate request, and dependency unavailable.
7. Propose idempotency semantics for `POST` register; distinguish idempotency keys from unique business constraints.
8. Choose cursor or offset pagination for enrollment history; define stable ordering.
9. Design how to add a response field without breaking old clients; give an example of a change that requires a new version.
10. Write an Application unit test, an HTTP adapter test, and a database integration test for races/tenant isolation.
11. Evaluate whether a separate BFF is needed for web/mobile; identify which logic must still stay in Use Case/Domain.

**Self-assessment hints:** The API must express consumer needs; `learnerId`, `tenantId`, `status`, and `availableSeats` must never be trusted from a form as sources of decision. The Use Case enforces policy; the controller only translates protocol; the presenter controls the response. Unit tests with fakes do not substitute integration tests for constraints and concurrency.

## 20. Summary

**Designing APIs from customer needs** starts with actors, jobs, acceptance criteria, and permitted data. Those needs are mapped onto Application capabilities; HTTP/GraphQL/UI adapters only translate protocols and representations. Request DTOs, Application input/output, Domain Entities, and Response DTOs each have their own boundaries so the public contract can evolve without coupling business policy to frameworks or storage schemas.

A durable API has intuitive resources and operations, actor/tenant authorization, clear error semantics, appropriate pagination/idempotency/concurrency, and a published versioning process. Testing must span each boundary: unit tests protect policy, adapter/contract tests protect protocol, and integration tests protect data and concurrency. In this way, multiple interfaces and consumers can share the same application capabilities while preserving the **Dependency Rule** and business consistency.
