# Receiving Requests and Translating Protocol Data into Use Case Inputs

## 1. The Role of a Controller in Clean Architecture

A course enrollment request can enter a system through HTTP, a message queue, a command-line interface, or a scheduled job. Each channel represents data differently: HTTP has URLs, headers, bodies, and status codes; a command line has arguments and exit codes; a queue has message envelopes and acknowledgment mechanisms. Even so, **the rule for who is allowed to enroll in which course** should not depend on the channel that received the request.

In Clean Architecture, **a Controller is an inbound adapter** belonging to the Interface Adapters layer. It receives data from an external protocol, converts that data into an **input model owned by the Application layer**, and then invokes the use case's **input port**. A Controller is not the place to implement business policies or query the database.

For example, when a learner sends an HTTP POST request to enroll in a course:

1. The web framework receives the request and triggers the route.
2. The authentication mechanism verifies the session/token and produces a trusted identity context.
3. The Controller reads `courseId` from the route, `studyNote` from the body, and the idempotency key from the header.
4. The Controller validates the data shape, normalizes it according to the API contract, and constructs `EnrollLearnerInput`.
5. The Controller calls `EnrollLearner.execute(input)` through the input port.
6. The Controller or presenter converts `EnrollLearnerOutput` into an appropriate HTTP response.

The application workflow and the Domain do not need to know that those fields previously lived in `req.params`, `req.body`, or `req.headers`.

**After this lesson, readers will be able to:**

- Distinguish the responsibilities of the Controller, authentication middleware, Use Case, Entity, Presenter, and repository adapter.
- Build an explicit mapping from HTTP path, query, header, body, and verified identity to a pure input model.
- Validate untrusted data at runtime, prevent overposting, and avoid reading roles/permissions from client-asserted payloads.
- Keep controllers thin yet sufficiently responsible, avoiding turning use cases into objects coupled to Express/NestJS.
- Write unit/adapter tests to verify mapping, protocol errors, and dependency direction.

## 2. The Boundary Between Controller and Use Case

### 2.1. Placing Responsibilities Correctly

| Task to Perform | Primary Responsible Component | Explanation |
| --- | --- | --- |
| Routing `POST /courses/:courseId/enrollments` | Router / framework | Decides which endpoint triggers the controller |
| Parsing JSON, limiting request size | Middleware / HTTP framework | Protocol concerns and resource protection |
| Verifying token signature or session | Authentication boundary / middleware | Must not trust unverified tokens |
| Reading and validating `courseId` in the URL | Controller | Converts protocol data into an identifier with a valid format |
| Validating the schema of `studyNote` | Controller / input mapper | Prevents extra fields, wrong types, or oversized payloads |
| Retrieving verified `learnerId` and `tenantId` | Controller from trusted context | Do not accept this identity from the request body |
| Deciding whether the learner has permission to enroll | Use Case / appropriate policy | Access rules and application policies |
| Deciding whether the course is still open for enrollment | Domain Entity / policy | Business invariant independent of HTTP |
| Checking tenant and reading the course | Use Case via port; adapter implements query | Protects data access boundaries |
| Creating a unique record | Repository port + persistence adapter | Application contract, transaction, and unique constraint |
| Choosing HTTP 201/200/404/409 | HTTP presenter / error mapper | Protocol-specific result presentation details |
| Initializing Express, database adapter, Use Case | Composition root | Manages implementations and resource lifecycles |

Do not go to the extreme of claiming a controller may only have a single line calling a Use Case. A controller still needs to handle things **belonging to the HTTP contract**: validating route params, body, headers, content type, data shape, authentication context, and response mapping. What must be protected is that the controller **does not own** domain formulas or invariants.

### 2.2. Source Code Dependency Diagram

In the diagram below, an arrow **A → B** represents **source code A depends on B**, not the runtime call order.

