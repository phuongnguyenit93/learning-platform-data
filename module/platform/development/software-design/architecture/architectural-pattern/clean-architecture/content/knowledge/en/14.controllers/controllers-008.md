# Testing Controllers in Isolation via Observable Input and Output Contracts

## 1. At Which Boundary Should a Controller Be Tested?

A learning platform has an endpoint allowing learners to enroll in a course. The controller receives the request, obtains identity from an authenticated session, invokes the use case, and translates the result into an HTTP status code and JSON response.

When testing a controller in isolation, we focus on two observable contracts:

1. **Input sent to application:** does the controller build the right command from the request and pass it to the input port exactly once when the request is valid?
2. **Output returned to the caller:** does the controller produce the right status, headers, and body matching the use case outcome?

We do not need to start a database, call external APIs, or spin up a real HTTP server just to verify this mapping. A fake input port lets us control the use case outcome and capture the command sent by the controller. Then the test observes the response returned by the controller.

> **Goal:** Test behavior at the boundary without locking tests to internal implementation details.

## 2. Distinguishing Controller, Use Case, and Framework

| Component | Responsibility | Example |
| --- | --- | --- |
| **HTTP framework** | Accepts sockets/requests, parses routes/bodies, runs middleware, serializes responses | Express, Fastify, or another framework |
| **Controller** | Translates a request prepared by framework/middleware into use case input; maps outcome to HTTP response | `EnrollmentController.post(...)` |
| **Input port** | Publishes an application capability with meaningful command and result | `EnrollLearner.execute(command)` |
| **Use-case interactor** | Coordinates loading data, domain behavior, and saving outcomes | `EnrollLearnerInteractor` |
| **Domain** | Protects invariants and business decisions | Prerequisite policies, enrollment states |
| **Outbound adapter** | Performs reads/writes/API calls via application ports | SQL enrollment repository |

Controllers must not decide whether a learner has completed prerequisite courses, write SQL directly, or invoke payment SDKs. Those responsibilities belong to the use case, domain, or corresponding adapters.

### 2.1. Dependency Direction

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> FW["HTTP framework"]
    FW --> CTRL["EnrollmentController"]
    CTRL --> PORT["Input port<br/>EnrollLearner"]
    UC["Use-case interactor"] --> PORT
    UC --> DOMAIN["Domain policy"]
    UC --> OUT["Output ports"]
    DB["Persistence adapter"] --> OUT
    ROOT["Composition root"] --> FW
    ROOT --> CTRL
    ROOT --> UC
    ROOT --> DB
```

The controller depends on the input port contract owned by application. The use case implements that contract and depends on required output ports. The composition root wires concrete implementations together.

**Source code dependency direction** runs from the outer-ring controller inward to the application contract. At runtime, the controller calls the use case; that is control flow, not a reason for the use case to import the controller or HTTP framework.

## 3. What Do “Observable Input and Output Contracts” Mean?

We do not need to inspect private methods, local variables, or how many times a controller calls an internal helper. We verify what a caller and the application can observe at the boundary.

### 3.1. Input Contract

The input contract covers:

- Whether the request carries an authenticated principal.
- Whether route parameters match required types and protocol formats.
- Whether the controller reads learner ID from a **trusted security context** rather than an arbitrary client-supplied field.
- Whether the command sent to the input port carries accurate values and semantics.
- Whether invalid requests are blocked before calling the use case.

### 3.2. Output Contract

The output contract covers:

- HTTP status codes.
- Protocol-meaningful headers, if any.
- Published body and field names.
- Which business result maps to which response.
- Whether transient dependency errors are presented according to the API contract.
- Whether unexpected errors propagate to error middleware instead of turning into fake business outcomes.

### 3.3. What Does Not Belong in Controller Unit Tests

| Subject | Appropriate Test Location |
| --- | --- |
| Course prerequisites | Domain policy unit tests |
| Use case calls repositories in the right order | Use case unit tests with fake output ports |
| SQL queries, transactions, and unique constraints | Persistence adapter integration tests |
| Whether tokens/sessions are genuinely verified | Authentication middleware integration tests |
| Whether framework registers routes and serializes JSON accurately | HTTP integration/contract tests |
| Controller translates requests to commands and results to responses | **Controller unit tests** |

A controller test does not need to prove every layer works. It needs to prove the translation that the controller itself is responsible for.

## 4. Define the Input Port Before Writing Tests

The course enrollment example has these application outcomes:

- `ENROLLED`: creates a new enrollment.
- `ALREADY_ENROLLED`: enrollment already exists.
- `COURSE_NOT_FOUND`: course not found.
- `COURSE_CLOSED`: course closed for enrollment.
- `MISSING_PREREQUISITES`: learner lacks prerequisite courses.
- `SUBSCRIPTION_REQUIRED`: learner lacks access under the required plan.

These are **use case outcomes**, not HTTP status codes yet. A CLI adapter may print messages; an HTTP adapter may use 404, 409, or 403 per the API contract.

### 4.1. Declaring Input Model and Application Outcomes

```ts
// enrollment/application/enroll-learner.ts
export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{
      kind: "ENROLLED";
      enrollmentId: string;
    }>
  | Readonly<{
      kind: "ALREADY_ENROLLED";
      enrollmentId: string;
    }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>
  | Readonly<{ kind: "COURSE_CLOSED" }>
  | Readonly<{
      kind: "MISSING_PREREQUISITES";
      courseIds: readonly string[];
    }>
  | Readonly<{ kind: "SUBSCRIPTION_REQUIRED" }>;

