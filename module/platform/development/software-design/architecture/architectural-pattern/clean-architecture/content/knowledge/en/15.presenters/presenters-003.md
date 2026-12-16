# Implementing an Output Boundary Without Coupling the Use Case to the Interface

## 1. The Problem to Solve

In a learning platform, a **lookup course enrollment** Use Case might return the enrollment ID, status, amount due, and creation timestamp. The web application wants JSON with an HTTP status code; a CLI application wants printed text; a Vietnamese interface may need the label `"Đã xác nhận"` and currency formatted as `"350.000 đ"`.

If the Use Case directly calls **`res.status(200).json(...)`**, builds HTML, uses React components, or formats prices for a specific device, it has to change whenever the UI or framework changes. Business policy becomes tied to outer-layer presentation details.

In Clean Architecture, a **Presenter** is an **output adapter** that converts the Use Case's result into a model suitable for the consumer. An **Output Boundary** is a contract owned by the **Application/Use Case** layer for passing results outward without knowing how the Presenter is implemented.

Central idea:

> The Use Case knows **which business result to publish**; the Presenter knows **how to represent that result for a specific communication channel**.

In this lesson, we design an output boundary for **GetEnrollment**, then implement an **HTTP Presenter** and a **CLI Presenter** sharing the same Use Case. The lesson also shows how to separate a Response Model from a View Model, keep sensitive data inside proper boundaries, and test dependency direction under the **Dependency Rule**.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the relationships among **Use Case, Output Boundary, Presenter, and View Model**.
2. Distinguish a presentation-oriented output boundary from an output port for persistence, payments, or notifications.
3. Define Presenter contracts on the Application side without importing web frameworks or UI components.
4. Implement HTTP JSON and CLI Presenters using the same Response Model.
5. Distinguish business errors, application errors, and HTTP status codes; protect data before publication.
6. Avoid sharing stateful Presenters across concurrent requests.
7. Write unit tests for the Use Case, Presenter, and HTTP Controller without starting a database.

## 2. Each Component Keeps One Responsibility

| Component | Question to Answer | Example in This Lesson | Should Not Know |
| --- | --- | --- | --- |
| **Domain Entity** | What are the business states and invariants? | Enrollment with `PENDING`/`CONFIRMED` status and valid VND amount | HTTP, JSON, CSS, Prisma |
| **Use Case / Interactor** | What steps fulfill the lookup goal? | Load enrollment within permitted scope and build Response Model | `res.status`, HTML, CLI stdout |
| **Input Boundary** | What can the outside world ask the application to do? | `GetEnrollmentInputBoundary.execute` | Express Request |
| **Output Boundary** | Which results can the Use Case hand to the outer layer? | `presentFound`, `presentNotFound` | Response objects, DOM, or logger frameworks |
| **Presenter** | How is the application result represented for a channel? | `HttpGetEnrollmentPresenter`, `CliGetEnrollmentPresenter` | SQL, authorization decisions on viewing data |
| **View Model / Output DTO** | What structure does the user or client receive? | JSON with status label and formatted amount | Full ORM record |
| **Controller** | How is a protocol request turned into Use Case input? | Read route params, verified identity, call `execute` | Repository details |
| **Repository Adapter** | What technical mechanism reads the data? | `PrismaEnrollmentReader` | Express Response |
| **Composition Root** | How are implementations wired and lifecycles managed? | Create repository, Use Case, controller, per-request presenter | Business invariants |

A Presenter is not an "all-knowing service". It handles **representation**, not data access permissions, SQL queries, payment confirmation, or Entity mutation. Likewise, a **Use Case** should not attach UI-only fields such as badge colors, HTML fragments, page routes, or HTTP status codes.

### 2.1. Data Types That Are Often Mixed Together

Suppose an enrollment has these fields:

- Business data: `enrollmentId`, `courseId`, `status`, `amountDueVnd`, `createdAtUtcIso`.
- Internal management data: `tenantId`, `learnerId`, `internalNotes`, `fraudFlag`, `version`.
- Presentation data: `statusLabel`, `amountDisplay`, `localDateDisplay`, HTTP status.

The **Domain Model** may need internal data to protect invariants. The **Response Model** holds only facts the Use Case is permitted to expose. The **View Model** can add labels, formatting, or JSON structures tailored to a communication channel.

Do not turn a Domain Entity into a default JSON response just because the two structures happen to share many fields right now.

## 3. The Dependency Rule and Where the Output Boundary Lives

In the diagram below, **A → B** means **source code A imports or references contract B**, not the runtime call order.

