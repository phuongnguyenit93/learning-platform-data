# Checking Format, Required Data, and Size Limits at the Inbound Adapter

## 1. The inbound adapter is the application's first line of defense

In Clean Architecture, the inbound adapter receives data from HTTP, CLI, a message broker, or another interface and converts it into input understood by the use case. External data must always be treated as **untrusted**: fields may be missing, have the wrong type, wrong format, be too long, too large, or come from an unauthorized source.

The adapter must perform binding, parsing, and contract validation before invoking the use case. For example, a course enrollment endpoint might receive:

~~~http
POST /api/courses/CLEAN-101/enrollments
Content-Type: application/json
Authorization: Bearer <token>

{
  "startDate": "2026-12-15",
  "note": "I would like to join the evening class."
}
~~~

Before converting this into a command, the adapter must ensure:

- `courseId` is present in the path and matches the published ID format.
- The caller is authenticated; `learnerId` is taken from the trusted principal.
- The body is a properly structured JSON object.
- `startDate` is a required field, of type string, and in a valid date format.
- `note`, if present, is a string within the length limit.
- The entire request fits within the allowed size limit.

These checks protect the **input contract and system resources**. They do not replace domain policies such as whether the course is open for enrollment or whether the requested date falls within the enrollment window.

### Learning Objectives

After this lesson, learners can:

1. Distinguish binding, parsing, structural/format validation, and business decisions.
2. Validate required fields, data types, formats, lengths, and request sizes at the inbound adapter.
3. Limit payload sizes before consuming excessive memory or CPU.
4. Translate input errors into stable responses without exposing sensitive data.
5. Convert validated data into commands and Value Objects for the use case.
6. Write unit tests for parsers/controllers and integration tests for request-limiting middleware.

## 2. Distinguishing validation across layers

The word "validation" is often used for many kinds of checks. Placing them in the right layer prevents controllers from becoming the dumping ground for all policies.

| Task | Question | Example | Appropriate location |
| --- | --- | --- | --- |
| **Binding** | Where does the data come from? | Extract `courseId` from path, `startDate` from body, actor from principal | Inbound adapter |
| **Parsing** | What type should the representation become? | Date string to `LocalDate`, query string to integer | Adapter/Value Object |
| **Contract validation** | Does the request match the published schema and limits? | Required fields, types, patterns, lengths, item counts | Inbound adapter/schema validator |
| **Domain invariant** | Can the value validly exist in the domain? | Real calendar date, non-negative money, completed lessons not exceeding total | Value Object/entity |
| **Business decision** | Is the operation allowed given the current state? | Course is open for enrollment, learner is eligible, seats are available | Use case/domain |
| **Authorization** | Does the actor have permission to perform this on the resource? | Learner can only view/enroll within allowed scope | Security adapter and application policy as required |

For example, with `startDate = "2026-02-30"`:

- The adapter checks that the field exists, is a string, and has the `YYYY-MM-DD` pattern.
- The Value Object checks whether it is a real calendar date.
- The use case/domain checks whether the date falls within the enrollment window.

These are three distinct questions. A well-formatted string is not necessarily a valid date; a valid date is not necessarily allowed by course policy.

**TypeScript types are not runtime validation.** Declaring `type RequestBody = { startDate: string }` does not guarantee the client sends a matching object. JSON parses to `unknown`; the adapter must validate before casting or building a command.

## 3. Define the request contract before writing the controller

For the enrollment endpoint in this lesson:

| Location | Field | Input rule |
| --- | --- | --- |
| Path | `courseId` | Required; 3–64 characters; uppercase letters, digits, and hyphens; rejects empty strings |
| Principal | `learnerId` | Required; taken from authentication middleware, not from the body |
| JSON body | `startDate` | Required; string in `YYYY-MM-DD` format; must be a real calendar date |
| JSON body | `note` | Optional; string up to 500 Unicode characters |
| HTTP body | Entire payload | Maximum 16 KiB after decompression |
| HTTP header | Content-Type | Must be `application/json` for this endpoint |