export interface EnrollLearner {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}

// Standardized application error letting inbound adapters know
// an essential dependency is temporarily unavailable.
export class EnrollmentDependencyUnavailableError extends Error {
  constructor() {
    super("Enrollment dependency is unavailable");
  }
}
```

The contract does not accept `Express.Request`, return ORM entities, or contain numbers like 201/404. These types belong to application and can be used from HTTP, CLI, or message consumers.

### 4.2. Distinguishing Business Outcomes from Technical Failures

`COURSE_CLOSED` is a valid business outcome. A database timeout or unresponsive plan service is a standardized technical error. The controller can map known application errors, yet must never catch every exception and return `COURSE_NOT_FOUND`.

Unexpected errors such as bugs or invariant violations should flow to shared error middleware to be recorded and handled. Turning every error into HTTP 400 hides incidents and hinders diagnostics.

## 5. Designing a Controller with Observable Responses

To test independently of frameworks, define a small request/response model in the adapter. In a real system, the HTTP framework converts its own objects into these types before calling the controller.

### 5.1. HTTP Adapter Data Types

```ts
// enrollment/adapters/http/enrollment-controller.ts
import {
  type EnrollLearner,
  type EnrollResult,
  type EnrollCommand,
  EnrollmentDependencyUnavailableError
} from "../../application/enroll-learner";

export type AuthenticatedPrincipal = Readonly<{
  learnerId: string;
}>;

export type EnrollmentHttpRequest = Readonly<{
  principal: AuthenticatedPrincipal | null;
  params: Readonly<{
    courseId: unknown;
  }>;
  body?: unknown;
}>;

export type EnrollmentHttpResponse = Readonly<{
  statusCode: number;
  headers?: Readonly<Record<string, string>>;
  body: unknown;
}>;

function present(result: EnrollResult): EnrollmentHttpResponse {
  switch (result.kind) {
    case "ENROLLED":
      return {
        statusCode: 201,
        headers: { Location: "/enrollments/" + result.enrollmentId },
        body: {
          enrollmentId: result.enrollmentId,
          status: "enrolled"
        }
      };
    case "ALREADY_ENROLLED":
      return {
        statusCode: 200,
        body: {
          enrollmentId: result.enrollmentId,
          status: "already_enrolled"
        }
      };
    case "COURSE_NOT_FOUND":
      return {
        statusCode: 404,
        body: { error: "course_not_found" }
      };
    case "COURSE_CLOSED":
      return {
        statusCode: 409,
        body: { error: "course_closed" }
      };
    case "MISSING_PREREQUISITES":
      return {
        statusCode: 409,
        body: {
          error: "missing_prerequisites",
          courseIds: result.courseIds
        }
      };
    case "SUBSCRIPTION_REQUIRED":
      return {
        statusCode: 403,
        body: { error: "subscription_required" }
      };
    default:
      return assertNever(result);
  }
}

