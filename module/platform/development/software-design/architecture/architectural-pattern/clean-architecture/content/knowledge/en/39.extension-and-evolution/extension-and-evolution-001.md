# Adding a New Use Case While Preserving Rule Ownership and Clear Contracts

## 1. Extending the system without blurring boundaries

A learning platform initially lets learners enroll in a course when seats are available. Later, the product adds a **join waitlist** feature when a course is full. This is a new behavior with its own input, result, rules, and side effects.

A common way to introduce confusion when extending the system is adding a branch directly into the enrollment controller, querying the ORM directly, sending emails inline, and returning the raw database row. When that happens, the controller owns business rules, the API depends on the storage schema, and other use cases may end up implementing waitlist rules differently.

In Clean Architecture, adding a new use case requires keeping four ownership responsibilities clear:

- **Domain** owns business rules and invariants.
- **Application** owns use case orchestration, input/output contracts, and the ports the use case needs.
- **Adapter** owns communication details with HTTP, databases, brokers, and external providers.
- **Composition root** wires implementations into ports.

The goal is to add new capability by extending the right boundary while reusing existing rules where the meaning is genuinely the same. Do not put every new feature into a generic service just because it already exists.

### Learning outcomes

After this lesson, learners can:

1. Identify a new use case along with the actor and outcome it serves.
2. Place business rules in the Domain and orchestration contracts in the Application layer.
3. Design input/output models and ports clear enough for adapters to implement independently.
4. Guarantee uniqueness when two concurrent requests execute the same use case.
5. Extend the composition root without letting controllers hold business policy.
6. Write unit, contract, and integration tests for the new use case.

## 2. Start with capability and ownership

For the join-waitlist feature, describe the behavior before choosing classes or frameworks:

| Question | Decision |
| --- | --- |
| Who performs it? | A learner belonging to a tenant |
| What is the goal? | To be recorded on a course's waitlist |
| When is it allowed? | The course is open, the waitlist is enabled, and no seats are left |
| What is forbidden? | The course is closed, the waitlist is disabled, or seats are still available |
| What outcomes are published? | Joined, already on the waitlist, or not eligible |
| Who owns the rules? | Domain |
| Who orchestrates reading and saving? | Application Use Case |
| Who knows SQL/ORM/API? | Adapter |

The rule "only join the waitlist when the course is full" is a business policy. The rule "only look up courses within the caller's tenant" is an access scope that must be enforced in both the application contract and the query adapter. The rule "there cannot be two active waitlist entries for the same learner and course" must be enforced atomically in the database because two requests can run concurrently.

## 3. Place the new rules in the Domain

The Domain describes validity conditions using data types and pure functions, without knowing HTTP statuses, ORMs, or message brokers:

~~~ts
// src/domain/waitlist-entry.ts
export type CourseWaitlistPolicy = Readonly<{
  courseId: string;
  tenantId: string;
  status: "OPEN" | "CLOSED";
  waitlistEnabled: boolean;
  capacity: number;
  enrolledCount: number;
}>;

export type WaitlistEntry = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  learnerId: string;
  status: "WAITING";
  joinedAt: Date;
}>;

export type WaitlistUnavailableReason =
  | "COURSE_CLOSED"
  | "WAITLIST_DISABLED"
  | "SEATS_AVAILABLE"
  | "TENANT_MISMATCH";

export type CreateWaitlistEntryResult =
  | { kind: "CREATED"; entry: WaitlistEntry }
  | { kind: "NOT_AVAILABLE"; reason: WaitlistUnavailableReason };

