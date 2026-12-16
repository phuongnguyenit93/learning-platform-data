# Choosing Between Returning Results Directly and Calling an Output Boundary Based on Needs

## 1. The Design Problem

In **Clean Architecture**, use cases live in the application policy layer, while HTTP controllers, CLIs, presenters, databases, and frameworks live in outer rings. The **Dependency Rule** requires source-code references to point inward. Once a use case finishes processing, however, how should it deliver its result to the caller?

Two common approaches exist:

1. **Return results directly:** the use-case method returns a response model/DTO or a result type distinguishing business successes and failures. An outer controller or presenter receives that result and converts it into HTTP JSON, a ViewModel, or CLI text.
2. **Call an output boundary:** the use case holds a reference to an **interface defined by the application layer**. Upon finishing, the use case invokes a method on that interface; an outer presenter implements the interface and converts the data into the appropriate representation.

Both approaches **can comply with the Dependency Rule**. They differ in the coordination protocol between the use case and presentation, the degree of control inversion, extensibility needs, and design overhead. **There is no rule requiring every use case in Clean Architecture to have a separate presenter class or output interface.**

### Learning Objectives

After this lesson, the learner will be able to:

- Distinguish **input ports**, **output boundaries/output ports for presenters**, and **outbound gateway ports** for databases/external services.
- Explain why returning a framework-neutral DTO does not violate the Dependency Rule.
- Design both approaches for the same use case without letting the core import HTTP, ORMs, or UI libraries.
- Choose an approach based on current needs: simplicity, delivery channels, multi-outcome handling, presenter lifecycle, and async requirements.
- Test business policy, output contracts, and adapter data conversions independently.

## 2. Clarifying Terminology: Not All Ports Are Alike

A system can have multiple boundaries and interfaces, so we must know **who calls whom and who owns the data types**.

| Component | Role | Runtime call direction | Source-code dependency direction |
| --- | --- | --- | --- |
| **Input port / input boundary** | Exposes operations supported by the application | Controller → use case | Outer adapter → application definition |
| **Input command** | Input data for the operation | Controller passes into use case | Application type, free of HTTP requests |
| **Response model / output DTO** | Protocol-neutral outcome data | Use case returns or passes to presenter | Type owned by application |
| **Output boundary for presenter** | Contract for use case to send results to render | Use case → concrete presenter at runtime | Use case → inner interface ← outer presenter |
| **Outbound gateway port** | Contract to fetch/persist data, invoke payments, emit events | Use case → repository/gateway adapter at runtime | Use case → inner interface ← outer adapter |
| **Composition root** | Instantiates implementations and wires dependencies | Assembles before execution | Allowed to know both use cases and adapters |

An **input boundary** does not have to be an interface in every language. A `CheckCertificateEligibility` class with an `execute(command)` method can itself serve as the application API called by controllers. When multiple implementations, dependency testing, or full Clean Architecture style are desired, extracting an input port interface is a design choice.

**Output boundary** in this lesson refers to the interface through which a **presenter** receives results. It differs from a **gateway port** such as `ProgressReader`: both are owned by inner layers, but an output boundary is about **presenting outcomes**, whereas a gateway is about **external capabilities required to execute the use case**.

## 3. Comparing Both Approaches Visually

### 3.1. Option A — Returning Results Directly

~~~mermaid
flowchart LR
  Request["HTTP / CLI"] --> Controller["Controller / input adapter"]
  Controller -->|"execute(command)"| UC["Use case"]
  UC -->|"returns EligibilityResult"| Controller
  Controller --> Mapper["Presenter / response mapper"]
  Mapper --> Request
  UC -->|"calls via port"| Reader["ProgressReader (interface in core)"]
  Sql["SQL adapter"] -.->|"implements"| Reader
  Sql --> Database[("Database")]
~~~

The use case does not import the controller or mapper. It merely returns an **EligibilityResult** type defined by the application itself. Controller code depends on that result type to decide how to present it. Returning a value up the call stack **does not create an import dependency from core out to the UI**.

### 3.2. Option B — Calling an Output Boundary

~~~mermaid
flowchart LR
  Request["HTTP / CLI"] --> Controller["Controller / input adapter"]
  Controller -->|"execute(command)"| UC["Use case"]
  UC -->|"presentFound / presentNotFound"| Port["EligibilityOutputBoundary<br/>interface in core"]
  Presenter["HTTP / CLI Presenter"] -.->|"implements"| Port
  Presenter --> Request
  UC --> Reader["ProgressReader<br/>gateway port in core"]
  Sql["SQL adapter"] -.->|"implements"| Reader
  Sql --> Database[("Database")]
~~~