~~~mermaid
flowchart TB
  subgraph FRAMEWORK["Outer Layer: Interface Adapters / Frameworks"]
    HTTP["HTTP Controller"]
    HTTPP["HTTP Presenter"]
    CLIP["CLI Presenter"]
    DB["Prisma Enrollment Reader"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application / Use Cases"]
    INPUT["GetEnrollment Input Boundary"]
    INTERACTOR["GetEnrollment Interactor"]
    OUTPUT["GetEnrollment Output Boundary"]
    READER["EnrollmentReader Port"]
    RESPONSE["GetEnrollment Response Model"]
  end
  subgraph DOMAIN["Domain"]
    E["Enrollment Entity"]
  end
  HTTP --> INPUT
  HTTP --> HTTPP
  HTTPP --> OUTPUT
  HTTPP --> RESPONSE
  CLIP --> OUTPUT
  CLIP --> RESPONSE
  INTERACTOR --> INPUT
  INTERACTOR --> OUTPUT
  INTERACTOR --> READER
  INTERACTOR --> E
  OUTPUT --> RESPONSE
  READER --> E
  DB --> READER
  DB --> E
  ROOT --> HTTP
  ROOT --> HTTPP
  ROOT --> CLIP
  ROOT --> INTERACTOR
  ROOT --> DB
~~~

This means:

- **Application defines** the Output Boundary and Response Model because the Use Case needs to emit the result.
- **Presenter implements** the Output Boundary and is allowed to know presentation types and frameworks.
- **Interactor only references** the Output Boundary interface, never importing HTTP or CLI implementations.
- **Repository adapter** implements the data-reading port defined on the inside.
- **Composition root** wires outer implementations together; it is allowed to know both Application and adapters.

At runtime, the Interactor calls `presentFound`, and the actual receiver is `HttpGetEnrollmentPresenter`. **Control flow** moves from inside to outside, while **source-code dependencies** still point inward to inner abstractions. That is how **Dependency Inversion** preserves the Dependency Rule.

### 3.1. Distinguishing Output Boundary from Outbound Port

The term **output port** is often used in two ways:

| Term in Context | Who Implements It? | Responsibility |
| --- | --- | --- |
| **Output Boundary** in Clean Architecture's Use Case/Presenter model | Outer-layer Presenter | Convert Response Model into a View Model or channel representation |
| **Outbound/Driven Port** in Ports & Adapters | Outer-layer Repository/payment/email adapter | Provide persistence, payment, notification, or integration capabilities |

Both are **contracts owned by the inside**, yet their roles differ. **`GetEnrollmentOutputBoundary`** must not be used in place of `EnrollmentReader`; a Presenter is not a repository; and a payment gateway is not a Presenter.

## 4. Two Ways to Emit Results and Why Choose Output Boundary

Not every application needs a `Presenter` class. At least two common designs exist.

### 4.1. Use Case Returns a Response Model

~~~ts
interface GetEnrollmentInputPort {
  execute(input: GetEnrollmentRequest): Promise<GetEnrollmentResponse>;
}

// Controller receives the response and calls mapResponseToHttp.
~~~

Advantages: fewer classes, easy to read, well suited to many small CRUD APIs. As long as the Response Model is completely pure, the Use Case still does not depend on the UI. This is valid under the Dependency Rule.

Disadvantages depending on the case: when results require many presentation branches or output flows have distinct callback contracts, presenter-interaction logic can scatter across adapters.

### 4.2. Use Case Calls an Output Boundary

~~~ts
interface GetEnrollmentOutputBoundary {
  presentFound(response: GetEnrollmentResponse): void;
  presentNotFound(response: GetEnrollmentNotFound): void;
}

interface GetEnrollmentInputBoundary {
  execute(
    input: GetEnrollmentRequest,
    output: GetEnrollmentOutputBoundary,
  ): Promise<void>;
}
~~~

Advantages: the Use Case explicitly declares **application-meaningful outcomes**; different Presenters implement the same contract. Each branch can be tested directly using a spy/fake Output Boundary.

This lesson chooses the second approach to make the **Use Case → Output Boundary → Presenter → View Model** flow explicit. Do not add extra layers merely for naming's sake: choose an architecture proportional to complexity, number of interfaces, and testing needs.

### 4.3. Pass the Presenter to `execute` or Inject via Constructor?

Two common options:

1. **Pass the output boundary to `execute`:** each invocation can use its own Presenter. Well suited to concurrent HTTP requests because no shared stateful Presenter is needed.
2. **Inject the output boundary into the constructor:** works when the Presenter holds no per-request mutable state or each request receives its own properly scoped interactor.

Our example **passes it into `execute`**. If a Presenter writes state to a field that the Controller reads after the Use Case finishes, it needs a **separate instance per request**. Using a singleton Presenter with a `currentView` field risks mixing results between two users.

## 5. Running Scenario: Looking Up a Learner's Own Enrollment

Assumed business requirements:

1. An authenticated learner can view **their own** course enrollment within their **authorized tenant**.
2. A learner must not discover the existence of enrollments belonging to other learners or tenants.
3. `Enrollment` has status **`PENDING`** or **`CONFIRMED`**, amount due in integer VND, and a UTC creation timestamp.
4. The Response Model omits `tenantId`, `fraudFlag`, `internalNotes`, and technical database fields.
5. The HTTP Presenter returns consumer-friendly JSON; the CLI Presenter outputs Vietnamese text. Both receive the same **Response Model**.
6. Both "not found" and "not authorized to view" are presented uniformly as **`ENROLLMENT_NOT_FOUND`** to limit resource enumeration.

API example:

~~~http
GET /enrollments/11111111-1111-4111-8111-111111111111
Authorization: Bearer <valid-access-token>
Accept: application/json
~~~

Expected HTTP output when found:

~~~json
{
  "enrollmentId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "state": {
    "code": "CONFIRMED",
    "label": "Đã xác nhận"
  },
  "amount": {
    "valueVnd": 350000,
    "display": "350.000 đ"
  },
  "createdAt": {
    "iso": "2026-01-15T08:30:00.000Z",
    "localText": "..."
  }
}
~~~

`localText` depends on the locale and time zone chosen by the Presenter. This example intentionally avoids pinning exact date/time text to one runtime version. **The Response Model still carries the canonical UTC timestamp**, while the Presenter is responsible for displaying it in the appropriate time zone.

## 6. Domain: Business Data Without a View Model

The Entity only holds identity, status, and necessary invariants. It knows nothing about whether users want Vietnamese labels or what JSON fields are named.

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export class EnrollmentDomainError extends Error {
  constructor() {
    super("INVALID_ENROLLMENT");
  }
}