~~~mermaid
flowchart TB
  subgraph OUTER["Interface Adapters / Frameworks"]
    ROUTE["Express Router"]
    CONTROLLER["Enroll HTTP Controller"]
    PRESENTER["HTTP Response Mapper"]
    DB["Database Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APPLICATION["Application"]
    INPUT["EnrollLearner Input Port"]
    UC["EnrollLearner Use Case"]
    PORTS["CourseReader / EnrollmentWriter Ports"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["Course Entity"]
    NOTE["EnrollmentNote Policy"]
  end
  ROUTE --> CONTROLLER
  CONTROLLER --> INPUT
  CONTROLLER --> PRESENTER
  UC --> INPUT
  UC --> PORTS
  UC --> COURSE
  UC --> NOTE
  DB --> PORTS
  DB --> COURSE
  ROOT --> ROUTE
  ROOT --> CONTROLLER
  ROOT --> UC
  ROOT --> DB
~~~

**Dependency Rule:** The Controller may import the input port in Application, but Application must not import the Controller, Express Request, or HTTP Response. The persistence adapter knows the inner ports; the Use Case does not import Prisma Client. The Composition Root sits in the outer layer, wiring implementations together and managing technical lifecycles.

When the Controller calls the input port, the executing object may be a concrete Use Case injected from the composition root. **Runtime call direction** does not invert **source code dependency direction**.

## 3. HTTP Data Sources to Distinguish

A request may contain the same semantic concept in multiple locations; an API must designate **one authoritative source** for each field.

| Location | Example | Appropriate Content | Trust Level |
| --- | --- | --- | --- |
| URL path | `/courses/COURSE_ID/enrollments` | Target object or resource being acted upon | Client-controlled; must validate and authorize |
| Query string | `?includeDetails=true` | Filtering, pagination, display, query options | Client-controlled |
| Request body | `{ "studyNote": "..." }` | Input data permitted for the operation | Client-controlled; must validate at runtime |
| Header | `Idempotency-Key: enroll-key-12345` | Protocol metadata, request deduplication per contract | Client-controlled; not proof of identity |
| Cookie / Authorization | Cookie or Bearer token | Credentials used for authentication | Trusted only after server verification |
| Verified auth context | `learnerId`, `tenantId` | Identity and scope verified by auth boundary | Trusted within the authentication contract |
| Server-derived data | Server time, current record | Data determined by the backend | Depends on data source and consistency policy |

For example, a client sends `learnerId = "admin"` or `tenantId = "other-school"` in JSON. The Controller **must not** treat that as an authenticated identity. It must obtain the actor from the server-verified context; the Use Case continues checking whether that person has permission for the target resource.

**Authentication** answers “who is sending the request?”. **Authorization** answers “is that person permitted to perform this action on this resource?”. Being logged in is not sufficient proof that a learner is allowed to modify or enroll in resources of every organization.

### 3.1. Do Not Let Protocol Data Leak Inside

An inappropriate example:

~~~ts
// WRONG example: The Use Case has to know Express.
import type { Request, Response } from "express";

export class EnrollLearner {
  async execute(req: Request, res: Response): Promise<void> {
    const courseId = req.params.courseId;
    const learnerId = req.body.learnerId;
    // Business orchestration, returning res.status(...), ORM queries...
  }
}
~~~

The Use Case becomes difficult to invoke via CLI, queue, or pure tests; moreover, reading `learnerId` from the body can cause the server to trust a self-asserted client identity. **The right design** is for the controller to construct a pure application data structure without passing `Request` or `Response` into the use case.

## 4. Running Scenario: Learner Enrolls in a Course

Let us build a hypothetical HTTP API:

~~~http
POST /courses/11111111-1111-4111-8111-111111111111/enrollments
Authorization: Bearer <access-token>
Idempotency-Key: enroll-key-123456789
Content-Type: application/json

{
  "studyNote": "Want to learn architecture fundamentals."
}
~~~

Example rules:

1. The actor must be an authenticated learner; subject ID and tenant ID come from the verified auth boundary.
2. Course ID is in the URL as a valid UUID; do not accept another `courseId` from the body.
3. The body only allows an optional `studyNote` field, at most 200 characters after trimming.
4. The `Idempotency-Key` header must follow the specified format; the key is neither a password nor an authentication token.
5. The course must belong to the tenant scope and still be open for enrollment.
6. A learner may have only one enrollment per course within the organization; persistence must be safe under concurrent requests.
7. The application result contains no HTTP codes; the HTTP adapter chooses the representation.

**Scope of this lesson:** describes the input boundary and basic coordination. Other requirements such as payment, prerequisites, capacity, staff enrolling on behalf of learners, or rate limiting are defined in separate use cases/policies when present in product specifications.

## 5. Defining the Input Port and Pure Data in Application

The input model is an **application contract**, not an HTTP DTO. For instance, Application needs the actor, course ID, normalized note, and idempotency key:

~~~ts
// src/application/enroll-learner.ts
import { EnrollmentNote } from "../domain/enrollment-note";
import type { Course } from "../domain/course";

export type AuthenticatedLearner = Readonly<{
  learnerId: string;
  tenantId: string;
}>;

export type EnrollLearnerInput = Readonly<{
  actor: AuthenticatedLearner;
  courseId: string;
  studyNote?: string;
  idempotencyKey: string;
}>;

export type EnrollLearnerOutput = Readonly<{
  outcome: "CREATED" | "ALREADY_ENROLLED";
  enrollmentId: string;
  status: "PENDING" | "CONFIRMED";
}>;

export interface EnrollLearnerInputPort {
  execute(input: EnrollLearnerInput): Promise<EnrollLearnerOutput>;
}

export interface CourseReader {
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<Course | null>;
}

export interface EnrollmentWriter {
  /**
   * At most one enrollment per (tenantId, learnerId, courseId).
   * The same idempotencyKey within the right actor + operation scope
   * and with the same payload must produce no additional side effects.
   */
  reserveUnique(input: {
    tenantId: string;
    learnerId: string;
    courseId: string;
    studyNote: string | null;
    idempotencyKey: string;
  }): Promise<EnrollLearnerOutput>;
}
~~~

Names such as **CourseReader** and **EnrollmentWriter** are Application output ports; they make no mention of Prisma or any SDK. The input port allows an HTTP controller, CLI adapter, or message handler to trigger the same enrollment workflow.

### 5.1. Domain Enforces Policies, Not HTTP Checks

~~~ts
// src/domain/course.ts
export class DomainFailure extends Error {
  constructor(
    public readonly code: "INVALID_COURSE" | "COURSE_CLOSED" |
      "INVALID_NOTE",
  ) {
    super(code);
    this.name = "DomainFailure";
  }
}

export class Course {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    private readonly registrationOpen: boolean,
  ) {
    if (!id.trim() || !tenantId.trim()) {
      throw new DomainFailure("INVALID_COURSE");
    }
  }

  assertEnrollmentOpen(): void {
    if (!this.registrationOpen) {
      throw new DomainFailure("COURSE_CLOSED");
    }
  }
}
~~~

~~~ts
// src/domain/enrollment-note.ts
import { DomainFailure } from "./course";

export class EnrollmentNote {
  private constructor(public readonly value: string | null) {}

  static from(value?: string): EnrollmentNote {
    if (value === undefined) return new EnrollmentNote(null);
    if (typeof value !== "string") {
      throw new DomainFailure("INVALID_NOTE");
    }
    const normalized = value.trim();
    if (normalized.length > 200) {
      throw new DomainFailure("INVALID_NOTE");
    }
    return new EnrollmentNote(normalized || null);
  }
}
~~~

The HTTP adapter checks protocol and formatting; the Domain still enforces the invariants **course open for enrollment** and **note length limit** so other input adapters cannot accidentally bypass the rules.

### 5.2. Use Case Orchestrates and Enforces Tenant Authorization

~~~ts
// Addition to src/application/enroll-learner.ts
export class EnrollmentApplicationFailure extends Error {
  constructor(
    public readonly code: "INVALID_INPUT" | "COURSE_NOT_FOUND",
  ) {
    super(code);
    this.name = "EnrollmentApplicationFailure";
  }
}

export class EnrollLearner implements EnrollLearnerInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(input: EnrollLearnerInput): Promise<EnrollLearnerOutput> {
    if (
      !input || !input.actor ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim() ||
      typeof input.idempotencyKey !== "string" ||
      !input.idempotencyKey.trim()
    ) {
      throw new EnrollmentApplicationFailure("INVALID_INPUT");
    }

    const course = await this.courses.findForTenant(
      input.courseId,
      input.actor.tenantId,
    );
    // Do not leak the existence of a course belonging to another tenant.
    if (!course || course.tenantId !== input.actor.tenantId) {
      throw new EnrollmentApplicationFailure("COURSE_NOT_FOUND");
    }

    course.assertEnrollmentOpen();
    const studyNote = EnrollmentNote.from(input.studyNote);
    return this.enrollments.reserveUnique({
      tenantId: input.actor.tenantId,
      learnerId: input.actor.learnerId,
      courseId: course.id,
      studyNote: studyNote.value,
      idempotencyKey: input.idempotencyKey,
    });
  }
}
~~~

