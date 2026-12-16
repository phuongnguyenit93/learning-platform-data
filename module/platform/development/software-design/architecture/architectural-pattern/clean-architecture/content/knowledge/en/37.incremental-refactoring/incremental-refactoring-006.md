# Incrementally Separating Models and Transactions With Behavior-Protecting Tests in Place

## 1. Why Refactor Incrementally?

A running system may use the exact same ORM model for the database, business logic, and API. One large service might check registration preconditions, insert an `Enrollment`, increment seat usage, call a payment provider, and send notifications inside a single long transaction. This structure is hard to change, yet changing everything at once risks breaking behaviors that users depend on.

Safe refactoring requires two things:

- **Protect current behavior:** write characterization tests describing the outcomes the system currently delivers before changing structure.
- **Narrow change scope:** separate models, mappers, and transaction boundaries step by step; re-run relevant tests after every step.

Behavior-protecting tests do not mean every current implementation is right from a business standpoint. They establish a baseline to distinguish structural changes from behavioral changes. If current behavior turns out to be a bug, record it and fix it in an intentional change with a test describing the new behavior.

### Learning Outcomes

After this lesson, learners will be able to:

1. Establish characterization tests before changing legacy code.
2. Separate Domain Entities, persistence models, and API models while preserving existing transactions.
3. Place mappers in the adapters that own source and target schemas.
4. Extract transactions into a Unit of Work or port defined by Application.
5. Keep invariants requiring atomicity inside the same local transaction.
6. Recognize when outbox/Saga is needed instead of long cross-service transactions.
7. Break refactoring into small commits that can be verified and rolled back.

## 2. Lock Down Behavior Before Changing Structure

Before editing, record the flow and what callers can observe:

| Behavior | What to Verify |
| --- | --- |
| Valid registration | Creates exactly one `Enrollment` and returns the expected code/status |
| Closed course | Rejects registration, writes no data |
| No seats left | Rejects according to current contract |
| Already registered | Does not create duplicate records |
| Database write failure | Changes within the transaction are rolled back |
| Caller outside tenant | Does not read or modify enrollments out of scope |

Initial tests should go through the public entry point or service boundary currently in use, without depending on private methods. They describe current outcomes before splitting classes and files.

~~~ts
it("valid registration creates an Enrollment and returns confirmed status", async () => {
  const result = await legacyRegistrationService.register({
    learnerId: "learner-7",
    courseId: "course-9",
    tenantId: "school-1",
  });

  expect(result).toMatchObject({ status: "CONFIRMED" });
  expect(await db.enrollment.count({
    where: { learnerId: "learner-7", courseId: "course-9" },
  })).toBe(1);
});
~~~

The example uses Vitest/Jest and a test database seeded with a valid course. Add tests for error branches and transaction rollbacks before altering structure. Do not merely snapshot entire ORM objects; focus on contracts and critical side effects.

## 3. Map Current Models and Transactions

Before separating, determine who owns the data and which operations must commit together:

| Current Component | Responsibility | Refactoring Target |
| --- | --- | --- |
| ORM Enrollment model | Storage schema and sometimes business rules | Persistence row in adapter |
| Large registration service | Orchestration and business checks | Application Use Case |
| Course/enrollment preconditions | Business invariants | Domain policy/entity |
| Converting row to response | Presentation mapping | Presenter/API adapter |
| ORM transaction callback | Database atomicity | Unit of Work adapter |
| Calling payment/email | External non-database side effects | Integration adapter and separate workflow |

Draw the current transaction: which statements share the same database, which invariants depend on committing together, and which operations make network calls. Do not split transactions solely because a callback is long; first understand what atomicity protects the data.

~~~mermaid
flowchart TB
  OLD["Legacy service"]
  TX["One large DB transaction"]
  CHECK["Check course / learner"]
  WRITE["Insert Enrollment"]
  COUNT["Update seat count"]
  PAY["Call payment provider"]
  MAIL["Send email"]
  OLD --> TX
  TX --> CHECK
  CHECK --> WRITE
  WRITE --> COUNT
  COUNT --> PAY
  PAY --> MAIL
~~~

The diagram highlights a common risk: the database transaction is held open while waiting on network calls. A database transaction cannot roll back a captured payment or a sent email. Non-database side effects must be designed separately.

## 4. Step 1: Separate Models While Keeping the Transaction Intact

Do not simultaneously change schemas, business rules, transactions, and API responses. The first step only creates models with clear ownership and mappers in adapters; the transaction still wraps the exact same database operations as before.

The domain model holds business concepts and valid states:

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "CONFIRMED" | "CANCELLED";

