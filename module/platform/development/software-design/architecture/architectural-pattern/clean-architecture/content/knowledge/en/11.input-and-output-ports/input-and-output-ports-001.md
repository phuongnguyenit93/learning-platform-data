# Input Port as a Contract for Executing an Application Capability

## 1. The Problem: One Application Capability, Many Ways to Invoke It

A learning platform allows learners to enroll in courses. Initially, this feature is triggered via HTTP: a learner clicks the **Enroll** button in the web UI. Later, the product team adds a command-line interface for the support team and an invocation channel from a mobile app.

If all business logic lives inside the HTTP controller, every new channel must either go through HTTP or duplicate the validation steps: whether the course is still open, whether the learner is already enrolled, whether prerequisites have been completed, and what needs to be persisted. If the controller directly executes SQL and sends notifications, a change in the web framework or database can force changes to application policy.

An **input port** (also called an *input boundary* or *inbound port* in many interpretations of Clean Architecture) solves this problem: it defines **the contract that outer-layer actors use to ask the application to perform a meaningful capability**.

For example, instead of requiring the controller to know enrollment details, the application exposes:

```ts
interface RequestCourseEnrollment {
  execute(command: RequestEnrollmentCommand):
    Promise<RequestEnrollmentResult>;
}
```

The HTTP controller, CLI adapter, or any other caller relies on this contract. The **use-case interactor** is the class or function that implements the contract, while domain entities/policies and output ports support it in making decisions and reading/writing data.

This lesson belongs to the **Input and Output Ports** chapter of Clean Architecture. Its focus is the input port: its purpose, ownership, request/response design, dependency direction, wiring, and testing. Output ports are introduced to place the input port accurately within the overall flow.

> **Key message:** An input port describes *"what action the application allows and what meaningful results it returns"*, not *"what JSON format an HTTP endpoint accepts"* or *"which SDK is called to do the work"*.

## 2. An Input Port Is a Boundary, Not an HTTP Endpoint

Let us distinguish three concepts that are frequently confused:

| Component | What does it expose? | Who defines/owns it? | Example |
| --- | --- | --- | --- |
| **HTTP endpoint** | Protocol, URL, method, authentication, status code, JSON schema of a channel | Delivery/transport layer | `POST /courses/:id/enrollments` |
| **Input port** | An application capability along with required input, outcomes, and business guarantees | Application layer | `RequestCourseEnrollment.execute(command)` |
| **Use-case interactor** | How that capability is executed: reading data, invoking domain logic, persisting results | Application layer | `RequestCourseEnrollmentInteractor` |

One input port does not necessarily correspond one-to-one with one HTTP endpoint. Multiple endpoints or channels may invoke the same use case; conversely, a single screen with multiple actions may invoke multiple different input ports. The number of contracts comes from **application capabilities**, not from the number of routes or buttons.

### 2.1. Key Characteristics

- **Owned by the application:** names and data types are driven by use-case needs, not by the framework or database vendor.
- **Protocol-independent:** does not accept `Express.Request`, `HttpServletRequest`, HTTP status codes, framework sessions, or ORM entities.
- **Clear intent:** methods typically express a user/actor action, such as `requestEnrollment`, `issueCertificate`, or `cancelBooking`.
- **Explicitly described outcomes:** distinguishes success, ineligibility, prior completion, and errors that callers need to handle.
- **Easily swappable adapters:** the same interactor can be invoked via REST, CLI, or a message consumer without changing domain policy.
- **Independently testable:** adapters are tested against the input port; interactors are tested via fake outbound dependencies.

**Do not equate the mere existence of an interface with a proper boundary.** An interface with `execute(request: Express.Request): Promise<Prisma.Enrollment>` still pulls protocol and ORM concerns into application policy.

### 2.2. Must an Input Port Always Be a Separate Interface?

In the classic Clean Architecture presentation, the controller calls an *input boundary* and the use-case interactor implements that boundary. In languages with interfaces, we can declare an explicit interface; in TypeScript, a function type or object type can also be used.

However, **there is no rule that every use case must have an `IUseCase` and `UseCaseImpl` pair**. If there is only one inbound adapter and no need to separate the contract from the class, the adapter can depend directly on an application class with a clear API. What matters is that the *dependency direction* still points from the outer layer into the application.

An explicit input port interface is especially useful when multiple adapters need a stable contract, when swapping the interactor in adapter tests, or when a module exposes a public API to other components. Do not create one just to satisfy a folder template.

## 3. Dependency Direction and Runtime Flow Are Not the Same

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> IP["Input port<br/>RequestCourseEnrollment"]
    CLI["CLI adapter"] --> IP
    UC["Application interactor"] --> IP
    UC --> DOM["Domain policy"]
    UC --> OP["Output ports<br/>CourseCatalog, EnrollmentRecords"]
    SQL["SQL adapters"] --> OP
    BOOT["Composition root"] --> HTTP
    BOOT --> CLI
    BOOT --> UC
    BOOT --> SQL
```

**Solid arrows in the diagram represent source-code dependencies.**

1. HTTP/CLI adapters know the input port interface defined by the application.
2. The interactor implements that interface, uses domain policy, and depends on output ports owned by the application side.
3. SQL adapters implement the output ports; the application does not import SQL adapters.
4. The composition root is allowed to know concrete implementations across layers in order to instantiate and wire them together.

At runtime, the flow may look like:

```text
User
  -> HTTP adapter
    -> RequestCourseEnrollment.execute(...)
      -> Use-case interactor
        -> CourseCatalog / LearningProgress / EnrollmentRecords (via ports)
        -> Domain policy
        -> EnrollmentRecords.registerOnce(...)
      <- RequestEnrollmentResult
    <- HTTP response