The contract must also decide **whether unknown fields are allowed**. In the example, the parser rejects unknown fields. This catches typos like `startdate` and prevents accidentally accepting sensitive fields unsupported by the server. Another API may ignore unknown fields for forward compatibility, but this choice must be explicit and tested.

Do not automatically coerce every value into the expected type. For instance, `"7"` is not necessarily equivalent to the number `7`; implicit coercion can make the contract ambiguous. Only support coercion if the API explicitly documents it.

## 4. Size limits must be applied before deep processing

Validating fields after parsing JSON is not enough to defend against oversized requests. A multi-megabyte body can exhaust memory before the controller even starts running. Limits must be enforced at the **proxy/gateway and HTTP server/body parser**, before checking individual fields.

### 4.1. Limits to define

| Component | Example limit | Purpose |
| --- | --- | --- |
| Request body | 16 KiB for small JSON endpoints | Limit memory usage and parse cost |
| `note` string | 500 Unicode characters | Protect contract and storage limits |
| Path/query | Limit URL length and individual query parameters | Prevent extremely long inputs |
| Pagination | `limit` from 1 to 50 | Prevent oversized queries and responses |
| Array | Maximum 100 items if required by contract | Limit number of objects to inspect |
| Headers | Limit total header size and count at server/proxy | Prevent oversized request headers |
| Upload | Limit bytes, file types, and file count during streaming | Avoid loading large files into memory |
| Nested JSON | Limit nesting depth/node count if supported by parser/schema | Prevent nested structures causing CPU/stack exhaustion |

The numbers above are **illustrative values**. Choose them based on business needs, infrastructure, and real workloads; a video upload endpoint needs different limits than an enrollment endpoint.

### 4.2. Do not rely solely on Content-Length

`Content-Length` can be missing or untrusted in certain transfer modes. The server must enforce limits on the **actual bytes read from the stream**. If compression is supported, consider the decompressed size because a small compressed payload can expand into huge data.

For multipart/file uploads, stream to temporary storage or object storage with a byte limit rather than loading the entire file into RAM before checking. Checking client-sent extensions or MIME types does not prove file content is safe; when needed, check file signatures/contents in a dedicated adapter.

### 4.3. HTTP middleware is the right place for request-wide limits

Express example:

~~~ts
import express from "express";

const app = express();
const apiRouter = express.Router();

// Body parser limits size before controller handles the request.
app.use(express.json({
  limit: "16kb",
  strict: true,
}));

const requireJsonContentType: express.RequestHandler = (req, res, next) => {
  if (!req.is("application/json")) {
    return res.status(415).json({
      error: { code: "UNSUPPORTED_MEDIA_TYPE" },
    });
  }
  next();
};

// This handler adapter is wired at the composition root.
declare const createEnrollmentHandler: express.RequestHandler;

// Only JSON endpoints require this Content-Type.
apiRouter.post(
  "/courses/:courseId/enrollments",
  requireJsonContentType,
  createEnrollmentHandler,
);
app.use("/api", apiRouter);

// Error handler placed after routes to map parser/size errors.
const bodyParserErrorHandler: express.ErrorRequestHandler =
  (error, _req, res, next) => {
  const parserError = error as { type?: string };

  if (parserError.type === "entity.too.large") {
    return res.status(413).json({
      error: { code: "REQUEST_TOO_LARGE" },
    });
  }
  if (parserError.type === "entity.parse.failed") {
    return res.status(400).json({
      error: { code: "MALFORMED_JSON" },
    });
  }
  return next(error);
};
app.use(bodyParserErrorHandler);
~~~

This is an Express example; middleware type declarations may need adjustments depending on your project's TypeScript version and configuration. Routes still need to check Content-Type, schema, and field limits. **A body limit does not replace per-field validation.**