export class Enrollment {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    public readonly learnerId: string,
    public readonly courseId: string,
    public readonly status: EnrollmentStatus,
    public readonly amountDueVnd: number,
    public readonly createdAtUtcIso: string,
  ) {
    const created = new Date(createdAtUtcIso);
    if (
      !id?.trim() || !tenantId?.trim() || !learnerId?.trim() ||
      !courseId?.trim() ||
      (status !== "PENDING" && status !== "CONFIRMED") ||
      !Number.isSafeInteger(amountDueVnd) || amountDueVnd < 0 ||
      Number.isNaN(created.getTime()) ||
      created.toISOString() !== createdAtUtcIso
    ) {
      throw new EnrollmentDomainError();
    }
  }
}
~~~

In a real product, the Entity might contain **`confirm`**, **`cancel`**, or richer state-transition rules. This lesson only needs a valid model to demonstrate the output boundary. If historical data contains other statuses, the Domain/mapper must apply a compatibility policy rather than forcing unknown statuses to `PENDING`.

**Never return `Enrollment` directly via `res.json`.** It holds `tenantId` and `learnerId` for permission checks, which are not part of the designed HTTP response contract.

## 7. Application Owns Input Boundary, Output Boundary, and Response Model

### 7.1. Defining the Inner Contracts

~~~ts
// src/application/get-enrollment-boundaries.ts
export type GetEnrollmentRequest = Readonly<{
  actor: Readonly<{
    learnerId: string;
    tenantId: string;
  }>;
  enrollmentId: string;
}>;

export type GetEnrollmentResponseModel = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED";
  amountDueVnd: number;
  createdAtUtcIso: string;
}>;

export type GetEnrollmentNotFound = Readonly<{
  code: "ENROLLMENT_NOT_FOUND";
}>;

export interface GetEnrollmentOutputBoundary {
  presentFound(response: GetEnrollmentResponseModel): void;
  presentNotFound(response: GetEnrollmentNotFound): void;
}

export interface GetEnrollmentInputBoundary {
  execute(
    input: GetEnrollmentRequest,
    output: GetEnrollmentOutputBoundary,
  ): Promise<void>;
}
~~~

**Notably:** these are pure TypeScript types, importing no Express, React, Prisma, HTML, or CLI. The Output Boundary has methods describing **outcome semantics**, not HTTP 200 or success CSS classes.

The Response Model is an **allowlisted snapshot** for the lookup use case. It is neither a Domain Entity nor a raw ORM row. Creating it inside Application enables authorization and data minimization **before** data reaches the Presenter.

### 7.2. Outbound Port Reads Data Within Authorized Scope

~~~ts
// src/application/enrollment-reader.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentReader {
  findVisibleTo(input: Readonly<{
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }>): Promise<Enrollment | null>;
}
~~~

The port lives on the Application side. It states clearly that the Use Case needs **an Enrollment visible to the actor**, without demanding a raw database record or SQL statement.

The repository adapter must scope the query by **`enrollmentId` + `learnerId` + `tenantId`**, rather than fetching by ID first and accidentally forwarding someone else's record to the Presenter. The Use Case can also re-check the returned Entity's scope as defense in depth.

### 7.3. Interactor Runs the Flow and Emits Results via the Boundary

~~~ts
// src/application/get-enrollment.ts
import type {
  GetEnrollmentInputBoundary,
  GetEnrollmentOutputBoundary,
  GetEnrollmentRequest,
} from "./get-enrollment-boundaries";
import type { EnrollmentReader } from "./enrollment-reader";

export class InvalidGetEnrollmentInput extends Error {
  constructor() {
    super("INVALID_GET_ENROLLMENT_INPUT");
  }
}

export class GetEnrollment implements GetEnrollmentInputBoundary {
  constructor(private readonly enrollments: EnrollmentReader) {}

  async execute(
    input: GetEnrollmentRequest,
    output: GetEnrollmentOutputBoundary,
  ): Promise<void> {
    if (
      !input || !input.actor ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim()
    ) {
      throw new InvalidGetEnrollmentInput();
    }

    const enrollment = await this.enrollments.findVisibleTo({
      enrollmentId: input.enrollmentId,
      learnerId: input.actor.learnerId,
      tenantId: input.actor.tenantId,
    });

    // Defense in depth: even if an adapter accidentally returns out-of-scope data,
    // never forward that record to the Presenter.
    if (
      !enrollment ||
      enrollment.id !== input.enrollmentId ||
      enrollment.learnerId !== input.actor.learnerId ||
      enrollment.tenantId !== input.actor.tenantId
    ) {
      output.presentNotFound({ code: "ENROLLMENT_NOT_FOUND" });
      return;
    }

    output.presentFound({
      enrollmentId: enrollment.id,
      courseId: enrollment.courseId,
      status: enrollment.status,
      amountDueVnd: enrollment.amountDueVnd,
      createdAtUtcIso: enrollment.createdAtUtcIso,
    });
  }
}
~~~

The Use Case is responsible for:

1. Validating the input contract.
2. Requesting a record scoped to the actor/tenant.
3. Avoiding disclosing results when missing or out of scope.
4. Building a Response Model containing **only the facts the application permits exposing**.
5. Calling the corresponding method on the Output Boundary.

The Use Case **does not decide** HTTP `200`/`404`, status badge colors, Vietnamese labels, currency grouping separators, or how to print to stdout.

**Why does the response omit `tenantId`?** Because the Presenter does not need that field to satisfy its display contract. Stripping sensitive fields before data leaves Application reduces the risk of accidental exposure when a new Presenter is added.

## 8. HTTP Presenter Implements the Output Boundary

The Presenter transforms application data into an HTTP-friendly view model. It can use `Intl`, JSON structure, UI labels, currency formatting, and time formatting. None of these details **leak into the Interactor**.

### 8.1. Defining an Explicit View Model

~~~ts
// src/adapters/http/get-enrollment-presenter.ts
import type {
  GetEnrollmentOutputBoundary,
  GetEnrollmentResponseModel,
  GetEnrollmentNotFound,
} from "../../application/get-enrollment-boundaries";