```

This is **control flow** going from outside to inside and back out. The Dependency Rule governs **source-code dependencies**, and does not forbid an interactor from calling an adapter object passed in through an interface.

### 3.1. How Do Input Ports and Output Ports Differ?

| Question | Input port | Output port for gateway/repository |
| --- | --- | --- |
| Direction of use | Outer layer asks the application to perform a capability | Use case asks the outside world for a capability |
| Contract owner | Application | Application (or inner layer owning the need) |
| Implementer | Use-case interactor | Persistence/API/notification adapter |
| Typical verbs | `requestEnrollment`, `cancelBooking`, `issueCertificate` | `findCourse`, `completedCourseIds`, `registerIfAbsent` |
| Data | Application command/query and meaningful outcomes | Read/write data or interaction results needed by the use case |
| What must not leak | HTTP request/response, SDK request, ORM model | SQL driver, HTTP client, provider-specific DTO |

**Terminology note:** In some Clean Architecture literature, *output boundary/output port* also refers to **the interface the use-case interactor uses to pass results to a presenter**, not just outbound gateways/repositories. Both meanings appear in practice; explicitly distinguish *presenter output boundary* from *outbound gateway port* to avoid confusion. This lesson uses "output port" primarily for gateways and explains presenters separately later.

## 4. From Business Requirements to a Meaningful Input Port

Assume the **Course Enrollment** use case has these requirements:

1. An authenticated learner may request enrollment for **themselves**.
2. If an enrollment already exists for the learner/course pair, return an "already enrolled" outcome and do not create another record.
3. The course must exist and still be open for enrollment.
4. The learner must have completed the prerequisite courses required by the course.
5. If eligible and not yet enrolled, create exactly one enrollment record; record an event to be published via a durable mechanism if the product requires notifications.
6. The use-case result does not assert that an email has already been sent or that a certificate has been issued.

To keep the example focused on the input port, assume there are no seat limits, payments, manual approvals, or re-enrollment-after-cancellation policies yet. If those requirements appear, they will change the contract and invariants.

### 4.1. Identify the Facts Actually Crossing the Input Port

**Requesting actor:** a learner already authenticated by the system. **Required data:** the trusted learner ID and the target course ID. There is no need to include the entire JWT token, HTTP headers, cookies, learner ORM entity, or UI form structure in the contract.

Input semantics:

| Field | Meaning | Trusted source |
| --- | --- | --- |
| `learnerId` | The learner enrolling themselves | Authenticated security context of the inbound adapter |
| `courseId` | The requested course | Route/CLI input, format-validated |

The word "trusted" does not mean the use case can blindly trust any caller. Every inbound adapter must perform appropriate authentication; the use case must also enforce authorization rules within its responsibility. If an admin-enrollment-on-behalf-of-learner feature is added later, introduce a separate use case or an explicit actor/authorization contract; do not simply let users submit an arbitrary `learnerId`.

### 4.2. Define Outputs by Business Outcomes

Outcomes to distinguish:

- `ENROLLED`: a new enrollment record has been persisted under storage guarantees.
- `ALREADY_ENROLLED`: a matching record already exists; no new record was created.
- `COURSE_NOT_FOUND`: the course does not exist.
- `COURSE_CLOSED`: the course is no longer open for enrollment.
- `MISSING_PREREQUISITES`: the learner is missing one or more prerequisite courses.

These outcomes **are not HTTP 200/404/409**. Adapters choose how to represent them per channel. A CLI can print a message, an HTTP API can return JSON, and a message consumer can record the outcome in business logs.

### 4.3. The Input Port Declares the Contract, Not the Algorithm

```ts
// enrollment/application/ports/request-course-enrollment.ts
export type RequestEnrollmentCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RequestEnrollmentResult =
  | Readonly<{ kind: "ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "ALREADY_ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>
  | Readonly<{ kind: "COURSE_CLOSED" }>
  | Readonly<{
      kind: "MISSING_PREREQUISITES";
      missingCourseIds: readonly string[];
    }>;

// Input port: a public capability of the application layer.
export interface RequestCourseEnrollment {
  execute(command: RequestEnrollmentCommand):
    Promise<RequestEnrollmentResult>;
}

export class InvalidEnrollmentCommandError extends Error {
  constructor() {
    super("Invalid enrollment command");
  }
}
```

Benefits of a *discriminated union* result type:

1. Callers can handle each `kind` explicitly without guessing from free-form message strings.
2. `enrollmentId` is present only when a record was actually saved or already existed.
3. The list of missing prerequisites is present only when the evaluation policy needs it.
4. No ORM rows, SQL error codes, SDK responses, or HTTP framework objects are leaked.
5. The contract can be reused across channels without creating a separate use case per transport.

`Promise` only reflects that use-case execution may be asynchronous because it performs I/O. It **does not require domain policy to be asynchronous as well**.

## 5. The Domain Holds the Rules; the Input Port Does Not Replace Entities

The use case needs to check whether the learner has completed all prerequisite courses. A pure domain function can perform this comparison.

```ts
// enrollment/domain/prerequisite-policy.ts
export function missingPrerequisiteCourseIds(
  requiredCourseIds: readonly string[],
  completedCourseIds: readonly string[]
): readonly string[] {
  const completed = new Set(completedCourseIds);
  return [...new Set(requiredCourseIds)]
    .filter((courseId) => !completed.has(courseId));
}
```

This is a simple domain rule. The function does not accept an HTTP request, read SQL, or call a learning SDK. If the prerequisite list is empty, the result is empty, meaning no prior courses are required.

**Do not confuse** `RequestCourseEnrollment.execute` with the owner of the prerequisite rule. The input port describes an application capability; the domain function evaluates a condition. When the rule expands into multiple academic policies, it can evolve into an appropriate domain policy/value object or aggregate behavior rather than being stuffed into a controller.

## 6. Outbound Dependencies: What Data the Use Case Needs

The interactor must:

1. Check whether the learner is already enrolled.
2. Look up the course's admission requirements.
3. Retrieve the learner's completed courses.
4. If eligible, register once under the no-duplicates invariant.

These I/O capabilities are **output ports/gateway ports** defined by the application based on actual needs.

```ts
// enrollment/application/ports/enrollment-dependencies.ts
export type CourseAdmission = Readonly<{
  courseId: string;
  openForEnrollment: boolean;
  requiredCourseIds: readonly string[];
}>;

export interface CourseCatalog {
  findForEnrollment(courseId: string):
    Promise<CourseAdmission | null>;
}

export interface LearningProgress {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}

export type ExistingEnrollment = Readonly<{
  enrollmentId: string;
}>;

export type EnrollmentRegistrationReceipt = Readonly<{
  kind: "CREATED" | "ALREADY_EXISTS";
  enrollmentId: string;
}>;

export interface EnrollmentRecords {
  findExisting(
    learnerId: string,
    courseId: string
  ): Promise<ExistingEnrollment | null>;

  // Ensures two enrollments are never created for the same learner/course pair.
  // When CREATED, persists the record and any event to publish (if applicable)
  // under the application's transaction guarantee.
  registerIfAbsent(input: Readonly<{
    learnerId: string;
    courseId: string;
  }>): Promise<EnrollmentRegistrationReceipt>;
}
```

Contract names reflect application needs rather than creating a `StorageManager` with every CRUD operation. `CourseCatalog` can be implemented with SQL or an API; the same applies to `LearningProgress`. The use case should not have to change merely because a storage vendor or framework changes.

**Important assumption of this example:** `findExisting` returns an existing enrollment record for the learner/course pair; we assume this pair can only be enrolled once in the business lifecycle. If the product allows canceling and re-enrolling, you must update the definition of "already enrolled", unique keys, and statuses allowed for new creation. Do not let an implicit `SELECT` silently dictate policy.

## 7. The Use-Case Interactor Implements the Input Port

The interactor lives in the application layer. It uses the input port to expose its API, outbound ports to fetch/persist data, and domain functions to apply rules:

```ts
// enrollment/application/request-course-enrollment-interactor.ts
import {
  InvalidEnrollmentCommandError,
  type RequestCourseEnrollment,
  type RequestEnrollmentCommand,
  type RequestEnrollmentResult
} from "./ports/request-course-enrollment";
import {
  type CourseCatalog,
  type LearningProgress,
  type EnrollmentRecords
} from "./ports/enrollment-dependencies";
import {
  missingPrerequisiteCourseIds
} from "../domain/prerequisite-policy";

export class RequestCourseEnrollmentInteractor
  implements RequestCourseEnrollment {
  constructor(
    private readonly records: EnrollmentRecords,
    private readonly courses: CourseCatalog,
    private readonly progress: LearningProgress
  ) {}

  async execute(
    command: RequestEnrollmentCommand
  ): Promise<RequestEnrollmentResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new InvalidEnrollmentCommandError();
    }

    // Prioritize recognizing repeated requests: an existing record is returned
    // even if the course closed after the initial enrollment.
    const existing = await this.records.findExisting(
      command.learnerId,
      command.courseId
    );
    if (existing !== null) {
      return {
        kind: "ALREADY_ENROLLED",
        enrollmentId: existing.enrollmentId
      };
    }

    const course = await this.courses.findForEnrollment(command.courseId);
    if (course === null) return { kind: "COURSE_NOT_FOUND" };
    if (!course.openForEnrollment) return { kind: "COURSE_CLOSED" };

    const completed = await this.progress.completedCourseIds(
      command.learnerId
    );
    const missing = missingPrerequisiteCourseIds(
      course.requiredCourseIds,
      completed
    );
    if (missing.length > 0) {
      return {
        kind: "MISSING_PREREQUISITES",
        missingCourseIds: missing
      };
    }

    // registerIfAbsent must prevent race conditions at write time,
    // not rely solely on the earlier findExisting read.
    const receipt = await this.records.registerIfAbsent({
      learnerId: command.learnerId,
      courseId: command.courseId
    });

    return {
      kind: receipt.kind === "CREATED"
        ? "ENROLLED"
        : "ALREADY_ENROLLED",
      enrollmentId: receipt.enrollmentId
    };
  }
}
```

### 7.1. Why Is This Application Orchestration?

The code in `execute` reads like a script:

1. Validate that the command has the required IDs.
2. Read existing enrollment state to handle retried commands.
3. Read course details.
4. Reject if the course is closed.
5. Read completed progress.
6. Invoke domain policy to determine whether prerequisites are missing.
7. Ask the port to write a record if absent, then return the outcome.

The interactor **never calls `SELECT` or `INSERT`**, **knows nothing about ORMs**, **knows nothing about HTTP status codes**, and **does not compute academic rules via scattered conditionals in a controller**.

### 7.2. Validation Order Is Part of the Behavioral Contract

The example checks for an existing enrollment **before** checking course open/closed status. Thus, an already-enrolled learner still receives `ALREADY_ENROLLED` if the course has just closed, rather than receiving `COURSE_CLOSED` and being unsure whether a retry created a new record.

This is a use-case decision, not a mandatory rule for every product. If the requirement is to check course status first in all situations, change the order and update the corresponding tests. **The input port should express stable meaningful outcomes**, while execution ordering is the interactor's responsibility according to acceptance criteria.

### 7.3. An Input Port Does Not Automatically Guarantee Concurrency Safety

Two requests may both read `findExisting = null` and then both proceed to `registerIfAbsent`. Therefore, the adapter must use a unique constraint, transaction, or equivalent atomic mechanism to ensure only one record is created. Naming a method `registerIfAbsent` does not turn two independent read/write calls into an atomic operation.

Another issue: course status or prerequisites can change after reading but before writing. If business requirements demand that conditions hold **at commit time**, the adapter and workflow must coordinate via versioning/transactions or re-verify against the appropriate source of truth. Do not claim the input port guarantees this when the contract only consists of read-then-write steps.

## 8. The HTTP Adapter Calls the Input Port Through the Shared Contract

The inbound HTTP adapter receives protocol data, authenticates the input source, and translates it into an application command. It can map the result to JSON/status codes.

```ts
// enrollment/adapters/http/enrollment-http-handler.ts
import {
  InvalidEnrollmentCommandError,
  type RequestCourseEnrollment,
  type RequestEnrollmentResult
} from "../../application/ports/request-course-enrollment";