export function createWaitlistEntry(input: {
  policy: CourseWaitlistPolicy;
  tenantId: string;
  learnerId: string;
  entryId: string;
  joinedAt: Date;
}): CreateWaitlistEntryResult {
  const { policy } = input;

  if (policy.tenantId !== input.tenantId) {
    return { kind: "NOT_AVAILABLE", reason: "TENANT_MISMATCH" };
  }
  if (policy.status !== "OPEN") {
    return { kind: "NOT_AVAILABLE", reason: "COURSE_CLOSED" };
  }
  if (!policy.waitlistEnabled) {
    return { kind: "NOT_AVAILABLE", reason: "WAITLIST_DISABLED" };
  }
  if (policy.enrolledCount < policy.capacity) {
    return { kind: "NOT_AVAILABLE", reason: "SEATS_AVAILABLE" };
  }
  if (!input.learnerId || !input.entryId ||
      Number.isNaN(input.joinedAt.getTime())) {
    throw new Error("Invalid waitlist entry data");
  }

  return {
    kind: "CREATED",
    entry: {
      id: input.entryId,
      tenantId: input.tenantId,
      courseId: policy.courseId,
      learnerId: input.learnerId,
      status: "WAITING",
      joinedAt: new Date(input.joinedAt),
    },
  };
}
~~~

The example uses a result type that clearly distinguishes rejection reasons. In a real domain model, string errors can be replaced with project-conventional error types or value objects. A tenant mismatch case should typically be masked as not found at the public boundary; do not disclose the existence of a course belonging to another tenant.

Do not place these rules in a controller or SQL adapter. The adapter may filter data by tenant, but the Domain still guards the validity conditions of the waitlist.

## 4. Application owns the use case and ports

The Use Case orchestrates the flow: find an existing entry, read the course policy, ask the Domain to create an entry, and persist it according to the contract. Ports are defined in the language of the capability:

~~~ts
// src/application/join-course-waitlist-ports.ts
import type {
  CourseWaitlistPolicy,
  WaitlistEntry,
} from "../domain/waitlist-entry";

export interface WaitlistTransaction {
  findPolicy(input: {
    courseId: string;
    tenantId: string;
  }): Promise<CourseWaitlistPolicy | null>;