export type Enrollment = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
  createdAt: Date;
}>;

export function confirmEnrollment(input: {
  id: string;
  learnerId: string;
  courseId: string;
  courseIsOpen: boolean;
  remainingSeats: number;
  createdAt: Date;
}): Enrollment {
  if (!input.courseIsOpen) throw new Error("COURSE_CLOSED");
  if (input.remainingSeats <= 0) throw new Error("COURSE_FULL");
  return {
    id: input.id,
    learnerId: input.learnerId,
    courseId: input.courseId,
    status: "CONFIRMED",
    createdAt: new Date(input.createdAt),
  };
}
~~~

The persistence row reflects the database schema and may keep different column names:

~~~ts
// src/adapters/persistence/enrollment-row.ts
export type EnrollmentRow = {
  enrollment_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  created_at: Date | string;
};
~~~

The mapper belongs to the persistence adapter:

~~~ts
// src/adapters/persistence/enrollment-mapper.ts
import type { Enrollment, EnrollmentStatus } from
  "../../domain/enrollment";
import type { EnrollmentRow } from "./enrollment-row";

export class PersistenceMappingError extends Error {}

function parseStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "confirmed": return "CONFIRMED";
    case "cancelled": return "CANCELLED";
    default:
      throw new PersistenceMappingError("Unknown enrollment status");
  }
}

export function toDomain(row: EnrollmentRow): Enrollment {
  const createdAt = row.created_at instanceof Date
    ? row.created_at
    : new Date(row.created_at);
  if (Number.isNaN(createdAt.getTime())) {
    throw new PersistenceMappingError("Invalid created_at");
  }
  if (!row.enrollment_id || !row.learner_id || !row.course_id) {
    throw new PersistenceMappingError("Missing enrollment identity");
  }
  return {
    id: row.enrollment_id,
    learnerId: row.learner_id,
    courseId: row.course_id,
    status: parseStatus(row.status),
    createdAt,
  };
}

export function toRow(entity: Enrollment): EnrollmentRow {
  return {
    enrollment_id: entity.id,
    learner_id: entity.learnerId,
    course_id: entity.courseId,
    status: entity.status.toLowerCase(),
    created_at: entity.createdAt,
  };
}
~~~

Do not copy ORM objects verbatim into Domain. Mappers must explicitly handle unknown enums, invalid dates, and nullable fields; never silently supply defaults that could mask corrupt data. In this step, the legacy repository can invoke the mapper while still running inside the legacy transaction. Thus, changing models has not altered atomicity.

### 4.1. Testing the Mapper Before Migrating Consumers

~~~ts
it("maps row to Domain and preserves timestamp", () => {
  const entity = toDomain({
    enrollment_id: "enr-42",
    learner_id: "learner-7",
    course_id: "course-9",
    status: "confirmed",
    created_at: "2026-12-10T08:00:00.000Z",
  });

  expect(entity.status).toBe("CONFIRMED");
  expect(entity.createdAt.toISOString())
    .toBe("2026-12-10T08:00:00.000Z");
});

it("rejects unsupported status", () => {
  expect(() => toDomain({
    enrollment_id: "enr-42",
    learner_id: "learner-7",
    course_id: "course-9",
    status: "archived",
    created_at: "2026-12-10T08:00:00.000Z",
  })).toThrow(PersistenceMappingError);
});
~~~

Mapper tests verify translation at the boundary. Characterization tests must still run to prove public behavior has not changed.

## 5. Step 2: Extract the Application Use Case From the Legacy Service

Once the Domain model and mapper stabilize, extract orchestration into a Use Case. The Use Case accepts explicit inputs, calls ports, and returns an Application output model. In this step, you can temporarily keep legacy repository implementations in the adapter.

~~~ts
// src/application/register-enrollment-ports.ts
import type { Enrollment } from "../domain/enrollment";

export type CourseSnapshot = Readonly<{
  id: string;
  isOpen: boolean;
  remainingSeats: number;
}>;

export interface RegistrationTransaction {
  findCourse(courseId: string): Promise<CourseSnapshot | null>;
  hasActiveEnrollment(learnerId: string, courseId: string): Promise<boolean>;
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  incrementEnrolledCount(courseId: string): Promise<void>;
}

export interface RegistrationUnitOfWork {
  execute<T>(
    work: (transaction: RegistrationTransaction) => Promise<T>,
  ): Promise<T>;
}
~~~

The Use Case keeps all operations requiring atomicity inside a single Unit of Work call:

~~~ts
// src/application/register-enrollment.ts
import { confirmEnrollment } from "../domain/enrollment";
import type { RegistrationUnitOfWork } from
  "./register-enrollment-ports";