At runtime, the use case invokes a method implemented by an outer presenter. **Even so, the use case imports only the interface declared by the core itself**, never the concrete HTTP presenter class. Outward runtime calls and inward source-code dependencies do not conflict.

**Note:** diagrams show logical components and relationships, not a mandate to split controllers, use cases, and presenters into separate processes or microservices. All of them can run inside the same application.

## 4. End-to-End Example: Checking Certificate Eligibility

A learning platform lets learners check whether they are eligible for an end-of-course certificate. Business data includes:

- Total module count and completed module count.
- Final course score, which may **not yet be recorded**.
- Corresponding learner and course.

Illustrative rules:

1. Complete **all** modules.
2. Have a valid final score of **at least 80/100**.
3. If ineligible, return **business reason codes**; do not construct UI messages, HTTP status codes, or UI elements inside the core.
4. If no learning progress is found for that learner, return a `not_found` result.

The goal here is **reading and evaluating eligibility**, not issuing certificates or persisting writes. Both output approaches will use **the exact same policy** and **the exact same gateway port** so their differences stand out clearly.

### 4.1. Shared Model and Policy

Illustrative file **src/core/check-certificate-eligibility.ts**:

~~~ts
export type Progress = Readonly<{
  courseId: string;
  learnerId: string;
  totalModules: number;
  completedModules: number;
  finalScore: number | null;
}>;

export interface ProgressReader {
  // Query is scoped by both course and learner.
  findByCourseAndLearner(
    courseId: string,
    learnerId: string,
  ): Promise<Progress | null>;
}

export type CheckEligibilityInput = Readonly<{
  courseId: string;
  learnerId: string;
}>;

export type IneligibilityReason =
  | "MODULES_INCOMPLETE"
  | "SCORE_NOT_RECORDED"
  | "SCORE_TOO_LOW";

export type EligibilityResult =
  | Readonly<{
      kind: "found";
      courseId: string;
      eligible: boolean;
      reasonCodes: readonly IneligibilityReason[];
    }>
  | Readonly<{
      kind: "not_found";
      courseId: string;
    }>;

export class InvalidProgressError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Pure policy: no DB reads, no HTTP calls, no UI formatting.
export function evaluateEligibility(progress: Progress): {
  eligible: boolean;
  reasonCodes: readonly IneligibilityReason[];
} {
  if (
    !Number.isSafeInteger(progress.totalModules) ||
    progress.totalModules < 1 ||
    !Number.isSafeInteger(progress.completedModules) ||
    progress.completedModules < 0 ||
    progress.completedModules > progress.totalModules
  ) {
    throw new InvalidProgressError("INVALID_MODULE_PROGRESS");
  }

  if (
    progress.finalScore !== null &&
    (!Number.isInteger(progress.finalScore) ||
      progress.finalScore < 0 ||
      progress.finalScore > 100)
  ) {
    throw new InvalidProgressError("INVALID_FINAL_SCORE");
  }

  const reasons: IneligibilityReason[] = [];
  if (progress.completedModules !== progress.totalModules) {
    reasons.push("MODULES_INCOMPLETE");
  }
  if (progress.finalScore === null) {
    reasons.push("SCORE_NOT_RECORDED");
  } else if (progress.finalScore < 80) {
    reasons.push("SCORE_TOO_LOW");
  }

  return {
    eligible: reasons.length === 0,
    reasonCodes: reasons,
  };
}
~~~

Notable points:

- `ProgressReader` is a **gateway port**. A database adapter implements it, while entities/use cases know nothing about tables, columns, ORMs, or SQL.
- `EligibilityResult` is an **output model**. Its `kind` branch represents a business outcome, not an HTTP code.
- Fixed reason codes allow web adapters to translate into Vietnamese, English, or UI badges without putting display logic in the core.
- Invariants like `completedModules <= totalModules` are checked in the policy. Adapters must still parse external data safely rather than letting corrupted records silently turn into valid outcomes.
- `learnerId` must come from a trusted identification mechanism in the input layer, never arbitrarily from a client-supplied body field.

## 5. Option A: Use Case Returns EligibilityResult Directly

Illustrative file **src/core/eligibility-direct.ts**:

~~~ts
import {
  evaluateEligibility,
  InvalidProgressError,
  type CheckEligibilityInput,
  type EligibilityResult,
  type ProgressReader,
} from "./check-certificate-eligibility";

export class CheckEligibilityDirect {
  constructor(private readonly progress: ProgressReader) {}