export type GetEnrollmentHttpView =
  | Readonly<{
      statusCode: 200;
      body: Readonly<{
        enrollmentId: string;
        courseId: string;
        state: Readonly<{
          code: "PENDING" | "CONFIRMED";
          label: string;
        }>;
        amount: Readonly<{
          valueVnd: number;
          display: string;
        }>;
        createdAt: Readonly<{
          iso: string;
          localText: string;
        }>;
      }>;
    }>
  | Readonly<{
      statusCode: 404;
      body: Readonly<{ code: "ENROLLMENT_NOT_FOUND" }>;
    }>;

const stateLabels = {
  PENDING: "Đang chờ",
  CONFIRMED: "Đã xác nhận",
} as const;

export class HttpGetEnrollmentPresenter
  implements GetEnrollmentOutputBoundary {
  private view: GetEnrollmentHttpView | null = null;

  presentFound(model: GetEnrollmentResponseModel): void {
    const moneyText = new Intl.NumberFormat("vi-VN")
      .format(model.amountDueVnd) + " đ";

    const localText = new Intl.DateTimeFormat("vi-VN", {
      timeZone: "Asia/Ho_Chi_Minh",
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(model.createdAtUtcIso));

    this.view = {
      statusCode: 200,
      body: {
        enrollmentId: model.enrollmentId,
        courseId: model.courseId,
        state: {
          code: model.status,
          label: stateLabels[model.status],
        },
        amount: {
          valueVnd: model.amountDueVnd,
          display: moneyText,
        },
        createdAt: {
          iso: model.createdAtUtcIso,
          localText,
        },
      },
    };
  }

  presentNotFound(_model: GetEnrollmentNotFound): void {
    this.view = {
      statusCode: 404,
      body: { code: "ENROLLMENT_NOT_FOUND" },
    };
  }

  getView(): GetEnrollmentHttpView {
    if (!this.view) {
      throw new Error("PRESENTER_HAS_NO_RESULT");
    }
    return this.view;
  }
}
~~~

**Every part has a reason:**

- The Presenter implements an Application interface, yet Application never imports this class.
- HTTP status codes appear only in the adapter; `404` can be swapped for another API contract representation without touching the Use Case.
- Money and time are formatted here, not in the Domain.
- The JSON body is **constructed explicitly**, never by spreading Domain/ORM objects.
- There are no database calls, permission lookups, authorization grants, or `Enrollment` mutations inside the Presenter.

**Locale note:** `Intl.NumberFormat` and `Intl.DateTimeFormat` may vary whitespace characters, separators, or ordering across runtime configurations/versions. If the UI requires byte-for-byte fixed formatting, define a rule-explicit formatter, test against the target locale version, and consider injecting the formatter from the outer layer.

### 8.2. Stateful Presenters: Must Be Instantiated per Request

The class above stores a **`view`** field for the Controller to read after the Interactor finishes. That pattern is straightforward, but it comes with usage conditions:

- **Do not register `HttpGetEnrollmentPresenter` as a singleton shared across all requests.**
- **Create a fresh instance inside each handler** or use a verified framework request scope.
- Never allow two concurrent use-case executions to write to the same `view` field and have Controllers read mixed results.
- To eliminate mutable state entirely, use a pure **`mapResponseToView`** function after the Use Case returns data, or an output boundary that performs a contracted callback/push immediately.

In this example, the **Interactor can be a stateless singleton** because it only depends on a repository port without user state; the **Presenter must not be a singleton** because it holds per-call View Model state.

## 9. HTTP Controller Accepts Input and Reads the Presenter Result

The Controller handles HTTP requests rather than calculating fees or building display labels. Example using Express and Zod in the outer layer:

~~~ts
// src/adapters/http/get-enrollment-controller.ts
import type { Request, Response, NextFunction } from "express";
import { z } from "zod";
import type {
  GetEnrollmentInputBoundary,
} from "../../application/get-enrollment-boundaries";
import { HttpGetEnrollmentPresenter } from "./get-enrollment-presenter";

const PathSchema = z.object({
  enrollmentId: z.string().uuid(),
}).strict();

type VerifiedActor = Readonly<{
  learnerId: string;
  tenantId: string;
}>;

function hasActorShape(value: unknown): value is VerifiedActor {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  return typeof v.learnerId === "string" &&
    v.learnerId.trim().length > 0 &&
    typeof v.tenantId === "string" &&
    v.tenantId.trim().length > 0;
}

export function getEnrollmentController(
  useCase: GetEnrollmentInputBoundary,
) {
  return async (req: Request, res: Response, next: NextFunction) => {
    // Only trust data ALREADY VERIFIED by authentication middleware.
    const actor: unknown = res.locals.verifiedActor;
    if (!hasActorShape(actor)) {
      res.status(401).json({ code: "UNAUTHENTICATED" });
      return;
    }

    const parsed = PathSchema.safeParse(req.params);
    if (!parsed.success) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    // Create a fresh Presenter per request; do not share mutable state.
    const presenter = new HttpGetEnrollmentPresenter();
    try {
      await useCase.execute({
        actor: {
          learnerId: actor.learnerId,
          tenantId: actor.tenantId,
        },
        enrollmentId: parsed.data.enrollmentId,
      }, presenter);

      const view = presenter.getView();
      res.status(view.statusCode).json(view.body);
    } catch (error) {
      next(error);
    }
  };
}
~~~

**Important:** `hasActorShape` only checks the *shape* of the object. It does **not** verify JWT signatures or sessions. Middleware running ahead of the route must genuinely verify the token, issuer, audience, expiration, and relevant claims before attaching **`verifiedActor`** to the context. Never read a similar value from a self-asserted `X-User-Id` header.

**Clear division of work:**

- Controller: request → input model, execute Use Case, get view → HTTP response.
- Interactor: input model → repository + policy → Response Model.
- Presenter: Response Model → HTTP View Model.

If Express is replaced by Fastify or an RPC transport, only the request parsing / response writing in the adapter changes; the output boundary and interactor need not import the new framework.

## 10. CLI Presenter: One Use Case, Multiple Interfaces

To verify that the design is truly interface-independent, build a second Presenter using the **same Output Boundary** to render plain text.

~~~ts
// src/adapters/cli/get-enrollment-cli-presenter.ts
import type {
  GetEnrollmentOutputBoundary,
  GetEnrollmentResponseModel,
  GetEnrollmentNotFound,
} from "../../application/get-enrollment-boundaries";

export class CliGetEnrollmentPresenter
  implements GetEnrollmentOutputBoundary {
  private text: string | null = null;

  presentFound(model: GetEnrollmentResponseModel): void {
    const label = model.status === "CONFIRMED"
      ? "Đã xác nhận"
      : "Đang chờ";
    const amount = new Intl.NumberFormat("vi-VN")
      .format(model.amountDueVnd);

    this.text = [
      "Đăng ký: " + model.enrollmentId,
      "Khóa học: " + model.courseId,
      "Trạng thái: " + label,
      "Học phí còn phải đóng: " + amount + " đ",
      "Tạo lúc (UTC): " + model.createdAtUtcIso,
    ].join("\n");
  }

  presentNotFound(_model: GetEnrollmentNotFound): void {
    this.text = "Không tìm thấy đăng ký có thể truy cập.";
  }

  getText(): string {
    if (this.text === null) throw new Error("PRESENTER_HAS_NO_RESULT");
    return this.text;
  }
}
~~~

A CLI adapter can call it like this:

~~~ts
// src/adapters/cli/get-enrollment-command.ts
import type {
  GetEnrollmentInputBoundary,
  GetEnrollmentRequest,
} from "../../application/get-enrollment-boundaries";
import { CliGetEnrollmentPresenter } from "./get-enrollment-cli-presenter";

export async function executeGetEnrollmentCli(
  useCase: GetEnrollmentInputBoundary,
  input: GetEnrollmentRequest,
): Promise<string> {
  // input.actor must be verified at the appropriate CLI/auth boundary.
  const presenter = new CliGetEnrollmentPresenter();
  await useCase.execute(input, presenter);
  return presenter.getText();
}
~~~

The CLI adapter is responsible for **authenticating or using a trusted identity context** before forwarding input. A user typing another `learnerId` on the command line must not automatically gain permission to read that person's enrollment.

The Interactor does not know whether it is serving HTTP or CLI. Both presenters understand the Response Model, while each presenter **decides its own representation**.

### 10.1. Other Types of Presenters

An application can have Presenters for:

- **HTML/server-rendered view:** maps codes and statuses into a template-ready View Model.
- **Mobile API:** converts into a mobile-tailored DTO.
- **Email/report:** exports data under a formatting contract, still enforcing authorization and data minimization.
- **GraphQL:** translates the Response Model into authorized schema fields.

Do not let a Presenter fetch extra data via a repository or make access decisions on its own. If a screen needs new data, decide whether a different **Use Case output contract** or a dedicated query use case is needed; presentation must never expand read permissions on its own.

## 11. Testing the Output Boundary and Presenter

Splitting tests helps pinpoint failures at the exact boundary:

- **Use Case unit test:** verifies found/not-found branches and that a pure Response Model reaches the boundary.
- **Presenter unit test:** verifies Response Model → View Model mapping, formatting, and exposed fields.
- **HTTP adapter test:** verifies the Controller instantiates a Presenter per request, accepts verified identity, and returns HTTP status/body.
- **Repository integration test:** verifies data is scoped by learner/tenant in real queries.
- **Architecture test:** verifies Application/Domain do not import outer layers.

### 11.1. Use Case Test with a Spy Output Boundary

~~~ts
// tests/application/get-enrollment.test.ts
import { it, expect } from "vitest";
import { Enrollment } from "../../src/domain/enrollment";
import { GetEnrollment } from "../../src/application/get-enrollment";
import type {
  GetEnrollmentResponseModel,
} from "../../src/application/get-enrollment-boundaries";

const ENROLLMENT_ID = "11111111-1111-4111-8111-111111111111";
const COURSE_ID = "22222222-2222-4222-8222-222222222222";

it("emits minimal Response Model when enrollment is found", async () => {
  const received: GetEnrollmentResponseModel[] = [];
  let notFoundCalled = false;
  const useCase = new GetEnrollment({
    findVisibleTo: async () => new Enrollment(
      ENROLLMENT_ID,
      "school-1",
      "learner-1",
      COURSE_ID,
      "CONFIRMED",
      350_000,
      "2026-01-15T08:30:00.000Z",
    ),
  });

  await useCase.execute({
    actor: { learnerId: "learner-1", tenantId: "school-1" },
    enrollmentId: ENROLLMENT_ID,
  }, {
    presentFound: (model) => { received.push(model); },
    presentNotFound: () => { notFoundCalled = true; },
  });

  expect(notFoundCalled).toBe(false);
  expect(received).toEqual([{
    enrollmentId: ENROLLMENT_ID,
    courseId: COURSE_ID,
    status: "CONFIRMED",
    amountDueVnd: 350_000,
    createdAtUtcIso: "2026-01-15T08:30:00.000Z",
  }]);
  expect(received[0]).not.toHaveProperty("tenantId");
  expect(received[0]).not.toHaveProperty("learnerId");
});

it("does not leak data if repository returns another tenant's record", async () => {
  let foundCount = 0;
  let notFoundCount = 0;
  const useCase = new GetEnrollment({
    findVisibleTo: async () => new Enrollment(
      ENROLLMENT_ID, "other-tenant", "other-learner",
      COURSE_ID, "CONFIRMED", 350_000,
      "2026-01-15T08:30:00.000Z",
    ),
  });

  await useCase.execute({
    actor: { learnerId: "learner-1", tenantId: "school-1" },
    enrollmentId: ENROLLMENT_ID,
  }, {
    presentFound: () => { foundCount += 1; },
    presentNotFound: () => { notFoundCount += 1; },
  });

  expect(foundCount).toBe(0);
  expect(notFoundCount).toBe(1);
});
~~~

These tests create no Express Response, use no locale formatter, and touch no database. They verify **the contract emitted by Application**.

### 11.2. Presenter Test Needs Only a Pure Response Model

~~~ts
// tests/adapters/http/get-enrollment-presenter.test.ts
import { it, expect } from "vitest";
import { HttpGetEnrollmentPresenter } from
  "../../../src/adapters/http/get-enrollment-presenter";

it("transforms Response Model to HTTP View Model without leaking data", () => {
  const presenter = new HttpGetEnrollmentPresenter();
  presenter.presentFound({
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "CONFIRMED",
    amountDueVnd: 350_000,
    createdAtUtcIso: "2026-01-15T08:30:00.000Z",
  });
  const view = presenter.getView();

  expect(view.statusCode).toBe(200);
  if (view.statusCode !== 200) throw new Error("UNEXPECTED_VIEW");
  expect(view.body.state).toEqual({
    code: "CONFIRMED",
    label: "Đã xác nhận",
  });
  expect(view.body.amount.valueVnd).toBe(350_000);
  expect(Object.keys(view.body).sort()).toEqual([
    "amount", "courseId", "createdAt", "enrollmentId", "state",
  ]);
  expect(view.body).not.toHaveProperty("tenantId");
  expect(view.body).not.toHaveProperty("internalNotes");
});

it("maps not-found to HTTP 404", () => {
  const presenter = new HttpGetEnrollmentPresenter();
  presenter.presentNotFound({ code: "ENROLLMENT_NOT_FOUND" });
  expect(presenter.getView()).toEqual({
    statusCode: 404,
    body: { code: "ENROLLMENT_NOT_FOUND" },
  });
});
~~~

The test verifies the integer monetary amount and exposed fields without locking byte-for-byte into locale-specific separators or date ordering. If the product requires exact display formatting, add tests for the adapter's standardized formatter.

### 11.3. HTTP Controller Test with a Fake Input Port

~~~ts
// tests/adapters/http/get-enrollment-controller.test.ts
import express from "express";
import request from "supertest";
import { it, expect } from "vitest";
import type {
  GetEnrollmentInputBoundary,
  GetEnrollmentRequest,
} from "../../../src/application/get-enrollment-boundaries";
import { getEnrollmentController } from
  "../../../src/adapters/http/get-enrollment-controller";

const ID = "11111111-1111-4111-8111-111111111111";

function makeTestApp(useCase: GetEnrollmentInputBoundary) {
  const app = express();
  app.use((_req, res, next) => {
    // Fake verified actor for testing only; DO NOT use in production.
    res.locals.verifiedActor = {
      learnerId: "learner-1",
      tenantId: "school-1",
    };
    next();
  });
  app.get("/enrollments/:enrollmentId", getEnrollmentController(useCase));
  return app;
}

it("controller forwards route/actor to Use Case and returns View Model", async () => {
  const received: GetEnrollmentRequest[] = [];
  const fake: GetEnrollmentInputBoundary = {
    execute: async (input, output) => {
      received.push(input);
      output.presentFound({
        enrollmentId: ID,
        courseId: "course-1",
        status: "PENDING",
        amountDueVnd: 120_000,
        createdAtUtcIso: "2026-01-15T08:30:00.000Z",
      });
    },
  };

  const response = await request(makeTestApp(fake))
    .get("/enrollments/" + ID);

  expect(response.status).toBe(200);
  expect(received).toEqual([{
    actor: { learnerId: "learner-1", tenantId: "school-1" },
    enrollmentId: ID,
  }]);
  expect(response.body.state.code).toBe("PENDING");
  expect(response.body).not.toHaveProperty("tenantId");
});
~~~

Additional test cases to cover:

| Scenario | Expected Check |
| --- | --- |
| Malformed `enrollmentId` | HTTP 400, Use Case not called |
| Missing verified actor | HTTP 401, Use Case not called |
| Use Case calls `presentNotFound` | HTTP 404, response does not reveal record |
| Two concurrent requests with different results | Two separate Presenters, no mixed View Models |
| User from another tenant | Repository/use case returns no out-of-scope data |
| Database timeout | Error mapper returns safe response without leaking SQL/stack |
| Changing Presenter locale | Domain/Application unaffected |
| Presenter receives a new Response Model | Verify mapping and output schema updated intentionally |

**Note:** a fake actor in an HTTP test does not prove real authentication. Token/session verification middleware requires its own integration tests.

## 12. Repository Adapter and Composition Root Complete the Loop

### 12.1. Persistence Mapper Without Leaking ORM Rows

Suppose the Prisma schema has an **`enrollment`** model with fields `id`, `tenantId`, `learnerId`, `courseId`, `status`, `amountDueVnd`, and `createdAt`.

~~~ts
// src/adapters/db/prisma-enrollment-reader.ts
import type { PrismaClient } from "@prisma/client";
import { Enrollment } from "../../domain/enrollment";
import type { EnrollmentReader } from "../../application/enrollment-reader";

export class PrismaEnrollmentReader implements EnrollmentReader {
  constructor(private readonly db: PrismaClient) {}

  async findVisibleTo(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        learnerId: input.learnerId,
        tenantId: input.tenantId,
      },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        status: true,
        amountDueVnd: true,
        createdAt: true,
      },
    });
    if (!row) return null;
    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
    }
    return new Enrollment(
      row.id,
      row.tenantId,
      row.learnerId,
      row.courseId,
      row.status,
      row.amountDueVnd,
      row.createdAt.toISOString(),
    );
  }
}
~~~