// Simulated type for data already processed by authentication middleware.
type AuthenticatedEnrollmentHttpRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  courseIdParam: unknown;
}>;

type HttpResult = Readonly<{
  statusCode: number;
  body: unknown;
}>;

export class EnrollmentHttpHandler {
  constructor(
    private readonly enrollment: RequestCourseEnrollment
  ) {}

  async handle(
    request: AuthenticatedEnrollmentHttpRequest
  ): Promise<HttpResult> {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "UNAUTHENTICATED" } };
    }
    if (
      typeof request.courseIdParam !== "string" ||
      !request.courseIdParam.trim()
    ) {
      return { statusCode: 400, body: { error: "INVALID_COURSE_ID" } };
    }

    let result: RequestEnrollmentResult;
    try {
      result = await this.enrollment.execute({
        learnerId: request.principal.learnerId,
        courseId: request.courseIdParam
      });
    } catch (error) {
      if (error instanceof InvalidEnrollmentCommandError) {
        return { statusCode: 400, body: { error: "INVALID_COMMAND" } };
      }
      throw error; // Infrastructure errors bubble to appropriate error-handling middleware.
    }

    switch (result.kind) {
      case "ENROLLED":
        return {
          statusCode: 201,
          body: { enrollmentId: result.enrollmentId }
        };
      case "ALREADY_ENROLLED":
        return {
          statusCode: 200,
          body: { enrollmentId: result.enrollmentId, alreadyExists: true }
        };
      case "COURSE_NOT_FOUND":
        return { statusCode: 404, body: { error: result.kind } };
      case "COURSE_CLOSED":
        return { statusCode: 409, body: { error: result.kind } };
      case "MISSING_PREREQUISITES":
        return {
          statusCode: 409,
          body: {
            error: result.kind,
            missingCourseIds: result.missingCourseIds
          }
        };
    }
  }
}
```

**Notable points:**

- Do not put `Express.Request` or `Response` in the input port signature. The adapter snippet uses simulated types so learners do not need to install a specific framework.
- `learnerId` comes from the authenticated `principal`, **not from client-supplied JSON**.
- HTTP status codes live in the adapter, not in `RequestEnrollmentResult`.
- Network/SQL failures are not turned into `COURSE_NOT_FOUND`. A shared error handler can return HTTP 503 when the system is temporarily unavailable.
- The controller depends on the **input port interface**, not on a SQL class. Thus, the controller can be unit-tested with a fake port.

In a real system, whether the authentication middleware is correct, tokens are valid, roles/tenants have access permissions, rate limiting is enforced, and logs avoid sensitive data must be verified separately. An input port does not automatically ensure security merely by using a `principal` type.

## 9. A CLI or Event Adapter Can Also Use the Same Input Port

A CLI for support staff can use the same contract **provided** the authorized learner identity has been established and business policy does not change. For example, a trusted CLI program receives a context containing a verified learner identity:

```ts
// enrollment/adapters/cli/enrollment-cli-action.ts
import {
  type RequestCourseEnrollment
} from "../../application/ports/request-course-enrollment";