  async execute(
    input: CheckEligibilityInput,
  ): Promise<EligibilityResult> {
    const record = await this.progress.findByCourseAndLearner(
      input.courseId,
      input.learnerId,
    );
    if (!record) {
      return { kind: "not_found", courseId: input.courseId };
    }

    // Never use a record accidentally belonging to another learner/course.
    if (
      record.courseId !== input.courseId ||
      record.learnerId !== input.learnerId
    ) {
      throw new InvalidProgressError("MISMATCHED_PROGRESS_IDENTITY");
    }

    const decision = evaluateEligibility(record);
    return {
      kind: "found",
      courseId: record.courseId,
      eligible: decision.eligible,
      reasonCodes: decision.reasonCodes,
    };
  }
}
~~~

The use case performs three application responsibilities: **read data**, **invoke policy**, and **build a neutral output DTO**. No presenter interface is needed because there are no callbacks, lifecycle constraints, or multi-step emissions inside the use case.

Clear advantages:

- Readable API: `const result = await useCase.execute(command)`.
- The caller decides which presenter to invoke, how to map, and when to send the response.
- Unit tests easily assert **outcomes and reason codes** by value equality.
- No stateful presenter instances or presenter lifecycles to manage.

**Do not confuse returning directly with returning HTTP objects from a use case.** Returning core-owned `EligibilityResult` is valid; returning Express `Response`, `HttpStatus`, or a UI-component-coupled ViewModel from the core violates the desired dependency direction.

## 6. Outer Presenter/Mapper When Returning Directly

In our example, the HTTP API returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "course_id": "CLEAN-101",
  "eligible": false,
  "reasons": ["MODULES_INCOMPLETE", "SCORE_TOO_LOW"]
}
~~~

This is an **HTTP contract**, not the `EligibilityResult` object itself.

### 6.1. Translating Input and Output in the HTTP Adapter

Illustrative file **src/adapters/http/eligibility-http.ts**:

~~~ts
import type {
  CheckEligibilityInput,
  EligibilityResult,
} from "../../core/check-certificate-eligibility";

export type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: string }>;
  // Principal produced by authentication middleware.
  principal?: Readonly<{ learnerId: string }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

type ParsedRequest =
  | { kind: "ok"; command: CheckEligibilityInput }
  | { kind: "error"; response: HttpResponse };

export function parseEligibilityRequest(
  req: HttpRequest,
): ParsedRequest {
  if (!req.principal?.learnerId) {
    return {
      kind: "error",
      response: { status: 401, body: { error: "UNAUTHENTICATED" } },
    };
  }
  const courseId = req.params.courseId?.trim();
  if (!courseId) {
    return {
      kind: "error",
      response: { status: 400, body: { error: "MISSING_COURSE_ID" } },
    };
  }
  return {
    kind: "ok",
    command: { courseId, learnerId: req.principal.learnerId },
  };
}

export function eligibilityToHttp(
  result: EligibilityResult,
): HttpResponse {
  if (result.kind === "not_found") {
    return {
      status: 404,
      body: { error: "PROGRESS_NOT_FOUND" },
    };
  }
  return {
    status: 200,
    body: {
      course_id: result.courseId,
      eligible: result.eligible,
      reasons: [...result.reasonCodes],
    },
  };
}
~~~

The controller accepts the framework request, maps it through validated adapter structures, and invokes the use case. Illustrative file **src/adapters/http/direct-eligibility-handler.ts**:

~~~ts
import { CheckEligibilityDirect } from "../../core/eligibility-direct";
import {
  eligibilityToHttp,
  parseEligibilityRequest,
  type HttpRequest,
  type HttpResponse,
} from "./eligibility-http";

export class DirectEligibilityHandler {
  constructor(private readonly useCase: CheckEligibilityDirect) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const parsed = parseEligibilityRequest(request);
    if (parsed.kind === "error") return parsed.response;

    const result = await this.useCase.execute(parsed.command);
    return eligibilityToHttp(result);
  }
}
~~~

The example **intentionally lets unexpected infrastructure errors bubble up** to HTTP boundary middleware/exception handlers for logging with correlation IDs and safe 5xx responses. Never turn a database timeout into `not_found` or `eligible=false`, because those are business outcomes distinct from **unable to verify**.

### 6.2. One Result Can Serve Multiple Channels

If a CLI is needed, we can write a separate **CLI presenter**:

~~~ts
import type { EligibilityResult } from "../../core/check-certificate-eligibility";

export function eligibilityToCli(result: EligibilityResult): string {
  if (result.kind === "not_found") {
    return "Course progress not found.";
  }
  if (result.eligible) {
    return "Learner is eligible for the certificate.";
  }
  return "Not eligible yet: " + result.reasonCodes.join(", ");
}
~~~

The same neutral output model can be rendered as HTTP JSON, CLI text, GraphQL, or UI without **requiring a switch to callbacks**. Having multiple display channels alone is not a decisive reason to require an output boundary.

## 7. Option B: Use Case Calls an Output Boundary