If a framework has built-in schema validation, you can use JSON Schema, Ajv, Zod, or Valibot. Regardless of the library, keep schemas in the inbound adapter and convert valid data into commands/application types; never let the core depend on an HTTP validation library.

## 5. Creating a Value Object for calendar dates

The adapter checks the format, while the Value Object protects date validity on the domain side. This matters because the use case may be invoked from a CLI or message consumer that bypasses the HTTP parser.

Illustrative file `src/core/domain/local-date.ts`:

~~~ts
export class InvalidLocalDateError extends Error {
  constructor() {
    super("INVALID_LOCAL_DATE");
  }
}

export class LocalDate {
  private constructor(readonly iso: string) {}

  static fromIso(value: string): LocalDate {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      throw new InvalidLocalDateError();
    }

    const parsed = new Date(`${value}T00:00:00.000Z`);
    if (
      !Number.isFinite(parsed.getTime()) ||
      parsed.toISOString().slice(0, 10) !== value
    ) {
      throw new InvalidLocalDateError();
    }
    return new LocalDate(value);
  }

  isBefore(other: LocalDate): boolean {
    return this.iso < other.iso;
  }

  isAfter(other: LocalDate): boolean {
    return this.iso > other.iso;
  }
}
~~~

For normalized `YYYY-MM-DD` strings already verified as valid calendar dates, lexicographical comparison matches chronological order. Do not use this approach for timestamps with timezones or other formats.

The Value Object does not replace request schema checking: the adapter must still return a clear error for the `startDate` field when the client sends a number, object, or malformed string. The Value Object guarantees the invariant for every caller of the core.

## 6. Parser in the inbound adapter: from unknown to command

The parser should not pass a raw JSON object directly to the use case. It inspects data sources, collects field errors, and constructs the command only when all input conditions pass.

Illustrative file `src/adapters/http/create-enrollment-input.ts`:

~~~ts
import { LocalDate, InvalidLocalDateError } from
  "../../core/domain/local-date";
import type { CreateEnrollmentCommand } from
  "../../core/application/create-enrollment";

export type ValidationIssue = Readonly<{
  path: string;
  code:
    | "REQUIRED"
    | "INVALID_TYPE"
    | "INVALID_FORMAT"
    | "INVALID_DATE"
    | "OUT_OF_RANGE"
    | "UNKNOWN_FIELD";
}>;

export type ParseResult =
  | { kind: "ok"; command: CreateEnrollmentCommand }
  | { kind: "unauthenticated" }
  | { kind: "invalid"; issues: readonly ValidationIssue[] };
export type ParseFailure = Exclude<ParseResult, { kind: "ok" }>;