function assertNever(value: never): never {
  throw new Error("Unhandled enrollment result: " + JSON.stringify(value));
}

export class EnrollmentController {
  constructor(private readonly useCase: EnrollLearner) {}

  async post(
    request: EnrollmentHttpRequest
  ): Promise<EnrollmentHttpResponse> {
    if (
      request.principal === null ||
      !request.principal.learnerId.trim()
    ) {
      return {
        statusCode: 401,
        body: { error: "unauthenticated" }
      };
    }

    const courseId = request.params.courseId;
    if (
      typeof courseId !== "string" ||
      courseId.trim().length === 0
    ) {
      return {
        statusCode: 400,
        body: { error: "invalid_course_id" }
      };
    }

    const command: EnrollCommand = {
      learnerId: request.principal.learnerId,
      courseId
    };

    try {
      const result = await this.useCase.execute(command);
      return present(result);
    } catch (error) {
      if (error instanceof EnrollmentDependencyUnavailableError) {
        return {
          statusCode: 503,
          headers: { "Retry-After": "5" },
          body: { error: "dependency_unavailable" }
        };
      }
      throw error;
    }
  }
}
```

### 5.2. Testable Guarantees

1. **Unauthenticated:** missing principal returns 401 and does not call the use case.
2. **Invalid input:** malformed or empty course ID returns 400 and does not call the use case.
3. **Authenticated:** learner ID from principal enters the command; self-declared body IDs are never accepted.
4. **Created:** `ENROLLED` outcome returns 201 with enrollment ID in body and `Location` header.
5. **Existing:** `ALREADY_ENROLLED` returns 200 with the appropriate status.
6. **Business rejection:** each rejection outcome has an explicit HTTP mapping.
7. **Known dependency failure:** standardized transient errors return 503.
8. **Unexpected failure:** unrecognized errors continue propagating for middleware handling.

Statuses 201/200/404/409/403/503 are choices of the illustrative API. Real projects must follow their published API contracts. What must remain stable is **deliberate mapping by the controller**, keeping status codes out of the use case.

## 6. Fake Input Port: Controlling Inputs and Recording Calls

A fake is a small object whose behavior is controlled by the test. It lets tests pick the use case outcome while recording the exact command sent by the controller.

```ts
// enrollment/adapters/http/fakes/fake-enroll-learner.ts
import {
  type EnrollLearner,
  type EnrollCommand,
  type EnrollResult
} from "../../../application/enroll-learner";

export class FakeEnrollLearner implements EnrollLearner {
  readonly receivedCommands: EnrollCommand[] = [];

  result: EnrollResult = { kind: "COURSE_NOT_FOUND" };
  failure: Error | null = null;

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    this.receivedCommands.push(command);
    if (this.failure !== null) {
      throw this.failure;
    }
    return this.result;
  }
}
```

This fake **implements the exact input port interface**. It does not need to know which helper functions the controller called or how many local variables were used. Tests observe only commands and responses.

A fake is often cleaner than complex mocking frameworks when only a few controlled outcomes are needed. If a project already uses a spy/mock library, it can be used; the goal remains observing contracts rather than asserting implementation details.

## 7. Controller Unit Tests: Verifying the Input Contract

### 7.1. Identity from Principal Enters Command

```ts
// enrollment/adapters/http/enrollment-controller.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EnrollmentDependencyUnavailableError
} from "../../application/enroll-learner";
import { EnrollmentController } from "./enrollment-controller";
import { FakeEnrollLearner } from "./fakes/fake-enroll-learner";

test("maps principal and route parameter into command", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "ENROLLED",
    enrollmentId: "enr-314"
  };

  const controller = new EnrollmentController(fake);
  await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(fake.receivedCommands, [{
    learnerId: "learner-7",
    courseId: "clean-architecture"
  }]);
});
```

This test confirms the controller **takes learner ID from the principal** and passes the right course ID. It does not need to know which repository the use case reads or which domain policy it applies.

### 7.2. Invalid Requests Never Enter Application

```ts
test("returns 401 and skips use case when principal is missing", async () => {
  const fake = new FakeEnrollLearner();
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: null,
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 401,
    body: { error: "unauthenticated" }
  });
  assert.equal(fake.receivedCommands.length, 0);
});