type VerifiedCliContext = Readonly<{
  learnerId: string;
  courseIdArgument: string;
}>;

export class EnrollmentCliAction {
  constructor(
    private readonly enrollment: RequestCourseEnrollment
  ) {}

  async run(context: VerifiedCliContext): Promise<string> {
    const result = await this.enrollment.execute({
      learnerId: context.learnerId,
      courseId: context.courseIdArgument
    });

    switch (result.kind) {
      case "ENROLLED":
        return "Enrollment successful: " + result.enrollmentId;
      case "ALREADY_ENROLLED":
        return "Already enrolled previously: " + result.enrollmentId;
      case "COURSE_NOT_FOUND":
        return "Course not found";
      case "COURSE_CLOSED":
        return "Course enrollment is closed";
      case "MISSING_PREREQUISITES":
        return "Missing prerequisites: " + result.missingCourseIds.join(", ");
    }
  }
}
```

The interactor and domain do not know whether the call came from web or CLI. Only **the adapter is responsible for presenting the result**.

If the CLI is for administrators enrolling **on behalf of someone else**, that is an action with different authorization requirements. It requires an authorization policy with clear ownership, or a dedicated input port such as `EnrollLearnerOnBehalfOfAdmin` when needed, rather than assuming any ID is trustworthy just because the CLI is "internal".

A message consumer can also act as an inbound adapter: it decodes the event, checks authenticity and idempotency, converts it into an application command, and handles errors/acks according to broker protocol. Broker retries must not produce duplicate enrollments; deduplication at the write boundary remains essential.

## 10. The Composition Root Wires One Interactor to Multiple Adapters

Do not let an HTTP handler instantiate repositories or use cases with `new PrismaClient()`. Concrete dependency assembly belongs in the outer region:

```ts
// bootstrap/main.ts — illustrating part of a composition root
const records = new SqlEnrollmentRecords(database);
const courses = new SqlCourseCatalog(database);
const progress = new SqlLearningProgress(database);