export type IncomingRequest = Readonly<{
  params: unknown;
  body: unknown;
  principal?: Readonly<{ learnerId?: unknown }>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

export function parseCreateEnrollmentInput(
  request: IncomingRequest,
): ParseResult {
  const learnerId = request.principal?.learnerId;
  if (typeof learnerId !== "string" || !learnerId.trim()) {
    return { kind: "unauthenticated" };
  }

  const issues: ValidationIssue[] = [];
  const params = isRecord(request.params) ? request.params : {};
  const rawCourseId = params.courseId;
  let courseId = "";

  if (typeof rawCourseId !== "string") {
    issues.push({ path: "params.courseId", code: "REQUIRED" });
  } else {
    courseId = rawCourseId.trim();
    if (!/^[A-Z0-9][A-Z0-9-]{2,63}$/.test(courseId)) {
      issues.push({
        path: "params.courseId",
        code: "INVALID_FORMAT",
      });
    }
  }

  if (!isRecord(request.body)) {
    issues.push({ path: "body", code: "INVALID_TYPE" });
    return { kind: "invalid", issues };
  }

  const allowedFields = new Set(["startDate", "note"]);
  for (const key of Object.keys(request.body)) {
    if (!allowedFields.has(key)) {
      issues.push({
        path: `body.${key}`,
        code: "UNKNOWN_FIELD",
      });
    }
  }

  let startDate: LocalDate | undefined;
  const rawStartDate = request.body.startDate;
  if (rawStartDate === undefined) {
    issues.push({ path: "body.startDate", code: "REQUIRED" });
  } else if (typeof rawStartDate !== "string") {
    issues.push({ path: "body.startDate", code: "INVALID_TYPE" });
  } else if (!/^\d{4}-\d{2}-\d{2}$/.test(rawStartDate)) {
    issues.push({ path: "body.startDate", code: "INVALID_FORMAT" });
  } else {
    try {
      startDate = LocalDate.fromIso(rawStartDate);
    } catch (error) {
      if (error instanceof InvalidLocalDateError) {
        issues.push({ path: "body.startDate", code: "INVALID_DATE" });
      } else {
        throw error;
      }
    }
  }

  let note: string | undefined;
  const rawNote = request.body.note;
  if (rawNote !== undefined) {
    if (typeof rawNote !== "string") {
      issues.push({ path: "body.note", code: "INVALID_TYPE" });
    } else {
      note = rawNote.trim();
      if (Array.from(note).length > 500) {
        issues.push({ path: "body.note", code: "OUT_OF_RANGE" });
      }
      if (!note) note = undefined;
    }
  }

  if (issues.length > 0 || !startDate) {
    return { kind: "invalid", issues };
  }

  return {
    kind: "ok",
    command: {
      courseId,
      learnerId: learnerId.trim(),
      startDate,
      ...(note ? { note } : {}),
    },
  };
}
~~~

Key decisions in the parser:

- The body has type `unknown`; fields are read only after `isRecord`.
- `learnerId` comes from the principal; a field with the same name in the body is rejected as an unknown field.
- The parser collects multiple independent errors instead of stopping at the first error, while avoiding continuing when the body is not an object.
- `Array.from(note).length` counts Unicode code points, avoiding splitting a surrogate pair. If the database/API specifies byte or grapheme cluster limits, use that exact unit and document it clearly in the contract.
- `LocalDate.fromIso` protects calendar dates; the parser converts that error into a field issue.
- Raw input is not included in the error response, avoiding reflecting sensitive data.

The parser is adapter code, not the place to check whether the course is open for enrollment.

## 7. Controller maps input errors to HTTP responses

Illustrative file `src/adapters/http/create-enrollment-controller.ts`:

~~~ts
import type { ParseFailure } from "./create-enrollment-input";
import type { CreateEnrollmentInputPort } from
  "../../core/application/create-enrollment";
import { parseCreateEnrollmentInput } from
  "./create-enrollment-input";

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function parseFailureToHttp(result: ParseFailure): HttpResponse {
  if (result.kind === "unauthenticated") {
    return {
      status: 401,
      body: { error: { code: "UNAUTHENTICATED" } },
    };
  }
  if (result.kind === "invalid") {
    return {
      status: 400,
      body: {
        error: {
          code: "INVALID_REQUEST",
          issues: result.issues,
        },
      },
    };
  }
  throw new Error("EXPECTED_PARSE_FAILURE");
}

export class CreateEnrollmentController {
  constructor(private readonly useCase: CreateEnrollmentInputPort) {}

  async handle(request: Parameters<
    typeof parseCreateEnrollmentInput
  >[0]): Promise<HttpResponse> {
    const parsed = parseCreateEnrollmentInput(request);
    if (parsed.kind !== "ok") return parseFailureToHttp(parsed);

    const result = await this.useCase.execute(parsed.command);
    switch (result.kind) {
      case "created":
        return {
          status: 201,
          body: { enrollmentId: result.enrollmentId },
        };
      case "course_not_found":
        return {
          status: 404,
          body: { error: { code: "COURSE_NOT_FOUND" } },
        };
      case "outside_enrollment_window":
        return {
          status: 422,
          body: { error: { code: "OUTSIDE_ENROLLMENT_WINDOW" } },
        };
      case "course_not_open":
        return {
          status: 409,
          body: { error: { code: "COURSE_NOT_OPEN" } },
        };
      case "already_exists":
        return {
          status: 409,
          body: { error: { code: "ALREADY_REGISTERED" } },
        };
      default: {
        const exhaustive: never = result;
        return exhaustive;
      }
    }
  }
}
~~~

The status codes in this example are a contract choice:

- **400 Bad Request:** malformed syntax/shape, missing fields, or invalid format.
- **401 Unauthorized:** no valid principal.
- **413 Content Too Large:** request exceeds body size limit.
- **415 Unsupported Media Type:** endpoint requires JSON but client sends another media type.
- **422 Unprocessable Content:** structurally valid request that violates a business condition expressible to the client.
- **409 Conflict:** current resource state conflicts with the request.

An API may choose a different convention; what matters is documenting it and keeping it consistent. Database errors, network errors, or unexpected exceptions must route to the global error handler and typically return 5xx, not masquerade as validation errors.

## 8. Schema validation library or manual parser?

A schema library can shorten code and provide type inference. For example, using Zod in the adapter:

~~~ts
import { z } from "zod";

const createEnrollmentSchema = z.object({
  startDate: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  note: z.string()
    .refine(value => Array.from(value).length <= 500)
    .optional(),
}).strict();

type CreateEnrollmentBody = z.infer<typeof createEnrollmentSchema>;
~~~

This schema checks types, formal format, length, and rejects unknown fields. It **does not yet prove the date is a real calendar date**, nor does it check permissions, enrollment windows, or capacity. You can refine the date or create Value Objects after parsing, but domain invariants must still be protected by the core.

| Approach | Suitable when | Points to watch out for |
| --- | --- | --- |
| Manual parser | Small contracts, needing fine-grained mapping control | Prone to repetitive logic across many endpoints |
| JSON Schema/Ajv | Many routes, public schemas, or codegen | Keep schemas in the adapter; manage format/strictness |
| Zod/Valibot | TypeScript needing runtime schemas and type inference | Do not let library types leak into the domain |
| Framework model binding | Framework has a clear validation pipeline | Know exactly whether errors happen before/after the controller and how responses map |

Avoid running two validators with conflicting rules on the same field. Pick a single source for defining the contract, then add Value Objects/domain policies at the proper layer.

## 9. Do not confuse validation with authentication and authorization

These three concerns are related but distinct:

- **Validation:** does the request have the right structure, types, format, and limits?
- **Authentication:** who is sending the request?
- **Authorization:** does that actor have permission to perform the operation on this resource?

For example, a validly formatted `learnerId` in the body does not prove the caller owns that identity. The adapter must take the actor from the principal created by authentication middleware. The use case/policy must verify resource access permissions according to business requirements.

Validation also does not prevent mass assignment if the controller passes the raw body straight into an ORM. **Allowlist fields** and construct a command with only the properties the use case needs. Never bind server-owned state fields like `role`, `isAdmin`, `acceptedCount`, or `paymentStatus` directly from the client.

## 10. Testing the parser and controller with Vitest

### 10.1. Testing required fields, formats, and types

Illustrative file `test/create-enrollment-input.test.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import { parseCreateEnrollmentInput } from
  "../src/adapters/http/create-enrollment-input";

const validRequest = {
  params: { courseId: "CLEAN-101" },
  principal: { learnerId: "learner-7" },
  body: {
    startDate: "2026-12-15",
    note: "Evening class",
  },
};

describe("parseCreateEnrollmentInput", () => {
  it("converts a valid request into a command", () => {
    const result = parseCreateEnrollmentInput(validRequest);
    expect(result.kind).toBe("ok");
    if (result.kind !== "ok") throw new Error("EXPECTED_VALID_INPUT");

    expect(result.command).toMatchObject({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      startDate: { iso: "2026-12-15" },
      note: "Evening class",
    });
  });

  it("reports required field when startDate is missing", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { note: "Evening class" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "REQUIRED" }],
    });
  });

  it("rejects non-string type", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { startDate: 20261215 },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "INVALID_TYPE" }],
    });
  });

  it("rejects malformed courseId", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      params: { courseId: "course/101" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "params.courseId", code: "INVALID_FORMAT" }],
    });
  });

  it("rejects invalid date format", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { startDate: "15/12/2026" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "INVALID_FORMAT" }],
    });
  });

  it("rejects non-existent date", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: { startDate: "2026-02-30" },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.startDate", code: "INVALID_DATE" }],
    });
  });

  it("rejects note exceeding 500 Unicode characters", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: {
        startDate: "2026-12-15",
        note: "😀".repeat(501),
      },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.note", code: "OUT_OF_RANGE" }],
    });
  });

  it("rejects unknown fields instead of mass-assigning", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: {
        startDate: "2026-12-15",
        isAdmin: true,
      },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.isAdmin", code: "UNKNOWN_FIELD" }],
    });
  });

  it("does not accept learnerId sent by client in body", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      body: {
        startDate: "2026-12-15",
        learnerId: "another-user",
      },
    });
    expect(result).toMatchObject({
      kind: "invalid",
      issues: [{ path: "body.learnerId", code: "UNKNOWN_FIELD" }],
    });
  });

  it("returns unauthenticated when principal is missing", () => {
    const result = parseCreateEnrollmentInput({
      ...validRequest,
      principal: undefined,
    });
    expect(result).toEqual({ kind: "unauthenticated" });
  });
});
~~~

### 10.2. Testing that the controller does not call the use case on invalid input

~~~ts
import { describe, expect, it, vi } from "vitest";
import { CreateEnrollmentController } from
  "../src/adapters/http/create-enrollment-controller";

describe("CreateEnrollmentController", () => {
  it("returns 400 and does not call use case when startDate is missing", async () => {
    const execute = vi.fn(async () => ({
      kind: "created" as const,
      enrollmentId: "enr-1",
    }));
    const controller = new CreateEnrollmentController({ execute });

    const response = await controller.handle({
      params: { courseId: "CLEAN-101" },
      principal: { learnerId: "learner-7" },
      body: {},
    });

    expect(response.status).toBe(400);
    expect(response.body).toMatchObject({
      error: { code: "INVALID_REQUEST" },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("returns 401 before calling use case when unauthenticated", async () => {
    const execute = vi.fn(async () => ({
      kind: "created" as const,
      enrollmentId: "enr-1",
    }));
    const controller = new CreateEnrollmentController({ execute });

    const response = await controller.handle({
      params: { courseId: "CLEAN-101" },
      body: { startDate: "2026-12-15" },
    });

    expect(response.status).toBe(401);
    expect(execute).not.toHaveBeenCalled();
  });
});
~~~

### 10.3. Testing body limit middleware

Parser unit tests do not prove that the HTTP server rejects oversized payloads before parsing. You need an integration test sending real requests through the test server:

~~~ts
// Supertest-style pseudocode; test server must enable
// express.json({ limit: "16kb", strict: true }).
it("returns 413 when JSON body exceeds limit", async () => {
  const response = await request(app)
    .post("/api/courses/CLEAN-101/enrollments")
    .set("Content-Type", "application/json")
    .send({ startDate: "2026-12-15", note: "x".repeat(20_000) });

  expect(response.status).toBe(413);
  expect(response.body).toEqual({
    error: { code: "REQUEST_TOO_LARGE" },
  });
});
~~~

This is an illustrative integration test, requiring a test server and error handler middleware configured identically to the application. Add tests for malformed JSON (400), wrong media type (415), oversized query limits, oversized multipart uploads, and compressed payloads if supported by the system.

## 11. Adapter validation does not replace use-case invariants

Suppose `startDate` is a valid calendar date within API limits. The course may still not be open for enrollment on that date. That is a business decision.

Illustrative file `src/core/application/create-enrollment.ts`:

~~~ts
import type { LocalDate } from "../domain/local-date";

export type Course = Readonly<{
  id: string;
  status: "draft" | "published" | "closed";
  opensOn: LocalDate;
  closesOn: LocalDate;
}>;

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  create(input: {
    courseId: string;
    learnerId: string;
    startDate: LocalDate;
    note?: string;
  }): Promise<"created" | "already_exists">;
}

export type CreateEnrollmentResult =
  | { kind: "created" }
  | { kind: "course_not_found" }
  | { kind: "course_not_open" }
  | { kind: "outside_enrollment_window" }
  | { kind: "already_exists" };

export type CreateEnrollmentCommand = Readonly<{
  courseId: string;
  learnerId: string;
  startDate: LocalDate;
  note?: string;
}>;

export interface CreateEnrollmentInputPort {
  execute(command: CreateEnrollmentCommand): Promise<CreateEnrollmentResult>;
}

export class CreateEnrollment implements CreateEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(command: CreateEnrollmentCommand): Promise<CreateEnrollmentResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) return { kind: "course_not_found" };
    if (course.status !== "published") return { kind: "course_not_open" };
    if (
      command.startDate.isBefore(course.opensOn) ||
      command.startDate.isAfter(course.closesOn)
    ) {
      return { kind: "outside_enrollment_window" };
    }

    const created = await this.enrollments.create({
      ...command,
      courseId: course.id,
    });
    return created === "created"
      ? { kind: "created" }
      : { kind: "already_exists" };
  }
}
~~~

The use case protects the policy regardless of whether the caller is HTTP, CLI, or a message consumer. The adapter ensures data matches the contract; the domain/use case still verifies business conditions. The adapter must not decide `published` status or check the enrollment window itself based on potentially stale data.

The adapter implementing `EnrollmentWriter.create` must guard against duplicate registrations using a unique constraint or an atomic write operation. Simply querying "does it already exist?" before inserting is not enough when two requests run concurrently.

### 11.1. Testing the use case for business conditions

~~~ts
import { expect, it, vi } from "vitest";
import { LocalDate } from "../src/core/domain/local-date";
import { CreateEnrollment } from
  "../src/core/application/create-enrollment";

it("rejects date outside enrollment window even when format is valid", async () => {
  const create = vi.fn(async () => "created" as const);
  const useCase = new CreateEnrollment(
    {
      async findById() {
        return {
          id: "CLEAN-101",
          status: "published" as const,
          opensOn: LocalDate.fromIso("2026-12-01"),
          closesOn: LocalDate.fromIso("2026-12-20"),
        };
      },
    },
    { create },
  );

  const result = await useCase.execute({
    courseId: "CLEAN-101",
    learnerId: "learner-7",
    startDate: LocalDate.fromIso("2026-12-21"),
  });

  expect(result).toEqual({ kind: "outside_enrollment_window" });
  expect(create).not.toHaveBeenCalled();
});
~~~

This test clearly separates two concerns: the parser can accept `2026-12-21` as a valid date, while the use case rejects it because the enrollment policy closes on the 20th.

## 12. Common pitfalls

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Treating TypeScript interfaces as runtime validation | JSON may have the wrong shape/types | Accept body as `unknown`, parse with a schema |
| Checking only after parsing JSON | Large payloads already consumed resources | Enforce body limits at proxy/server/parser |
| Checking only Content-Length | Header can be missing/wrong; compression changes size | Count actual bytes and check after decompression |
| Using regex instead of calendar date validation | `2026-02-30` passes regex | Parse through a Value Object |
| Automatically coercing strings to numbers | Ambiguous input, accepting out-of-contract data | Check types and parse explicitly |
| Passing the raw body straight into an ORM | Mass assignment and exposing internal fields | Allowlist fields, construct explicit commands |
| Reading actor ID from the body | Allows impersonating another user | Take principal from the authentication adapter |
| Putting business rules in controllers | CLI/workers can bypass them | Enforce in use cases/domain |
| Returning full exceptions in responses | Leaks SQL, stack traces, sensitive data | Stable error codes, controlled logging |
| Turning timeouts/database errors into 400 | Disguises system errors as client errors | Classify input, domain, and infrastructure errors |
| Unit-testing only the parser | Unknown whether body limit works in the server | Add HTTP integration tests |

## 13. Workflow for building validation on a new endpoint

1. **Define the contract:** path, query, headers, body, required/optional fields, types, and semantics.
2. **Set resource limits:** body bytes, URL/headers, field lengths, array sizes, pagination, uploads.
3. **Configure server/proxy:** reject oversized payloads and unsupported content types before controller processing.
4. **Bind data from the right sources:** actor from principal, IDs from path, business data from body/query.
5. **Parse from `unknown`:** check object/array structure, field allowlists, types, formats, and limits.
6. **Build Value Objects:** protect core value invariants in the core so all adapters are protected.
7. **Construct the command:** include only fields needed by the use case; never pass raw requests/transport DTOs.
8. **Execute policy:** use case/domain checks current state and business conditions.
9. **Map errors:** 400/401/413/415/422/409/5xx per an explicit contract.
10. **Test:** parser, controller, use case, body-limit middleware, and HTTP integration.

### Review checklist

- Is the body treated as `unknown` until runtime validation succeeds?
- Are byte limits enforced before parsing and field limits after parsing?
- Are Content-Type, malformed JSON, empty bodies, and unknown fields handled explicitly?
- Are types/formats checked without out-of-contract coercion?
- Do character limits use the right unit: code point, byte, or grapheme?
- Are actor/tenant obtained from a trusted source and is authorization checked separately?
- Does the parser build an allowlisted command instead of passing the raw request?
- Do Value Objects/domain still protect invariants when callers do not come via HTTP?
- Do error responses avoid leaking raw values, stack traces, SQL, or secrets?
- Are there integration tests proving oversized requests are rejected?

## 14. Practice questions

1. A request has `startDate: "2026-02-30"`. The regex passes, but the date does not exist. Which layer is responsible for rejecting it?
2. A body is only 5 KiB, yet it contains a `note` string of 4,000 characters. Why does a body limit not replace field limits?
3. A client sends a valid `learnerId` in the JSON body. Why must the adapter still reject or ignore this field?
4. A valid date falls outside the enrollment period. Is this a format error or a business decision?
5. Why can we not rely solely on `Content-Length` to limit payloads?
6. If parser unit tests pass, what test is needed to prove the server actually returns 413 before the controller runs?

**Hints:** (1) The Value Object validates calendar dates; (2) body limits control total resources, field limits protect individual contracts; (3) the actor comes from the trusted principal; (4) use-case/domain policy; (5) headers can be missing/spoofed and compressed payloads can expand; (6) an integration test sending a large body through the HTTP server with configured middleware.

## 15. Conclusion

The inbound adapter must validate **data source, structure, types, formats, and size limits** before converting a request into a command. Body limits must be applied at the proxy/server/parser before consuming resources; field limits are checked after parsing. Dates, money, and identifiers can be further protected with Value Objects to preserve invariants across all caller types.

Clean Architecture keeps contract checking in the adapter, and business rules and decisions in the domain/use cases. When these two layers are properly separated, controllers do not bloat into policy containers, the core remains independent of HTTP/schema libraries, and every entry point into the system can be tested at its respective boundary.
