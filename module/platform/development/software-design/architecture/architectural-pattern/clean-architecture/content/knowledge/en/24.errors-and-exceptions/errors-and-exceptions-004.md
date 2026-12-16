# Converting Application Errors into HTTP, CLI, or Message Responses in Adapters

## 1. One Business Error Can Surface Across Multiple Interfaces

Suppose a learning platform has a course enrollment Use Case. Learners can register via the web, support staff can run a CLI command to process a request, and a background consumer processes data-sync messages. All three entry points use the same business policy: the course must be open, the learner must be eligible, and seats must be available.

If the Use Case returns HTTP 409 directly, prints a message to the terminal, or calls `nack` on a message broker, the Application depends on external protocols. When adding a CLI or switching brokers, business logic would have to change too.

In **Clean Architecture**, Application errors and outcomes must carry protocol-independent meaning. Inbound adapters turn requests into inputs; the Use Case enforces policy and returns a result or raises a meaningful error; adapters map that outcome into HTTP responses, CLI output, or message ACK/retry actions. Database and gateway adapters are likewise responsible for translating their own technical errors into error contracts understood by inner layers.

**Lesson goal:** keep error semantics stable on the inside, so each adapter decides how to present and handle errors appropriately for its consumers.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish business rejections, input errors, authorization errors, dependency failures, and programming defects.
2. Choose between `Result`/union types and exceptions for each situation.
3. Design error codes/types independent of HTTP, CLI, and message brokers.
4. Map errors to HTTP statuses/Problem Details, CLI output/exit codes, and ACK/retry/DLQ.
5. Preserve technical root causes for diagnostics without leaking internal details.
6. Handle errors properly alongside transactions, retries, cancellation, and idempotency.
7. Write unit, adapter, and integration tests to verify error contracts.

## 2. Classify Errors Before Deciding How to Handle Them

Not every unsuccessful situation is an exception. Classify according to **meaning and recoverability**:

| Category | Example | Meaning | Typical Handling |
| --- | --- | --- | --- |
| Invalid input | Missing `courseId`, malformed UUID | Consumer sent data violating the contract | Return validation error; do not run Use Case |
| Business rejection | Course full, enrollment closed | Action disallowed under current policy | Return rejection result with stable code |
| Authorization | Actor lacks permission to enroll on learner's behalf | Actor is not allowed to perform the action | Reject; do not disclose out-of-scope resources |
| Resource conflict | Enrollment already exists, version changed | Current state conflicts with the request | Report conflict or return idempotent result |
| Dependency unavailable | Database timeout, upstream temporarily down | System cannot complete the work yet | Bounded retry or report temporarily unavailable |
| Unexpected failure | Null dereference, invariant broken by bug | Error outside the expected contract | Log/alert, return generic error |

`COURSE_FULL` is a predictable business outcome. It does not necessarily need an exception for control flow. Conversely, a lost database connection during save is an operational failure that the Use Case cannot treat as a normal success or business rejection.

### 2.1. Distinguishing "Rejected" from "Unable to Process"

- **Rejected:** the system understood the request and determined that conditions disallow the action. For example, the course is closed.
- **Unable to process:** the system could not determine the outcome because a dependency failed. For example, a database timeout before confirming the transaction.
- **Unknown outcome:** connection drops during commit; the client does not know whether the transaction committed. Requires idempotency/reconciliation rather than assuming rollback.

Distinguishing these three situations helps adapters decide whether to retry, ask the client to fix input, or report a business rejection.

## 3. How Does the Dependency Rule Apply to Errors?