The Use Case does not care whether `courseId` came from a URL or a CLI option, or whether `idempotencyKey` came from a header or a message ID. It only knows the semantics of the input model and ports. At runtime, the persistence adapter **must fulfill** the uniqueness and idempotency guarantees; declaring an interface does not replace unique constraints, transactions, payload replay checks, or concurrency tests.

**Security note:** a client-supplied `Idempotency-Key` must be **partitioned by user/tenant/action** and bound to a payload fingerprint per the contract. One actor must not be allowed to guess another actor's key and read back their data. The key does not prove identity and cannot replace a token/session.

## 6. Controller Maps HTTP Request to Input Model

In the example, Express is a library in the outer layer. Zod is used for runtime input validation and does not appear in Domain or Use Case. Token/session authentication is performed by **configured middleware** before the controller.

### 6.1. Declaring HTTP Schemas

~~~ts
// src/adapters/http/enroll-schemas.ts
import { z } from "zod";

export const EnrollPathSchema = z.object({
  courseId: z.string().uuid(),
}).strict();

export const EnrollBodySchema = z.object({
  studyNote: z.string().trim().max(200).optional(),
}).strict();

export const IdempotencyHeaderSchema = z
  .string()
  .min(12)
  .max(80)
  .regex(/^[A-Za-z0-9_-]+$/);
~~~

- **Path schema** accepts a UUID for `courseId`; whether a UUID exists or belongs to a given tenant is determined afterward via the Use Case.
- **Body schema** only accepts `studyNote`; extra fields such as `role`, `tenantId`, `learnerId`, `registrationStatus`, or `amountVnd` will be rejected.
- **Header schema** validates the key format. Length, character set, and whether the key is mandatory are API contract decisions of this example, not fixed rules for every HTTP API.
- **Runtime schema** protects real data. A TypeScript interface or type cast does not automatically strip extra fields from parsed JSON.

At route bootstrap, configure the JSON parser with an appropriate payload limit (e.g., a few KB for this small body), handle malformed JSON errors, enforce request timeouts, and check `Content-Type` per contract. Such parser errors can occur **before the controller runs**; framework error middleware must return controlled responses.

### 6.2. Trust Only Verified Identity

