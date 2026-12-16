# Reusing the Same Use Case Across REST Controllers, CLIs, and Message Consumers

## 1. Three Entry Points, One Business Action

A learning platform lets learners **submit a course enrollment**. A request can be triggered through three mechanisms:

- Web/mobile sends HTTP `POST /courses/course-9/enrollments` to a REST controller.
- An authenticated learner runs `learning enroll --student student-7 --course course-9` in a CLI.
- An internal system emits a **command message** requesting enrollment under an authorized workflow.

In all three cases, if the intent is the same **self-enrollment** action, business logic must guarantee: the learner is permitted to enroll themselves; the course exists and is still open; no duplicate record is created; concurrent writes do not break invariants.

If each controller writes its own business logic, the system easily drifts into:

~~~text
REST:     auth + deadline check + SQL INSERT + JSON
CLI:      slightly different deadline check + SQL INSERT + stdout
Consumer: trusts message valid + SQL INSERT + ACK
~~~

When policy changes, REST might reject expired registrations while CLI still allows them, or a broker delivering a message twice creates two records. In **Clean Architecture**, all three channels must translate data into **a shared input port and a shared use case**, rather than duplicating policies per channel.

This lesson belongs to the **Controllers** chapter, within a module using Clean Architecture to separate business policy from UI, databases, and frameworks via the **Dependency Rule**. This is not a rule forcing every message type or actor into the same use case: reuse applies only when goals, permissions, and outcomes are genuinely compatible.

Learning goals:

1. Distinguish input ports, inbound adapters, use cases, outbound ports, and presenters.
2. Build a command/result independent of REST, CLI, and message brokers.
3. Map verified requests, args, and messages into the same `SubmitEnrollment`.
4. Handle authentication, authorization, and validation at the right boundaries.
5. Map results into HTTP status codes, CLI exit codes, and ACK/retry/dead-letter policies.
6. Distinguish command messages from domain events and control redelivery/idempotency.
7. Test the use case once, alongside dedicated tests per adapter.

Identifiers, course conditions, and uniqueness rules below are **illustrative assumptions**, not universal defaults for every product.

## 2. Controllers Are Adapters, Not Use Cases

A REST controller is an **inbound adapter** in the Interface Adapters layer. A CLI command handler and a message consumer also act as inbound adapters, even though they are not HTTP controllers.

~~~mermaid
flowchart LR
    REST["REST Controller"] -->|"command"| UC["SubmitEnrollment<br/>Input Port / Use Case"]
    CLI["CLI Handler"] -->|"command"| UC
    MSG["Message Consumer"] -->|"command"| UC
    UC --> DOMAIN["Domain Policy"]
    UC --> R["CourseReader<br/>Outbound Port"]
    UC --> W["EnrollmentRegistrar<br/>Outbound Port"]
    PG["Persistence Adapters"] -.->|"implements"| R
    PG -.->|"implements"| W
    PG --> DB[("Database")]
    UC --> OUT["Application Result"]
    OUT --> HTTP["HTTP Presenter"]
    OUT --> TXT["CLI Formatter"]
    OUT --> ACK["Message Outcome + ACK Policy"]
~~~

- **Input port:** the use case contract allowing outsiders to request fulfillment of a goal.
- **Inbound adapter:** parses data, verifies the actor per channel, and calls the input port.
- **Use case:** orchestrates business rules, domain policies, and outbound ports.
- **Outbound port:** read/write/clock capabilities needed by the use case, described in business language.
- **Outbound adapter:** implements ports using databases, APIs, or other technologies.
- **Presenter:** converts application results into the channel's format.

The diagram shows high-level interaction. **Source code dependency direction** must point inward: REST/CLI/consumers may import application contracts; application never imports Express, `process.argv`, RabbitMQ, or Kafka SDKs.

### A Boundary Litmus Test

If `if (channel === "queue") skipDeadline()` appears in the domain, or `res.status(201)` appears in the use case, the inner layer has been contaminated by external mechanics. If channels truly require different policies, model the difference as **meaningful actions or domain policies** rather than using channel names as flags to bypass business rules.

## 3. What Is Shared vs. Different Across the Three Channels?

| Dimension | REST | CLI | Message Consumer |
| --- | --- | --- | --- |
| Trigger | HTTP request | Terminal command | Broker delivery |
| Identity | Verified JWT/session | Verified CLI login/credentials | Verified producer and actor binding |
| Raw input | URL, JSON body, headers | Flags, args | Payload, headers, schema/version |
| Output | HTTP status + JSON | Exit code + stdout/stderr | Outcome message, ACK/retry/DLQ |
| Resubmission | Client retry | User re-runs command | Broker may automatically redeliver |
| Timing | Usually right when user clicks | At command execution time | May be delayed in queue |
| Transient failure | 5xx and retry policy | Non-zero exit code | Bounded backoff/retry |
| Permanent failure | 4xx | Input error message | Reject/quarantine/dead-letter |
| Completion semantics | Response to request | Command exits | ACK means delivery processed, not necessarily enrollment succeeded |

**What is reused:** command, domain policy, action authorization, use case logic, and application result. **What adapters keep separate:** actor verification, data parsing, result presentation, timeouts, and delivery policies.

Never let a REST controller run SQL directly while a CLI calls the use case: doing so means **one of the three channels has bypassed the boundary**.

## 4. Lock Down the Shared Goal Before Reusing

Suppose product rules for the self-service flow are:

- The actor must be **the learner themselves** being enrolled. Admin-assisted enrollment is a separate use case/policy.
- The course must exist, have status `PUBLISHED`, and not be past its deadline.
- Each `studentId + courseId` pair may have only one enrollment within this lesson's scope.
- If a record already exists, resubmitting returns `already-enrolled` with the original ID, **even after the course closes**.
- If course state/revision changes between check and creation, never write against a stale snapshot.
- A welcome email is not a precondition for considering the enrollment committed.

From this, the use case statement is:

> **SubmitEnrollment:** an authenticated learner asks the system to ensure a valid enrollment for a course under self-service policy.

Decision table:

| Scenario | Share `SubmitEnrollment`? | Why? |
| --- | --- | --- |
| Learner web app | Yes | Same actor and intent |
| Authenticated learner CLI | Yes | Only the interface differs |
| Command forwarded from a trusted source representing that learner | Yes, after verification | Same goal |
| `EnrollmentCreated` event announcing an existing enrollment | **No** | That is a fact that already happened |
| Admin enrolling on behalf of someone | Not by default | Different actor and authorization |
| Batch job force-enrolling cohorts | Not by default | Policies and lifecycles may differ |
| Consumer sending confirmation email | No | Goal is notification, not enrollment |

**Reusing policy differs from reusing the entire workflow.** Two distinct use cases can still share domain policies, yet must never spoof actors or bypass guards just to force them into one use case.

## 5. Shared Input Command and Result

~~~typescript
// application/enrollment/contracts.ts
export type SubmitEnrollmentCommand = Readonly<{
  actorStudentId: string;
  studentId: string;
  courseId: string;
}>;

export type SubmitEnrollmentResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-not-found" }
  | { kind: "not-authorized" }
  | {
      kind: "course-unavailable";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    }
  | { kind: "conflict"; reason: "COURSE_CHANGED" };

export interface SubmitEnrollmentInputPort {
  execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult>;
}
~~~

Why keep `actorStudentId` and `studentId` separate? So application can enforce **learners may only enroll themselves**, regardless of which channel delivered the command. `actorStudentId` must come from an **authenticated source**; clients must never self-declare it in unverified body/flags/payloads.

No `Express.Request`, `ProcessExitCode`, `BrokerMessage`, or `Prisma.Record` appears in the contract. If a business result simply returned `false`, callers wouldn't know whether permission failed, the course was missing, or a conflict occurred; a discriminated union makes it explicit.

Smaller codebases might omit a separate interface and treat `SubmitEnrollment.execute` directly as the input port. An interface helps publish contracts, swap implementations, or fake in tests; **not every method needs an interface purely for formality**.

## 6. Value Objects and Domain Policy Know Nothing About Channels