The convention `A → B` in the diagram means **source code A depends on B**.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks and Interface Adapters"]
    HTTP["HTTP Controller / Error Mapper"]
    CLI["CLI Command"]
    MSG["Message Consumer"]
    DB["Database Adapter"]
  end
  subgraph APP["Application"]
    UC["RegisterLearner Use Case"]
    PORT["RegistrationRepository Port"]
    RESULT["RegistrationResult / Application Errors"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["Registration Policy"]
    ENTITY["Course / Enrollment"]
  end
  HTTP --> UC
  CLI --> UC
  MSG --> UC
  UC --> PORT
  UC --> POLICY
  UC --> RESULT
  POLICY --> ENTITY
  DB --> PORT
  HTTP --> RESULT
  CLI --> RESULT
  MSG --> RESULT
~~~

The Use Case does not import Express, `process.exit`, `amqplib`, KafkaJS, `PrismaClient`, or HTTP status codes. It can return an Application-owned `RegistrationResult` or throw a meaningful Application error. Outer adapters import those types to translate them.

### 3.1. Technical Failures Must Also Pass Through Abstractions

The database adapter knows PostgreSQL/ORM error codes; the HTTP gateway knows timeouts and upstream statuses; the broker adapter knows delivery tags and channel states. Those details should not pass raw into the Domain.

An adapter can translate:

- A unique constraint matching the business key → `ALREADY_REGISTERED` result.
- An identified connection reset or timeout → `DependencyUnavailable`.
- An unrecognized SQL syntax error or programming defect → keep the internal error so the system records it as an unexpected failure.

**Do not map every database error to `DependencyUnavailable`.** A broken migration or invalid SQL query is not a transient network glitch and should not be retried indefinitely.

## 4. Use Results for Business Outcomes, Exceptions for Abnormal Failures

Both approaches can coexist; choose based on the contract and how expected the situation is.

### 4.1. Result/Union Types for Expected Rejections

A Use Case can define:

~~~ts
// src/application/register-learner-contract.ts
export type RegisterFailure =
  | { kind: "COURSE_CLOSED" }
  | { kind: "COURSE_FULL" }
  | { kind: "LEARNER_NOT_ELIGIBLE" }
  | { kind: "ALREADY_REGISTERED" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" };

export type RegisterSuccess = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING";
  replayed: boolean;
}>;

export type RegisterResult =
  | { ok: true; value: RegisterSuccess }
  | { ok: false; error: RegisterFailure };

export type RegisterInput = Readonly<{
  tenantId: string;
  learnerId: string;
  courseId: string;
  idempotencyKey: string;
}>;
~~~

Application consumers are forced to handle both `ok` branches. TypeScript can verify completeness via an exhaustive switch.

~~~ts
function assertNever(value: never): never {
  throw new Error("UNHANDLED_REGISTER_FAILURE");
}

function describeFailure(error: RegisterFailure): string {
  switch (error.kind) {
    case "COURSE_CLOSED": return "COURSE_CLOSED";
    case "COURSE_FULL": return "COURSE_FULL";
    case "LEARNER_NOT_ELIGIBLE": return "LEARNER_NOT_ELIGIBLE";
    case "ALREADY_REGISTERED": return "ALREADY_REGISTERED";
    case "IDEMPOTENCY_KEY_REUSED": return "IDEMPOTENCY_KEY_REUSED";
    default: return assertNever(error);
  }
}
~~~

Do not use `Result` as a grab bag for arbitrary exceptions. Define meaningful, stable outcomes; unforeseen errors still need to be caught, logged, and handled in outer layers.

### 4.2. Exceptions for Dependency Failures

The Application can own an error representing a temporarily unavailable required dependency:

~~~ts
// src/application/errors/dependency-unavailable.ts
export class DependencyUnavailable extends Error {
  readonly code = "DEPENDENCY_UNAVAILABLE";

  constructor(
    readonly dependency: "registration-store" | "learner-directory",
    options?: ErrorOptions,
  ) {
    super("A required dependency is unavailable", options);
    this.name = "DependencyUnavailable";
  }
}
~~~

This error has meaning for the Application/host. It does not contain HTTP 503 or a database library name. `cause` preserves the underlying error for internal diagnostics; public responses must never serialize `cause`.

### 4.3. Practical Selection Rules

| Question | Usually Appropriate Approach |
| --- | --- |
| Is this a normal outcome the consumer needs to branch on? | Result/union type |
| Is this a rejected business condition? | Result or typed domain/application error per project convention |
| Is this a technical failure preventing the Use Case from completing? | Typed exception or Application error channel |
| Is this an unexpected bug? | Unrecognized exception, left for the error boundary to record |

There is no absolute rule that business errors must always be `Result` or always be exceptions. What matters is **a consistent Use Case, a clear contract, and adapters that never have to guess from message strings**.

## 5. Use Case Orchestrates Without Knowing External Protocols

Suppose the Application has an atomic enrollment port:

~~~ts
// src/application/registration-repository.ts
import type {
  RegisterInput, RegisterSuccess,
} from "./register-learner-contract";

export type PersistRegistrationOutcome =
  | { kind: "CREATED"; value: RegisterSuccess }
  | { kind: "COURSE_FULL" }
  | { kind: "ALREADY_REGISTERED" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" };

export interface RegistrationRepository {
  registerAtomically(
    input: RegisterInput,
  ): Promise<PersistRegistrationOutcome>;
}
~~~

The repository contract speaks in terms of business outcomes coordinated with storage, not `SQLState` or ORM exceptions. The adapter runs transactions/constraints and converts known cases into outcomes.

~~~ts
// src/application/register-learner.ts
import type {
  RegisterInput, RegisterResult,
} from "./register-learner-contract";
import type {
  RegistrationRepository,
} from "./registration-repository";

export interface RegistrationPolicy {
  check(input: RegisterInput): Promise<
    { allowed: true } |
    { allowed: false; reason: "COURSE_CLOSED" | "LEARNER_NOT_ELIGIBLE" }
  >;
}

export class RegisterLearner {
  constructor(
    private readonly policy: RegistrationPolicy,
    private readonly repository: RegistrationRepository,
  ) {}

  async execute(input: RegisterInput): Promise<RegisterResult> {
    const decision = await this.policy.check(input);
    if (!decision.allowed) {
      return { ok: false, error: { kind: decision.reason } };
    }

    const outcome = await this.repository.registerAtomically(input);
    switch (outcome.kind) {
      case "CREATED":
        return { ok: true, value: outcome.value };
      case "COURSE_FULL":
      case "ALREADY_REGISTERED":
      case "IDEMPOTENCY_KEY_REUSED":
        return { ok: false, error: { kind: outcome.kind } };
    }
  }
}
~~~

`DependencyUnavailable` is thrown by the repository adapter and propagates up to the error boundary in the adapter calling the Use Case. The Use Case does not convert technical failures into business rejections. Input shape validation (UUIDs, required fields) usually happens in the inbound adapter; the Application should still guard critical preconditions if the Use Case is invoked from a CLI, job, or another adapter.

## 6. Database Adapter Translates Vendor Errors into the Inner Contract

An adapter may receive a unique constraint error from PostgreSQL. Only when it knows which business key that constraint represents should it convert the error into `ALREADY_REGISTERED`.

~~~ts
// src/adapters/db/postgres-registration-repository.ts
import type {
  RegistrationRepository, PersistRegistrationOutcome,
} from "../../application/registration-repository";
import type {
  RegisterInput,
} from "../../application/register-learner-contract";
import { DependencyUnavailable } from
  "../../application/errors/dependency-unavailable";

export class PostgresRegistrationRepository
  implements RegistrationRepository {
  constructor(private readonly db: DatabaseClient) {}

  async registerAtomically(
    input: RegisterInput,
  ): Promise<PersistRegistrationOutcome> {
    try {
      return await this.db.transaction(async (tx) => {
        // Transaction must check idempotency and seat availability atomically.
        return tx.createEnrollmentIfAvailable(input);
      });
    } catch (error) {
      if (isUniqueConstraintViolation(error, "uq_enrollment_business_key")) {
        return { kind: "ALREADY_REGISTERED" };
      }
      if (isTransientConnectionFailure(error)) {
        throw new DependencyUnavailable(
          "registration-store",
          { cause: error },
        );
      }
      throw error;
    }
  }
}
~~~

`DatabaseClient`, `isUniqueConstraintViolation`, and `isTransientConnectionFailure` are driver-specific abstractions/helpers omitted to focus on the mapping. In a real adapter, check the **exact constraint name**; never turn every unique violation into a duplicate registration, because another constraint might indicate a bug or corrupted data.

### 6.1. Why Not Catch Every Error and Return `COURSE_FULL`?

If a dropped connection is turned into `COURSE_FULL`, users see the wrong message and may not retry. If a SQL bug is turned into `ALREADY_REGISTERED`, the bug is hidden. Mapping is safe only when based on **recognized error codes/constraints and a defined contract**.

## 7. HTTP Adapter: Result to Status and Problem Details

The HTTP controller receives the Application result and converts it into a response. It does not alter business rules to fit HTTP.

### 7.1. Mapping Business Outcomes

| Application Result | Example HTTP Status | Public Code |
| --- | ---: | --- |
| Created | 201 | — |
| COURSE_CLOSED | 409 | COURSE_CLOSED |
| COURSE_FULL | 409 | COURSE_FULL |
| LEARNER_NOT_ELIGIBLE | 422 | LEARNER_NOT_ELIGIBLE |
| ALREADY_REGISTERED | 409 | ALREADY_REGISTERED |
| IDEMPOTENCY_KEY_REUSED | 409 | IDEMPOTENCY_KEY_REUSED |
| DependencyUnavailable | 503 | DEPENDENCY_UNAVAILABLE |
| Unexpected exception | 500 | INTERNAL_ERROR |

Specific status codes should be published consistently. For instance, one API might use 422 for business rules, while another uses 409 when the resource's current state conflicts with the command.

### 7.2. Problem Details Mapper

~~~ts
// src/adapters/http/registration-problem-mapper.ts
import type { RegisterFailure } from
  "../../application/register-learner-contract";

type Problem = Readonly<{
  type: string;
  title: string;
  status: number;
  code: string;
}>;

export function toRegistrationProblem(
  error: RegisterFailure,
): Problem {
  switch (error.kind) {
    case "COURSE_CLOSED":
      return {
        type: "https://api.example.com/problems/course-closed",
        title: "Course enrollment is closed",
        status: 409,
        code: error.kind,
      };
    case "COURSE_FULL":
      return {
        type: "https://api.example.com/problems/course-full",
        title: "Course is full",
        status: 409,
        code: error.kind,
      };
    case "LEARNER_NOT_ELIGIBLE":
      return {
        type: "https://api.example.com/problems/learner-not-eligible",
        title: "Learner is not eligible",
        status: 422,
        code: error.kind,
      };
    case "ALREADY_REGISTERED":
      return {
        type: "https://api.example.com/problems/already-registered",
        title: "Learner is already registered for the course",
        status: 409,
        code: error.kind,
      };
    case "IDEMPOTENCY_KEY_REUSED":
      return {
        type: "https://api.example.com/problems/idempotency-key-reused",
        title: "Idempotency key was already used for another request",
        status: 409,
        code: error.kind,
      };
  }
}
~~~

This follows RFC 9457 Problem Details, with `code` as a stable extension for clients. `title` can be localized in the adapter; clients should rely on `code`/`type`, not parse localized sentences.

### 7.3. Error Boundary for Exceptions

~~~ts
// src/adapters/http/error-boundary.ts
import { DependencyUnavailable } from
  "../../application/errors/dependency-unavailable";

export function mapUnexpectedHttpError(error: unknown) {
  if (error instanceof DependencyUnavailable) {
    return {
      status: 503,
      body: {
        type: "https://api.example.com/problems/dependency-unavailable",
        title: "Service temporarily unavailable",
        status: 503,
        code: error.code,
      },
    };
  }

  // Logger records stack/cause internally with redaction.
  return {
    status: 500,
    body: {
      type: "about:blank",
      title: "An error occurred",
      status: 500,
      code: "INTERNAL_ERROR",
    },
  };
}
~~~

Never return `error.message`, `stack`, `cause`, SQL text, connection strings, or tokens to clients. Log internally with a correlation/trace ID and redacted data so operations teams can find the root cause.

## 8. CLI Adapter: Same Error, Different Contract

A CLI typically needs short, actionable messages and exit codes so scripts/CI know whether a command succeeded or failed.

~~~ts
// src/adapters/cli/register-command.ts
export async function runRegisterCommand(
  useCase: RegisterLearner,
  input: RegisterInput,
  io: { stdout: (text: string) => void; stderr: (text: string) => void },
): Promise<number> {
  try {
    const result = await useCase.execute(input);
    if (result.ok) {
      io.stdout("Created enrollment " + result.value.enrollmentId);
      return 0;
    }

    switch (result.error.kind) {
      case "COURSE_FULL":
        io.stderr("Course is full.");
        return 3;
      case "COURSE_CLOSED":
        io.stderr("Registration is closed.");
        return 3;
      case "LEARNER_NOT_ELIGIBLE":
        io.stderr("Learner is not eligible.");
        return 3;
      case "ALREADY_REGISTERED":
        io.stderr("Learner is already registered.");
        return 3;
      case "IDEMPOTENCY_KEY_REUSED":
        io.stderr("Idempotency key belongs to another request.");
        return 2;
    }
  } catch (error) {
    if (error instanceof DependencyUnavailable) {
      io.stderr("A required service is temporarily unavailable.");
      return 75; // Illustrative convention for temporary failure.
    }
    io.stderr("Registration failed. Reference: see operation logs.");
    return 1;
  }
}
~~~

Exit code `75` is an illustrative choice following a common convention for temporary failures on some Unix systems; a real CLI must publish its own convention and consider target platforms. Never print raw exceptions to the terminal if they may contain secrets or user data.

The CLI does not need to emulate HTTP 503. It represents the same `DependencyUnavailable` using a message and an exit code meaningful to shells and automation.

## 9. Message Adapter: ACK, Retry, and Dead-Letter

Message consumers have different semantics from HTTP and CLI. When processing a message:

- Permanent business rejections are typically recorded and **ACKed** to avoid infinite redelivery.
- Temporarily unavailable dependencies can be **NACKed/retried** with backoff and an attempt limit.
- Malformed messages or messages that cannot be processed after the retry policy should go to a **dead-letter queue (DLQ)** for investigation.
- ACK only after required outcomes have committed durably.

~~~ts
// src/adapters/messaging/registration-consumer.ts
export async function handleRegistrationMessage(
  message: RegistrationMessage,
  useCase: RegisterLearner,
  broker: {
    ack(message: RegistrationMessage): Promise<void>;
    retry(message: RegistrationMessage, delayMs: number): Promise<void>;
    deadLetter(message: RegistrationMessage, reason: string): Promise<void>;
  },
) {
  try {
    const result = await useCase.execute(message.payload);

    if (result.ok) {
      await broker.ack(message);
      return;
    }

    // Business rejection is a known outcome; do not retry fruitlessly.
    await recordRejectedMessage(message.id, result.error.kind);
    await broker.ack(message);
  } catch (error) {
    if (error instanceof DependencyUnavailable) {
      if (message.attempt < 5) {
        const delayMs = Math.min(30_000, 500 * 2 ** message.attempt);
        await broker.retry(message, delayMs);
      } else {
        await broker.deadLetter(message, "DEPENDENCY_RETRY_EXHAUSTED");
      }
      return;
    }

    // Unexpected error: record, bound retries, then DLQ.
    await broker.deadLetter(message, "UNEXPECTED_PROCESSING_FAILURE");
  }
}
~~~

`RegistrationMessage`, the broker API, and `recordRejectedMessage` are illustrative components. A real adapter must follow the broker's semantics (visibility timeout, ack deadline, requeue, delivery count). If `recordRejectedMessage` is a write that must be guaranteed, it must commit before the ACK.

### 9.1. Why Not Retry Every Exception?

Retrying a permanent schema error or deterministic bug can create a **poison message** and loop forever. Retries need:

- Transient vs. permanent classification.
- Exponential backoff and appropriate jitter.
- An attempt limit or processing deadline.
- A DLQ and a controlled replay procedure.
- An idempotent consumer because messages can be delivered more than once.

### 9.2. Do Not ACK Before Committing

If a consumer ACKs first and writes to the database afterward, a process crash in between can lose work. If it commits first and crashes before ACK, the message may be redelivered. That is why consumers need idempotency/deduplication and transactional outbox/inbox patterns when coordinating multiple systems.

## 10. Retries, Transactions, and Unknown Outcomes

### 10.1. Do Not Retry Business Rejections

`COURSE_FULL`, `COURSE_CLOSED`, or `LEARNER_NOT_ELIGIBLE` will not resolve themselves simply because a client resends immediately. Consumers can reload fresh state or wait for conditions to change, but should not retry blindly.

### 10.2. Dependency Failures Can Be Retried, Within Bounds

Retrying is justified only when:

- The failure is identified as transient.
- The operation has safe repeat semantics or carries an idempotency key.
- Sufficient overall deadline remains.
- Attempt count and backoff are bounded.

Never retry permission errors, invalid data, SQL syntax errors, or business errors as though they were network glitches.

### 10.3. Timeout During Commit Is an Unknown State

If the connection drops while the client awaits the `COMMIT` result, the server may have committed while the response never reached the client. **Transaction rollback cannot be inferred from a timeout alone.**

Common solutions:

- Store the idempotency key alongside the outcome in the same transaction.
- Client retries with the same key to receive the already-committed outcome.
- Provide a query/reconciliation endpoint by business key when needed.
- Emit side effects to other systems via an outbox after commit.

Never generate a new key for each retry of the same business intent.

## 11. Cancellation and Failures After Processing Has Started

An HTTP client closing the connection does not mean the Use Case stopped. A cancellation signal can propagate through the adapter and Application if the contract supports it, but cancellation **does not prove** the transaction rolled back or external side effects did not happen.

- Before starting side effects: safe to stop early.
- Inside a transaction: the adapter must roll back if possible and always release connections.
- During commit: outcome may be unknown; use idempotency/reconciliation.
- After sending a message/email: cannot assume it was recalled; use compensating actions if the business supports them.

Do not mechanically convert `AbortError` into `COURSE_FULL` or `INTERNAL_ERROR`. Classify cancellation according to caller semantics and side-effect state.

## 12. Logging, Correlation, and Protecting Information

Errors need enough detail for diagnostics without turning logs or responses into data leaks.

A useful log event may include:

- Standardized error code/type.
- Use Case or operation name.
- Correlation ID / trace ID.
- Dependency name and retry attempt if relevant.
- Tenant/actor identifier in a policy-permitted form, potentially pseudonymized.
- Duration, transaction outcome, and deployment version.
- Original cause/stack in an access-controlled logging system.

Never log access tokens, passwords, connection strings, cookies, secrets, full request bodies, or unnecessary personal data. Never return stack traces/causes to HTTP consumers. Use appropriate log levels: business rejections usually do not need error-level logs per occurrence if already tracked by metrics; unexpected failures require observability and alerts.

## 13. Testing the Error Contract

Tests should verify **error semantics and adapter behavior**, not merely compare message strings.

### 13.1. Unit Test: Business Rejection Is a Result

~~~ts
import { it, expect } from "vitest";

it("returns COURSE_FULL without throwing an exception", async () => {
  const useCase = new RegisterLearner(
    { check: async () => ({ allowed: true }) },
    {
      registerAtomically: async () => ({ kind: "COURSE_FULL" }),
    },
  );

  const result = await useCase.execute({
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "key-1",
  });

  expect(result).toEqual({
    ok: false,
    error: { kind: "COURSE_FULL" },
  });
});
~~~

### 13.2. Adapter Test: Connection Failure Is Translated Properly

~~~ts
import { it, expect } from "vitest";
import { DependencyUnavailable } from
  "../src/application/errors/dependency-unavailable";

it("wraps connection failure and preserves cause for diagnostics", async () => {
  const networkError = new Error("connection reset");
  const db = {
    transaction: async () => { throw networkError; },
  };
  const repository = new PostgresRegistrationRepository(db as any);
  const input = {
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "key-1",
  };

  await expect(repository.registerAtomically(input))
    .rejects.toMatchObject({
      code: "DEPENDENCY_UNAVAILABLE",
      dependency: "registration-store",
      cause: networkError,
    });
});
~~~

This is an illustrative test; the fake `db` must match the real interface and the `isTransientConnectionFailure` helper must recognize `networkError` in the test fixture. Avoid casting `any` in production test code.

### 13.3. HTTP Mapper: Do Not Leak Cause

~~~ts
it("maps dependency error to 503 without internal details", () => {
  const secretCause = new Error("password=do-not-return");
  const error = new DependencyUnavailable(
    "registration-store",
    { cause: secretCause },
  );
  const response = mapUnexpectedHttpError(error);

  expect(response.status).toBe(503);
  expect(JSON.stringify(response.body)).not.toContain("password");
  expect(JSON.stringify(response.body)).not.toContain("connection");
});
~~~

### 13.4. Consumer Test: Business Rejection Does Not Retry

~~~ts
it("ACKs business rejection instead of retrying message", async () => {
  const calls = { ack: 0, retry: 0, deadLetter: 0 };
  const broker = {
    ack: async () => { calls.ack += 1; },
    retry: async () => { calls.retry += 1; },
    deadLetter: async () => { calls.deadLetter += 1; },
  };
  const useCase = {
    execute: async () => ({
      ok: false as const,
      error: { kind: "COURSE_FULL" as const },
    }),
  };

  await handleRegistrationMessage(
    { id: "msg-1", attempt: 0, payload: {} as any },
    useCase as any,
    broker,
  );

  expect(calls).toEqual({ ack: 1, retry: 0, deadLetter: 0 });
});
~~~

### 13.5. Integration Tests for Transactions and Retries

With a real test database/broker, verify:

- Unique constraints map to `ALREADY_REGISTERED`, not 500 errors.
- Genuine connection errors are classified properly, while unrecognized SQL errors still surface.
- Retrying with the same idempotency key does not create two `Enrollment` records or deduct seats twice.
- Messages are ACKed after commit; crashing after commit and before ACK does not produce duplicate side effects on redelivery.
- Exhausted retries send messages to the DLQ with sufficient correlation metadata for investigation.

Fake tests prove mapping logic; integration tests prove the real driver/broker behaves with the assumed semantics.

## 14. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Use Case returns `res.status(409)` | Application depends on HTTP | Return meaningful `Result`/error |
| Domain calls `process.exit(1)` | Business logic depends on CLI/runtime | Adapter decides exit codes |
| Use Case calls `channel.nack()` | Application depends on broker | Message adapter handles ACK/retry |
| Every error becomes 500 | Consumers cannot distinguish handleable errors | Clear error taxonomy and mapping |
| Catching every exception and returning success | Masks data failures | Never swallow errors; follow the contract |
| Catching every DB error as `COURSE_FULL` | Misreports cause, hides bugs | Map recognized constraints/errors |
| Retrying every error continuously | Poison messages, increased load | Classify transient, backoff, bounds, DLQ |
| Returning `error.message` and stack to clients | Leaks secrets/implementation | Public error codes + internal logs |
| Treating timeout as rollback | Creates duplicate side effects on retry | Idempotency and reconciliation |
| Comparing exceptions by free-form message strings | Fragile contract, easy to misclassify | Typed errors/codes |

## 15. Design and Review Workflow

1. Enumerate normal business outcomes and possible technical failures.
2. Decide which outcomes use `Result` and which failures use typed exceptions/error channels.
3. Define error codes/types in Domain/Application without HTTP/CLI/broker types.
4. Require every inbound adapter to handle all Application outcomes exhaustively.
5. Require every outbound adapter to translate recognized driver/upstream errors into the inner contract.
6. Define retryability, deadlines, idempotency, and unknown states after timeout.
7. Place error boundaries at entrypoints/controllers/consumers; log with correlation IDs and redaction.
8. Write unit tests for `Result`/errors, adapter tests for mapping, and integration tests for transactions/retries/ACKs.

## 16. Review Checklist

- [ ] Business rejections have stable codes and are distinguished from dependency failures.
- [ ] Application/Domain do not import HTTP, CLI, broker, or framework exceptions.
- [ ] HTTP, CLI, and message adapters each map the same contract according to their own semantics.
- [ ] Database/Gateway adapters do not leak vendor error codes into Application.
- [ ] Only recognized technical errors are treated as transient/retryable.
- [ ] Unknown exceptions are not swallowed or turned into success results.
- [ ] HTTP responses do not expose stacks, SQL, credentials, or causes.
- [ ] CLI provides appropriate exit codes and messages for human/script callers.
- [ ] Messages are ACKed only after commit; retries have backoff/limits/DLQ.
- [ ] Timeouts during commit are treated as unknown outcomes.
- [ ] Idempotency/deduplication protects operations during retries/redeliveries.
- [ ] Logs/metrics include correlation IDs, error types, and redaction.
- [ ] Appropriate unit, adapter, HTTP/CLI/message, and integration tests exist.

## 17. Practice Exercise

A course registration Use Case is throwing free-form error strings: full, duplicate, db timeout. The HTTP controller returns 500 for all of them; the CLI prints stack traces; the message consumer NACKs every error with immediate requeue.

**Requirements:**

1. Classify each error as an input error, business rejection, conflict, dependency failure, or unexpected failure.
2. Design protocol-independent `RegisterResult` and `DependencyUnavailable`.
3. Write an adapter mapping a named unique constraint to `ALREADY_REGISTERED`; connection errors to `DependencyUnavailable`; unrecognized SQL errors must remain surfaced.
4. Map `Result` to HTTP Problem Details and status codes.
5. Map the same `Result` to CLI output/exit codes with a documented convention.
6. Design a message consumer that ACKs business rejections, retries transient failures, and DLQs after limits.
7. Analyze timeout after `COMMIT`; design an idempotency key and reconciliation.
8. Write a unit test for business rejection, an adapter test preserving `cause`, an HTTP redaction test, and a consumer retry test.
9. Propose logs/metrics to trace errors by correlation ID without recording secrets.

**Self-assessment hints:** The Use Case does not know whether the caller is HTTP, CLI, or a broker. `COURSE_FULL` is not retried endlessly; database timeouts are not disguised as business rejections; unrecognized errors are not hidden. Each adapter expresses the same meaning according to its protocol contract.

## 18. Summary

**Internal errors must express application meaning; outer adapters decide how to present and handle them.** Business outcomes can use `Result`/union types for explicit consumer handling. Dependency failures and unexpected exceptions need proper error boundaries, preserving `cause` for diagnostics without leaking internal details.

HTTP mappers turn outcomes into statuses/Problem Details; CLIs turn them into messages and exit codes; message adapters decide ACK, retry, or DLQ. Outbound adapters translate driver/upstream errors into the inner contract. When combining error classification, bounded retries, idempotency, transaction semantics, and boundary tests, a single Use Case can serve multiple interfaces while honoring the **Dependency Rule**.