The Controller may receive identity from `res.locals`, but **the source that produces the identity must actually verify** the session or token. Checking that an object has `subjectId` and `tenantId` fields is merely a **shape check**, not signature verification!

~~~ts
// src/adapters/http/verified-identity.ts
export type VerifiedIdentity = Readonly<{
  subjectId: string;
  tenantId: string;
}>;

export function hasIdentityShape(value: unknown):
  value is VerifiedIdentity {
  if (!value || typeof value !== "object") return false;
  const data = value as Record<string, unknown>;
  return typeof data.subjectId === "string" &&
    data.subjectId.trim().length > 0 &&
    typeof data.tenantId === "string" &&
    data.tenantId.trim().length > 0;
}
~~~

**Precondition for use:** only call `hasIdentityShape` on a value placed into context by **verified authentication middleware**. If a controller reads from `req.headers["x-user-id"]` or decodes an unverified JWT and passes it through the function above, that remains an identity spoofing vulnerability.

### 6.3. Thin Controller with Explicit Mapping

~~~ts
// src/adapters/http/enroll-controller.ts
import type { Request, Response, NextFunction } from "express";
import type {
  EnrollLearnerInputPort,
} from "../../application/enroll-learner";
import {
  EnrollPathSchema,
  EnrollBodySchema,
  IdempotencyHeaderSchema,
} from "./enroll-schemas";
import { hasIdentityShape } from "./verified-identity";

export function enrollController(useCase: EnrollLearnerInputPort) {
  return async (req: Request, res: Response, next: NextFunction) => {
    // res.locals.identity is set only by authenticated middleware,
    // never read from arbitrary client-supplied headers.
    const identity: unknown = res.locals.identity;
    if (!hasIdentityShape(identity)) {
      res.status(401).json({ code: "UNAUTHENTICATED" });
      return;
    }

    const path = EnrollPathSchema.safeParse(req.params);
    const body = EnrollBodySchema.safeParse(req.body ?? {});
    const key = IdempotencyHeaderSchema.safeParse(
      req.get("Idempotency-Key"),
    );

    if (!path.success || !body.success || !key.success) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({
        actor: {
          learnerId: identity.subjectId,
          tenantId: identity.tenantId,
        },
        courseId: path.data.courseId,
        studyNote: body.data.studyNote,
        idempotencyKey: key.data,
      });

      // HTTP presentation at the boundary: Use Case does not return status codes.
      const status = result.outcome === "CREATED" ? 201 : 200;
      res.status(status).json({
        enrollmentId: result.enrollmentId,
        status: result.status,
        outcome: result.outcome,
      });
    } catch (error) {
      next(error);
    }
  };
}
~~~

The Controller has no Prisma Client, does not call a payment SDK, and does not decide business enrollment state. It only validates and **constructs a new object** containing the data the Use Case actually needs.

**Why not use spread?** If you write `useCase.execute({ ...req.body, ...req.params })`, a client can inject `role`, `tenantId`, `paid`, or `status`. Even if the current Use Case does not read them, forwarding excessive data makes the contract hard to review and invites mass assignment bugs when features are added later.

**Why not blindly return the entire result?** When an API's public contract differs from the output model, the controller or presenter must explicitly enumerate allowed fields. In this example, the response is built explicitly from `enrollmentId`, `status`, and `outcome`; it does not serialize an ORM row or an Entity holding sensitive attributes.

### 6.4. Mapping Across Five Data Sources

| Value Passed to Use Case | HTTP Source | Transformation in Controller | What the Use Case Continues to Control |
| --- | --- | --- | --- |
| `actor.learnerId` | `res.locals.identity.subjectId` | Read from verified context | Actor's permission to perform the action |
| `actor.tenantId` | `res.locals.identity.tenantId` | Read from verified context | Tenant scope of the course and write command |
| `courseId` | `req.params.courseId` | Validate UUID, normalize if API specifies | Existence, state, and access rights on the course |
| `studyNote` | `req.body.studyNote` | Runtime parse, trim, max length | Domain/`EnrollmentNote` invariants |
| `idempotencyKey` | `Idempotency-Key` header | Validate format and presence | Actor scope, payload matching, retry semantics |

Some APIs take values from query strings or authenticated cookies; the principle remains identical: **the Controller translates protocol data into Use Case language**, while policy decisions stay inside.

## 7. Error Handling: Controllers Should Not Decide Every Rule

Errors can happen in three zones:

1. **Protocol/validation:** malformed JSON, invalid UUID, missing header, unexpected body fields. The Controller or HTTP middleware returns an appropriate 400 error.
2. **Business/application:** course not found, course closed, actor unauthorized, already enrolled. The Use Case/Domain produces a meaningful result or error code without mentioning HTTP.
3. **Infrastructure:** database timeout, lost connection, integration failure. The adapter classifies errors according to the contract; the error presenter turns them into safe responses without exposing technical details.

### 7.1. Error Mapping Table at the HTTP Boundary