### 6.1. Runtime-Verified IDs

~~~typescript
// domain/identifiers.ts
export class InvalidDomainIdentifier extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "InvalidDomainIdentifier";
  }
}

export class StudentId {
  private constructor(public readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: unknown): StudentId {
    if (
      typeof raw !== "string" ||
      !/^student-[a-z0-9]{1,24}$/.test(raw)
    ) {
      throw new InvalidDomainIdentifier("INVALID_STUDENT_ID");
    }
    return new StudentId(raw);
  }

  equals(other: StudentId): boolean {
    return this.value === other.value;
  }
}

export class CourseId {
  private constructor(public readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: unknown): CourseId {
    if (
      typeof raw !== "string" ||
      !/^course-[a-z0-9]{1,24}$/.test(raw)
    ) {
      throw new InvalidDomainIdentifier("INVALID_COURSE_ID");
    }
    return new CourseId(raw);
  }
}
~~~

The regexes here are **example conventions**; domains using UUIDs or case sensitivity need corresponding rules. Do not let REST automatically lowercase IDs while CLI keeps original casing unless the domain explicitly permits that normalization.

### 6.2. Course Availability Policy Is a Pure Decision

~~~typescript
// domain/course-availability.ts
export type PublicationStatus =
  | "DRAFT"
  | "PUBLISHED"
  | "ARCHIVED";

export type CourseAvailabilityFacts = Readonly<{
  publicationStatus: PublicationStatus;
  enrollmentClosesAtMs: number;
}>;

export type EnrollmentAvailability =
  | { kind: "open" }
  | {
      kind: "closed";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    };

function validTime(raw: unknown): raw is number {
  return typeof raw === "number" &&
    Number.isSafeInteger(raw) &&
    raw >= 0 &&
    raw <= 8_640_000_000_000_000;
}

export function assessEnrollmentAvailability(
  facts: CourseAvailabilityFacts,
  evaluatedAtMs: number
): EnrollmentAvailability {
  if (
    !validTime(evaluatedAtMs) ||
    !validTime(facts.enrollmentClosesAtMs)
  ) {
    throw new Error("INVALID_COURSE_TIME");
  }

  if (facts.publicationStatus !== "PUBLISHED") {
    return { kind: "closed", reason: "NOT_PUBLISHED" };
  }

  // Illustrative: right at the deadline is still allowed.
  return evaluatedAtMs <= facts.enrollmentClosesAtMs
    ? { kind: "open" }
    : { kind: "closed", reason: "DEADLINE_PASSED" };
}
~~~

This function never calls `Date.now()`. Application retrieves time from a `Clock` port and passes it in. A delayed message can be evaluated at **processing time**, rather than producer send time; that choice must be stated in the business contract.

## 7. Outbound Ports Express Requirements Without Copying SDKs

~~~typescript
// application/enrollment/ports.ts
import type {
  CourseId,
  StudentId
} from "../../domain/identifiers";
import type {
  CourseAvailabilityFacts
} from "../../domain/course-availability";

export type CourseForEnrollment = Readonly<{
  id: CourseId;
  facts: CourseAvailabilityFacts;
  revision: number;
}>;

export interface CourseReader {
  findById(id: CourseId): Promise<CourseForEnrollment | null>;
}

export interface Clock {
  nowMs(): number;
}

export type RegistrationReceipt = Readonly<{
  enrollmentId: string;
}>;

export type RegistrationOutcome =
  | { kind: "created"; receipt: RegistrationReceipt }
  | { kind: "already-enrolled"; receipt: RegistrationReceipt }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  findExisting(
    studentId: StudentId,
    courseId: CourseId
  ): Promise<RegistrationReceipt | null>;

  registerOnce(input: {
    studentId: StudentId;
    courseId: CourseId;
    expectedCourseRevision: number;
    evaluatedAtMs: number;
  }): Promise<RegistrationOutcome>;
}
~~~

**Essential guarantees of the ports:**

1. `findExisting` returns only committed records; never convert a database error into `null`.
2. `registerOnce` enforces uniqueness by business key **atomically**, even under concurrent requests across multiple processes.
3. `already-enrolled` returns **the original ID**, creates no duplicate record, and emits no duplicate creation event.
4. `course-changed` indicates critical Course facts diverged from the snapshot; merely bumping version client-side to bypass the guard is wrong.
5. `evaluatedAtMs` specifies when the use case evaluated the rule. If business policy requires conditions to hold **at commit time**, enforce it further inside the adapter/transaction using a trusted timestamp.
6. When saving an Enrollment and an outbox event must succeed together, the adapter must wrap both in an appropriate transaction.

Checking `findExisting` before creation rules ensures post-commit redeliveries find the original enrollment even if the Course later closed. Nonetheless, `registerOnce` must still guard against races between “not found” and insertion.

## 8. Single Use Case Called by All Three Adapters

~~~typescript
// application/enrollment/submit-enrollment.ts
import {
  StudentId, CourseId
} from "../../domain/identifiers";
import {
  assessEnrollmentAvailability
} from "../../domain/course-availability";
import type {
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult,
  SubmitEnrollmentInputPort
} from "./contracts";
import type {
  CourseReader, EnrollmentRegistrar, Clock
} from "./ports";

export class SubmitEnrollment implements SubmitEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly registrations: EnrollmentRegistrar,
    private readonly clock: Clock
  ) {}

  async execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult> {
    const actor = StudentId.from(command.actorStudentId);
    const student = StudentId.from(command.studentId);
    const courseId = CourseId.from(command.courseId);

    if (!actor.equals(student)) {
      return { kind: "not-authorized" };
    }

    // Resubmission after commit must not duplicate, even if Course closed.
    const existing = await this.registrations.findExisting(
      student, courseId
    );
    if (existing) {
      return {
        kind: "already-enrolled",
        enrollmentId: existing.enrollmentId
      };
    }

    const course = await this.courses.findById(courseId);
    if (!course) {
      return { kind: "course-not-found" };
    }

    const evaluatedAtMs = this.clock.nowMs();
    const availability = assessEnrollmentAvailability(
      course.facts, evaluatedAtMs
    );

    if (availability.kind === "closed") {
      return {
        kind: "course-unavailable",
        reason: availability.reason
      };
    }

    const saved = await this.registrations.registerOnce({
      studentId: student,
      courseId,
      expectedCourseRevision: course.revision,
      evaluatedAtMs
    });

    switch (saved.kind) {
      case "created":
        return {
          kind: "created",
          enrollmentId: saved.receipt.enrollmentId
        };
      case "already-enrolled":
        return {
          kind: "already-enrolled",
          enrollmentId: saved.receipt.enrollmentId
        };
      case "course-changed":
        return {
          kind: "conflict",
          reason: "COURSE_CHANGED"
        };
    }
  }
}
~~~

The use case accepts no `HTTP request`, prints nothing to a terminal, never ACKs a broker, and depends on no concrete SQL statement. Every channel passes through the exact same guards.

**Authorization note:** self-service policy here compares two `StudentId` values. A channel cannot bypass this check when calling the same input port, yet it could still spoof the actor if an inbound adapter fails to verify identity. Therefore, the trust boundary must be enforced in each channel.

## 9. REST Controller: Parse HTTP and Present JSON

Illustrative REST endpoint:

~~~http
POST /courses/course-9/enrollments
Authorization: Bearer <verified-token>
Content-Type: application/json

{"studentId":"student-7"}
~~~

`<verified-token>` is merely a placeholder. REST middleware must verify the token and provide the actor through a trusted context. The body must never be used to self-authenticate the caller.

### 9.1. Runtime Input Parsing

~~~typescript
// adapters/http/submit-enrollment-controller.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";
import {
  InvalidDomainIdentifier
} from "../../domain/identifiers";

type AuthenticatedRequest = Readonly<{
  params: Record<string, unknown>;
  body: unknown;
  authenticatedStudentId: string | null;
}>;

type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function isRecord(raw: unknown): raw is Record<string, unknown> {
  return typeof raw === "object" &&
    raw !== null &&
    !Array.isArray(raw);
}