const requestEnrollment: RequestCourseEnrollment =
  new RequestCourseEnrollmentInteractor(
    records,
    courses,
    progress
  );

const httpHandler = new EnrollmentHttpHandler(requestEnrollment);
const cliAction = new EnrollmentCliAction(requestEnrollment);
```

This is **wiring illustration code**; concrete adapter classes, database connections, and imports are defined in the actual deployment setup. The composition root knows all implementations, while the domain/application only know the interfaces they own.

The practical benefit is: if you switch from SQL to a learning API, you can replace `SqlLearningProgress` with another adapter without changing the `RequestCourseEnrollment.execute` signature or prerequisite logic. If you add a mobile interface calling the existing HTTP API, the application is likewise not pulled into mobile-specific protocol details.

## 11. Input Ports and Output Boundaries for Presenters

In the example above, the interactor **returns a `RequestEnrollmentResult`**. The HTTP/CLI adapter maps the result for its respective channel. This is a simple, common approach in applications using Promises and synchronous request/response APIs.

Another Clean Architecture variant uses a **presenter output boundary**: instead of returning a result DTO directly to the controller, the interactor invokes an inner-defined interface so a presenter constructs the view model. Example of *an alternative design*:

```ts
// application/ports/enrollment-presenter.ts
export interface EnrollmentOutputBoundary {
  present(result: RequestEnrollmentResult): void | Promise<void>;
}

// Illustrates the idea; not a full replacement for the interactor above.
class EnrollmentInteractorWithPresenter {
  constructor(
    private readonly output: EnrollmentOutputBoundary
  ) {}

  async report(result: RequestEnrollmentResult): Promise<void> {
    await this.output.present(result);
  }
}
```

In this setup, an HTTP or UI presenter in the adapter layer implements `EnrollmentOutputBoundary` and converts the result into a view model. The interactor depends on the **presenter interface** in the application layer, without importing the concrete presenter class.

**Distinguish the two options clearly:**

1. **Return result:** the input port returns `Promise<RequestEnrollmentResult>`; the inbound adapter maps the result.
2. **Output boundary/presenter:** the input port may return `Promise<void>` or a minimal receipt; the interactor sends the result to the presenter port; the presenter adapter prepares the output.

There is no need to use both if doing so creates two duplicating sources of result data. Choose based on presentation control needs, asynchronicity, UI structure, and reasonable complexity. **The input port remains the entry point to an application capability in both approaches.**

### 11.1. Do Not Confuse Outbound Gateways with Presenters

A port like `EnrollmentRecords.registerIfAbsent` asks the outside world to **persist data**. A presenter output boundary asks the outside world to **present a result**. Both are invoked from the inside via interfaces, yet they differ in purpose, lifecycle, and semantics.

If a team calls both "OutputPort" without distinction, code reviews can easily confuse repositories with presenters. Name ports by capability and consumer group: `EnrollmentRecords`, `CourseCatalog`, `EnrollmentOutputBoundary`.

## 12. Testing Input Ports at Three Levels

### 12.1. Unit-Testing the Use-Case Interactor

The goal is to verify **the behavior of the application capability**, not SQL queries or HTTP status codes. Fake outbound ports allow exercising every branch without running a database.

```ts
// enrollment/application/request-course-enrollment-interactor.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { RequestCourseEnrollmentInteractor } from
  "./request-course-enrollment-interactor";
import {
  type EnrollmentRecords,
  type CourseCatalog,
  type LearningProgress
} from "./ports/enrollment-dependencies";

const command = {
  learnerId: "learner-7",
  courseId: "clean-architecture"
} as const;