| Inner Outcome | Possible HTTP Response | Notes |
| --- | --- | --- |
| Input fails schema or missing required header | `400 INVALID_INPUT` | Do not echo the raw faulty payload |
| Unauthenticated | `401 UNAUTHENTICATED` | Do not return token or session info |
| Unauthorized for action | `403 FORBIDDEN` or `404` per policy | Consider avoiding leaking resource existence |
| Course not found in tenant | `404 COURSE_NOT_FOUND` | Do not leak other tenant names |
| Course closed | `409 COURSE_CLOSED` (example) | This is a policy error, not a JSON error |
| Enrollment already exists | `200 ALREADY_ENROLLED` in example API | Avoid creating duplicates on retry |
| Transient DB failure | `503 SERVICE_UNAVAILABLE` or `500` | Do not return SQL, stack trace, or credentials |
| Unexpected error | `500 INTERNAL_ERROR` | Logs must be scrubbed of sensitive data |

Choosing `409` or `422` for a business violation is an **API contract decision**; there is no single status code universally right for every system. The Domain only needs to express the condition “course closed” and should not throw an error named `HTTP_CONFLICT`.

### 7.2. Sample Error Mapping Placed in the HTTP Layer

~~~ts
// src/adapters/http/enroll-error-middleware.ts
import type {
  ErrorRequestHandler,
} from "express";
import { EnrollmentApplicationFailure } from
  "../../application/enroll-learner";
import { DomainFailure } from "../../domain/course";

export const enrollErrorMiddleware: ErrorRequestHandler =
  (error: unknown, _req, res, _next) => {
    if (error instanceof EnrollmentApplicationFailure) {
      const status = error.code === "COURSE_NOT_FOUND" ? 404 : 400;
      res.status(status).json({ code: error.code });
      return;
    }
    if (error instanceof DomainFailure &&
        error.code === "COURSE_CLOSED") {
      res.status(409).json({ code: "COURSE_CLOSED" });
      return;
    }

    // Database/integration errors should be classified separately in the adapter;
    // never return raw exception objects to the client.
    res.status(500).json({ code: "INTERNAL_ERROR" });
  };
~~~

This is an abridged error mapper; in real usage you must define retryable/unavailable adapter errors, handle JSON parser errors, track correlation IDs, and avoid double-sending after headers have been sent. Error monitoring should record sanitized metadata rather than logging full request bodies, `Authorization` headers, or sensitive personal data.

## 8. Route Configuration and Composition Root

The Composition Root is where concrete implementations are chosen for ports, controllers are assembled, and technical resources are managed. The Controller can hold a reference to an injected **input port** without calling a service locator or instantiating Prisma Client itself.

~~~ts
// src/bootstrap/app.ts — wiring example with imports omitted.
const prisma = new PrismaClient();
const courses = new PrismaCourseReader(prisma);
const enrollmentWriter = new PrismaEnrollmentWriter(prisma);
const useCase = new EnrollLearner(courses, enrollmentWriter);

const app = express();
app.use(express.json({ limit: "8kb" }));
app.post(
  "/courses/:courseId/enrollments",
  verifiedAuthMiddleware, // real token/session verification middleware
  enrollController(useCase),
);
app.use(enrollErrorMiddleware);

// Bootstrap also manages Prisma connection shutdown.
~~~

The illustrative code omits implementations of Prisma adapters or `verifiedAuthMiddleware`; those belong to other boundaries. Real wiring must use implementations that fulfill Application contracts with appropriate authentication and tenant scoping policies.

**Key takeaway:** if you swap Express for another HTTP framework, the new Controller may change how it reads requests and builds responses, yet **`EnrollLearnerInput` and the `EnrollLearner` Use Case can remain unchanged**. If you replace Prisma with another database, swap the persistence adapter—do not modify the Controller or Domain just because SQL changed.

## 9. Input Boundary Is Not Synonymous with HTTP

An **input port** describes a capability the application provides. A **Controller** describes one way of translating a specific protocol into that capability.

### 9.1. CLI Adapter Using the Same Input Port

~~~ts
// src/adapters/cli/enroll-command.ts — illustrative example.
import type {
  EnrollLearnerInputPort,
} from "../../application/enroll-learner";

export async function enrollFromCli(
  useCase: EnrollLearnerInputPort,
  args: {
    learnerId: string;
    tenantId: string;
    courseId: string;
    studyNote?: string;
    requestKey: string;
  },
) {
  // CLI is used by an appropriately authorized process.
  // Do not blindly trust these IDs if the CLI user is unauthenticated.
  const result = await useCase.execute({
    actor: { learnerId: args.learnerId, tenantId: args.tenantId },
    courseId: args.courseId,
    studyNote: args.studyNote,
    idempotencyKey: args.requestKey,
  });
  return result.outcome === "CREATED"
    ? "Enrollment succeeded: " + result.enrollmentId
    : "Already enrolled: " + result.enrollmentId;
}
~~~

The CLI adapter does not fabricate a fake HTTP request just to invoke the Use Case. It converts CLI data into the same input model. If a CLI task is admin-only, privileges must be verified at the operational boundary and appropriate Use Case—never treat typed arguments as a trusted identity.

### 9.2. A Message Consumer Is Another Inbound Adapter