In the **Interactor → Output Boundary → Presenter** style of Clean Architecture, the use case does not return an output DTO to the controller for mapping; instead, the interactor reports results through an **output interface**.

Illustrative file **src/core/eligibility-presented.ts**:

~~~ts
import {
  evaluateEligibility,
  InvalidProgressError,
  type CheckEligibilityInput,
  type EligibilityResult,
  type ProgressReader,
} from "./check-certificate-eligibility";

type Found = Extract<EligibilityResult, { kind: "found" }>;
type NotFound = Extract<EligibilityResult, { kind: "not_found" }>;

// Contract owned by application; never imports concrete presenter classes.
export interface EligibilityOutputBoundary {
  presentFound(result: Found): void;
  presentNotFound(result: NotFound): void;
}

export class CheckEligibilityPresented {
  constructor(
    private readonly progress: ProgressReader,
    private readonly output: EligibilityOutputBoundary,
  ) {}

  async execute(input: CheckEligibilityInput): Promise<void> {
    const record = await this.progress.findByCourseAndLearner(
      input.courseId,
      input.learnerId,
    );
    if (!record) {
      this.output.presentNotFound({
        kind: "not_found",
        courseId: input.courseId,
      });
      return;
    }
    if (
      record.courseId !== input.courseId ||
      record.learnerId !== input.learnerId
    ) {
      throw new InvalidProgressError("MISMATCHED_PROGRESS_IDENTITY");
    }

    const decision = evaluateEligibility(record);
    this.output.presentFound({
      kind: "found",
      courseId: record.courseId,
      eligible: decision.eligible,
      reasonCodes: decision.reasonCodes,
    });
  }
}
~~~

**Difference from Option A:** `execute` returns `Promise<void>`. Creating the output is still decided by the use case, yet **the receiver** is an interface in the application layer. `presentFound` and `presentNotFound` represent outcome branches; they **contain no HTTP 200/404 or display strings**.

Another valid variant uses just one method `present(result: EligibilityResult)`. If an interface grows too many methods like `presentFound`, `presentMissing`, `presentInvalid`, `presentLoading` without substantive semantic differences, consider trimming it to avoid unnecessarily wide contract surfaces.

### 7.1. Presenter Implements the Output Boundary

Illustrative file **src/adapters/http/eligibility-http-presenter.ts**:

~~~ts
import type { EligibilityOutputBoundary } from
  "../../core/eligibility-presented";
import type { EligibilityResult } from
  "../../core/check-certificate-eligibility";
import {
  eligibilityToHttp,
  type HttpResponse,
} from "./eligibility-http";

type Found = Extract<EligibilityResult, { kind: "found" }>;
type NotFound = Extract<EligibilityResult, { kind: "not_found" }>;

export class EligibilityHttpPresenter implements EligibilityOutputBoundary {
  private current: HttpResponse | null = null;

  presentFound(result: Found): void {
    this.assign(eligibilityToHttp(result));
  }

  presentNotFound(result: NotFound): void {
    this.assign(eligibilityToHttp(result));
  }

  private assign(response: HttpResponse): void {
    if (this.current !== null) {
      throw new Error("PRESENTER_ALREADY_USED");
    }
    this.current = response;
  }

  response(): HttpResponse {
    if (this.current === null) {
      throw new Error("PRESENTER_NOT_CALLED");
    }
    return this.current;
  }
}
~~~

The outer presenter imports the core interface and HTTP mapping helper; the core never imports the presenter. This is **Dependency Inversion**. The contract lets the presenter store the output as a response, update a ViewModel, or perform other conversions, provided it never distorts business decisions.

### 7.2. Lifecycle and Composition Point

The pseudocode below shows how the composition root can create **a fresh presenter per request**:

~~~ts
import { CheckEligibilityPresented } from "../core/eligibility-presented";
import type { ProgressReader } from "../core/check-certificate-eligibility";
import { EligibilityHttpPresenter } from
  "../adapters/http/eligibility-http-presenter";
import {
  parseEligibilityRequest,
  type HttpRequest,
  type HttpResponse,
} from "../adapters/http/eligibility-http";

// progressReader is the port implementation initialized at bootstrap.
export async function handleWithOutputBoundary(
  req: HttpRequest,
  progressReader: ProgressReader,
): Promise<HttpResponse> {
  const parsed = parseEligibilityRequest(req);
  if (parsed.kind === "error") return parsed.response;

  const presenter = new EligibilityHttpPresenter();
  const interactor = new CheckEligibilityPresented(
    progressReader,
    presenter,
  );

  await interactor.execute(parsed.command);
  return presenter.response();
}
~~~

**Concurrency warning:** never create a singleton `EligibilityHttpPresenter` with a `current` field shared across all HTTP requests. Two concurrent requests could overwrite or read each other's ViewModel. In the example, **each invocation creates its own presenter**, so response data is never shared.