The adapter converts the ORM row into a Domain Entity. **Never** pass a raw row to the Presenter, because a real schema may include `paymentToken`, `internalNotes`, or operations-only metadata.

**Illustrative assumption:** the code assumes a Prisma schema matching the selected fields and a `Date` type for `createdAt`. Real systems must test invalid data, new statuses, tenant-scoped query indexes, and proper integration error handling.

### 12.2. Composition Root Wires the Use Case Once and the Presenter per Request

~~~ts
// src/bootstrap/app.ts — illustrative; imports and auth implementation omitted
const prisma = new PrismaClient();
const reader = new PrismaEnrollmentReader(prisma);
const useCase = new GetEnrollment(reader);

const app = express();
app.get(
  "/enrollments/:enrollmentId",
  verifiedAuthenticationMiddleware,
  getEnrollmentController(useCase),
);

// A fresh Presenter is created inside getEnrollmentController for EACH request.
// Bootstrap closes the database connection when the application shuts down.
~~~

The Composition Root is allowed to know Express, Prisma, and concrete Use Cases. **The Interactor knows nothing about** Express, and the HTTP Presenter knows nothing about Prisma. DI container scoping must ensure stateful Presenters are not accidentally shared across requests.

## 13. Presentation Errors, Business Errors, and Infrastructure Errors