function parseBody(raw: unknown):
  | { ok: true; studentId: string }
  | { ok: false } {
  if (
    !isRecord(raw) ||
    typeof raw.studentId !== "string" ||
    !raw.studentId.trim()
  ) {
    return { ok: false };
  }

  // Extract only the API-permitted field; never mass-assign status.
  return { ok: true, studentId: raw.studentId };
}
~~~

`req.body as SubmitEnrollmentCommand` is not runtime validation. The API adapter should validate shape/type, while domain factories validate meaningful IDs.

### 9.2. HTTP Presenter

~~~typescript
// adapters/http/submit-enrollment-controller.ts (continued)
function present(result: SubmitEnrollmentResult): HttpReply {
  switch (result.kind) {
    case "created":
      return {
        status: 201,
        body: {
          outcome: "created",
          enrollmentId: result.enrollmentId
        }
      };
    case "already-enrolled":
      return {
        status: 200,
        body: {
          outcome: "already-enrolled",
          enrollmentId: result.enrollmentId
        }
      };
    case "course-not-found":
      return {
        status: 404,
        body: { code: "COURSE_NOT_FOUND" }
      };
    case "not-authorized":
      return {
        status: 403,
        body: { code: "NOT_AUTHORIZED" }
      };
    case "course-unavailable":
      return {
        status: 409,
        body: {
          code: "COURSE_UNAVAILABLE",
          reason: result.reason
        }
      };
    case "conflict":
      return {
        status: 409,
        body: { code: "COURSE_CHANGED" }
      };
  }
}
~~~

HTTP codes are choices of the illustrative API; they do not belong to the domain. Another API might pick 422 for business conditions or 404 instead of 403 under an info-concealment policy.

### 9.3. HTTP Controller Calls the Input Port

~~~typescript
// adapters/http/submit-enrollment-controller.ts (continued)
export async function postEnrollment(
  req: AuthenticatedRequest,
  useCase: SubmitEnrollmentInputPort
): Promise<HttpReply> {
  if (!req.authenticatedStudentId) {
    return {
      status: 401,
      body: { code: "UNAUTHENTICATED" }
    };
  }

  const courseId = req.params.courseId;
  const body = parseBody(req.body);

  if (
    typeof courseId !== "string" ||
    !courseId.trim() ||
    !body.ok
  ) {
    return {
      status: 400,
      body: { code: "INVALID_REQUEST" }
    };
  }

  try {
    const result = await useCase.execute({
      actorStudentId: req.authenticatedStudentId,
      studentId: body.studentId,
      courseId
    });

    return present(result);
  } catch (error) {
    if (error instanceof InvalidDomainIdentifier) {
      return {
        status: 400,
        body: { code: error.code }
      };
    }
    throw error; // HTTP global handler classifies unexpected errors.
  }
}
~~~

The controller does not read the database, directly call `EnrollmentRegistrar`, or enforce expiration policies itself. A DB timeout error must never be turned into `course-not-found` simply for convenient HTTP mapping.

## 10. CLI Adapter: Args and Exit Codes Stay Outside the Use Case

Example command:

~~~text
learning enroll --student student-7 --course course-9
~~~

The CLI must obtain the actor from a **verified CLI login session**. Never provide an unauthenticated `--actorId` flag allowing users to impersonate another student.

~~~typescript
// adapters/cli/submit-enrollment-command.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";
import {
  InvalidDomainIdentifier
} from "../../domain/identifiers";

export type CliSession = Readonly<{
  authenticatedStudentId: string;
}>;

export type CliOutput = Readonly<{
  exitCode: number;
  stdout: string;
  stderr: string;
}>;

type ParsedFlags =
  | { ok: true; studentId: string; courseId: string }
  | { ok: false; message: string };

function parseFlags(args: readonly string[]): ParsedFlags {
  if (!args.length || args.length % 2 !== 0) {
    return { ok: false, message: "Missing arguments" };
  }

  const values = new Map<string, string>();

  for (let i = 0; i < args.length; i += 2) {
    const flag = args[i];
    const value = args[i + 1];

    if (
      (flag !== "--student" && flag !== "--course") ||
      !value ||
      values.has(flag)
    ) {
      return { ok: false, message: "Invalid argument" };
    }

    values.set(flag, value);
  }

  const studentId = values.get("--student");
  const courseId = values.get("--course");

  return studentId && courseId
    ? { ok: true, studentId, courseId }
    : { ok: false, message: "Missing student/course" };
}
~~~

This parser merely illustrates the boundary. A real tool may use a CLI parsing library, yet that library **must never be imported into the use case**.

### 10.1. Formatting Results for Terminal Output

~~~typescript
// adapters/cli/submit-enrollment-command.ts (continued)
function formatResult(result: SubmitEnrollmentResult): CliOutput {
  switch (result.kind) {
    case "created":
      return {
        exitCode: 0,
        stdout: "Created enrollment: " + result.enrollmentId,
        stderr: ""
      };
    case "already-enrolled":
      return {
        exitCode: 0,
        stdout: "Already enrolled: " + result.enrollmentId,
        stderr: ""
      };
    case "course-not-found":
      return {
        exitCode: 4,
        stdout: "",
        stderr: "Course not found"
      };
    case "not-authorized":
      return {
        exitCode: 3,
        stdout: "",
        stderr: "Not authorized to enroll another learner"
      };
    case "course-unavailable":
      return {
        exitCode: 4,
        stdout: "",
        stderr: "Course unavailable for enrollment: " + result.reason
      };
    case "conflict":
      return {
        exitCode: 5,
        stdout: "",
        stderr: "Data changed; reload and try again"
      };
  }
}
~~~

### 10.2. CLI Handler Calls the Same Input Port

~~~typescript
// adapters/cli/submit-enrollment-command.ts (continued)
export async function runEnrollCommand(
  args: readonly string[],
  session: CliSession,
  useCase: SubmitEnrollmentInputPort
): Promise<CliOutput> {
  if (!session.authenticatedStudentId) {
    return {
      exitCode: 3,
      stdout: "",
      stderr: "You are not signed in"
    };
  }

  const parsed = parseFlags(args);
  if (!parsed.ok) {
    return {
      exitCode: 2,
      stdout: "",
      stderr: parsed.message
    };
  }

  try {
    return formatResult(await useCase.execute({
      actorStudentId: session.authenticatedStudentId,
      studentId: parsed.studentId,
      courseId: parsed.courseId
    }));
  } catch (error) {
    if (error instanceof InvalidDomainIdentifier) {
      return {
        exitCode: 2,
        stdout: "",
        stderr: error.code
      };
    }
    throw error;
  }
}
~~~

The actual entry point sets `process.exitCode` and writes to stdout/stderr. Those are adapter/host details, not part of the use case.

## 11. Message Consumers Must Distinguish Commands from Events

A **command** asks the system to attempt an action:

~~~json
{
  "messageType": "SubmitEnrollmentRequested",
  "schemaVersion": 1,
  "messageId": "msg-41",
  "actorStudentId": "student-7",
  "studentId": "student-7",
  "courseId": "course-9"
}
~~~

A **domain event** describes a fact that already happened:

~~~json
{
  "eventType": "EnrollmentCreated",
  "schemaVersion": 1,
  "eventId": "evt-42",
  "enrollmentId": "enr-42",
  "studentId": "student-7",
  "courseId": "course-9"
}
~~~

Never consume `EnrollmentCreated` and call `SubmitEnrollment` just to “reuse code.” Doing so **re-executes an action that already happened**, risking duplicate events or infinite loops. Events can trigger different use cases such as sending emails or updating projections.

Command messages must also come from a **trusted source**. Having `actorStudentId` in JSON does not prove that person authorized the producer to enroll on their behalf. You must verify producer provenance, actor binding, command-issuing permission, and schema version.

## 12. Verifying Command Messages in the Adapter

A broker can restrict producers with ACLs, yet permission to publish to a topic does not necessarily prove the actor inside the payload. The consumer needs to verify producer identity and confirmed delegation/binding mechanisms.