  findActive(input: {
    courseId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<WaitlistEntry | null>;

  insertIfAbsent(entry: WaitlistEntry): Promise<
    "INSERTED" | "ALREADY_EXISTS"
  >;
}

export interface WaitlistUnitOfWork {
  execute<T>(
    work: (transaction: WaitlistTransaction) => Promise<T>,
  ): Promise<T>;
}

export interface WaitlistIdGenerator {
  next(): string;
}

export interface Clock {
  now(): Date;
}
~~~

The `insertIfAbsent` contract has clear semantics: the operation must be atomic and return `ALREADY_EXISTS` if a waiting entry has already been created by another request. This is a critical condition; merely calling `findActive` followed by a separate insert cannot prevent race conditions.

Use Case:

~~~ts
// src/application/join-course-waitlist.ts
import { createWaitlistEntry } from "../domain/waitlist-entry";
import type {
  Clock,
  WaitlistUnitOfWork,
  WaitlistIdGenerator,
} from "./join-course-waitlist-ports";

export type JoinCourseWaitlistResult =
  | { kind: "JOINED"; entryId: string }
  | { kind: "ALREADY_WAITLISTED" }
  | { kind: "COURSE_NOT_FOUND" }
  | {
      kind: "NOT_AVAILABLE";
      reason:
        | "COURSE_CLOSED"
        | "WAITLIST_DISABLED"
        | "SEATS_AVAILABLE"
        | "TENANT_MISMATCH";
    };

export class JoinCourseWaitlist {
  constructor(
    private readonly unitOfWork: WaitlistUnitOfWork,
    private readonly ids: WaitlistIdGenerator,
    private readonly clock: Clock,
  ) {}

  async execute(input: {
    courseId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<JoinCourseWaitlistResult> {
    return this.unitOfWork.execute(async (tx) => {
      const existing = await tx.findActive(input);
      if (existing) return { kind: "ALREADY_WAITLISTED" };

      const policy = await tx.findPolicy({
        courseId: input.courseId,
        tenantId: input.tenantId,
      });
      if (!policy) return { kind: "COURSE_NOT_FOUND" };

      const creation = createWaitlistEntry({
        policy,
        tenantId: input.tenantId,
        learnerId: input.learnerId,
        entryId: this.ids.next(),
        joinedAt: this.clock.now(),
      });
      if (creation.kind === "NOT_AVAILABLE") return creation;

      const inserted = await tx.insertIfAbsent(creation.entry);
      if (inserted === "ALREADY_EXISTS") {
        return { kind: "ALREADY_WAITLISTED" };
      }
      return { kind: "JOINED", entryId: creation.entry.id };
    });
  }
}
~~~

The Use Case has no knowledge of table names, SQL statements, HTTP statuses, or how emails are sent. The input/output contracts belong to Application; the Domain decides the entry creation conditions; the store port expresses the uniqueness requirement for persistence.

## 5. Adapter guarantees uniqueness and translates the schema

The database adapter translates ports into queries. A unique index for waiting entries and an insert with conflict handling handle two concurrent requests:

~~~sql
CREATE UNIQUE INDEX uq_active_waitlist_entry
ON waitlist_entries (tenant_id, course_id, learner_id)
WHERE status = 'WAITING';
~~~

This is the storage policy for an active entry. If the product allows rejoining after leaving the waitlist, the partial unique index applies only to status `WAITING` so an older `CANCELLED` entry does not block a new join.

The adapter can use an equivalent PostgreSQL statement:

~~~sql
INSERT INTO waitlist_entries
  (id, tenant_id, course_id, learner_id, status, joined_at)
VALUES
  ($1, $2, $3, $4, 'WAITING', $5)
ON CONFLICT (tenant_id, course_id, learner_id)
  WHERE status = 'WAITING'
DO NOTHING
RETURNING id;
~~~

If a row is returned, the result is `INSERTED`; otherwise, an active entry already exists. Verify the syntax and conflict target against the actual database. Do not catch every unique constraint error and treat it as a duplicate; other constraint violations must still be propagated as appropriate adapter errors.

The seat availability policy and entry insertion must be evaluated within a clear consistency boundary. In this example, the Unit of Work runs the policy read, existing-entry check, and insert inside the same local transaction. The adapter should lock the course record when reading the policy, for example with `SELECT ... FOR UPDATE`; all flows that modify seat counts must also lock/update the same record or use an equivalent concurrency mechanism. Otherwise, a seat could be released while the use case reads a stale snapshot and still adds someone to the waitlist.

The adapter is also responsible for mapping rows into Domain models and keeping tenant scope in every query. Application must never receive ORM entities or provider responses directly.

A transaction adapter can execute in this order:

1. Start the transaction.
2. Look up an existing `WAITING` entry within the same tenant/course/learner scope.
3. If none exists, read the course policy by `courseId` and `tenantId`, locking the row according to the concurrency policy.
4. Check the Domain policy and insert with the unique constraint.
5. Commit; roll back if an error occurs.

The seat enrollment flow must also coordinate on the same row/lock or use an equivalent conditional update. If sharing a lock is not possible, clearly define the semantics when seat availability changes concurrently and recheck the condition inside the transaction before committing.

## 6. API adapter and composition root keep their proper responsibilities

The controller translates the request into the input contract, invokes the Use Case, and maps the result to the protocol:

~~~ts
import type { JoinCourseWaitlistResult } from
  "../../application/join-course-waitlist";

function toHttpResponse(result: JoinCourseWaitlistResult) {
  switch (result.kind) {
    case "JOINED":
      return {
        status: 201,
        body: { entryId: result.entryId, status: "WAITING" },
      };
    case "ALREADY_WAITLISTED":
      return { status: 200, body: { status: "WAITING" } };
    case "COURSE_NOT_FOUND":
      return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
    case "NOT_AVAILABLE":
      if (result.reason === "TENANT_MISMATCH") {
        return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
      }
      return {
        status: 409,
        body: { code: result.reason },
      };
  }
}
~~~

Mapping HTTP statuses is an adapter responsibility. Clients do not need to know ORM or Domain exception types. If the public contract should not disclose a tenant mismatch reason, the controller should map it to the agreed-upon safe response.

The composition root wires the implementations:

~~~ts
const joinCourseWaitlist = new JoinCourseWaitlist(
  new SqlWaitlistUnitOfWork(database),
  new UuidGenerator(),
  systemClock,
);
~~~

This is the only place that needs to know the Use Case is implemented with a specific SQL Unit of Work, UUID generator, and clock. When replacing the database, only the adapter/wiring changes as long as the Application contract preserves its semantics.

## 7. Testing Domain rules

Domain tests verify policies independently of databases and frameworks:

~~~ts
import { describe, it, expect } from "vitest";
import { createWaitlistEntry } from
  "../src/domain/waitlist-entry";
import type { CourseWaitlistPolicy } from
  "../src/domain/waitlist-entry";

const fullOpenCourse: CourseWaitlistPolicy = {
  courseId: "course-9",
  tenantId: "school-1",
  status: "OPEN" as const,
  waitlistEnabled: true,
  capacity: 20,
  enrolledCount: 20,
};

describe("createWaitlistEntry", () => {
  it("creates an entry when the course is full and the waitlist is enabled", () => {
    const result = createWaitlistEntry({
      policy: fullOpenCourse,
      tenantId: "school-1",
      learnerId: "learner-7",
      entryId: "wait-42",
      joinedAt: new Date("2026-12-10T08:00:00.000Z"),
    });

    expect(result.kind).toBe("CREATED");
    if (result.kind === "CREATED") {
      expect(result.entry.status).toBe("WAITING");
      expect(result.entry.courseId).toBe("course-9");
    }
  });

  it("rejects if the course still has seats available", () => {
    const result = createWaitlistEntry({
      policy: { ...fullOpenCourse, enrolledCount: 19 },
      tenantId: "school-1",
      learnerId: "learner-7",
      entryId: "wait-42",
      joinedAt: new Date("2026-12-10T08:00:00.000Z"),
    });

    expect(result).toEqual({
      kind: "NOT_AVAILABLE",
      reason: "SEATS_AVAILABLE",
    });
  });
});

it("prevents another tenant from using the course policy", () => {
  const result = createWaitlistEntry({
    policy: fullOpenCourse,
    tenantId: "another-school",
    learnerId: "learner-7",
    entryId: "wait-42",
    joinedAt: new Date("2026-12-10T08:00:00.000Z"),
  });

  expect(result).toEqual({
    kind: "NOT_AVAILABLE",
    reason: "TENANT_MISMATCH",
  });
});
~~~

Add tests for a closed course, disabled waitlist, tenant mismatch, and invalid date. These tests guard the policy that every adapter and Use Case must honor.

## 8. Testing the Application Use Case

Fake ports allow testing orchestration without a database:

~~~ts
import { it, expect, vi } from "vitest";
import { JoinCourseWaitlist } from
  "../src/application/join-course-waitlist";
import type {
  WaitlistTransaction,
  WaitlistUnitOfWork,
} from "../src/application/join-course-waitlist-ports";
import type { CourseWaitlistPolicy } from
  "../src/domain/waitlist-entry";

const fullOpenCourse: CourseWaitlistPolicy = {
  courseId: "course-9",
  tenantId: "school-1",
  status: "OPEN",
  waitlistEnabled: true,
  capacity: 20,
  enrolledCount: 20,
};

function makeWaitlistUnitOfWork(
  overrides: Partial<WaitlistTransaction> = {},
): { transaction: WaitlistTransaction; unitOfWork: WaitlistUnitOfWork } {
  const transaction: WaitlistTransaction = {
    findActive: vi.fn().mockResolvedValue(null),
    findPolicy: vi.fn().mockResolvedValue(fullOpenCourse),
    insertIfAbsent: vi.fn().mockResolvedValue("INSERTED"),
    ...overrides,
  };
  const unitOfWork: WaitlistUnitOfWork = {
    execute<T>(work: (tx: WaitlistTransaction) => Promise<T>) {
      return work(transaction);
    },
  };
  return { transaction, unitOfWork };
}

it("creates an entry and returns JOINED when persistence succeeds", async () => {
  const { transaction, unitOfWork } = makeWaitlistUnitOfWork();
  const useCase = new JoinCourseWaitlist(
    unitOfWork,
    { next: () => "wait-42" },
    { now: () => new Date("2026-12-10T08:00:00.000Z") },
  );

  const result = await useCase.execute({
    courseId: "course-9",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result).toEqual({ kind: "JOINED", entryId: "wait-42" });
  expect(transaction.insertIfAbsent).toHaveBeenCalledTimes(1);
});

it("does not write when the learner already has a waiting entry", async () => {
  const { transaction, unitOfWork } = makeWaitlistUnitOfWork({
    findActive: vi.fn().mockResolvedValue({
      id: "wait-existing",
      tenantId: "school-1",
      courseId: "course-9",
      learnerId: "learner-7",
      status: "WAITING",
      joinedAt: new Date("2026-12-10T08:00:00.000Z"),
    }),
  });
  const useCase = new JoinCourseWaitlist(
    unitOfWork,
    { next: () => "unused" },
    { now: () => new Date("2026-12-10T08:00:00.000Z") },
  );

  const result = await useCase.execute({
    courseId: "course-9",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result).toEqual({ kind: "ALREADY_WAITLISTED" });
  expect(transaction.findPolicy).not.toHaveBeenCalled();
  expect(transaction.insertIfAbsent).not.toHaveBeenCalled();
});

it("returns ALREADY_WAITLISTED if another request wins the insert race", async () => {
  const { transaction, unitOfWork } = makeWaitlistUnitOfWork({
    insertIfAbsent: vi.fn().mockResolvedValue("ALREADY_EXISTS"),
  });
  const useCase = new JoinCourseWaitlist(
    unitOfWork,
    { next: () => "wait-racing-request" },
    { now: () => new Date("2026-12-10T08:00:00.000Z") },
  );

  const result = await useCase.execute({
    courseId: "course-9",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result).toEqual({ kind: "ALREADY_WAITLISTED" });
  expect(transaction.insertIfAbsent).toHaveBeenCalledTimes(1);
});
~~~

Additional tests should check `COURSE_NOT_FOUND`, each `NOT_AVAILABLE` reason, and the case where `insertIfAbsent` returns `ALREADY_EXISTS` due to two racing requests. The last test proves that the Use Case handles conflict outcomes according to the contract, but it does not replace an integration test for the real unique index.

## 9. Contract and integration tests for the adapter

The store adapter must satisfy the same contract regardless of whether the implementation uses PostgreSQL, SQL Server, or another database:

- `findActive` only finds an entry matching the exact tenant/course/learner and currently in an active state.
- `insertIfAbsent` creates at most one waiting entry for the same business key tuple.
- Duplicates are returned as `ALREADY_EXISTS`; unrelated database errors are still raised as errors.
- Mapping preserves the ID, status, and timestamp.

Integration tests should run two concurrent inserts with the same tenant, course, and learner:

~~~ts
import { it, expect } from "vitest";
import {
  unitOfWork,
  testDb,
  waitlistEntry,
} from "./fixtures/waitlist-database";

it("allows only one insert to succeed when two requests run concurrently", async () => {
  const [first, second] = await Promise.all([
    unitOfWork.execute((tx) => tx.insertIfAbsent(waitlistEntry("wait-1"))),
    unitOfWork.execute((tx) => tx.insertIfAbsent(waitlistEntry("wait-2"))),
  ]);

  expect([first, second].filter((value) => value === "INSERTED"))
    .toHaveLength(1);
  expect([first, second].filter(
    (value) => value === "ALREADY_EXISTS",
  )).toHaveLength(1);
  expect(await testDb.waitlistEntry.count({
    where: {
      tenantId: "school-1",
      courseId: "course-9",
      learnerId: "learner-7",
      status: "WAITING",
    },
  })).toBe(1);
});
~~~

Tests must run against a test database with the real unique index. A fake store cannot prove atomicity under concurrency.

## 10. Extending further without creating a monolithic Use Case

When the product adds "leave waitlist," that is a different capability from "join waitlist." You can create `LeaveCourseWaitlist` with appropriate input/output models and ports while reusing Domain transitions if they share invariants. Do not add a boolean mode flag to `JoinCourseWaitlist` to turn one Use Case into multiple unrelated behaviors.

When a notification needs to be sent upon joining, Application can record an event through an outbox in the same transaction as the waitlist entry. An adapter worker sends the email after commit. Do not call an email provider directly inside the Domain or keep a database transaction open while waiting on the network.

Each time you extend the system, ask:

1. Is this a distinct capability/actor goal?
2. Which rules belong in the Domain and can be reused?
3. Does the Application contract need to change, or should only a new port be added?
4. Which adapter is responsible for mapping and side effects?
5. Are there invariants or consistency boundaries that require a transaction?
6. Which tests prove the new behavior works and existing behavior is unbroken?

## 11. Common pitfalls

- **Putting policy in controllers:** different entry points may apply different rules.
- **Letting ORM models act as Domain Entities:** schema changes leak into business logic.
- **Adding methods to a generic service for every feature:** the service ends up owning every policy.
- **Designing ports around technology:** Application ends up knowing vendor queries or responses.
- **Only checking for duplicates before inserting:** two concurrent requests can still create two records.
- **Swallowing every unique/database error as a duplicate:** hides other data errors.
- **Sending notifications before commit:** can report success even if the transaction rolls back.
- **Changing public responses unintentionally:** existing clients break when a new capability is added.
- **Testing Use Cases only with fakes:** fails to catch broken adapter queries or missing constraints.

## 12. Review checklist

- [ ] The new Use Case describes a clear capability and outcome.
- [ ] Domain owns rules/invariants without importing frameworks.
- [ ] Application owns input/output contracts and required ports.
- [ ] Ports are named after capabilities, not copied from ORM/provider APIs.
- [ ] Adapters translate schemas, protocols, and external errors.
- [ ] Tenant/actor scope is enforced in queries and contracts.
- [ ] Concurrency invariants are protected by appropriate constraints/transactions.
- [ ] The composition root is where implementations are wired.
- [ ] Unit tests cover policy and orchestration.
- [ ] Integration tests verify constraints, transactions, and race conditions.
- [ ] API contracts do not expose persistence models or internal fields.
- [ ] Side effects outside the database run after commit via an appropriate workflow/outbox.

## 13. Hands-on exercise

A platform currently only allows course enrollment when seats are available. Add a waitlist feature for when a course is full.

**Requirements:**

1. Write a specification of the actor, input, outcomes, and ineligibility reasons.
2. Place the policy "course is open, waitlist is enabled, and full" in the Domain.
3. Design the `JoinCourseWaitlist` input/output contracts and ports.
4. Write an adapter that persists entries with a unique constraint on tenant/course/learner.
5. Map results to HTTP responses in the controller.
6. Wire the Use Case in the composition root.
7. Write Domain tests and Use Case tests for success, duplicate, course closed, and seats available.
8. Write an integration test for two concurrent inserts.
9. Propose how to add notifications via an outbox without making the Domain depend on an email provider.

**Self-assessment hints:** rules are enforced in the Domain; Application orchestrates through clear contracts; adapters handle persistence and HTTP; the database protects uniqueness under concurrency. Adding the use case does not force controllers or legacy services to know ORM details.

## 14. Summary

Adding a new use case is safe when each boundary continues to own its proper responsibility: Domain holds rules, Application holds orchestration and contracts, adapters hold technology details, and the composition root holds wiring. Design around actor capabilities, reuse genuinely shared invariants, and avoid creating generic abstractions just to group code together.

A new use case needs tests at multiple levels: Domain tests for policy, Application tests for orchestration, adapter contract/integration tests for persistence and concurrency, and API tests for the public contract. When ownership is clear and invariants are protected in the right places, the system can extend behavior without blurring dependency direction or existing contracts.