test("enrolls exactly once when prerequisites are met", async () => {
  const calls: string[] = [];
  const records: EnrollmentRecords = {
    findExisting: async () => {
      calls.push("existing");
      return null;
    },
    registerIfAbsent: async (input) => {
      calls.push("register");
      assert.deepEqual(input, command);
      return { kind: "CREATED", enrollmentId: "enrollment-42" };
    }
  };
  const courses: CourseCatalog = {
    findForEnrollment: async (courseId) => {
      calls.push("course");
      return {
        courseId,
        openForEnrollment: true,
        requiredCourseIds: ["intro-programming"]
      };
    }
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => {
      calls.push("progress");
      return ["intro-programming"];
    }
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  const result = await port.execute(command);

  assert.deepEqual(result, {
    kind: "ENROLLED",
    enrollmentId: "enrollment-42"
  });
  assert.deepEqual(
    calls,
    ["existing", "course", "progress", "register"]
  );
});

test("does not look up course/progress or write again when already enrolled", async () => {
  const records: EnrollmentRecords = {
    findExisting: async () => ({ enrollmentId: "enrollment-old" }),
    registerIfAbsent: async () => {
      throw new Error("Register must not run");
    }
  };
  const courses: CourseCatalog = {
    findForEnrollment: async () => {
      throw new Error("Course lookup must not run");
    }
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => {
      throw new Error("Progress lookup must not run");
    }
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  assert.deepEqual(await port.execute(command), {
    kind: "ALREADY_ENROLLED",
    enrollmentId: "enrollment-old"
  });
});
```

The first test verifies success and the expected calls. The second test verifies idempotent replay behavior according to the chosen rule. When optimizing I/O later, avoid asserting strict call order on everything if ordering does not affect outcomes; in this example, checking for an existing enrollment first is **an intentional part of the behavior**.

### 12.2. Testing Rejection Branches and Race Conditions

```ts
test("does not persist when prerequisites are missing", async () => {
  let writes = 0;
  const records: EnrollmentRecords = {
    findExisting: async () => null,
    registerIfAbsent: async () => {
      writes++;
      return { kind: "CREATED", enrollmentId: "unexpected" };
    }
  };
  const courses: CourseCatalog = {
    findForEnrollment: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: ["intro-programming", "data-structures"]
    })
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => ["intro-programming"]
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  assert.deepEqual(await port.execute(command), {
    kind: "MISSING_PREREQUISITES",
    missingCourseIds: ["data-structures"]
  });
  assert.equal(writes, 0);
});

test("returns ALREADY_ENROLLED when concurrent write finds an existing record", async () => {
  const records: EnrollmentRecords = {
    findExisting: async () => null,
    // Another request already registered before write time.
    registerIfAbsent: async () => ({
      kind: "ALREADY_EXISTS",
      enrollmentId: "enrollment-created-elsewhere"
    })
  };
  const courses: CourseCatalog = {
    findForEnrollment: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: []
    })
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => []
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  assert.deepEqual(await port.execute(command), {
    kind: "ALREADY_ENROLLED",
    enrollmentId: "enrollment-created-elsewhere"
  });
});
```

The final fake test shows that the interactor **handles the adapter result properly** during a write race. It **does not prove** that the real SQL adapter has proper unique constraints or transactions; that requires integration testing.

### 12.3. Unit-Testing Inbound Adapters with a Fake Input Port

To test the HTTP handler, we can provide a fake implementing the same application interface:

```ts
// enrollment/adapters/http/enrollment-http-handler.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  type RequestCourseEnrollment
} from "../../application/ports/request-course-enrollment";
import { EnrollmentHttpHandler } from "./enrollment-http-handler";