~~~typescript
// adapters/messaging/message-contracts.ts
export type VerifiedSubmitCommand = Readonly<{
  messageId: string;
  actorStudentId: string;
  studentId: string;
  courseId: string;
}>;

export type VerificationOutcome =
  | { ok: true; command: VerifiedSubmitCommand }
  | {
      ok: false;
      code:
        | "INVALID_MESSAGE"
        | "UNTRUSTED_PRODUCER"
        | "UNVERIFIED_ACTOR";
    };

export interface SubmitCommandVerifier {
  verify(
    payload: unknown,
    headers: Readonly<Record<string, string | undefined>>
  ): Promise<VerificationOutcome>;
}
~~~

This is the **contract of an adapter verifier that must be genuinely implemented**, not a claim that casting `payload as VerifiedSubmitCommand` suffices. Depending on infrastructure, implementations may require broker identity, ACLs, mTLS, message signatures, or an actor-verification service. The goal is **never turning self-asserted claims into granted privileges**.

If a message arrives from an automated system deciding to enroll people without a real learner actor, it **does not fit self-service policy**. You must design a separate use case/authorization policy instead of fabricating `actorId` to bypass checks.

## 13. Representing Delivery and Outcomes Independently of Broker SDKs

REST sends an HTTP response; CLI prints output and exits; a consumer must **manage delivery lifecycle**. Kafka, RabbitMQ, and queue services differ on offset commits, ACK/NACK, and delayed retries. The interfaces below are adapter-level illustrations of semantics, not claims that any real broker shares this exact API.

~~~typescript
// adapters/messaging/message-contracts.ts (continued)
export interface Delivery {
  readonly payload: unknown;
  readonly headers: Readonly<Record<string, string | undefined>>;

  ack(): Promise<void>;
  retryAfter(delayMs: number): Promise<void>;
  deadLetter(code: string): Promise<void>;
}

export type TerminalMessageOutcome =
  | { kind: "enrollment-ensured"; enrollmentId: string }
  | {
      kind: "rejected";
      reason:
        | "COURSE_NOT_FOUND"
        | "NOT_AUTHORIZED"
        | "COURSE_UNAVAILABLE";
    };

export interface OutcomePublisher {
  publishOnce(input: {
    messageId: string;
    outcome: TerminalMessageOutcome;
  }): Promise<void>;
}
~~~

`OutcomePublisher.publishOnce` is a **guarantee that must be implemented and tested**: emit the outcome logically once per `messageId`, handle duplicates, and never silently overwrite if the same ID is reused with a different payload.

We deliberately normalize `created` and `already-enrolled` into `enrollment-ensured` on the message channel: producers usually need to know **the learner now has an enrollment**, not whether this exact run happened to perform the INSERT.

If producers require **recovering the exact original outcome of every command ID**, including rejections, a durable inbox/idempotency ledger is required. Relying solely on a unique business key does not guarantee a command rejected yesterday will always be rejected if redelivered tomorrow.

### Why Not Pass `Delivery` into the Use Case?

`Delivery.ack()` and `Delivery.retryAfter()` are infrastructure protocol concerns. If the use case depended on `Delivery`, REST and CLI would have to pass a fake broker object just to invoke the same use case. That defeats policy separation and forces business tests to mock brokers.

## 14. Message Consumer Calls the Same Use Case While Owning ACK/Retry

### 14.1. Converting Result to Message Outcome

~~~typescript
// adapters/messaging/submit-enrollment-consumer.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";
import {
  InvalidDomainIdentifier
} from "../../domain/identifiers";
import type {
  Delivery,
  OutcomePublisher,
  SubmitCommandVerifier,
  TerminalMessageOutcome
} from "./message-contracts";

function toTerminalOutcome(
  result: Exclude<SubmitEnrollmentResult, { kind: "conflict" }>
): TerminalMessageOutcome {
  switch (result.kind) {
    case "created":
    case "already-enrolled":
      return {
        kind: "enrollment-ensured",
        enrollmentId: result.enrollmentId
      };
    case "course-not-found":
      return {
        kind: "rejected",
        reason: "COURSE_NOT_FOUND"
      };
    case "not-authorized":
      return {
        kind: "rejected",
        reason: "NOT_AUTHORIZED"
      };
    case "course-unavailable":
      return {
        kind: "rejected",
        reason: "COURSE_UNAVAILABLE"
      };
  }
}
~~~

This is an **illustrative contract**: `course-not-found` is treated as terminal when Course data is strongly consistent without waiting for projections. In an eventually consistent event-driven system, a Course might already exist without yet syncing to the consumer; in that case `course-not-found` might warrant bounded retries before becoming terminal.

### 14.2. Standardizing Infrastructure Failures at the Port

~~~typescript
// application/ports/port-failure.ts
export class PortFailure extends Error {
  constructor(
    public readonly kind:
      | "TEMPORARILY_UNAVAILABLE"
      | "UNKNOWN_COMMIT_RESULT"
      | "PERMANENT_FAILURE"
  ) {
    super(kind);
    this.name = "PortFailure";
  }
}
~~~

`PortFailure` contains no `PrismaError`, `AxiosError`, or database error codes. Persistence adapters classify driver errors into the right variant; application and consumers do not need to know the underlying technology.

### 14.3. Consumer Processing a Delivery

~~~typescript
// adapters/messaging/submit-enrollment-consumer.ts (continued)
import { PortFailure } from "../../application/ports/port-failure";

export class SubmitEnrollmentConsumer {
  constructor(
    private readonly useCase: SubmitEnrollmentInputPort,
    private readonly verifier: SubmitCommandVerifier,
    private readonly outcomes: OutcomePublisher
  ) {}

  async handle(delivery: Delivery): Promise<void> {
    const verification = await this.verifier.verify(
      delivery.payload,
      delivery.headers
    );

    if (!verification.ok) {
      await delivery.deadLetter(verification.code);
      return;
    }

    const verified = verification.command;

    try {
      const result = await this.useCase.execute({
        actorStudentId: verified.actorStudentId,
        studentId: verified.studentId,
        courseId: verified.courseId
      });

      if (result.kind === "conflict") {
        // Next attempt must re-run the use case to load fresh facts.
        await delivery.retryAfter(2_000);
        return;
      }

      // Persist/publish terminal outcome before ACKing delivery.
      await this.outcomes.publishOnce({
        messageId: verified.messageId,
        outcome: toTerminalOutcome(result)
      });

      await delivery.ack();
    } catch (error) {
      if (error instanceof InvalidDomainIdentifier) {
        await delivery.deadLetter("INVALID_DOMAIN_ID");
        return;
      }

      if (
        error instanceof PortFailure &&
        error.kind !== "PERMANENT_FAILURE"
      ) {
        await delivery.retryAfter(2_000);
        return;
      }

      // Do not ACK if outcome has not been determined.
      // Runtime/worker handles unknown errors, retry budgets, and alerts.
      throw error;
    }
  }
}
~~~

Key details to read carefully:

1. **Verifier runs before the use case.** If producer or actor is untrusted, do not invoke enrollment policy.
2. **Business outcomes convert to message-protocol outcomes.** Never return HTTP 201 or CLI exit 0 from a consumer.
3. **Conflicts retry via a fresh execution**, reloading the latest Course and re-evaluating domain policy—never simply increment `expectedRevision` to bypass guards.
4. **`publishOnce` completes before ACK.** If saving/publishing the outcome fails, the message is not considered processed.
5. **ACK failures can still trigger redelivery** even after business commit; persistence and outcome publication must be idempotent.
6. **Permanently invalid data must not retry infinitely.** Such errors are routed separately at the boundary.
7. `retryAfter(2_000)` is an illustrative constant without exponential backoff, jitter, or max retry limits.

With Kafka, the equivalent action might be committing offsets after processing; with another queue, ACK/NACK. **The adapter must translate real broker semantics into the wrapper**, never promising guarantees the broker lacks. In production, infra failures in the verifier also need retry rules, while legitimate failed verifications should be security-audited.

## 15. ACK Does Not Mean Business Success

A message can be processed **successfully at the delivery level** even when business logic rejects the request.