test("rejects wrong-type course ID before input port", async () => {
  const fake = new FakeEnrollLearner();
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: { id: "clean-architecture" } }
  });

  assert.deepEqual(response, {
    statusCode: 400,
    body: { error: "invalid_course_id" }
  });
  assert.equal(fake.receivedCommands.length, 0);
});
```

These two tests verify **boundary guards**. If a controller called the use case first and only checked the principal or route parameter afterward, the tests would fail even if the final response looked right.

### 7.3. Never Accept Identity from Caller-Declared Data

Suppose an HTTP request also includes a body containing `learnerId`. This example's contract ignores that field; identity must come from the authenticated principal. A test can verify this:

```ts
test("client-declared body does not override verified learner ID", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = { kind: "ALREADY_ENROLLED", enrollmentId: "enr-1" };
  const controller = new EnrollmentController(fake);

  await controller.post({
    principal: { learnerId: "learner-authenticated" },
    params: { courseId: "clean-architecture" },
    body: { learnerId: "learner-attacker" }
  });

  assert.deepEqual(fake.receivedCommands, [{
    learnerId: "learner-authenticated",
    courseId: "clean-architecture"
  }]);
});
```

In the current minimal request type, there is no used body field, so this test proves the input contract ignores caller-sent learner IDs. If a real controller accepts a body, include the body in the request type and verify body fields cannot replace the principal.

## 8. Controller Unit Tests: Verifying the Output Contract

### 8.1. Successful Creation

```ts
test("ENROLLED maps to 201 and Location header", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "ENROLLED",
    enrollmentId: "enr-314"
  };
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 201,
    headers: { Location: "/enrollments/enr-314" },
    body: {
      enrollmentId: "enr-314",
      status: "enrolled"
    }
  });
});
```

### 8.2. Already Enrolled

```ts
test("ALREADY_ENROLLED returns 200 without pretending newly created", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "ALREADY_ENROLLED",
    enrollmentId: "enr-existing"
  };
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 200,
    body: {
      enrollmentId: "enr-existing",
      status: "already_enrolled"
    }
  });
});
```

### 8.3. Business Rejection Outcomes

```ts
test("missing prerequisites returns 409 with missing course list", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "MISSING_PREREQUISITES",
    courseIds: ["intro-programming", "data-structures"]
  };
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 409,
    body: {
      error: "missing_prerequisites",
      courseIds: ["intro-programming", "data-structures"]
    }
  });
});
```

Similar tests can be added for `COURSE_NOT_FOUND` → 404, `COURSE_CLOSED` → 409, and `SUBSCRIPTION_REQUIRED` → 403. When multiple outcomes share a straightforward mapping, a table-driven test reduces repetition while still verifying every case clearly.

### 8.4. Table-Driven Test for Multiple Outcomes

```ts
test("maps remaining business outcomes", async (t) => {
  const cases = [
    {
      result: { kind: "COURSE_NOT_FOUND" } as const,
      expected: {
        statusCode: 404,
        body: { error: "course_not_found" }
      }
    },
    {
      result: { kind: "COURSE_CLOSED" } as const,
      expected: {
        statusCode: 409,
        body: { error: "course_closed" }
      }
    },
    {
      result: { kind: "SUBSCRIPTION_REQUIRED" } as const,
      expected: {
        statusCode: 403,
        body: { error: "subscription_required" }
      }
    }
  ];

  for (const item of cases) {
    await t.test(item.result.kind, async () => {
      const fake = new FakeEnrollLearner();
      fake.result = item.result;
      const response = await new EnrollmentController(fake).post({
        principal: { learnerId: "learner-7" },
        params: { courseId: "clean-architecture" }
      });
      assert.deepEqual(response, item.expected);
    });
  }
});
```

Table-driven tests fit well when cases differ only in input result and expected response. Avoid turning tables into giant opaque tests that hide which case failed; give subtests clear names.

## 9. Error Testing: Never Turn Technical Failures into Business Outcomes

### 9.1. Known Dependency Error

```ts
test("dependency unavailable maps to 503", async () => {
  const fake = new FakeEnrollLearner();
  fake.failure = new EnrollmentDependencyUnavailableError();
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 503,
    headers: { "Retry-After": "5" },
    body: { error: "dependency_unavailable" }
  });
});
```

In production systems, `Retry-After` should only be sent when service retry policies and recovery capacity justify it. Five seconds is an illustrative value, not a universal default.

### 9.2. Unexpected Errors Propagate

```ts
test("unrecognized errors are not turned into business responses", async () => {
  const fake = new FakeEnrollLearner();
  fake.failure = new Error("unexpected programming failure");
  const controller = new EnrollmentController(fake);

  await assert.rejects(
    controller.post({
      principal: { learnerId: "learner-7" },
      params: { courseId: "clean-architecture" }
    }),
    /unexpected programming failure/
  );
});
```

The controller can let shared error middleware log, attach a correlation ID, and return 500. It must not return 404 simply because an arbitrary exception occurred. If a specific infrastructure failure needs dedicated mapping, define an explicit application error type and test that mapping.

### 9.3. Why Not Deep-Mock Repositories in Controller Tests?

The controller knows only the `EnrollLearner` input port. If a controller test has to mock SQL repositories, transactions, domain entities, and subscription APIs, the test has crossed past the boundary it is supposed to verify.

Those collaborators belong in use case tests or adapter integration tests. A fake input port keeps controller tests fast, isolated, and resilient when use case internals evolve.

## 10. Test Controllers by Contract, Not Implementation Details

A good test observes:

- The exact command actually sent to the input port.
- Appropriate call count matching boundary behavior (e.g., once for valid requests, zero when blocked).
- Accurate status, headers, and body.
- Errors handled properly per contract.

Avoid observing:

- How many local variables the controller creates.
- Which private helpers are called.
- Whether the controller uses `switch` or a lookup map.
- Statement ordering that does not affect the contract.
- Temporary variable names or internal JSON formatting before serialization.

### 10.1. When Should Call Counts Be Asserted?

Call counts are **observable behavior** when they protect a meaningful guarantee, for example:

- Unauthenticated requests must not call the use case.
- Valid requests invoke the use case once.
- The use case is not called a second time just to build another response.

However, if a test demands the controller call three exact private helpers in order, that usually tests implementation. Assert the final command and response unless a specific interaction is itself a boundary guarantee.

### 10.2. Are Snapshot Tests Enough?

Snapshots can catch unexpected JSON response changes, yet they fail to explain why a change is wrong. Use explicit assertions for status, headers, and key fields; add snapshots only as supplements for large responses with clear review discipline.

Crucially, snapshots do not verify that the controller took identity from a trusted principal or skipped calling the use case on bad requests.

## 11. How Controller Unit Tests Differ from HTTP Integration Tests

### 11.1. Controller Unit Tests

Call `controller.post(request)` directly with plain objects, inject a fake input port, and inspect the returned response object. No framework, router, middleware, sockets, or database need to start.

**What it proves:** mapping logic at the controller.

### 11.2. HTTP Integration Tests

Boot the test router/application with the real framework, send HTTP requests through a test client, and verify the serialized response:

```ts
// Illustrative example of testing with an HTTP test client.
test("POST /courses/:courseId/enrollments returns contract-compliant JSON", async () => {
  const app = buildTestHttpApp({
    useCase: {
      execute: async () => ({
        kind: "ENROLLED",
        enrollmentId: "enr-314"
      })
    },
    authenticatedLearnerId: "learner-7"
  });

  const response = await request(app)
    .post("/courses/clean-architecture/enrollments")
    .set("Authorization", "Bearer test-token");

  assert.equal(response.status, 201);
  assert.equal(response.headers.location, "/enrollments/enr-314");
  assert.deepEqual(response.body, {
    enrollmentId: "enr-314",
    status: "enrolled"
  });
});
```

This is **pseudo-code in the style of an HTTP test client**, not a standalone runnable program: `buildTestHttpApp`, `request`, and authentication middleware must be defined by the project's framework. Integration tests verify real routing, middleware, controller binding, and serialization.

### 11.3. Testing Authentication and Authorization

Controller unit tests treat `principal` as already authenticated data. They cannot prove JWT signatures are verified, sessions haven't expired, or roles came from a trusted source.

Those guarantees require dedicated middleware/security adapter tests:

- Missing or invalidly signed tokens are rejected.
- Expired tokens do not yield a valid principal.
- Identity from the token flows into the controller.
- Users cannot swap learner IDs via self-declared body/query/header values.
- Roles/tenants are checked accurately against permitted actions.

Never lump all security testing into a controller unit test and assume the entire trust boundary is verified.

## 12. Minimum Test Matrix

| Group | Case | Input Port Called? | Expected Output |
| --- | --- | --- | --- |
| Authentication | Missing principal | No | 401 |
| Input validation | Malformed/empty Course ID | No | 400 |
| Input mapping | Valid principal, valid Course ID | Yes, accurate command | Response matching fake outcome |
| Success | `ENROLLED` | Yes | 201 + ID + Location |
| Idempotent outcome | `ALREADY_ENROLLED` | Yes | 200 + ID |
| Business rejection | `COURSE_NOT_FOUND` | Yes | 404 |
| Business rejection | `COURSE_CLOSED` | Yes | 409 |
| Business rejection | `MISSING_PREREQUISITES` | Yes | 409 + missing list |
| Business rejection | `SUBSCRIPTION_REQUIRED` | Yes | 403 |
| Dependency | Standardized failure | Yes | 503 |
| Unexpected error | Bug/unrecognized error | Yes | Propagates to middleware |

This matrix does not mean every controller must have those exact cases. Derive test branches from the actual input port outcomes and protocol contract.

## 13. Common Anti-Patterns

| Anti-Pattern | Why It Hurts | Fix |
| --- | --- | --- |
| Testing controller with a real DB just to verify mapping | Slow, environment-dependent, tests multiple layers at once | Inject a fake input port |
| Mocking private methods or asserting internal structure | Small refactors break tests even when behavior stays identical | Assert command and response |
| Checking only status codes, ignoring body and headers | Can return right code while violating contract | Verify fields callers actually rely on |
| Failing to assert the command sent to the use case | Controller might pass wrong ID while test stays green | Capture commands inside the fake |
| Reading learner ID from request body | Callers can spoof identity without proper checks | Read from authenticated principal |
| Catching all exceptions and returning 400/404 | Masks infra outages and programming bugs | Map only known errors; propagate the rest |
| Testing controller by mocking all repositories | Controller tests know too many layers | Mock the input port at the exact boundary |
| Using one snapshot for the entire response | Hard to spot which critical field/status broke | Explicit assertions for key contract fields |
| Writing unit tests while skipping routes/middleware | Misses binding, auth, and serialization bugs | Add HTTP integration tests |
| Treating fake auth as complete security testing | Doesn't verify real tokens or trust boundaries | Test security middleware separately |
| Duplicating business policy in controller | Other adapters can bypass policies | Move decisions into use case/domain |
| Letting controller call SDKs/databases directly | Violates boundaries and prevents isolated testing | Call input port; use case coordinates output ports |

### 13.1. What Does an Implementation-Locked Test Look Like?

For example, a test that fails when renaming `mapResultToHttp` to `present` even though responses did not change is overly coupled to implementation. Similarly, a test asserting that the controller calls one internal helper before another usually does not protect any contract visible to callers.

By contrast, a test asserting that unauthenticated requests never invoke the input port is sound: that is a security-meaningful, observable boundary guarantee.

## 14. Process for Writing Controller Tests

**Step 1 — Read the input port contract.** Identify the command, business outcomes, and application errors the controller can receive.

**Step 2 — Read the protocol contract.** Identify route, method, authentication, parameter/body formats, and response status/headers/body.

**Step 3 — Build a minimal fake input port.** The fake must capture commands and let tests configure outcomes and known errors.

**Step 4 — Write input boundary tests.** Verify identity, route/body mapping, invalid data rejection, and skipping the use case on invalid requests.

**Step 5 — Write output mapping tests.** Every significant application outcome must map to the right response.

**Step 6 — Write error tests.** Distinguish dependency unavailable, validation errors, business rejections, and unexpected errors.

**Step 7 — Review observability.** Assert only behavior visible to callers or application; remove assertions tied to meaningless private details.

**Step 8 — Add integration tests at the framework boundary.** Verify route registration, middleware, serialization, and real authentication where those guarantees matter.

**Step 9 — Keep domain and persistence in separate tests.** Test use cases with fake output ports; test database transactions and external adapters in appropriate integration environments.

## 15. Exercise: Testing a Certificate Request Controller

An API lets learners request a certificate after completing a course. The input port returns:

- `ACCEPTED_FOR_PROCESSING` with `requestId` when the request is recorded.
- `ALREADY_ISSUED` with `certificateId` if the certificate was already issued.
- `NOT_ELIGIBLE` if the learner has not met requirements.
- `COURSE_NOT_FOUND` if the course does not exist.

The controller must:

- Obtain `learnerId` from the authenticated principal.
- Read `courseId` from the route.
- Return 202 when accepted for async processing.
- Return 200 when the certificate already exists.
- Return appropriate responses when the learner is ineligible or the course is missing.
- Never return 201 “certificate issued” when a worker has only queued PDF generation.

### 15.1. Tasks

1. Write request/response types for the controller and input port.
2. Create a fake input port configurable for all four outcomes.
3. Write a test verifying the command reads `learnerId` from the principal.
4. Write a test verifying `ACCEPTED_FOR_PROCESSING` returns 202 with `requestId`.
5. Write a test verifying `ALREADY_ISSUED` returns 200 with `certificateId`.
6. Write a test verifying unauthenticated requests return 401 without calling the use case.
7. Write an integration test verifying the route, auth middleware, and JSON serialization.

### 15.2. Mapping Hints

| Use Case Outcome | Suggested HTTP Response |
| --- | --- |
| `ACCEPTED_FOR_PROCESSING` | 202 Accepted, returns `requestId` |
| `ALREADY_ISSUED` | 200 OK, returns `certificateId` |
| `NOT_ELIGIBLE` | 409 Conflict or 422 Unprocessable Content per API contract |
| `COURSE_NOT_FOUND` | 404 Not Found |

Tests must prove the controller does not confuse “request accepted” with “certificate issued.” Generating the PDF, storing it in object storage, and emitting events belong to another workflow/use case; the controller only presents the result returned by the input port.

## 16. Controller Test Review Checklist

- **Right boundary:** Does the test invoke the controller directly through its adapter API without booting unnecessary infrastructure?
- **Input contract:** Does it verify route/body/query map accurately into the command?
- **Identity:** Does it read user ID from a trusted principal and block unauthenticated requests?
- **Guards:** Are invalid requests blocked before calling the use case?
- **Output contract:** Are status, headers, and body explicitly asserted?
- **Business outcomes:** Do key variants of the input port have clear mappings?
- **Errors:** Are dependency errors distinguished from unexpected errors?
- **No implementation coupling:** Does it avoid checking private helpers, variable names, and irrelevant internal ordering?
- **Right fake role:** Do controller tests use a fake input port rather than deep-mocking SQL repositories?
- **Framework integration:** Are routes, middleware, and serialization tested at the appropriate level?
- **Security:** Are principal unit tests not mistaken for proof that real token/middleware checks are secure?
- **Maintainability:** When refactoring internals while keeping contracts unchanged, do tests stay stable?

## 17. Conclusion

Testing controllers in isolation in Clean Architecture centers on **observable input and output contracts**. The controller receives protocol data, obtains verified identity, builds a command for the input port, and maps application outcomes into responses. A fake input port is enough to verify sent commands, required call counts, statuses, headers, bodies, and error handling without a database or SDKs.

These tests do not replace domain/use case unit tests or integration tests for frameworks, authentication middleware, and persistence adapters. Each test level verifies a distinct guarantee: controller tests verify boundary mapping; use case tests verify orchestration; domain tests verify policies; adapter/database tests verify real communication and consistency.

Review a controller by asking: **“Looking only at the request, the command entering the input port, and the returned response, can I prove the controller translates properly without knowing how the use case is implemented inside?”** If the answer is yes, the tests are protecting the exact boundary the controller owns.