test("HTTP passes only authenticated identity to the input port", async () => {
  const fakePort: RequestCourseEnrollment = {
    execute: async (command) => {
      assert.deepEqual(command, {
        learnerId: "authenticated-learner",
        courseId: "clean-architecture"
      });
      return { kind: "ENROLLED", enrollmentId: "enrollment-42" };
    }
  };
  const handler = new EnrollmentHttpHandler(fakePort);
  const response = await handler.handle({
    principal: { learnerId: "authenticated-learner" },
    courseIdParam: "clean-architecture"
  });

  assert.deepEqual(response, {
    statusCode: 201,
    body: { enrollmentId: "enrollment-42" }
  });
});
```

This test needs no database. It proves the adapter receives the domain-neutral result from the input port, converts it to the right status/JSON, and passes identity from the authenticated context. Real authentication middleware and unauthorized cases must be tested separately.

### 12.4. Integration/Contract Tests for Output Ports

Key guarantees to verify at the outer layer:

| Boundary | What to verify with integration tests |
| --- | --- |
| `CourseCatalog` | Does not leak ORM rows/DTOs; returns `null` only when the course truly does not exist |
| `LearningProgress` | Completed list matches business semantics, excluding in-progress courses |
| `EnrollmentRecords.registerIfAbsent` | Two concurrent requests create only one enrollment; both receive the appropriate ID |
| Transaction/outbox | Creates event only when the new enrollment commits; rollback leaves no phantom events |
| HTTP adapter and authentication middleware | Identity comes from a genuinely verified context; clients cannot spoof IDs |
| Retry/connection failures | Does not return `COURSE_NOT_FOUND` on SQL/API timeout; uncertain outcomes are handled properly |

Input ports help separate **what to test** between application and adapters. Never equate a unit test using a fake repository with proof that the system resists race conditions in production.

## 13. An Input Port Contract Must Specify Both Success and Failure

A well-designed input port has more than a parameter list. It also defines **semantics**:

### 13.1. Expected Business Outcomes

`COURSE_CLOSED` and `MISSING_PREREQUISITES` are **expected** policy rejections; they belong in the result union. Similarly, `ALREADY_ENROLLED` is a well-defined duplicate scenario.

An input port returning only `boolean` forces adapters to guess: does `false` mean course not found, enrollment closed, missing prerequisites, or database failure? That destroys meaning and introduces implicit coupling.

### 13.2. Precondition Violations and Invalid Data

Input from the web may be malformed, missing IDs, overly long, or contain disallowed data. Adapters must validate at the protocol boundary; the application should also guard critical preconditions because the use case may be called from other adapters.

In the example, a command with blank IDs throws `InvalidEnrollmentCommandError`. That is not a "learner missing prerequisites" result and should be mapped appropriately in the adapter. If you want the application contract not to throw for precondition errors, you can add `INVALID_INPUT` to the result type, but do so consistently—do not randomly mix throwing and returning incompatible results.

### 13.3. Technical Failures and Uncertain Outcomes

When SQL or the learning system times out, do not turn the error into `COURSE_NOT_FOUND`. A timeout during a write step can occur **after the database has already committed**. If the client retries, storage-level uniqueness and reconciliation/receipt mechanisms are required to return a sensible outcome.

Use an error hierarchy/result type suited to your project, ensuring callers can distinguish:

- **Rejected by business policy** because conditions are not met.
- **Currently unable to process** due to infrastructure failure.
- **Uncertain whether the operation committed** due to lost response.

**An input port does not automatically create idempotency or exactly-once guarantees.** That responsibility requires explicit contracts and implementations in the corresponding storage/workflow.

### 13.4. Access Control Is Application Policy, Not Just Middleware

Inbound adapters authenticate callers and extract a trusted identity. The use case must enforce application rules regarding **who may request this capability for which target**. For self-enrollment, the adapter provides the logged-in learner's `learnerId`; for admin enrollment on someone's behalf, roles/permissions and target scope must be checked via an explicit policy.

Do not build a catch-all input port `execute(actorId, targetLearnerId, bypassRules)` just so every caller can reuse it. A `bypassRules` flag moves policy-override authority to callers and makes the boundary hard to audit. Privileged capabilities should have separate contracts and controlled authorization.

## 14. Keep Input Ports Small Enough Without Going to Extremes

### 14.1. One Application Capability, Not a Catch-All Gateway

Poor design:

```ts
// Discouraged:
interface ApplicationController {
  execute(action: string, payload: any): Promise<any>;
}
```

This loses action semantics, preconditions, types, and outcomes; when adding new capabilities, every adapter ends up guessing action names and payload shapes.

Good design usually exposes a clear goal such as `RequestCourseEnrollment`, `CancelEnrollment`, `IssueCertificate`, or `RequestRefund`. However, an interface can contain multiple methods **that genuinely belong to the same capability and consumer group** if that improves cohesion. There is no rule requiring "exactly one method per interface".

### 14.2. An Input Port Need Not Know External Systems

Do not pass `DbTransaction`, `PaymentSdkClient`, or `HttpResponseWriter` as input parameters for "flexibility". Those details belong to infrastructure or wiring. If the use case needs to send notifications, it should depend on an output port describing notification or outbox writing, rather than accepting an SDK client directly from the controller.

### 14.3. Do Not Design Contracts for Speculative Futures

If there is currently only one enrollment flow, the input port should express the known requirements. Do not create a `BaseUseCase<In, Out>` hierarchy with 20 configuration hooks, strategies for every auth type, and factories for nonexistent databases.

When a genuinely different need arises, refactor the contract deliberately. The goal is **stability against non-domain changes**, not predicting every future feature.

## 15. When UI, Infrastructure, or Policy Changes, What Must Change?

| Change | Typically affected components | Must the input port change? |
| --- | --- | --- |
| Switching Express to Fastify | HTTP adapter, bootstrap | No, if application capability and outcomes stay the same |
| Adding a CLI for the same workflow | CLI adapter, wiring | No |
| Switching SQL to a data API | Outbound adapter, integration tests | No, if read/write semantics stay the same |
| Changing JSON response from `snake_case` to `camelCase` | Presenter/HTTP adapter | No |
| Changing policy to require an extra prerequisite certificate | Domain policy and use case if new data is needed | Possibly not, if input/output still express it |
| Adding a `WAITLISTED` status for full courses | Domain, workflow, output contract, adapters | Likely needs a new meaningful result variant |
| Allowing admins to enroll on behalf of learners | Authorization/use case and possibly a separate input port | May need a new contract; avoid policy-bypass flags |
| Returning `PENDING_APPROVAL` instead of immediate enrollment | Workflow/application and result type | Likely needs contract semantics updated |

Do not try to freeze interfaces at all costs. **Genuine business changes** legitimately change input ports. What to avoid is SQL/HTTP/SDK changes forcing unnecessary edits to business contracts.

### 15.1. Versioning and Compatibility

If an input port is used by other modules as an internal public API, treat signature changes as contract changes: adding a required field, changing the meaning of `ENROLLED`, or removing a variant can break callers. Use type checking, contract tests, module versioning, or compatibility phases when there are multiple consumers.

Do not automatically version every interface just because the HTTP API has `/v1`. Versioning decisions depend on consumer count, deployment model, and the project's change process.

## 16. Anti-Patterns to Avoid

| Symptom | Why is it problematic? | How to fix it |
| --- | --- | --- |
| Input port accepts `Express.Request` | Application depends on the web framework | Map to an application command in the HTTP adapter |
| Input port returns `Prisma.Enrollment` | Leaks schema and ORM types | Return a meaningful result/response model |
| Controller runs SQL and evaluates policy | Duplicates business logic across channels; hard to test | Call interactor through the input port |
| Interactor calls `new SqlRepository` directly | Reverses the Dependency Rule | Inject output port; wire in the composition root |
| Every route creates a distinct use case for the same capability | Duplicates logic and spreads changes | Share the input port when semantics match |
| One `ApplicationGateway.execute(any)` for everything | Loses type safety and capability meaning | Define contracts per concrete action |
| Input port has a `skipChecks = true` flag | Callers can bypass business policy | Separate privileged capabilities and authorization |
| Turning infrastructure errors into `COURSE_NOT_FOUND` | Hides outages and returns false business results | Distinguish technical errors from business outcomes |
| Assuming a pre-write check prevents duplicates | Concurrent requests can still double-write | Enforce uniqueness/atomicity at write time |
| Treating `ENROLLED` as email delivered | Conflates DB commit with external side effects | Define semantics explicitly; use outbox if needed |
| Creating `IUseCase` for every function without reason | Adds abstraction without reducing coupling | Use explicit interfaces where they add clear value |
| Testing only by mocking HTTP or ORM | Fails to verify use-case behavior independently | Fake input/output ports; unit + integration test at the right layers |

## 17. Exercise: Designing an Input Port for Certificate Requests

A training system allows learners to request certificate issuance after completing a course. Requirements:

- Only authenticated learners may request a certificate for themselves.
- They must have completed the course per program rules and not already have an issued certificate.
- If a certificate already exists, return a reference to it.
- When eligible, the system **records an issuance request** so a worker generates the PDF and stores it in object storage.
- The API must not return `ISSUED` when merely queued; it must distinguish `ACCEPTED_FOR_PROCESSING` from `ISSUED`.
- Both the REST API and an authorized CLI task must invoke the same capability.
- If recording the request succeeds but the response is lost, retries must not unintentionally create duplicate requests.

**Tasks:**

1. Name the input port after the application capability and define the command and meaningful outcomes.
2. List the required outbound ports: reading completion results, reading existing certificates, and recording the issuance request.
3. Propose an interactor executing in the right order, calling domain policy only when needed.
4. Show where the HTTP adapter obtains `learnerId` and how it maps `ACCEPTED_FOR_PROCESSING` to a response.
5. Define the transaction/idempotency boundary between recording the issuance request and the PDF-generation side effect.
6. Write two interactor unit tests and one contract test for the storage adapter.

### 17.1. Reference Solution Guide

An input port can be written as:

```ts
export type RequestCertificateCommand = Readonly<{
  learnerId: string;     // from authenticated identity
  courseId: string;
}>;