| Use Case / Infra Outcome | REST Presenter | CLI Formatter | Message Adapter |
| --- | --- | --- | --- |
| `created` | 201 | Exit 0 | Publish `enrollment-ensured` then ACK |
| `already-enrolled` | 200 | Exit 0 | Publish `enrollment-ensured` then ACK |
| `course-not-found` | 404 | Exit 4 | Terminal rejection or bounded retry if eventual |
| `not-authorized` | 403 | Exit 3 | Record rejection, audit; never retry infinitely |
| `course-unavailable` | 409/422 | Exit 4 | Record rejection then ACK per contract |
| `conflict` | 409 | Exit 5 | Retry with backoff and reload data |
| Invalid ID/schema | 400 | Exit 2 | Reject/quarantine/DLQ |
| DB timeout | 5xx | Technical error exit | Bounded retry |
| Unknown commit | Do not immediately assume failure | Report indeterminate | Verify via idempotency and retry |
| Unverified message | N/A | N/A | DLQ/quarantine + security audit |

Never assume a data error is transient simply because it arrived from a message broker. Retrying unfixable messages causes a **poison-message loop** and can stall the queue. Conversely, in eventually consistent systems, “Course not found” may simply mean projection data hasn't arrived yet.

**ACK means the delivery was resolved according to workflow**, not that an `Enrollment` was necessarily created. For business rejections, publish the rejected outcome and ACK so the producer knows the action was declined.

## 16. Processing Flow from Three Channels to the Same Use Case

~~~mermaid
sequenceDiagram
    actor Sender as User / Producer
    participant Adapter as REST / CLI / Consumer
    participant UC as SubmitEnrollment
    participant Repo as EnrollmentRegistrar
    participant Course as CourseReader + Domain
    participant DB as Database

    Sender->>Adapter: HTTP / args / message
    Adapter->>Adapter: Parse + verify actor
    Adapter->>UC: execute(SubmitEnrollmentCommand)
    UC->>Repo: findExisting(student, course)
    Repo->>DB: Query business key
    DB-->>UC: None
    UC->>Course: findById + assessAvailability
    Course-->>UC: Open + revision
    UC->>Repo: registerOnce(expectedRevision, evaluatedAtMs)
    Repo->>DB: Atomic insert + uniqueness
    DB-->>Repo: created + enrollmentId
    Repo-->>UC: RegistrationOutcome
    UC-->>Adapter: SubmitEnrollmentResult
    Adapter->>Adapter: HTTP / CLI / outcome + ACK
    Adapter-->>Sender: Channel-specific result
~~~

Ports are interfaces; the diagram shows logical interactions, so each arrow does not necessarily represent a separate network call. With an in-memory adapter in tests, there is no network; with PostgreSQL, the adapter manages real transactions.

**Thought experiment:** remove the REST controller and plug in a CLI; the use case and domain policy must still work. Adding a message consumer may require a verifier, delivery policy, and idempotency, without forcing the use case to learn a broker SDK.

## 17. Idempotency When Brokers Deliver the Same Message Multiple Times

Many messaging systems allow duplicate deliveries; even when a broker offers “exactly-once” within a specific scope, never extrapolate that **database + email + external APIs** automatically become exactly-once.

~~~text
T1: Consumer receives msg-41.
T2: SubmitEnrollment creates Enrollment enr-42 and DB commits.
T3: Outcome is persisted/published successfully.
T4: Consumer loses connection before broker receives ACK.
T5: Broker redelivers msg-41.
T6: Use case findExisting -> already-enrolled enr-42.
T7: Outcome publisher detects msg-41 was already processed.
T8: Consumer ACKs delivery.
~~~

Critical guarantees:

- `EnrollmentRegistrar.registerOnce` never creates business-key duplicates under concurrent requests.
- `findExisting` lets post-commit retries return the original ID even if the Course has since expired.
- `OutcomePublisher.publishOnce` must be idempotent by `messageId`, detecting if an ID is reused with a different payload when required by contract.
- Side effects like sending emails trigger only when a record is **newly created** and must deduplicate by event ID.

### Four Keys Never to Mix Up

| Key Type | Used to Protect |
| --- | --- |
| Business key `studentId + courseId` | Prevents creating multiple enrollments for the same pair per policy |
| `messageId` | Deduplicates a logical message upon broker redelivery |
| `operationId` / idempotency key | Returns the effect/result of **the same command** across retries, including rejected commands |
| `eventId` | Deduplicates post-transaction events, such as email notifications |

Business uniqueness **does not** replace an **operation-level idempotency ledger**. For instance, a command was rejected because the Course did not exist; tomorrow the Course is created and the old command is redelivered. If `messageId` is required to preserve its outcome permanently, you must store **terminal outcomes** by operation ID rather than checking Enrollment rows alone.

### What Does an Inbox / Result Ledger Need?

~~~text
command_id
actor_id
payload_fingerprint
state: PROCESSING | COMPLETED | REJECTED
result_snapshot
completed_at
~~~

Such a record detects reusing an ID with a different payload and replays the original outcome. However, merely inserting `PROCESSING` and then calling the use case is insufficient if a crash occurs midway. You must define transactions alongside business effects, ownership of in-flight work, timeouts, retries, and recovery.

When business commits and inbox/outbox writes share the same database, a single transaction can cover them. Across multiple services, a proper stateful workflow is needed rather than claiming “exactly once” merely because an inbox table exists.

## 18. Outbox: Side Effects Must Not Depend on the REST Controller

After an Enrollment is created, a welcome email may need to be sent. If REST sends the email itself while CLI and consumer do not, channels produce inconsistent side effects for the exact same business action.

A reliable design is the **transactional outbox**:

~~~mermaid
sequenceDiagram
    participant UC as SubmitEnrollment
    participant DB as Database Transaction
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Email as Email Consumer

    UC->>DB: registerOnce
    DB->>DB: Insert Enrollment + Outbox Event
    DB-->>UC: Commit + Created
    Relay->>DB: Fetch undelivered event
    Relay->>Broker: Publish EnrollmentCreated
    Broker-->>Email: At-least-once delivery
    Email->>Email: Dedup eventId
    Email->>Email: Send notification
~~~

- If the transaction fails: no `EnrollmentCreated` event exists for an uncommitted record.
- If the transaction commits while the broker is down: the outbox still holds the event for the relay to retry.
- If the relay republishes: the consumer processes events idempotently by `eventId`.
- `created` promises only that **the enrollment was saved**, not that the email has already been delivered.

**Never place `sendWelcomeEmail` inside an inbound controller.** Notification is a post-transaction job triggered via events, shared regardless of whether REST, CLI, or a message created the enrollment.

Illustrative SQL schema:

~~~sql
CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at_ms BIGINT NOT NULL,
  CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);
~~~

A database unique constraint protects concurrency across connections/processes, whereas `if (!exists) insert()` in application **cannot guarantee uniqueness on its own**. If a product allows a learner to enroll across multiple terms, the business key must include term or attempt; the unique constraint above is just the illustrative policy.

## 19. Time, Versioning, and Delayed Messages

Sharing use case code does not mean all three channels **execute at the same moment**:

- REST/CLI usually execute immediately upon learner action.
- Messages may sit in a queue for minutes or hours.
- Clocks across processes may drift without a reliable time source.

A command sent at 09:59 and processed by the consumer at 10:03 will be rejected if the deadline is 10:00 and policy evaluates against **execution time**. That follows the example's chosen semantics, not a consumer bug.

### Three Moments to Distinguish

1. **Command-created time:** when the producer created the message; requires proof of a trustworthy timestamp source.
2. **Evaluation time:** when the use case checks domain policy via `Clock`.
3. **Commit time:** when the database write succeeds and takes effect.

If business rules require evaluating as of request receipt, the adapter can forward a trusted timestamp per contract—never take an unverified `sentAt` from JSON as truth. If policy requires validity at commit time, transactions/conditional writes must guard that deadline.

**Course version** must also reflect every piece of data affecting enrollment eligibility. If seat capacity lives in a separate service, a version column on the Course row alone won't suffice; consistency boundaries or compensating workflows must match policy.