An Output Boundary should express **use case outcomes**, rather than forcing every exception into a presenter method. Classify failures first:

| Situation | Who Decides | How It Crosses the Boundary |
| --- | --- | --- |
| Enrollment found | Use Case | `presentFound(responseModel)` |
| Not found or unauthorized to view | Use Case per access policy | `presentNotFound({code})` |
| Malformed UUID input | HTTP Controller | HTTP 400 before calling the Use Case |
| Application input lacks valid actor | Use Case | Application input error, handled by HTTP mapper |
| Database timeout error | Infrastructure adapter | Classify integration error; HTTP mapper returns 503/500 as appropriate |
| Schema mismatch or corrupted record | Domain/adapter | Data error, never return raw row |
| Presenter received no result | Programming/lifecycle bug | Fail fast; tests prevent silent implicit responses |
| Client requests another locale | HTTP Presenter/API contract | Format View Model per valid locale |

**Avoid:** throwing `HttpNotFound` inside the Domain, or having the Use Case return an HTML error page. **Also avoid:** having a Presenter receive an unnormalized Domain Exception and run permission queries itself to decide between 403 and 404.

### 13.1. Where to Map Unexpected Errors

With Express, outer error middleware can catch errors from the Controller and convert them into minimal JSON:

~~~ts
// Simplified HTTP-layer error boundary example
function errorResponse(error: unknown) {
  if (error instanceof InvalidGetEnrollmentInput) {
    return { statusCode: 400, body: { code: "INVALID_INPUT" } };
  }
  // Integration errors with specific codes can map to 503.
  return { statusCode: 500, body: { code: "INTERNAL_ERROR" } };
}
~~~