export class CourseNotFound extends Error {}
export class DuplicateEnrollment extends Error {}

export class RegisterEnrollment {
  constructor(
    private readonly unitOfWork: RegistrationUnitOfWork,
    private readonly newId: () => string,
    private readonly now: () => Date,
  ) {}

  execute(input: {
    learnerId: string;
    courseId: string;
  }): Promise<{ enrollmentId: string; status: "CONFIRMED" }> {
    return this.unitOfWork.execute(async (tx) => {
      const course = await tx.findCourse(input.courseId);
      if (!course) throw new CourseNotFound();
      if (await tx.hasActiveEnrollment(input.learnerId, input.courseId)) {
        throw new DuplicateEnrollment();
      }

      const enrollment = confirmEnrollment({
        id: this.newId(),
        learnerId: input.learnerId,
        courseId: input.courseId,
        courseIsOpen: course.isOpen,
        remainingSeats: course.remainingSeats,
        createdAt: this.now(),
      });

      await tx.saveEnrollment(enrollment);
      await tx.incrementEnrolledCount(course.id);
      return {
        enrollmentId: enrollment.id,
        status: enrollment.status,
      };
    });
  }
}
~~~

IDs and timestamps are injected so tests are deterministic. In production, the composition root provides real implementations. Checking duplicates in the Use Case does not replace unique constraints or concurrency control in the database; two concurrent requests can still pass the check simultaneously. Adapters/databases must enforce invariants with proper constraints, locking, or conditional writes.

## 6. Step 3: Move Transactions Into a Unit of Work Adapter

Unit of Work is a port owned by Application; the implementation using the database's transaction API lives in the adapter. Simplified example:

~~~ts
// src/adapters/persistence/prisma-registration-unit-of-work.ts
import type { PrismaClient } from "@prisma/client";
import type {
  RegistrationTransaction,
  RegistrationUnitOfWork,
} from "../../application/register-enrollment-ports";
import { toRow } from "./enrollment-mapper";

export class PrismaRegistrationUnitOfWork
  implements RegistrationUnitOfWork {
  constructor(private readonly db: PrismaClient) {}

  execute<T>(
    work: (transaction: RegistrationTransaction) => Promise<T>,
  ): Promise<T> {
    return this.db.$transaction(async (dbTx) => {
      const transaction: RegistrationTransaction = {
        async findCourse(courseId) {
          const course = await dbTx.course.findUnique({
            where: { id: courseId },
          });
          if (!course) return null;
          return {
            id: course.id,
            isOpen: course.status === "OPEN",
            remainingSeats: course.capacity - course.enrolledCount,
          };
        },
        async hasActiveEnrollment(learnerId, courseId) {
          const existing = await dbTx.enrollment.findFirst({
            where: {
              learnerId,
              courseId,
              status: { in: ["confirmed", "pending"] },
            },
            select: { enrollment_id: true },
          });
          return existing !== null;
        },
        async saveEnrollment(enrollment) {
          await dbTx.enrollment.create({ data: toRow(enrollment) });
        },
        async incrementEnrolledCount(courseId) {
          await dbTx.course.update({
            where: { id: courseId },
            data: { enrolledCount: { increment: 1 } },
          });
        },
      };
      return work(transaction);
    });
  }
}
~~~

This is Prisma-style pseudocode; table names, fields, and transaction types must match the actual schema. Crucially, every database operation inside the callback must use the same `dbTx`. Never pull an external `db` client inside the callback to write part of the data on a different transaction.

### 6.1. Testing the Use Case With a Fake Unit of Work

~~~ts
import { it, expect, vi } from "vitest";

it("saves Enrollment and increments seat count within the same UoW", async () => {
  const saved: Enrollment[] = [];
  const calls: string[] = [];
  const transaction: RegistrationTransaction = {
    findCourse: vi.fn().mockResolvedValue({
      id: "course-9",
      isOpen: true,
      remainingSeats: 3,
    }),
    hasActiveEnrollment: vi.fn().mockResolvedValue(false),
    saveEnrollment: async (value) => {
      calls.push("save");
      saved.push(value);
    },
    incrementEnrolledCount: async () => {
      calls.push("increment");
    },
  };
  const unitOfWork: RegistrationUnitOfWork = {
    execute: async (work) => work(transaction),
  };
  const useCase = new RegisterEnrollment(
    unitOfWork,
    () => "enr-42",
    () => new Date("2026-12-10T08:00:00.000Z"),
  );

  const result = await useCase.execute({
    learnerId: "learner-7",
    courseId: "course-9",
  });

  expect(result).toEqual({
    enrollmentId: "enr-42",
    status: "CONFIRMED",
  });
  expect(saved).toHaveLength(1);
  expect(calls).toEqual(["save", "increment"]);
});
~~~