## 20. Infrastructure Failures Differ from Business Rejections

Controllers easily err with `catch { return false }`, yet a lost DB connection does not mean the course is closed.

~~~typescript
// application/ports/port-failure.ts
export class PortFailure extends Error {
  constructor(
    public readonly kind:
      | "TEMPORARILY_UNAVAILABLE"
      | "UNKNOWN_COMMIT_RESULT"
      | "PERMANENT_FAILURE"
  ) {
    super(kind);
    this.name = "PortFailure";
  }
}
~~~

| Category | Example | Proper Behavior |
| --- | --- | --- |
| Business rejection | Course expired | `course-unavailable` |
| Invalid input | `CourseId.from(42)` | Fact error, handled at boundary |
| Authorization | Actor differs from student | `not-authorized` |
| Concurrency | Course revision changed | `conflict`, reload if retrying |
| Infrastructure transient | DB timeout before commit | Appropriate retry/backoff |
| Unknown commit | DB committed then response lost | Never guess; verify/idempotent retry |
| Unexpected bug | Internal assertion violated | Record and treat as error; never unconditionally ACK |

**Unknown commit errors** are a key reason to maintain `findExisting` and business uniqueness. In production, verification must preserve the same semantics when records are deletable or when one transaction writes multiple side effects.

Consumers must not throw raw database errors up to UIs; REST adapters use global error handlers, CLI adapters use process-level handlers, and message adapters use retry/DLQ pipelines. The use case keeps consistent business semantics.

## 21. Testing the Use Case Only Once with Fake Ports

One of the clearest benefits is that domain and use case unit tests **do not triple** across REST, CLI, and broker.

### 21.1. Happy Path: Use Case Calls Ports in Order

~~~typescript
// tests/application/submit-enrollment.test.ts
import { strict as assert } from "node:assert";
import { SubmitEnrollment } from
  "../../application/enrollment/submit-enrollment";
import type {
  CourseReader,
  EnrollmentRegistrar
} from "../../application/enrollment/ports";

const calls: string[] = [];

const courses: CourseReader = {
  async findById(id) {
    calls.push("read-course");
    return {
      id,
      facts: {
        publicationStatus: "PUBLISHED",
        enrollmentClosesAtMs: 2000
      },
      revision: 7
    };
  }
};

const registrations: EnrollmentRegistrar = {
  async findExisting() {
    calls.push("find-existing");
    return null;
  },
  async registerOnce(input) {
    calls.push("register");
    assert.equal(input.studentId.value, "student-7");
    assert.equal(input.courseId.value, "course-9");
    assert.equal(input.expectedCourseRevision, 7);
    assert.equal(input.evaluatedAtMs, 1000);

    return {
      kind: "created",
      receipt: { enrollmentId: "enr-42" }
    };
  }
};

const useCase = new SubmitEnrollment(
  courses, registrations, { nowMs: () => 1000 }
);