Never send full error objects, stack traces, SQL, connection strings, or sensitive data to clients. When logging, use a correlation ID and controlled metadata instead of dumping entire requests/responses into monitoring systems.

## 14. Common Anti-Patterns

### 14.1. Use Case Importing the HTTP Presenter

~~~ts
// WRONG: Application imports a class from an outer layer
import { HttpGetEnrollmentPresenter } from "../adapters/http/presenter";

class GetEnrollment {
  async execute() {
    const presenter = new HttpGetEnrollmentPresenter();
    // Concrete dependency on a specific interface.
  }
}
~~~

**Why is this wrong?** Switching from HTTP to CLI or changing frameworks affects the Use Case. **Fix:** place an Output Boundary interface in Application and inject or pass the Presenter from outside.

### 14.2. Use Case Formatting the View Model

~~~ts
// WRONG: Use Case decides UI-specific formatting
return {
  statusLabel: "Đã xác nhận",
  amountText: "350.000 đ",
  cssClass: "badge-green",
  httpStatus: 200,
};
~~~

**Why is this wrong?** The Use Case is deciding language, CSS, and HTTP details. **Fix:** emit a Response Model with `status` and `amountDueVnd`; let the Presenter handle labels, money formatting, and protocol details.

**A nuance to understand correctly:** if a notification text or contract title has intrinsic business meaning and must remain fixed by law or policy, the inner layer may own that **business-meaningful content**. The Presenter still decides how to display or deliver it; do not equate every string with UI formatting.

### 14.3. Presenter Receiving the Full Entity/ORM Record

~~~ts
// WRONG: private data may leak when the schema changes
presentFound(enrollmentEntityOrOrmRecord: unknown): void;
~~~

**Fix:** the Response Model uses an allowlist containing only the fields the Use Case is authorized to expose. The Presenter builds the View Model from explicit fields.

### 14.4. Sharing a Presenter with Mutable State

~~~ts
// WRONG: singleton Presenter holds per-request results
const sharedPresenter = new HttpGetEnrollmentPresenter();

app.get("/enrollments/:id", async (req, res) => {
  await useCase.execute(mapRequest(req), sharedPresenter);
  res.json(sharedPresenter.getView().body);
});
~~~

Two async requests can overwrite each other's `currentView`. This bug does not just produce wrong responses—it can cause **cross-user data leakage**. **Fix:** instantiate a separate Presenter per request, or use a pure design with no mutable state across calls.

### 14.5. Presenter Querying Extra Data or Mutating State