This fake tests Use Case orchestration. It does not prove real database rollback; an integration test against the adapter and a test database is required.

### 6.2. Integration Test for Unit of Work Rollback

~~~ts
it("rolls back insert when a subsequent operation fails", async () => {
  const before = await testDb.enrollment.count();

  await expect(unitOfWork.execute(async (tx) => {
    await tx.saveEnrollment(validEnrollment);
    throw new Error("force rollback");
  })).rejects.toThrow("force rollback");

  expect(await testDb.enrollment.count()).toBe(before);
});
~~~

Tests must run against a real database used for integration testing. They verify that an insert executed inside the callback is not committed when the callback throws. Add similar tests for all invariants requiring the same transaction, such as inserting `Enrollment` and incrementing `enrolledCount`.

## 7. Step 4: Separate API Models After the Application Contract Stabilizes

Do not let controllers return ORM rows. Application returns a stable output model; the HTTP adapter translates it into the public contract:

~~~ts
export type EnrollmentResult = Readonly<{
  enrollmentId: string;
  status: "CONFIRMED";
}>;

export type RegisterEnrollmentResponse = Readonly<{
  id: string;
  state: "confirmed";
}>;

export function toRegisterEnrollmentResponse(
  result: EnrollmentResult,
): RegisterEnrollmentResponse {
  return {
    id: result.enrollmentId,
    state: "confirmed",
  };
}
~~~

Test the mapper to confirm the response does not depend on ORM fields:

~~~ts
it("converts Application result to API contract", () => {
  expect(toRegisterEnrollmentResponse({
    enrollmentId: "enr-42",
    status: "CONFIRMED",
  })).toEqual({
    id: "enr-42",
    state: "confirmed",
  });
});
~~~

If the legacy API already published different fields or statuses, keep the contract intact during refactoring. Changing the API is a separate product change requiring versioning or client migration, and should not accidentally accompany model separation.

## 8. Separating Transactions: Keep Atomicity Where Invariants Require It

Once the Unit of Work is extracted, you can clearly see what the transaction protects. For operations on the same database that must succeed or fail together, keep them in one local transaction:

- Inserting `Enrollment` and updating seat counts.
- Writing an aggregate and its corresponding outbox event.
- Updating workflow state and recording an inbox receipt.

Do not split them into two transactions merely to shorten a method. If transaction A commits while transaction B fails, the system can be left with inconsistent data.

Conversely, do not keep a database transaction open while making HTTP calls to a payment provider or sending emails. Networks can be slow, time out, or return indeterminate results; database locks are held too long and rollbacks cannot undo external side effects.

### 8.1. Moving Non-Database Side Effects to an Outbox

When payment must happen asynchronously, a first step can:

1. Write `Enrollment` in `PENDING` status.
2. Write `PaymentCaptureRequested` to the outbox.
3. Commit both in the same transaction.
4. Worker publishes the command and calls the payment provider outside the database transaction.
5. Consumer updates `Enrollment` to `CONFIRMED` or transitions the workflow to a state needing handling.

~~~mermaid
sequenceDiagram
  participant API as HTTP Adapter
  participant APP as Application
  participant DB as Database
  participant W as Outbox Worker
  participant PAY as Payment Provider
  API->>APP: Register
  APP->>DB: Save PENDING Enrollment + outbox
  DB-->>APP: Commit
  W->>DB: Claim outbox
  W->>PAY: Capture with idempotency key
  PAY-->>W: Result
  W->>DB: Update workflow / Enrollment
~~~

This is a semantic change: callers may receive `PROCESSING` instead of immediate `CONFIRMED`. Do this only when the product accepts an intermediate state and has APIs/read models to track it. You must add idempotency keys, retries, timeout reconciliation, and compensation if the business requires it. An outbox solves writing state atomically with a message; it does not by itself guarantee payment succeeds or the workflow eventually completes.

### 8.2. Tests for Asynchronous States

When switching to an outbox, old characterization tests must be intentionally updated for the new contract:

- After the initial request, `Enrollment` is `PENDING` and the outbox holds exactly one command.
- Re-publishing the same message does not create a duplicate capture.
- Successful payment transitions `Enrollment` to `CONFIRMED`.
- Declined payment transitions to the defined business outcome and releases the seat if required.
- Timeouts are not treated as declines; the workflow reconciles using the idempotency key.