export type RequestCertificateResult =
  | Readonly<{
      kind: "ACCEPTED_FOR_PROCESSING";
      requestId: string;
    }>
  | Readonly<{
      kind: "ALREADY_ISSUED";
      certificateId: string;
    }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>;

export interface RequestCertificate {
  execute(command: RequestCertificateCommand):
    Promise<RequestCertificateResult>;
}
```

The interactor can use `CourseCompletionReader`, `CertificateCatalog`, and `CertificateIssuanceRequests`. It checks for an existing certificate record first, checks completion eligibility, and then calls a method to **record the request if absent**. If two concurrent requests ask for the same certificate, the adapter must enforce uniqueness on the business key and return the same receipt or appropriate state—never rely solely on the pre-read check to prevent duplicates.

**Distinguish key states:**

- `ACCEPTED_FOR_PROCESSING` means only that the request has been durably recorded and queued under contract; no PDF exists yet.
- `ALREADY_ISSUED` appears only when a finalized certificate actually exists.
- If a prior request is already in progress, the contract may need `ALREADY_PENDING` with the request ID, or specify that `ACCEPTED_FOR_PROCESSING` returns the existing ID. This choice must be clarified with the product team.
- If the PDF worker fails, the process needs failure/retry/reconciliation states rather than having the input port report permanent issuance success.

The HTTP adapter can return 202 Accepted for `ACCEPTED_FOR_PROCESSING`, 200 OK for `ALREADY_ISSUED`, and appropriate rejections for ineligibility. The CLI adapter can print `"Request recorded; tracking ID: ..."` without involving HTTP. Status numbers are protocol representations, not input port data.

**Testing hints:** an ineligible learner never triggers recording a request; an already-issued certificate returns its reference without creating a new request; two concurrent commands through the storage adapter create only one request in a valid state; the issuance processing event is recorded only after commit. Unit tests with fake ports do not replace database transaction tests.

## 18. Pre-Finalization Input Port Review Checklist

Walk from requirements to source code in order:

1. **Identify actor and capability:** "Who is asking the application to do what?" rather than "Which method does this route use?"
2. **Identify trust boundaries:** caller identity, action permissions, which data is user-supplied vs. from an authoritative source.
3. **Define command/query:** which fields are genuinely needed by the use case, and what needs converting/normalizing at the boundary?
4. **Define results:** which business states must callers distinguish to decide their next action?
5. **Identify domain policy:** invariants belonging to entities/aggregates or cross-concept rules without a natural owner?
6. **Identify outbound dependencies:** what needs to be read/written, which ports hide external systems, and what are their guarantees?
7. **Design the interactor:** does the orchestration flow read like a business script without SQL/HTTP or duplicated policy?
8. **Create inbound adapters:** do HTTP/CLI/event adapters share the contract and map outcomes per protocol?
9. **Wire at the composition root:** is the interactor injected with output ports, and do adapters depend on the input port in the right direction?
10. **Test in layers:** fake output ports for the use case, fake input port for the controller, integration/contract tests for real adapters.
11. **Review concurrency/idempotency:** are promises like "created" or "issued" guaranteed at commit time and on retries?
12. **Review necessity:** does the interface solve a real boundary or merely add classes to match a template?

## 19. Conclusion

**An input port is a contract exposing a capability of the application layer.** It allows outer-layer actors—HTTP controllers, CLIs, event consumers, or other UI adapters—to ask a use-case interactor to execute behavior via a command/query and receive business-meaningful results. The contract belongs to the application and contains no HTTP requests, ORM entities, database drivers, or SDK responses.

The interactor implements the input port and coordinates domain policies and the necessary output ports to read/write data. Outbound adapters implement those ports, and the composition root wires concrete implementations. **The Dependency Rule holds because the source code of outer mechanisms depends on inner contracts**, not because a project has four folders or every use case has a boilerplate interface.

A good input port is small enough and explicit enough: it expresses the exact capability users need, distinguishes success/rejection/retry outcomes, does not disguise infrastructure errors as business outcomes, and carries sound consistency guarantees on writes. Fewer methods or classes do not automatically make architecture good; **policy independence, changeability, and testability** are the real goals.

When reviewing, ask yourself: **"If I replace the entire HTTP framework and database while keeping the enrollment capability unchanged, can I keep the input port, interactor, and domain policy intact?"** If yes, the boundary is genuinely protecting your application from outer details.