If a Presenter calls the database for payment info or updates Enrollment status, presentation has usurped Use Case responsibilities. A Presenter should **only transform representations**. If a screen needs more data, consider designing a query use case or a properly authorized, complete output model rather than querying infrastructure inside the Presenter.

## 15. Considerations as the Application Grows

### 15.1. Localization and Time Zones

The Use Case can return a **status code** and **UTC timestamp**, while the Presenter picks labels by locale. If the locale comes from HTTP `Accept-Language` or verified account preferences, the adapter should validate it against supported locales. Never use an arbitrary locale string to construct template file paths or execute unsafe logic.

Creation timestamps should standardize on UTC in the Response Model. Formatters can display them in **`Asia/Ho_Chi_Minh`** or the user's valid time zone. When business logic itself depends on local calendar dates (such as an enrollment cutoff), the policy defining that cutoff belongs in Domain/Application, not an arbitrary Presenter choice.

### 15.2. Output Data Security

- Only permitted Response Models cross the output boundary; never pass `passwordHash`, `paymentSecret`, or `internalNotes`.
- Presenters must never escalate read permissions; verify authorization before creating the Response Model.
- View Models for learners, support staff, and administrators may need separate contracts.
- If a Presenter generates HTML, use **contextual output encoding** or a safe template engine; JSON serialization alone is not enough if the frontend injects strings into HTML.
- Never log full Response Models containing private data; apply data minimization and log access controls.

### 15.3. Streams or Long-Running Outputs

A synchronous Output Boundary with `presentFound`/`presentNotFound` fits single-result queries. For streams or multi-part outputs, you can use callbacks, async iterators, Application-level stream abstractions, or appropriate DTO delivery mechanisms. Preserve **backpressure/cancellation** at the boundary without forcing the Domain to import WebSockets, HTTP Response streams, or transport SDKs.

### 15.4. Is a View Model an "Application Model"?

No. A View Model may contain labels, formatted amounts, links, UI pagination, colors, or screen-specific structures. It is a **representation-specific model**. A Use Case Response Model holds application-meaningful information published by contract without presentation details.

**A case needing extra care:** some applications require different output models for different roles. Never rely on a Presenter hiding secrets that the Use Case over-exposed; instead, consider **separate Use Cases or queries** with Response Models whose allowlists match the recipient's permissions.

## 16. Output Boundary and Presenter Review Checklist

- [ ] Output Boundary is declared in Application / the inner ring; imports no HTTP framework or UI components.
- [ ] Use Case references only the Output Boundary interface and never instantiates concrete presenters.
- [ ] Response Model uses pure application data types; never returns raw ORM rows.
- [ ] Response Model fields are selected based on consumer needs and authorization.
- [ ] Presenter handles status/labels/formatting/time zones per communication channel.
- [ ] Presenter never queries data, recalculates business values, grants permissions, or mutates Entities.
- [ ] HTTP and CLI Presenters can share the same Input Boundary and Use Case.
- [ ] Stateful Presenters are instantiated per invocation/request, or designed statelessly.
- [ ] Results are never mixed across concurrent requests.
- [ ] Not-found and unauthorized outcomes follow exposure policy without leaking other objects.
- [ ] HTTP error mappers never expose stack traces, SQL, credentials, or internal metadata.
- [ ] Use Case unit tests need no concrete Presenter; Presenter unit tests need no database.
- [ ] Repository integration tests verify tenant scoping and object-level authorization.
- [ ] Import graph has no `Application → HTTP Presenter / Express / Prisma`.
- [ ] Composition root manages wiring and lifecycles explicitly.

## 17. Practice Exercise

An application has a `GetEnrollmentUseCase` class that accepts **`Express.Response`**, queries Prisma directly, and returns JSON containing Vietnamese status text, formatted tuition fees, `tenantId`, and `internalNotes`. The team wants to add a CLI and an English interface.

**Tasks:**

1. Identify the Dependency Rule violations and information leakage risks.
2. Define `GetEnrollmentRequest`, `GetEnrollmentResponseModel`, and `GetEnrollmentOutputBoundary` independently of HTTP.
3. Design an `EnrollmentReader` port that reads only an enrollment belonging to the actor/tenant, never returning another user's record.
4. Move scope checks and Response Model creation into Application; let Domain manage data and invariants.
5. Write an HTTP Presenter returning 200/404 and JSON with `amountDisplay` and `statusLabel`, omitting `tenantId` and `internalNotes`.
6. Write a CLI Presenter displaying plain text, calling the same Use Case without constructing a fake Express Request.
7. Explain why a Presenter with a `currentView` field must not be a singleton; write a test simulating two concurrent requests from different users.
8. Write tests verifying the Response Model contains no secrets and both Presenters do not expose fields outside the allowlist.
9. Switch the display locale from Vietnamese to English; identify **which files** must change and **which files** stay untouched.
10. Propose a lower-layer-count approach for a simple API using a returned DTO and a pure mapper function while still preserving the Dependency Rule.

**Self-assessment hint:** a sound design lets you change presentation mechanisms **without modifying the Domain or Use Case algorithm**. Application owns the result contract, Presenter owns the View Model, Controller owns HTTP request/response handling, and the repository adapter owns queries. Each actor can only receive data authorized by Application across the boundary.

## 18. Summary

**Implementing an Output Boundary properly** means placing the result-output contract in the Application layer, having the Interactor depend only on that abstraction, and letting outer-layer Presenters implement the **Response Model → View Model** conversion. Language labels, date/currency formatting, and HTTP status codes belong to presentation adapters; access control, business rules, and publishable data belong inside.

This is a direct application of the **Dependency Rule**: the stable policy core does not depend on frameworks, UIs, or output mechanisms. With explicit Response Models, per-request Presenters, and boundary-level tests, a system can add HTTP, CLI, mobile, or any other interface with minimal disruption to business logic.