For long-lived UIs or stateful presenters, explicitly define scope and synchronization. Alternatives include keeping the output boundary pure and stateless, or passing the presenter per `execute(command, output)` call when appropriate—either way, keep the interface owned by the application layer.

## 8. Comparing Benefits and Costs of Both Options

| Criterion | Return results directly | Call output boundary |
| --- | --- | --- |
| API style | `result = await execute(command)` | `await execute(command)`, results pushed to presenter |
| Valid source-code dependencies | Adapter imports core use case/output DTO | Adapter implements core output interface; core references interface |
| Number of objects/contracts | Fewer; usually only DTO/result types | Adds output interface, implementation, and wiring |
| Testing the use case | Assert returned result directly | Use fake/spy output boundary to assert calls and payloads |
| Presentation separation | Mapper/presenter invoked after use case returns | Presenter invoked during use-case execution |
| Multiple channels (HTTP/CLI/UI) | Create multiple mappers over the same DTO | Create multiple presenters implementing the output boundary |
| Multiple outcome branches | Can use discriminated union/Result | Can use multiple methods or one method taking a Result |
| Data flow / lifecycle | Easy to follow via return/await | Must clarify callback timing, errors, presenter lifecycle |
| Concurrency | No shared presenter state when simply returning | Shared mutable presenters risk cross-request contamination |
| Best suited for | Typical request-response tasks, single outcome | Architectures wanting explicit output contracts, callbacks, multi-step output |

Neither column is **always better**. A small codebase using returned DTOs can be cleaner and easier to maintain than creating a presenter per use case; an application with complex output requirements may benefit from making output boundaries explicit early on.

### 8.1. When to Prefer Returning Directly

- One execution yields **one final outcome**.
- Callers already have a mapping mechanism for HTTP, GraphQL, or CLI.
- Outcomes are modeled cleanly with a neutral **DTO/Result union**.
- You value readability, testability, and minimizing interfaces/objects.
- There is no special need for multi-stage notifications or presenter lifecycles.

### 8.2. When to Consider an Output Boundary

- The project consistently follows the **Interactor/Presenter** style and wants use cases to declare where output goes.
- You need **distinct response behaviors** expressed as application contracts: `presentFound`, `presentNotFound`, `presentValidationFailure`.
- You need **progress notifications across execution stages**, though semantics, backpressure, and errors must be designed carefully.
- A dedicated presenter transforms outputs into a complex ViewModel wired into the use case's dependency graph.
- You want to verify interactor–output boundary interactions as part of the contract.

**Note:** multiple ViewModels or multiple UI channels **do not force** an output boundary; independent mappers on a returned value solve that too. Conversely, using an output boundary does not automatically isolate controllers from every lifecycle or protocol concern.

## 9. Error Handling: Keep HTTP Out of Policy

For business outcomes, two common techniques exist:

1. **Discriminated outcome variants** such as `{kind: "found"} | {kind: "not_found"}`; the caller or presenter maps variants to protocol.
2. **Exceptions carrying business codes** or `Success | Failure` Result/Either types; establish a consistent convention separating expected failures from infrastructure errors.

When **returning DTOs**, the use case can return `{kind:"not_found"}`. When **calling an output boundary**, the use case can call `presentNotFound(...)`. **Both express the exact same business outcome** without coupling HTTP 404 to the core.

| State | In the core | How HTTP adapter may map |
| --- | --- | --- |
| Progress found, eligible | `found`, `eligible: true` | 200, JSON with result |
| Progress found, not eligible | `found`, `eligible: false`, reason codes | 200, JSON with reasons |
| Progress not found | `not_found` | 404 |
| No authenticated principal | Use case not called | 401 at HTTP/auth boundary |
| Stored data violates invariant | `InvalidProgressError` | Server error with logging/monitoring |
| Database timeout, connection lost | Adapter/infrastructure error | Controlled 5xx; never pretend ineligible |

**Key point:** in this example, "not eligible" is a **valid outcome** of the eligibility check, not an exception; a database connection failure is a **technical failure**, not `eligible=false`. A presenter must never convert a technical failure into "learner failed" when actual status could not be verified.

### 9.1. Errors Raised Inside the Presenter

When an output boundary is called, the presenter itself can fail: e.g., unsupported serialization data, ViewModel invariant mismatch, or closed output stream. The contract must clarify:

- If a synchronous presenter throws, does that error propagate to the use case's caller?
- If a presenter method needs async I/O, must the interface declare `Promise<void>` and must the use case **await** that call?
- If partial output was already sent, is retrying allowed? Is there a risk of duplicate delivery?

Never write `void output.present(...)` on a Promise and swallow async errors. In the example above, output only constructs an in-memory HTTP response, so a synchronous `void` method suffices.