A consumer might receive an **`enrollment.requested`** event containing event ID, learner ID, tenant ID, and course ID. It validates the message schema, authenticates the event producer, maps event ID to idempotency key, and calls the input port. ACK/NACK, retry, dead-lettering, and message ordering belong to the adapter/transport.

Do not put a RabbitMQ delivery tag or Kafka offset into a Domain Entity. A redelivered request caused by retry must also not create a second enrollment; the persistence/idempotency contract must guarantee that.

Sharing a single Use Case has limits: if a message consumer performs **a different business goal** (such as staff-initiated enrollment by administrative decision), it requires a corresponding input port/use case—do not widen permissions on `EnrollLearner` merely to reuse code.

## 10. Overload Protection and Data Defense at the Controller

The Controller is one of the first points of contact with untrusted input, though it cannot replace other defensive layers on its own.

### 10.1. Keep Input Contracts Narrow

- Accept only body fields that are genuinely allowed: in this example, only `studyNote`.
- Reject unknown fields such as `learnerId`, `tenantId`, `paid`, `role`, or `status`; never deep-merge/spread directly into Domain/ORM.
- Enforce JSON body size limits, string lengths, and ID/header formats at the HTTP layer.
- Distinguish absent fields, `null`, and empty strings according to the API contract: for example, absent `studyNote` and empty string normalize in Domain to a `null` note, while `studyNote = null` is rejected by the schema.
- Restrict `Content-Type` and body parsing behavior. Avoid treating `text/html`, `multipart`, or `form-urlencoded` data as JSON when the API does not support them.

### 10.2. Do Not Confuse Validation with Authorization

A well-formed UUID does **not** prove the actor is allowed to access that course. A valid header key does **not** prove permission. Even after the Controller runs authentication middleware, the Use Case should verify object/tenant scope appropriate for the action.

If the system has distinct roles such as `STAFF` or `ADMIN`, role information must come from a **verified authentication/authorization context** and corresponding Use Case; clients cannot grant themselves privileges by sending `role = ADMIN` in the body.

### 10.3. Additional Controls

| Concern | Where to Enforce |
| --- | --- |
| Oversized body, malformed JSON, wrong content type | HTTP parser, middleware, and Controller |
| Brute force, excessive API call rates | Gateway/rate limiter per policy |
| Forged requests reusing session/cookie | CSRF protection when using cookie-based auth |
| Invalid signature, expired token, wrong issuer/audience | Authentication middleware |
| Enrolling in another tenant's course | Application + scoped repository |
| Concurrent enrollment, duplicate requests | Persistence contract, DB constraint/transaction |
| Personal data leaked into logs | Logging middleware, redaction, audit policy |
| HTML/script inside notes when rendered | Contextual output encoding in presenter/view |

Do not cram all of these requirements into a thousand-line Controller. Controls can be split into small middleware, runtime schemas, input mappers, Use Cases, Domain policies, and persistence adapters; **clear boundaries** matter more than putting everything in one class.

## 11. Testing the Controller Independently of the ORM

A well-designed Controller can be tested with a fake input port without booting Prisma or using a real database. The goal of the test is to verify **mapping** and **protocol behavior**.

### 11.1. Testing Routes with Express + Supertest and a Fake Input Port

~~~ts
// tests/enroll-controller.test.ts — example using Vitest + Supertest.
import express from "express";
import request from "supertest";
import { describe, it, expect } from "vitest";
import type {
  EnrollLearnerInput,
  EnrollLearnerInputPort,
} from "../src/application/enroll-learner";
import { enrollController } from
  "../src/adapters/http/enroll-controller";

const COURSE_ID = "11111111-1111-4111-8111-111111111111";

function makeApp(
  useCase: EnrollLearnerInputPort,
  authenticated = true,
) {
  const app = express();
  app.use(express.json());
  if (authenticated) {
    // Authenticated fixture for TEST only,
    // not production authentication middleware.
    app.use((_req, res, next) => {
      res.locals.identity = {
        subjectId: "learner-1",
        tenantId: "school-1",
      };
      next();
    });
  }
  app.post("/courses/:courseId/enrollments", enrollController(useCase));
  return app;
}