Do not edit old tests just to turn CI green. Document which tests protect the old contract and which prove the new contract after the product change decision.

## 9. Reviewable and Rollback-Capable Refactoring Sequence

| Step | Change | Verification Before Proceeding |
| --- | --- | --- |
| 0 | Characterization tests for current behavior | Happy path, failure paths, authorization, atomicity |
| 1 | Create Domain model and mapper | Mapper tests; characterization tests remain green |
| 2 | Extract Application Use Case | Unit tests with fake ports; public contract unchanged |
| 3 | Extract Unit of Work adapter | Transaction/rollback integration tests |
| 4 | Separate API response model/mapper | API contract tests; no internal fields exposed |
| 5 | Move network side effects outside DB transaction if needed | Outbox, idempotency, retry/reconciliation tests |
| 6 | Remove replaced legacy code paths | All tests and architecture checks pass |

Each step should be a small commit that can be reviewed and reverted independently. Avoid changing database schemas, public APIs, transaction isolation, and rewriting Use Cases all in one large change.

## 10. Common Mistakes

- **Separating models and transactions simultaneously:** when tests fail, it is hard to pinpoint the cause.
- **No characterization tests:** no way to tell which behaviors the refactoring changed.
- **Splitting transactions just for shorter code:** breaks atomicity between invariants.
- **Keeping network calls inside DB transactions:** prolongs locks and rollbacks cannot undo external side effects.
- **Mapper returning defaults for unknown data:** hides schema drift or corrupted data.
- **Unplanned dual writes to old and new models:** two data sources can drift out of sync.
- **Running two implementations in parallel without comparing outcomes:** fails to detect behavioral discrepancies.
- **Deleting legacy paths before all consumers migrate:** causes hard-to-recover runtime failures.
- **Unintended API contract changes:** impacts clients when the goal was only internal refactoring.
- **Treating fake tests as proof of transactions:** only database integration tests verify real rollbacks.

## 11. Review Checklist

- [ ] Characterization tests exist for current behavior before editing.
- [ ] Invariants requiring atomicity are explicitly documented.
- [ ] Domain models do not import ORMs/frameworks.
- [ ] Persistence rows and API models have clear ownership.
- [ ] Mappers live in adapters and handle invalid enums/dates/nulls.
- [ ] Use Cases depend on ports owned by Application.
- [ ] Unit of Work keeps database writes that must commit/roll back together.
- [ ] Integration tests verify rollback with a real database.
- [ ] Unique constraints/concurrency control protect invariants against concurrent requests.
- [ ] Network side effects do not execute inside long database transactions.
- [ ] If using outbox/Saga, idempotency, retries, reconciliation, and intermediate states are handled.
- [ ] Old API contracts are preserved unless a separate versioning decision was made.
- [ ] Every step can be reviewed, tested, and reverted independently.

## 12. Practice Exercise

A course registration service currently uses ORM models directly in the controller, checks seat counts, inserts `Enrollment`, increments `enrolledCount`, and calls the payment provider inside the same transaction. There are no rollback tests.

**Tasks:**

1. Write characterization tests for successful registration, closed course, full course, duplicates, and write failures.
2. Create separate Domain Entity and persistence row types; write a bidirectional mapper.
3. Keep the existing transaction intact while moving the mapper into a repository adapter.
4. Extract a `RegisterEnrollment` Use Case and capability-oriented ports.
5. Extract a Unit of Work adapter ensuring insert and increment commit together.
6. Write an integration test forcing the second operation to fail and verifying the first operation rolls back.
7. Separate the API response mapper and verify the public contract is unchanged.
8. Propose how to move payment to an outbox without holding the DB transaction during the provider call.
9. List the new tests needed for `PENDING`, retries, idempotency, and timeouts.

**Self-assessment hints:** each refactoring step has evidence that preserved behaviors remain protected. New models know nothing of the ORM; Application knows nothing of frameworks; invariants requiring atomicity stay inside the same transaction. When moving to asynchronous execution, state transitions and contract changes must be documented, tested, and approved separately.

## 13. Summary

Safely separating models and transactions starts with characterization tests, then moves each responsibility across explicit boundaries. Separate Domain from persistence and API via mappers first; extract Use Cases and Unit of Work next; only change transaction semantics once invariants are understood and a strategy for intermediate states is ready.

Keep same-database operations requiring atomicity inside one local transaction. Move network side effects outside transactions and use outbox/Saga when workflows span multiple commit steps, along with idempotency, retries, and reconciliation. With small, testable, revertible steps, the system evolves incrementally toward Clean Architecture while protecting critical behaviors.