## 10. Avoid Mixing Presenter Responsibilities with Business Decisions

A presenter may handle:

- Renaming `courseId` to JSON `course_id`, renaming outcome branches.
- Translating `MODULES_INCOMPLETE` into locale-specific display text.
- Choosing HTTP statuses, GraphQL fields, or CLI exit codes per protocol contract.
- Formatting numbers/dates into user-friendly units and formats.
- Building a ViewModel with labels, display ordering, and UI states.

A presenter **should not**:

- Change the passing score threshold from 80 to 70 or decide which modules are required.
- Query the database to "double-check" conditions the use case already evaluated, unless an explicitly modeled new requirement demands it.
- Record certificate issuance or publish business events just because the screen needs a notification.
- Use response mapping to paper over bad data—for example, turning `finalScore=null` into `0` and declaring the learner failed.

**Rule of separation:** policy decides **whether the learner is eligible**; the presenter decides **how to express that decision for a channel**. If a request to change HTTP rendering forces modifying the eligibility formula, boundaries are likely misplaced.

## 11. Testing Both Approaches and Adapters

### 11.1. Testing the Direct-Return Use Case

Illustrative file **test/eligibility-direct.test.ts**, using Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import { CheckEligibilityDirect } from "../src/core/eligibility-direct";
import type {
  Progress,
  ProgressReader,
} from "../src/core/check-certificate-eligibility";

const stored: Progress = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
  totalModules: 8,
  completedModules: 7,
  finalScore: 75,
};

function reader(progress: Progress | null): ProgressReader {
  return {
    async findByCourseAndLearner(courseId, learnerId) {
      if (!progress) return null;
      if (
        progress.courseId !== courseId ||
        progress.learnerId !== learnerId
      ) {
        return null;
      }
      return { ...progress };
    },
  };
}

const command = {
  courseId: "CLEAN-101",
  learnerId: "learner-7",
};

describe("CheckEligibilityDirect", () => {
  it("returns two business reasons when incomplete and score is low", async () => {
    const useCase = new CheckEligibilityDirect(reader(stored));
    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "found",
      courseId: "CLEAN-101",
      eligible: false,
      reasonCodes: ["MODULES_INCOMPLETE", "SCORE_TOO_LOW"],
    });
  });

  it("returns eligible when complete and score meets threshold", async () => {
    const useCase = new CheckEligibilityDirect(
      reader({ ...stored, completedModules: 8, finalScore: 80 }),
    );
    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "found",
      courseId: "CLEAN-101",
      eligible: true,
      reasonCodes: [],
    });
  });

  it("distinguishes unrecorded score from low score", async () => {
    const useCase = new CheckEligibilityDirect(
      reader({ ...stored, finalScore: null }),
    );
    const result = await useCase.execute(command);
    expect(result).toMatchObject({
      kind: "found",
      reasonCodes: ["MODULES_INCOMPLETE", "SCORE_NOT_RECORDED"],
    });
  });

  it("returns not_found when repository has no record", async () => {
    const useCase = new CheckEligibilityDirect(reader(null));
    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "not_found",
      courseId: "CLEAN-101",
    });
  });
});
~~~

These tests verify **output DTOs by value** and domain rules without spinning up an HTTP server, presenter, or database. Add dedicated tests for `evaluateEligibility` to verify rejection of invalid module counts or scores.

### 11.2. Testing the Output-Boundary Use Case with a Spy

Illustrative file **test/eligibility-presented.test.ts**:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  CheckEligibilityPresented,
  type EligibilityOutputBoundary,
} from "../src/core/eligibility-presented";
import type {
  ProgressReader,
} from "../src/core/check-certificate-eligibility";

const foundProgress: ProgressReader = {
  async findByCourseAndLearner(courseId, learnerId) {
    return {
      courseId,
      learnerId,
      totalModules: 4,
      completedModules: 4,
      finalScore: 93,
    };
  },
};

describe("CheckEligibilityPresented", () => {
  it("calls presentFound with business facts", async () => {
    const output: EligibilityOutputBoundary = {
      presentFound: vi.fn(),
      presentNotFound: vi.fn(),
    };
    const useCase = new CheckEligibilityPresented(foundProgress, output);

    await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    });

    expect(output.presentFound).toHaveBeenCalledWith({
      kind: "found",
      courseId: "CLEAN-101",
      eligible: true,
      reasonCodes: [],
    });
    expect(output.presentNotFound).not.toHaveBeenCalled();
  });

  it("calls presentNotFound when progress does not exist", async () => {
    const output: EligibilityOutputBoundary = {
      presentFound: vi.fn(),
      presentNotFound: vi.fn(),
    };
    const none: ProgressReader = {
      async findByCourseAndLearner() {
        return null;
      },
    };
    await new CheckEligibilityPresented(none, output).execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
    });

    expect(output.presentNotFound).toHaveBeenCalledWith({
      kind: "not_found",
      courseId: "CLEAN-101",
    });
    expect(output.presentFound).not.toHaveBeenCalled();
  });
});
~~~