describe("Enroll HTTP Controller", () => {
  it("maps path, body, header, and verified identity", async () => {
    const inputs: EnrollLearnerInput[] = [];
    const fake: EnrollLearnerInputPort = {
      execute: async (input) => {
        inputs.push(input);
        return {
          outcome: "CREATED",
          enrollmentId: "enr-1",
          status: "PENDING",
        };
      },
    };

    const response = await request(makeApp(fake))
      .post("/courses/" + COURSE_ID + "/enrollments")
      .set("Idempotency-Key", "enroll-key-123456789")
      .send({ studyNote: "  Learn architecture  " });

    expect(response.status).toBe(201);
    expect(response.body).toEqual({
      enrollmentId: "enr-1",
      status: "PENDING",
      outcome: "CREATED",
    });
    expect(inputs).toEqual([{
      actor: { learnerId: "learner-1", tenantId: "school-1" },
      courseId: COURSE_ID,
      studyNote: "Learn architecture",
      idempotencyKey: "enroll-key-123456789",
    }]);
  });

  it("rejects client-added fields without calling Use Case", async () => {
    let called = false;
    const fake: EnrollLearnerInputPort = {
      execute: async () => {
        called = true;
        throw new Error("SHOULD_NOT_BE_CALLED");
      },
    };
    const response = await request(makeApp(fake))
      .post("/courses/" + COURSE_ID + "/enrollments")
      .set("Idempotency-Key", "enroll-key-123456789")
      .send({ learnerId: "admin", role: "ADMIN" });

    expect(response.status).toBe(400);
    expect(response.body).toEqual({ code: "INVALID_INPUT" });
    expect(called).toBe(false);
  });

  it("blocks request when authentication context is missing", async () => {
    let called = false;
    const fake: EnrollLearnerInputPort = {
      execute: async () => {
        called = true;
        throw new Error("SHOULD_NOT_BE_CALLED");
      },
    };
    const response = await request(makeApp(fake, false))
      .post("/courses/" + COURSE_ID + "/enrollments")
      .set("Idempotency-Key", "enroll-key-123456789")
      .send({});

    expect(response.status).toBe(401);
    expect(called).toBe(false);
  });
});
~~~

These tests verify mapping from an HTTP request to an application input. They do not prove that production auth middleware verifies token signatures; that requires integration tests with the real auth mechanism.

### 11.2. Required Test Matrix

| Case | Expected Outcome | Is Use Case Called? |
| --- | --- | --- |
| Valid request, authenticated actor | Maps input accurately, 201/200 response | Yes, exactly once |
| Body includes extra `role`/`tenantId`/`learnerId` | `400 INVALID_INPUT` | No |
| Invalid UUID Course ID | `400 INVALID_INPUT` | No |
| Missing/malformed idempotency header | `400 INVALID_INPUT` | No |
| Wrong body type, `studyNote` too long | `400 INVALID_INPUT` | No |
| Syntactically invalid JSON body | Parser error presented safely | No |
| Missing verified identity | `401 UNAUTHENTICATED` | No |
| Course in another tenant | Use Case rejects, e.g., 404 | Yes |
| Course closed | Domain/Use Case errors, HTTP mapper responds per contract | Yes |
| DB adapter timeout | Standardized infrastructure error response | Yes |
| Use Case returns `ALREADY_ENROLLED` | 200 response, no duplicate created in adapter | Yes |

### 11.3. Testing Dependency Direction

Beyond unit and HTTP adapter tests, check the **import graph** so there are no reverse imports:

~~~text
domain/*              MUST NOT import application/*, adapters/*, express, prisma
application/*         MUST NOT import adapters/*, express, prisma
adapters/http/*       MAY import application/input port
adapters/db/*         MAY import application/output port and domain model
bootstrap/*           MAY know concrete implementations to wire them
~~~

ESLint rules, module boundary linters, dependency-cruiser, or architecture checks in CI can enforce this rule. Frameworks do not enforce the Dependency Rule on their own; without explicit module constraints, an Express import inside Application will still be accepted by the compiler.

## 12. Refactoring from a Fat Controller to a Thin Controller

A common anti-pattern:

~~~ts
// WRONG example: controller contains the entire workflow.
app.post("/enrollments", async (req, res) => {
  const course = await prisma.course.findUnique({
    where: { id: req.body.courseId },
  });
  if (!course || !course.registrationOpen) {
    return res.status(409).json({ error: "CANNOT_ENROLL" });
  }
  const enrollment = await prisma.enrollment.create({
    data: {
      learnerId: req.body.learnerId,
      courseId: req.body.courseId,
      status: "PENDING",
    },
  });
  return res.status(201).json(enrollment);
});
~~~

**Problems:**

- The Controller imports the ORM, holds policies, and depends on the storage schema.
- `learnerId` comes from the client-controlled body, risking enrolling on behalf of someone else.
- No tenant/object-level access restriction.
- No clear idempotency/uniqueness contract; concurrent requests can create duplicates.
- Returning raw ORM rows can expose internal data when the schema evolves.
- Adding a CLI or message consumer requires duplicating the enrollment workflow.

**Refactoring steps:**

1. **Specify the Use Case:** actor, inputs, Domain rules, outputs, and business errors.
2. **Create a pure input model** owned by Application; no Express Request or HTTP status codes.
3. **Extract Domain invariants:** Course validates its own enrollment state; handle notes per domain rules.
4. **Create outbound ports** for `CourseReader` and `EnrollmentWriter`, describing uniqueness/idempotency as well.
5. **Move orchestration into the Use Case**, placing tenant checks and the read/validate/write sequence there.
6. **Slim down the Controller:** parse and validate HTTP, retrieve trusted identity, map input, call input port, map response.
7. **Place the ORM inside the persistence adapter**, never returning raw rows over HTTP.
8. **Wire components in the composition root**, write controller tests with a fake input port, test Domain/Use Case independently, and add transaction/auth integration tests.

There is no need to create a controller class for every endpoint if small route functions are clear enough and well tested. **Controller is an architectural role**, independent of whether a class has an `@Controller` decorator or a file is named `Controller.ts`.

## 13. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| “A Controller may only call the Use Case and must not validate anything.” | A Controller is responsible for validating/normalizing **protocol** data; Domain/Application enforce business rules. |
| “If TypeScript defines a DTO, JSON data is safe.” | TypeScript does not filter JSON at runtime; runtime schemas or controlled mappers are required. |
| “Once authenticated, any `courseId` can be accessed.” | Authorization per action, resource, and tenant is still required. |
| “`Idempotency-Key` is the user's token.” | The key only prevents duplicate processing; it does not prove identity or permissions. |
| “Passing `Express.Request` into the Use Case is more convenient.” | It couples Application to a protocol and makes reuse across other adapters difficult. |
| “Every `if` in a Controller is business logic.” | `if` checks for shape/schema, route/header, or HTTP status selection are adapter logic; enrollment rules belong to Domain/Application. |
| “Use Cases should return `Response` to reduce code.” | Output models should stay independent; the presenter/controller builds protocol responses. |
| “Testing the controller tests the business rules.” | Controller tests verify mapping; Domain/Application tests protect policies; integration tests verify ORM/auth/concurrency. |
| “Input port and Controller are the same thing.” | The input port is an Application contract; the Controller is an adapter calling that contract. |
| “A clean DTO alone prevents persistence bugs.” | Atomicity, unique constraints, tenant scoping, and retries require real contracts and implementations. |

## 14. Controller Review Checklist

- [ ] Does the Controller have a clear single responsibility: receiving protocol data and invoking the appropriate Use Case?
- [ ] Are the input port and input model owned by Application, free of Request/Response/Prisma types?
- [ ] Do route params, query, headers, and body have schemas/normalization per the API contract?
- [ ] Is spreading raw `req.body` into the Use Case or ORM avoided?
- [ ] Do identity/tenant/role come from a verified auth boundary rather than arbitrarily from client payloads?
- [ ] Does Application verify permissions on the actual resource even when the Controller enforces authentication?
- [ ] Does the Controller avoid calculating fees, mutating Domain state, or writing SQL queries?
- [ ] Does Domain hold invariants, Application hold use-case sequencing, and adapters implement output ports?
- [ ] Does the response explicitly construct allowed fields without serializing raw ORM records or exceptions?
- [ ] Is API error mapping clear, distinguishing validation, business, and integration failures?
- [ ] Do retry/idempotency, timeouts, and concurrency have proper contracts and tests?
- [ ] Are there tests for HTTP mapping and invalid inputs without using a real database?
- [ ] Are import graph checks in place to prevent reverse dependencies?

## 15. Practice Exercise

A development team has a `POST /courses/:id/enrollments` route with the following behaviors:

- Reads `learnerId` and `role` directly from `req.body`.
- Uses Prisma to fetch the course and insert the record.
- Calculates discounted tuition right inside the controller.
- Sends a confirmation email using an SDK.
- Returns the entire Prisma object via `res.json`.
- When a client retries the request due to a timeout, it can create a second duplicate record.

**Requirements:**

1. Clearly categorize each behavior under **Controller**, **Use Case**, **Domain Entity/Policy**, **Outbound Port**, or **Infrastructure Adapter**.
2. Design an HTTP input contract containing only the fields a client is permitted to send; specify sources for path, header, body, and verified auth context.
3. Write `EnrollLearnerInput` in pure TypeScript without importing Request/Response or using ORM objects.
4. Identify where authentication and tenant authorization must occur; explain why client-sent roles are untrusted.
5. Write a controller using a runtime schema and explicit mapping that invokes an injected input port.
6. Design an output DTO that does not leak database records; describe how to map at least three errors.
7. Specify a write operation contract to prevent duplicate enrollments when two requests run concurrently.
8. Write HTTP adapter tests for a valid body, extra fields, missing identity, invalid idempotency key, and Use Case errors.
9. Suppose the same request must arrive from a message queue: write the mapping in another inbound adapter **without modifying Domain to know about Kafka or HTTP**.

**Self-assessment hint:** A strong solution demonstrates a Controller that **understands the protocol without knowing storage details**, a Use Case that **understands the application goal without knowing Express**, and a Domain that **protects rules without knowing requests or databases**. If Express is replaced by another framework, most changes stay confined to the HTTP adapter and composition root; if enrollment rules change, you update Domain/Use Case and their tests rather than editing multiple controllers.

## 16. Summary

A Controller in Clean Architecture is an **inbound adapter**: it receives requests, validates data at the protocol boundary, translates path/query/body/headers and trusted identity into a Use Case input model, and presents results or hands them off to a presenter. A Controller should not hold business rules, query databases, or tie Application to framework lifecycles.

This separation does more than enable reusing the same Use Case across HTTP, CLI, or message consumers. It also reduces risks of mass assignment, identity spoofing, data leakage, and brittle testing. Upholding the **Dependency Rule** with input/output ports, explicit mapping, boundary-specific tests, and composition-root wiring allows a system to swap interfaces or infrastructure without disrupting business policies.