const result = await useCase.execute({
  actorStudentId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(result, {
  kind: "created",
  enrollmentId: "enr-42"
});
assert.deepEqual(calls, [
  "find-existing", "read-course", "register"
]);
~~~

This unit test runs no HTTP server, CLI process, broker, or PostgreSQL. It tests the **application goal**, not external technologies.

### 21.2. Authorization Must Not Live Only in REST

~~~typescript
let touchedPort = false;

const denyCase = new SubmitEnrollment(
  {
    async findById() {
      touchedPort = true;
      return null;
    }
  },
  {
    async findExisting() {
      touchedPort = true;
      return null;
    },
    async registerOnce() {
      touchedPort = true;
      throw new Error("Must not register");
    }
  },
  { nowMs: () => 1000 }
);

const denied = await denyCase.execute({
  actorStudentId: "student-7",
  studentId: "student-8",
  courseId: "course-9"
});

assert.deepEqual(denied, { kind: "not-authorized" });
assert.equal(touchedPort, false);
~~~

All three adapters are protected by the same domain/application guard. However, this checks only **whether the two IDs match**; it does not prove that REST JWTs, CLI sessions, or message actors were properly authenticated. Those require dedicated adapter tests.

### 21.3. Retry After Course Closes

~~~typescript
const duplicateCase = new SubmitEnrollment(
  {
    async findById() {
      throw new Error("Should not read Course");
    }
  },
  {
    async findExisting() {
      return { enrollmentId: "enr-42" };
    },
    async registerOnce() {
      throw new Error("Should not create twice");
    }
  },
  { nowMs: () => 999_999 }
);

assert.deepEqual(
  await duplicateCase.execute({
    actorStudentId: "student-7",
    studentId: "student-7",
    courseId: "course-9"
  }),
  { kind: "already-enrolled", enrollmentId: "enr-42" }
);
~~~

This test protects critical semantics for REST retries and message redeliveries. If someone later moves `findExisting` to the end, the test immediately reveals that repeated requests are mis-evaluated against the new deadline.

## 22. REST and CLI Tests Focus Only on Mapping

### 22.1. REST Controller Test

~~~typescript
// tests/adapters/rest-controller.test.ts
import { strict as assert } from "node:assert";
import { postEnrollment } from
  "../../adapters/http/submit-enrollment-controller";

let received: unknown;

const reply = await postEnrollment(
  {
    authenticatedStudentId: "student-7",
    params: { courseId: "course-9" },
    body: { studentId: "student-7" }
  },
  {
    async execute(command) {
      received = command;
      return { kind: "created", enrollmentId: "enr-42" };
    }
  }
);

assert.deepEqual(received, {
  actorStudentId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(reply, {
  status: 201,
  body: {
    outcome: "created",
    enrollmentId: "enr-42"
  }
});
~~~

Additional tests should verify: unauthenticated returns 401; bad body returns 400; controller skips input port on invalid input; `not-authorized` maps to 403; infrastructure errors are never disguised as `course-not-found`.

### 22.2. CLI Handler Test

~~~typescript
// tests/adapters/cli-command.test.ts
import { strict as assert } from "node:assert";
import { runEnrollCommand } from
  "../../adapters/cli/submit-enrollment-command";

let commandFromCli: unknown;

const cliOutput = await runEnrollCommand(
  ["--student", "student-7", "--course", "course-9"],
  { authenticatedStudentId: "student-7" },
  {
    async execute(command) {
      commandFromCli = command;
      return {
        kind: "already-enrolled",
        enrollmentId: "enr-42"
      };
    }
  }
);

assert.deepEqual(commandFromCli, {
  actorStudentId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});
assert.equal(cliOutput.exitCode, 0);
assert.equal(cliOutput.stdout.includes("enr-42"), true);
assert.equal(cliOutput.stderr, "");
~~~

Additional tests: unknown/missing flags → exit 2; unauthenticated session → exit 3; conflict → exit 5; invalid domain ID → reasonable CLI error; never fabricate actors from flags.

Do not spin up a database when testing CLI formatters; keep each test suite focused on its own responsibility.

## 23. Testing Consumers for ACK/Retry and Redelivery

### 23.1. Consumer Must Publish Outcome Before ACK

~~~typescript
// tests/adapters/consumer.test.ts
import { strict as assert } from "node:assert";
import { SubmitEnrollmentConsumer } from
  "../../adapters/messaging/submit-enrollment-consumer";

const operations: string[] = [];

const delivery = {
  payload: { raw: "example" },
  headers: {},
  async ack() { operations.push("ack"); },
  async retryAfter(ms: number) {
    operations.push("retry:" + ms);
  },
  async deadLetter(code: string) {
    operations.push("dlq:" + code);
  }
};

const consumer = new SubmitEnrollmentConsumer(
  {
    async execute(command) {
      operations.push("execute:" + command.courseId);
      return {
        kind: "created",
        enrollmentId: "enr-42"
      };
    }
  },
  {
    async verify() {
      operations.push("verify");
      return {
        ok: true as const,
        command: {
          messageId: "msg-41",
          actorStudentId: "student-7",
          studentId: "student-7",
          courseId: "course-9"
        }
      };
    }
  },
  {
    async publishOnce(input) {
      operations.push("publish:" + input.messageId);
      assert.deepEqual(input.outcome, {
        kind: "enrollment-ensured",
        enrollmentId: "enr-42"
      });
    }
  }
);

await consumer.handle(delivery);

assert.deepEqual(operations, [
  "verify",
  "execute:course-9",
  "publish:msg-41",
  "ack"
]);
~~~

Tests with a fake verifier only prove **coordination order**, not that real tokens/signatures were verified. Production verifiers need dedicated security/integration tests.

### 23.2. Conflicts Are Retried, Not ACKed

~~~typescript
const actions: string[] = [];

const conflictConsumer = new SubmitEnrollmentConsumer(
  {
    async execute() {
      return {
        kind: "conflict",
        reason: "COURSE_CHANGED"
      };
    }
  },
  {
    async verify() {
      return {
        ok: true as const,
        command: {
          messageId: "msg-42",
          actorStudentId: "student-7",
          studentId: "student-7",
          courseId: "course-9"
        }
      };
    }
  },
  {
    async publishOnce() {
      throw new Error("Should not publish conflict");
    }
  }
);

await conflictConsumer.handle({
  payload: {},
  headers: {},
  async ack() { actions.push("ack"); },
  async retryAfter(ms) { actions.push("retry:" + ms); },
  async deadLetter() { actions.push("dlq"); }
});

assert.deepEqual(actions, ["retry:2000"]);
~~~

Tests should further cover:

- Verifier rejection → quarantine/DLQ, never calls use case.
- `TEMPORARILY_UNAVAILABLE` error → retry, no ACK.
- `publishOnce` error → no ACK; redelivery does not publish twice.
- ACK fails after publish → redelivery handled safely.
- Duplicate command ID with different payload → contract violation detected.
- Exceeding retry budget → dead-letter and alert per policy.
- Corrupt schema or unsupported message version → never retry infinitely.

### 23.3. Integration Tests for Outbound Ports

A fake `EnrollmentRegistrar` returning the right result does not prove the real database prevents duplicates. Must verify:

~~~text
[ ] Two concurrent registerOnce calls with same business key -> 1 Enrollment.
[ ] Repeated request -> original ID and no extra events emitted.
[ ] Course revision changed -> does not create against stale snapshot.
[ ] Database commit succeeds but response lost -> retry finds original record.
[ ] Rollback -> leaves no half-written Enrollment/outbox rows.
[ ] Consumer redelivery -> does not duplicate side effects.
~~~

Run tests against an isolated test database/broker, never production. A `Promise.all` test against an in-memory `Map` in one Node process does not prove multi-process or multi-node consistency.

## 24. Composition Root Wires Adapters Without Changing the Use Case

The composition root is allowed to import both inner layers and outer concrete implementations:

~~~typescript
// bootstrap/build-application.ts (sketch)
import { SubmitEnrollment } from
  "../application/enrollment/submit-enrollment";
import { PostgresCourseReader } from
  "../adapters/persistence/postgres-course-reader";
import { PostgresEnrollmentRegistrar } from
  "../adapters/persistence/postgres-enrollment-registrar";

export function buildApplication(settings: Settings) {
  const database = connectDatabase(settings.database);

  const submitEnrollment = new SubmitEnrollment(
    new PostgresCourseReader(database),
    new PostgresEnrollmentRegistrar(database),
    createClock()
  );

  return { submitEnrollment };
}
~~~

`Settings`, `connectDatabase`, `createClock`, and the adapters require real implementations. The snippet only illustrates **where dependencies are instantiated and wired**, not a standalone runnable program.

Entry points can receive the same input port:

~~~typescript
// bootstrap/entrypoints.ts (sketch)
const app = buildApplication(settings);

httpServer.post("/courses/:courseId/enrollments", req =>
  postEnrollment(toAuthenticatedRequest(req), app.submitEnrollment)
);

cli.register("enroll", (args, session) =>
  runEnrollCommand(args, session, app.submitEnrollment)
);

const consumer = new SubmitEnrollmentConsumer(
  app.submitEnrollment,
  createMessageVerifier(),
  createOutcomePublisher()
);

broker.subscribe("SubmitEnrollmentRequested", rawDelivery =>
  consumer.handle(adaptBrokerDelivery(rawDelivery))
);
~~~

In production, the web server, CLI, and worker may be **three separate processes/deployments**, each with its own composition root while **sharing the same use case class**. You neither need nor can assume a single in-RAM `SubmitEnrollment` instance is shared between a user's machine and a worker.

Never select implementations via `if (source === "REST")` inside the use case. The composition root selects outbound adapters per environment, while inbound adapters determine interaction channels.

## 25. Checking the Dependency Rule and Architecture

### Allowed

~~~text
adapters/http        -> application/contracts
adapters/cli         -> application/contracts
adapters/messaging   -> application/contracts
adapters/persistence -> application/ports + domain
application          -> domain + outbound port interfaces
bootstrap            -> application + adapter implementations
~~~

### Avoid

~~~text
domain -> Express / Prisma / broker SDK
application -> HTTP Request / Kafka message / process.argv
application -> PostgresEnrollmentRegistrar implementation
use case -> res.status(...) / process.exit(...) / delivery.ack()
~~~

Linters, import-graph checks, or architecture tests can block illegal dependency edges. **Folder names alone do not make Clean Architecture**; a class inside `application/` that imports a broker SDK still depends in the wrong direction.

Another check: `SubmitEnrollmentCommand` and `SubmitEnrollmentResult` belong to application and must not change merely because the HTTP API switches to `snake_case` or the CLI adds a `--json` flag. Adapters/presenters can change formatting without touching policy as long as business semantics stay the same.

## 26. When Should You Not Force the Same Use Case?

| Context | Decision | Reason |
| --- | --- | --- |
| Learner web self-enrollment | Use `SubmitEnrollment` | Same permissions and goal |
| Authenticated learner CLI | Use `SubmitEnrollment` | Only interface differs |
| Trusted command forwarding self-enrollment | Use `SubmitEnrollment` after verification | Same policy |
| Receiving `EnrollmentCreated` event | **No** | Enrollment was already created earlier |
| Admin enrolling on behalf of learner | Not by default | Requires different authorization/actor semantics |
| Batch job enrolling thousands of learners | Not by default | Batching, transactions, retries, and policies differ |
| Updating read model after an event | Separate use case/projection handler | Does not create an enrollment |
| Sending welcome email | Notification handler | Post-transaction task |
| Previewing enrollment eligibility | Separate query use case if needed | Does not commit; outputs explanatory details |

The same domain policies can be shared across multiple use cases. What to avoid is **a single use case carrying flags like `skipAuthorization`/`isBackgroundJob` to bypass rules** simply because a caller came from another channel.

## 27. Common Anti-Patterns

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| REST controller writes SQL, CLI writes SQL too | Duplicated policies that drift apart | Share an input port/use case |
| Use case accepts `Express.Request` | Locked into HTTP | Use business-meaningful commands |
| Consumer passes `Delivery` into domain | Domain depends on broker | Keep ACK/retry in inbound adapter |
| CLI declares actor via a flag | Impersonation risk | Read actor from verified CLI session |
| Trusting `actorId` from JSON message | Producer can spoof learners | Verifier checks provenance and actor binding |
| Consuming `EnrollmentCreated` and calling Submit | Loops actions and events | Separate commands from events |
| ACKing before commit | Lost work on processing failure | ACK only after durable outcome |
| Retrying schema-invalid messages forever | Poison message, stalls queue | Validate, enforce retry budget, DLQ |
| Treating timeout as `course-not-found` | Misstates business reality | Define port error taxonomy |
| `if (channel === "queue")` skips deadline | Inconsistent policy across channels | Use explicit time policy |
| Treating a unique index as full idempotency | Loses history of rejected commands | Use inbox/operation ledger when needed |
| Assuming broker exactly-once means system-wide exactly-once | Email/DB can still duplicate | Use outbox, inbox, idempotent handlers |
| Email sent only from REST controller | CLI/messages lack same side effect | Trigger via post-commit events/outbox |
| Controller returns raw ORM records | Exposes schema/sensitive data | Return application result + presenter |
| `SubmitEnrollmentFromQueueUseCase` copies every rule | Duplicates policies | Share use case when intent matches |
| Admin impersonates student to invoke self-service | Bypasses authorization | Dedicated use case/policy for assisted enrollment |
| Testing only the REST happy path | Misses redelivery/ACK/races | Test application, adapters, contracts, integration |
| Backend CLI always calls loopback HTTP to reuse logic | Adds unnecessary coupling/latency | Call input port directly in-process; use HTTP when a real remote boundary exists |

**Not every HTTP call from a CLI is bad.** If the CLI runs on a user's machine and the backend exposes only a remote API, the CLI calling HTTP respects the **deployment boundary**. What to avoid is making loopback HTTP calls between modules **inside the same backend** solely because policies were trapped inside controllers.

## 28. Process for Refactoring Three Duplicated Flows

1. **Verify all three intents genuinely match.** If a message is an event or a CLI is for admin-assisted enrollment, separate goals first.
2. **Rewrite acceptance criteria.** Who is permitted, when Courses are open, unique keys, duplicate outcomes, and evaluation timestamps.
3. **Extract domain policy from controllers.** Pure functions/aggregates independent of HTTP/CLI/brokers.
4. **Define input commands/results.** Carry only business facts and outcomes.
5. **Define outbound ports.** Specify `findExisting`, `registerOnce`, versioning, and transaction semantics.
6. **Write `SubmitEnrollment`.** Every channel invokes the single input port.
7. **Write application tests.** Permissions, deadlines, duplicates, conflicts, unknown commits.
8. **Turn REST into an adapter.** Parse body/identity, call port, present HTTP.
9. **Turn CLI into an adapter.** Parse args, verify session, map to exit codes.
10. **Define message schema and producer trust.** Never confuse events with commands.
11. **Write consumer + ACK/retry/DLQ policy.** Handle duplicates and bounded transient failures.
12. **Add outbox/inbox when reliability requires it.** Lock down commit points and side-effect semantics.
13. **Wire via composition root.** No transport-switching conditionals inside the use case.
14. **Run integration/concurrency tests.** Concurrent requests, lost ACKs, redeliveries, stale Courses, rollbacks.
15. **Monitor rollout and retire legacy paths.** Verify unchanged behavior except where business updates were approved.

Success is measured not by reducing file count, but by **changing policy in one place** while all three protocols remain properly handled at their boundaries.

## 29. Applied Scenarios

### Scenario A — User Enrolls via CLI

REST gets the actor from a JWT while CLI gets it from a verified OAuth session. Both build a command with `actorStudentId`, `studentId`, and `courseId`.

**Hint:** Use one `SubmitEnrollment` and two adapters. Do not create two use cases just to return different HTTP status codes and exit codes.

### Scenario B — Message Contains a Committed Event

A consumer receives `EnrollmentCreated` and wants to invoke `SubmitEnrollment` to “avoid duplicating logic.”

**Hint:** No. An event is a fact that already happened. The consumer may update a read model or send notifications, never re-execute creation.

### Scenario C — Unverified Message Actor

Payload says `actorStudentId = student-7` and `studentId = student-7`, yet the producer is unknown.

**Hint:** Two matching strings do not prove authority. The verifier must authenticate provenance and actor binding before invoking the input port.

### Scenario D — Redelivery After Deadline

The consumer created an Enrollment but lost the ACK; the broker redelivers after the deadline has passed.

**Hint:** Calling `findExisting` before creation checks returns the original ID without duplicating or falsely rejecting. Deduplicate outcomes by message ID.

### Scenario E — Admin Wants to Enroll on Behalf of Someone

An admin CLI authenticates as `admin-1` but wants to enroll `student-7`.

**Hint:** Never fake `actorStudentId = student-7`. Use an authorization policy/use case for delegated enrollment, potentially sharing domain rules.

### Scenario F — ACK Before Commit

Consumer code calls `ack()` and then invokes `submitEnrollment.execute(...)`.

**Hint:** If the use case fails after ACK, the broker has no obligation to redeliver. ACK only after durable processing and outcome handling.

### Scenario G — Course Has Not Reached Projection Yet

A producer sends a command right after a Course is created in another service. The consumer cannot see the Course yet.

**Hint:** Bounded retries can match an eventual consistency contract; do not blindly treat `course-not-found` as permanent in every workflow.

### Scenario H — Same Message ID, Different Payload

Two messages share an ID yet have different `courseId` values. The publisher deduplicates only by message ID.

**Hint:** Check payload fingerprint/actor and reject conflicting ID reuse; never silently return the prior command's outcome for a different command.

### Scenario I — Retrying Conflict by Bumping Version

The consumer increments `expectedCourseRevision` and calls `registerOnce` directly without reloading the Course.

**Hint:** Wrong. Re-run the use case to load a fresh snapshot and re-evaluate domain policy; never bypass optimistic concurrency.

### Scenario J — Email Fails After Creating Enrollment

HTTP already returned 201, yet the email provider is failing. Should the enrollment be rolled back or reported as failed?

**Hint:** If use case success means the record committed, email must have its own post-transaction lifecycle; use an outbox/worker retry when reliability is required.

## 30. Review Checklist for a New Inbound Adapter

- **Goal:** Does the new channel truly share the same action and actor semantics?
- **Input port:** Is the command independent of REST/CLI/brokers?
- **Identity:** Is the actor verified at each channel's trust boundary?
- **Authorization:** Does the use case enforce critical policies itself, not just the controller?
- **Validation:** Is `unknown` input parsed and runtime-checked by value objects?
- **Event/command:** Does the message schema distinguish a requested action from a past fact?
- **Domain:** Do deadlines, eligibility, and transitions live in the shared inner layer?
- **Port contract:** Are uniqueness, versioning, and evaluation time semantics explicit?
- **HTTP:** Does status/body mapping live in the presenter/controller?
- **CLI:** Do exit codes and terminal formatting live in the CLI handler?
- **Messaging:** Does ACK happen after durable processing, with bounded retries and DLQ?
- **Idempotency:** Are business key, message ID, operation ID, and event ID kept distinct?
- **Concurrency:** Are uniqueness and transactions tested on a real database?
- **Time:** Could queue delays affect policy, and is that behavior accepted?
- **Side effects:** Are email/analytics triggered reliably post-commit?
- **Error taxonomy:** Are infrastructure errors prevented from masquerading as business rejections?
- **Observability:** Are logs/traces/metrics/DLQ alerts present without pulling SDKs into domain?
- **Dependency Rule:** Do application/domain avoid importing HTTP/CLI/broker/ORM implementations?
- **Tests:** Are there shared use case unit tests plus adapter-specific, contract, and integration tests?
- **Composition root:** Are implementations chosen at bootstrap rather than switched by channel in the use case?

Not every system needs interfaces and separate classes for every step. What must be preserved are **responsibility boundaries, contract semantics, and the ability to swap communication mechanisms without duplicating policies**.

## 31. Summary

**REST controllers, CLI handlers, and message consumers can call the same use case when they share the same business intent and guarantees.** Each inbound adapter verifies identity, parses protocol-specific data, and constructs a shared command. The use case applies policies, calls outbound ports, and returns a transport-independent result. Adapters then convert that result into HTTP responses, CLI output, or message outcomes with proper ACK/retry handling.

Three boundaries are especially critical:

1. **Policy boundary:** domain/use case protects authorization, invariants, deadlines, outcomes, and uniqueness; controllers never write their own divergent version of business rules.
2. **Trust boundary:** JWTs, CLI sessions, and producer/actor bindings must be verified; self-declared actor values are never treated as privileges.
3. **Delivery boundary:** brokers can redeliver; ACK, retry, inbox/outbox, unique constraints, and concurrency control belong to application/infrastructure design, not special flags inside the domain.

Because of this, the **Dependency Rule** manifests concretely: **adding new channels without modifying business policies**, while still respecting each channel's real differences in security, timing, failures, and reliability.