The two test styles protect different contracts: Option A asserts **return values**; Option B asserts **output port calls**. Never write a spy test that fails to verify the exact payload passed to the presenter.

### 11.3. Testing Mappers/Presenters Independently

~~~ts
import { expect, it } from "vitest";
import { eligibilityToHttp } from
  "../src/adapters/http/eligibility-http";
import { EligibilityHttpPresenter } from
  "../src/adapters/http/eligibility-http-presenter";

it("HTTP mapper translates business outcome to protocol", () => {
  expect(eligibilityToHttp({
    kind: "not_found",
    courseId: "CLEAN-101",
  })).toEqual({
    status: 404,
    body: { error: "PROGRESS_NOT_FOUND" },
  });
});

it("presenter holds isolated response and rejects second call", () => {
  const presenter = new EligibilityHttpPresenter();
  presenter.presentFound({
    kind: "found",
    courseId: "CLEAN-101",
    eligible: true,
    reasonCodes: [],
  });
  expect(presenter.response()).toEqual({
    status: 200,
    body: {
      course_id: "CLEAN-101",
      eligible: true,
      reasons: [],
    },
  });
  expect(() => presenter.presentNotFound({
    kind: "not_found",
    courseId: "CLEAN-101",
  })).toThrow("PRESENTER_ALREADY_USED");
});
~~~

In a TypeScript project with Vitest installed, matching test files can be run with **npx vitest run**. The lesson's snippets are examples meant to be placed into an appropriate project, not a standalone repository with a complete build configuration.

These tests do not prove SQL queries are right, repository data is properly authorized, or the HTTP server runs middleware correctly. Those belong to **adapter integration/contract tests and end-to-end tests**. Add tests confirming the adapter returns progress belonging only to the authenticated learner.

## 12. Advanced Scenarios

### 12.1. Streaming, Progress Updates, and Multi-Stage Output

For a task importing thousands of records, outputs might include `started`, multiple `progress` updates, and `finished`. An output boundary lets you define methods like **onProgress/onCompleted**, provided you specify:

- Can callbacks be invoked multiple times, and in what order?
- Are callbacks synchronous or `Promise<void>`? Who awaits and handles failures?
- How does execution stop when a client cancels or the receiver cannot keep up?
- Is progress a **durable business event** or strictly presentation telemetry?

Callbacks are not mandatory. You can return an **AsyncIterable**, stream results, or return a job ID paired with a status-query API. The decision depends on use-case semantics and runtime limits; avoid holding an HTTP connection open long when the work should run in the background.

### 12.2. Presenters Are Not Event Publishers

An output boundary is for **presenting task outcomes**. If a use case must emit a `CertificateIssued` event to another system, that belongs on an **outbound event port** with its own delivery, retry, and consistency semantics. Never send domain events through a presenter merely because both "push info outward".

Similarly, an error-display screen is not a transaction compensation mechanism. Consistency is handled by use cases/ports/storage or business workflows, not by a presenter changing an error label.

### 12.3. Input Ports Do Not Solve Authorization by Themselves

An input boundary interface merely declares `execute(command)`; it does not prove the caller has permission. In the example, the HTTP adapter supplies `learnerId` from the authenticated principal and the repository queries by course/learner pair. If other channels exist—CLI, background workers, message consumers—each channel must supply a **trusted subject context**, and the use case must enforce required business permissions.

Never rely on hiding a "View certificate" button in the UI as the sole protection for learner data.

### 12.4. Overly UI-Specific Result Structures

Example of a coupling-prone design:

~~~ts
// Should not live in core if these are strictly web-screen concerns.
type WebOnlyEligibilityResult = {
  httpStatus: 200 | 404;
  cssBadgeClass: string;
  toastVietnameseMessage: string;
  reactComponentProps: unknown;
};
~~~

Changing the UI or language would force editing the use case. Output DTOs should keep business meanings such as `eligible` and `reasonCodes`; adapters choose CSS, i18n, HTTP statuses, JSON fields, or UI components.

## 13. Common Mistakes When Choosing an Output Strategy

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Creating a presenter interface for every simple use case | Extra classes and hard-to-trace lifecycles | Consider returning a DTO directly when there is one outcome |
| Returning `Express.Response` or `HttpResponse` from core | Core depends on external protocol | Return an output DTO; map in the HTTP adapter |
| Calling a concrete presenter class from the use case | Violates source-code dependency direction | Declare the output boundary in core |
| Output interface containing `setHttpStatus`, `showToast`, `setCssClass` | Policy tied to a specific UI | Name operations after application outcomes, not technology |
| Singleton presenter holding mutable response | Cross-request data contamination | Instantiate per request or use stateless implementations |
| Output boundary returning Promise that the use case does not await | Async errors ignored, incomplete output sent | Declare async semantics in the interface and await properly |
| Treating database timeout as `not_found` | System lies and masks operational outages | Separate business outcomes from infrastructure errors |
| Presenter checking score thresholds or updating state | Rules fragment across channels | Keep policy in entities/domain/use cases |
| Assuming multiple channels require an output port | Over-engineering when mappers already suffice | Compare returned DTO vs. callbacks for actual needs |
| Using output ports for durable business events | Loses retry, persistence, and outbox semantics | Separate presentation output boundaries from event gateways |

## 14. Decision Process and Refactoring Path

For a new use case, follow this process:

1. **Write the output model in business language.** E.g., `eligible`, `reasonCodes`, `kind`; avoid HTTP statuses, CSS, or SDK types.
2. **Determine emission cardinality:** one final outcome or multi-stage updates? Synchronous, streaming, or background job?
3. **Start with the simplest option satisfying the contract.** Usually a returned DTO/Result union for ordinary request-response flows.
4. **Evaluate an output boundary when specifically needed:** application-level callback contracts, presenter composition, multiple emission points, or established team conventions.
5. **Keep import directions clean:** both input/output models and interfaces are owned by application; presenter implementations and HTTP mappers live outside.
6. **Define errors and lifecycles:** `not_found` differs from timeout; stateful presenters need per-request instances; async callbacks need awaiting and failure handling.
7. **Test appropriately:** value assertions for returns; output spies for boundaries; mapper/presenter tests for protocols; integration tests for repositories.
8. **Stress-test future changes:** would adding a CLI, replacing React, or swapping databases force changing business policy? If yes, review boundaries.

### Migrating from Direct Return to an Output Boundary

If a use case initially returns a result but later needs presenter callbacks:

1. **Preserve the verified response model** and policy tests.
2. Create `EligibilityOutputBoundary` in the application layer expressing only application-known outcomes.
3. Replace `return result` with `output.present...(result)` at the required boundaries.
4. Move existing mappers into the presenter adapter or reuse them from the presenter to avoid duplicating presentation rules.
5. Instantiate and inject the presenter in the composition root with the right lifetime; update use-case tests to assert output calls.
6. Check for new async/error/transaction implications; never assume changing the return style is completely behavior-neutral.

The reverse migration is equally valid if an output boundary becomes pure ceremony: the use case can return an output DTO and callers use outer presenter mappers, provided no HTTP/UI types sneak back into the core.

## 15. Review Questions

1. A use case returns `{kind:"found", eligible:false, reasonCodes:["SCORE_TOO_LOW"]}`. Does this violate the Dependency Rule merely because data flows from use case back to controller?
2. If an application has both web UI and CLI, is an output boundary mandatory? What simpler alternative exists?
3. Which presenter may translate `SCORE_TOO_LOW` into a Vietnamese message? May a presenter lower the threshold from 80 to 70?
4. If `CheckEligibilityPresented` shares one presenter with a `currentResponse` field across concurrent requests, what is the risk?
5. When the database is unreachable, should the system return `not_found`, `eligible=false`, or an infrastructure error? Why?
6. When reliably emitting a `CertificateIssued` event to another system, should you reuse the UI output boundary as the event mechanism?
7. If an output boundary declares `present(result): Promise<void>`, how must the use case handle the async call?

**Hints:** (1) No; returning data does not mean core imports the controller; (2) No, two mappers over the same DTO suffice; (3) Presenters only translate/format, never alter policy; (4) Data leakage and concurrency bugs; (5) Infrastructure errors must be identified separately; (6) No, use an outbound event port with delivery semantics; (7) Await the Promise and define error propagation and lifecycle clearly.

## 16. Conclusion

**Returning results directly** and **calling an output boundary** are both valid ways to deliver use-case outcomes outward in Clean Architecture. What keeps a boundary clean is not the direction of returned data or the count of interfaces, but **which types/contracts belong to policy, which direction source code depends, and where protocol or UI formatting lives**.

For single-outcome use cases, **returning a DTO/Result union** is typically clear and straightforward to test. When presenter callbacks or explicit interactor–presenter output contracts are warranted, **a core-owned output boundary** is well-founded. Either way, keep domain/use cases independent of HTTP, databases, and frameworks, let controllers/adapters translate data, and let the composition root wire dependencies. That protects the **Dependency Rule** without adding abstractions that bring no real value.
