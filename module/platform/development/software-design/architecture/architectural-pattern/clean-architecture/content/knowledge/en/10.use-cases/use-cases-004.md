# Separating Application Orchestration from Domain Calculations and Invariants

## 1. The Problem: Is the Use Case Orchestrating or Making Business Decisions?

Suppose a learner enrolls in a course with a listed tuition of **350,000 VND** and a **15%** discount program. The application must find the course, verify account standing, fetch the applicable promotion, calculate the amount due, create the enrollment, and persist the result.

If a single `register()` method simultaneously calls APIs, computes discounts, checks state transitions, saves via Prisma, and directly returns HTTP 201/409, every change to tuition rules, SDKs, or UI can force edits to the same class. Even testing a simple arithmetic formula might require mocking HTTP and a database.

In **Clean Architecture**, we separate two kinds of decisions:

- **Application/Use Case Orchestration:** handles *which steps run, in what order, which contracts are called, and how the application result is returned*. For example: fetch course data → fetch learner standing → check rules → calculate tuition → request saving the enrollment.
- **Domain Calculations and Invariants:** decide *what is valid or how business values are computed*. For example: closed courses cannot accept enrollments; discount rate must be between 0% and 100%; tuition must be non-negative; an already-confirmed enrollment cannot be confirmed again.

An **invariant** is a business condition that must always hold across key model states or moments. Invariants can be enforced in Entities, Value Objects, or Domain Services. **Application orchestration** should never become the sole guardian of those conditions.

### Learning Outcomes

After this lesson, learners will be able to:

1. Identify orchestration logic, domain calculations, and invariants within the same workflow.
2. Move entity-bound rules into Entities and cross-fact calculations into Domain policies/services where appropriate.
3. Write Use Cases that orchestrate through **input/output boundaries** and **outbound ports**.
4. Understand source-code dependency direction among Use Cases, Domain, adapters, and the composition root under the **Dependency Rule**.
5. Write I/O-free unit tests for Domain, Use Case unit tests with fake ports, and integration tests for persistence guarantees.

## 2. Three Questions to Classify Any Piece of Code

| Question | If the Answer Is… | Usually Belongs To |
| --- | --- | --- |
| **Is this rule true regardless of where the user comes from or which database is used?** | "Course must be open", "discount must be valid" | Entity, Value Object, Domain service/policy |
| **Is this a decision about the workflow to fulfill a user goal?** | "Load course then check eligibility before writing" | Application Use Case |
| **Is this an implementation detail using specific technology?** | "Call REST", "query Prisma", "pick HTTP status" | Adapter, framework/driver, composition root |

A practical classification for the enrollment feature:

| Behavior | Owning Layer | Reason |
| --- | --- | --- |
| Verify request contains both student and course IDs | HTTP adapter for syntax; Application protects use case contract | Input contract must be valid before processing |
| Find course by ID | Application calls `CourseCatalog` port | Data-fetching step needed to achieve the goal |
| Decide whether a closed course permits enrollment | Domain policy/Entity | Rule does not depend on transport or UI |
| Fetch approved discount rate for student | Application via `PromotionSource` port | Needs external facts, not the calculation itself |
| Calculate 15% off tuition | Domain policy | Formula and rounding rules belong to business policy |
| Create Enrollment in `PENDING` state | Domain Entity | Initial state and Entity invariants |
| Choose when to invoke enrollment persistence | Application Use Case | Workflow sequencing and coordination point |
| Execute insert and enforce unique constraint | Persistence adapter/database | Consistency enforcement mechanism |
| Convert result to HTTP 201/409 | HTTP presenter/controller | Delivery channel detail |

**Not every `if` statement is Domain logic.** Application can still branch on "not found," use case execution permissions, step ordering, or orchestration policy. What to avoid is letting Application **redefine** core formulas or invariants.

## 3. The Dependency Rule and Where Domain Calculations Live

In the diagram below, an arrow **A → B** means **source code A depends on types or contracts in B**. It does not depict runtime call direction.

~~~mermaid
flowchart TB
  subgraph OUT["Outer Layer: Adapters and Frameworks"]
    ROOT["Composition Root"]
    HTTP["HTTP Controller"]
    DB["Prisma Course / Enrollment Adapters"]
    API["Student / Promotion API Adapters"]
  end
  subgraph APP["Application: Use Cases"]
    UC["EnrollLearner"]
    PORTS["CourseCatalog / StudentDirectory / PromotionSource / EnrollmentWriter ports"]
    CLOCK["Clock / IdGenerator ports"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering"]
    ELIGIBILITY["EnrollmentEligibility"]
    TUITION["TuitionPolicy"]
    ENTITY["Enrollment"]
  end
  ROOT --> HTTP
  ROOT --> DB
  ROOT --> API
  ROOT --> UC
  HTTP --> UC
  DB --> PORTS
  API --> PORTS
  UC --> PORTS
  UC --> CLOCK
  UC --> COURSE
  UC --> ELIGIBILITY
  UC --> TUITION
  UC --> ENTITY
  PORTS --> COURSE
  PORTS --> ENTITY
  ELIGIBILITY --> COURSE
~~~

**Dependency Rule:** Domain imports neither Application, HTTP controllers, Prisma, nor SDKs; Application imports no concrete adapters. Adapters depend on the inner ports they implement. The composition root knows concrete implementations in order to wire them together.

At runtime, `EnrollLearner` calls `EnrollmentWriter.createIfAbsent()`; the object receiving that call is an injected Prisma adapter. The **runtime call flow** crosses outward, while the Use Case's **import dependencies** stop at Application ports. This is **Dependency Inversion** in practice.

## 4. Business Scenario: Course Enrollment with Tuition Discount

Suppose a learning platform has these requirements:

1. A learner may enroll only if their account is **active** and the course is **open for enrollment**.
2. Tuition is stored in **integer Vietnamese Dong (VND)**; floating-point numbers must not be used for fractional currency.
3. Promotions have a rate from **0 to 10,000 basis points**; 10,000 basis points = 100%, 1,500 basis points = 15%.
4. Discount amount is rounded to the nearest VND, rounding half up on exact `.5` VND; amount due is non-negative.
5. Each `(studentId, courseId)` pair may have **only one enrollment**.
6. A new enrollment starts in `PENDING`; only `PENDING` may transition to `CONFIRMED`.

The discount rate must never come directly from a learner-supplied payload; the use case reads it from an authoritative promotion source. If that source is unavailable, the adapter reports an integration error; the system must not silently default to 0% unless policy allows it.

**Use Case Input:** `studentId`, `courseId`. **Output:** creation outcome (enrollment ID, amount due) or existing status. HTTP responses, UI layouts, SQL, and vendor endpoints remain outside the inner policy core.

### 4.1. Separating Responsibilities Before Coding

| Component | What It Decides | What It Must Not Know |
| --- | --- | --- |
| `CourseOffering` | Identity, open status, valid listed tuition | How records are fetched with Prisma |
| `EnrollmentEligibility` | Whether a course and student standing allow enrollment | HTTP endpoint supplying standing |
| `TuitionPolicy` | Formula, rate bounds, and tuition rounding | Campaign or promotion source |
| `Enrollment` | Initial state, valid amount, state transitions | Enrollment table structure |
| `EnrollLearner` | Order of loading facts, evaluating policy, creating and saving | SQL and SDK responses |
| `EnrollmentWriter` | Contract to persist at most one enrollment | How database enforces uniqueness |
| `PrismaEnrollmentWriter` | Write query, unique constraint, ORM error mapping | How tuition discounts are calculated |

## 5. Domain: Calculations and Invariants in the Inner Layer

The examples below use plain TypeScript with no web framework or ORM. Files under `domain/*` can be imported and tested directly.

### 5.1. Course Entity and Eligibility Policy

~~~ts
// src/domain/course-offering.ts
export type StudentStanding = "ACTIVE" | "INACTIVE";

export type DomainErrorCode =
  | "INVALID_COURSE"
  | "INVALID_DISCOUNT"
  | "INVALID_ENROLLMENT"
  | "COURSE_CLOSED"
  | "STUDENT_INACTIVE"
  | "INVALID_TRANSITION";

export class DomainError extends Error {
  constructor(public readonly code: DomainErrorCode) {
    super(code);
    this.name = "DomainError";
  }
}

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly tuitionVnd: number,
    public readonly registrationOpen: boolean,
  ) {
    if (
      typeof id !== "string" || !id.trim() ||
      !Number.isSafeInteger(tuitionVnd) || tuitionVnd < 0
    ) {
      throw new DomainError("INVALID_COURSE");
    }
  }

  assertRegistrationOpen(): void {
    if (!this.registrationOpen) {
      throw new DomainError("COURSE_CLOSED");
    }
  }
}

// src/domain/enrollment-eligibility.ts
import {
  CourseOffering,
  DomainError,
  type StudentStanding,
} from "./course-offering";

export class EnrollmentEligibility {
  assertCanEnroll(
    course: CourseOffering,
    studentStanding: StudentStanding,
  ): void {
    course.assertRegistrationOpen();
    if (studentStanding !== "ACTIVE") {
      throw new DomainError("STUDENT_INACTIVE");
    }
  }
}
~~~

`CourseOffering` owns the open-registration rule. `EnrollmentEligibility` combines course facts and student standing to evaluate enrollment eligibility; it **receives** standing already normalized by an adapter rather than calling a student profile API. In small projects, this combined policy can be a pure domain function rather than requiring a class.

**Note:** `ACTIVE` and `INACTIVE` are statuses defined by the domain contract. If an external service returns `SUSPENDED`, `UNKNOWN`, or an invalid response, the adapter and policy owner must agree on how to map it. Do not automatically turn network failures into `INACTIVE`.

### 5.2. Domain Policy for Calculating Tuition

~~~ts
// src/domain/tuition-policy.ts
import { DomainError } from "./course-offering";

export type TuitionQuote = Readonly<{
  baseVnd: number;
  discountVnd: number;
  amountDueVnd: number;
}>;

export class TuitionPolicy {
  quote(baseVnd: number, discountBps: number): TuitionQuote {
    if (!Number.isSafeInteger(baseVnd) || baseVnd < 0) {
      throw new DomainError("INVALID_COURSE");
    }
    if (
      !Number.isInteger(discountBps) ||
      discountBps < 0 ||
      discountBps > 10_000
    ) {
      throw new DomainError("INVALID_DISCOUNT");
    }

    // BigInt avoids intermediate precision loss when multiplying money by rate.
    // +5000 before dividing by 10000: round half up for non-negative integers.
    const discountVnd = Number(
      (BigInt(baseVnd) * BigInt(discountBps) + 5_000n) / 10_000n,
    );
    return {
      baseVnd,
      discountVnd,
      amountDueVnd: baseVnd - discountVnd,
    };
  }
}
~~~

For a 350,000 VND course and 1,500 basis points, the result is **52,500 VND discount** and **297,500 VND amount due**. The formula belongs in Domain because even if the UI or database changes, learners must still be billed by the same policy.

`BigInt` is used here for exact integer arithmetic in TypeScript/JavaScript. The example requires a runtime/target supporting ES2020 or higher. In production, you can wrap amounts in a `Money` Value Object, use an appropriate decimal library, or extend rules for currencies and taxes; what matters is that **rounding rules are defined and tested in Domain**.

### 5.3. Entity Enforcing State-Transition Invariants

~~~ts
// src/domain/enrollment.ts
import { DomainError } from "./course-offering";

export type EnrollmentStatus = "PENDING" | "CONFIRMED";
export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  amountDueVnd: number;
  status: EnrollmentStatus;
  createdAtIso: string;
}>;

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static begin(input: {
    id: string;
    studentId: string;
    courseId: string;
    amountDueVnd: number;
    now: Date;
  }): Enrollment {
    if (
      typeof input.id !== "string" || !input.id.trim() ||
      typeof input.studentId !== "string" || !input.studentId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim() ||
      !Number.isSafeInteger(input.amountDueVnd) ||
      input.amountDueVnd < 0 ||
      !(input.now instanceof Date) ||
      Number.isNaN(input.now.getTime())
    ) {
      throw new DomainError("INVALID_ENROLLMENT");
    }

    return new Enrollment({
      id: input.id,
      studentId: input.studentId,
      courseId: input.courseId,
      amountDueVnd: input.amountDueVnd,
      status: "PENDING",
      createdAtIso: input.now.toISOString(),
    });
  }

  confirm(): Enrollment {
    if (this.data.status !== "PENDING") {
      throw new DomainError("INVALID_TRANSITION");
    }
    return new Enrollment({ ...this.data, status: "CONFIRMED" });
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

This Entity prevents calling `confirm()` twice on an already-`CONFIRMED` instance. It encapsulates internal immutable data and returns a new instance after business behavior. Application code does not need to check `if (status === "PENDING")` and mutate a `status` field manually.

**Limitation of this example:** `begin()` creates a new enrollment, while reconstituting saved data requires a dedicated `restore()` method that also validates invariants. Never instantiate an Entity from a raw ORM row by bypassing its constructor or mutating private fields. In the Application section below, the use case only creates new enrollments, so `restore()` is not needed yet.

## 6. Application: The Use Case Orchestrates These Components

The Use Case accepts an **input DTO**, gathers facts via ports, invokes Domain policies, and returns an **output DTO**. Ports belong to Application and describe what the use case needs without exposing databases or external APIs.

### 6.1. Declaring Outbound Ports

~~~ts
// src/application/ports.ts
import type { CourseOffering, StudentStanding } from "../domain/course-offering";
import type { Enrollment } from "../domain/enrollment";

export interface CourseCatalog {
  findById(courseId: string): Promise<CourseOffering | null>;
}

export interface StudentDirectory {
  getStanding(studentId: string): Promise<StudentStanding>;
}

export interface PromotionSource {
  // Value already resolved from an authoritative policy source.
  getDiscountBps(studentId: string, courseId: string): Promise<number>;
}

export interface EnrollmentWriter {
  // Atomic guarantee: at most one record per (studentId, courseId).
  createIfAbsent(
    enrollment: Enrollment,
  ): Promise<"CREATED" | "ALREADY_ENROLLED">;
}

export interface Clock {
  now(): Date;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
~~~

`PromotionSource` only returns the rate resolved by an authoritative source; **TuitionPolicy** decides how to compute amounts and validate rate bounds. When the promotion source moves from a database table to a partner API, the use case contract remains unchanged if business meaning stays the same.

### 6.2. The Use Case Orchestrates Without Computing Tuition Itself

~~~ts
// src/application/enroll-learner.ts
import { Enrollment } from "../domain/enrollment";
import { EnrollmentEligibility } from "../domain/enrollment-eligibility";
import { TuitionPolicy } from "../domain/tuition-policy";
import type {
  CourseCatalog, StudentDirectory, PromotionSource,
  EnrollmentWriter, Clock, EnrollmentIdGenerator,
} from "./ports";

export type EnrollLearnerInput = {
  studentId: string;
  courseId: string;
};

export type EnrollLearnerOutput =
  | { outcome: "CREATED"; enrollmentId: string; amountDueVnd: number }
  | { outcome: "ALREADY_ENROLLED" };

export class ApplicationError extends Error {
  constructor(public readonly code: "INVALID_INPUT" | "COURSE_NOT_FOUND") {
    super(code);
  }
}

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly students: StudentDirectory,
    private readonly promotions: PromotionSource,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator,
    private readonly eligibility: EnrollmentEligibility,
    private readonly tuition: TuitionPolicy,
  ) {}

  async execute(input: EnrollLearnerInput): Promise<EnrollLearnerOutput> {
    if (
      typeof input?.studentId !== "string" || !input.studentId.trim() ||
      typeof input?.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new ApplicationError("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new ApplicationError("COURSE_NOT_FOUND");

    const standing = await this.students.getStanding(input.studentId);
    this.eligibility.assertCanEnroll(course, standing);

    const discountBps = await this.promotions.getDiscountBps(
      input.studentId, course.id,
    );
    const quote = this.tuition.quote(course.tuitionVnd, discountBps);

    const enrollment = Enrollment.begin({
      id: this.ids.nextId(),
      studentId: input.studentId,
      courseId: course.id,
      amountDueVnd: quote.amountDueVnd,
      now: this.clock.now(),
    });

    const persisted = await this.enrollments.createIfAbsent(enrollment);
    if (persisted === "ALREADY_ENROLLED") {
      return { outcome: "ALREADY_ENROLLED" };
    }

    return {
      outcome: "CREATED",
      enrollmentId: enrollment.snapshot().id,
      amountDueVnd: quote.amountDueVnd,
    };
  }
}
~~~

What the Use Case **decides**:

1. Accept and guard the input contract at the application boundary.
2. Read the course; if missing, raise an error meaningful to the use case.
3. Fetch student standing and ask Domain to verify eligibility.
4. Fetch resolved promotion rate and ask Domain to quote tuition.
5. Construct the Entity with valid data and request persistence via an atomic contract.
6. Map persistence outcome into an application business outcome.

What the Use Case **does not decide**: the formula `350000 * 15 / 100`, what makes a course open, how `PENDING` transitions to `CONFIRMED`, the SQL `INSERT`, promotion API endpoints, or HTTP statuses.

Using constructor injection lets the Use Case receive required dependencies instead of creating `PrismaClient`, HTTP clients, or clocks itself. **Dependency Injection** is the mechanism for passing dependencies; **Dependency Inversion** is the principle that source-code dependencies point inward toward inner abstractions.

### 6.3. Application Still Has Its Own Policy

Do not go to the extreme of claiming a Use Case may only contain sequential calls with zero conditionals. Decisions such as "turn a missing course into `COURSE_NOT_FOUND`," "step call ordering," "return `ALREADY_ENROLLED` instead of duplicating," or "coordinate an approval step" can be **application policy**.

The boundary to keep clear is **rules of business concepts** versus **the sequence to achieve a user goal**. If tuition calculation is used across multiple use cases (enrollment, price preview, renewal), the formula belongs in Domain so three inconsistent versions do not appear. If a step serves only the enrollment workflow, it can live in the Use Case.

## 7. Adapters and the Composition Root Keep Technical Details Outside

### 7.1. Inbound HTTP Adapter

The HTTP controller translates framework data into an input DTO and maps outcomes to HTTP responses. Here is an Express illustration:

~~~ts
// src/adapters/http/enroll-controller.ts
import type { Request, Response, NextFunction } from "express";
import type { EnrollLearner } from "../../application/enroll-learner";

export function enrollController(useCase: EnrollLearner) {
  return async (req: Request, res: Response, next: NextFunction) => {
    try {
      const result = await useCase.execute({
        studentId: req.body?.studentId,
        courseId: req.body?.courseId,
      });
      if (result.outcome === "CREATED") {
        res.status(201).json(result);
      } else {
        res.status(200).json(result);
      }
    } catch (error) {
      next(error);
    }
  };
}
~~~

Error middleware at the HTTP layer can map `INVALID_INPUT` to 400, `COURSE_NOT_FOUND` to 404, or `COURSE_CLOSED` to a code matching the API contract. Entities and Use Cases never import `Request`, `Response`, or return HTTP status codes.

`ALREADY_ENROLLED` could be represented as HTTP 200, 409, or another mechanism depending on the chosen **API contract**; this snippet picks 200 to illustrate an idempotent repeatable operation that creates no duplicate. There is no single HTTP mapping applicable to every product.

### 7.2. Outbound Persistence Adapter

Suppose the Prisma schema defines an enrollment model with fields `id`, `studentId`, `courseId`, `status`, `amountDueVnd`, and `createdAt`, and the database has a **unique constraint** on `(studentId, courseId)`. The adapter maps Domain snapshots to ORM rows and fulfills the write contract.

~~~ts
// src/adapters/db/prisma-enrollment-writer.ts
import { Prisma } from "@prisma/client";
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../../domain/enrollment";
import type { EnrollmentWriter } from "../../application/ports";

function isEnrollmentPairUniqueError(error: unknown): boolean {
  if (
    !(error instanceof Prisma.PrismaClientKnownRequestError) ||
    error.code !== "P2002"
  ) return false;

  // Illustrates providers returning both column names in meta.target.
  const target = error.meta?.target;
  return Array.isArray(target) &&
    ["studentId", "courseId"].every((name) => target.includes(name));
}

export class PrismaEnrollmentWriter implements EnrollmentWriter {
  constructor(private readonly db: PrismaClient) {}

  async createIfAbsent(
    enrollment: Enrollment,
  ): Promise<"CREATED" | "ALREADY_ENROLLED"> {
    const data = enrollment.snapshot();
    try {
      await this.db.enrollment.create({
        data: {
          id: data.id,
          studentId: data.studentId,
          courseId: data.courseId,
          status: data.status,
          amountDueVnd: data.amountDueVnd,
          createdAt: new Date(data.createdAtIso),
        },
      });
      return "CREATED";
    } catch (error) {
      if (isEnrollmentPairUniqueError(error)) return "ALREADY_ENROLLED";
      throw error;
    }
  }
}
~~~

Details of `P2002` and `meta.target` depend on Prisma and the database driver. The example specifically handles cases where `target` identifies the **student/course pair**; if a provider reports constraints by constraint name instead, the adapter must match the real schema accurately. Never convert **every** unique error (such as a duplicate `id`) into `ALREADY_ENROLLED`.

**Responsibilities are cleanly separated:** Application owns the meaning "a student cannot enroll twice in the same course"; the repository port demands unique persistence; the adapter and database enforce that constraint. Domain Entities check invariants inside a single instance, whereas system-wide uniqueness requires a consistency mechanism in persistence.

### 7.3. Composition Root

~~~ts
// src/bootstrap/main.ts — wiring illustration, imports and middleware omitted
const prisma = new PrismaClient();

const useCase = new EnrollLearner(
  new PrismaCourseCatalog(prisma),
  new HttpStudentDirectory(studentApiClient),
  new HttpPromotionSource(promotionApiClient),
  new PrismaEnrollmentWriter(prisma),
  { now: () => new Date() },
  { nextId: () => crypto.randomUUID() },
  new EnrollmentEligibility(),
  new TuitionPolicy(),
);

app.post("/enrollments", enrollController(useCase));
// Bootstrap manages connection lifecycles, config, and shutdown.
~~~

This snippet simply shows assembly. `PrismaCourseCatalog`, `HttpStudentDirectory`, and `HttpPromotionSource` are adapters implementing ports declared in Application. When swapping ORMs or partner APIs, update adapters and the composition root; Domain remains unaware of technology names.

## 8. Two Counter-Examples and How to Refactor Them

### 8.1. "Fat Use Case": Orchestration Mixed with Calculations

~~~ts
// WRONG responsibility placement (intentionally abbreviated):
async function enroll(input: {
  studentId: string;
  courseId: string;
  discount: number;
}) {
  const course = await prisma.course.findUnique({
    where: { id: input.courseId },
  });
  if (!course?.open) throw new Error("COURSE_CLOSED");
  const amount = Math.round(course.tuitionVnd * (1 - input.discount));
  await prisma.enrollment.create({
    data: { studentId: input.studentId, courseId: input.courseId, amount },
  });
  return { httpStatus: 201 };
}
~~~

Risks:

- The Use Case is coupled to Prisma and HTTP, violating dependency direction.
- The discount formula sits in Application, easily drifting from other use cases.
- The discount rate comes from the client, vulnerable to tampering if not resolved from an authoritative source.
- Floating-point numbers and rounding lack an explicit business contract.
- Status checking, tuition calculation, and persistence are tangled; unit testing policy is difficult.

**How to fix:** Application fetches the course, student standing, and promotion via ports; Domain decides eligibility and calculates tuition; Entity protects status; adapter persists data; HTTP presenter chooses how to respond.

### 8.2. "Omniscient Active Record": Entity Self-Orchestrating

~~~ts
// WRONG example: Domain imports infrastructure and self-orchestrates.
class Enrollment {
  async activate(prisma: PrismaClient, studentApi: StudentSdk) {
    const standing = await studentApi.fetchStatus(this.studentId);
    if (standing !== "ACTIVE") throw new Error("STUDENT_INACTIVE");
    await prisma.enrollment.update({
      where: { id: this.id },
      data: { status: "CONFIRMED" },
    });
  }
}
~~~

The Entity now knows SDKs, ORMs, and query sequences, even though "transitioning `PENDING` to `CONFIRMED`" is an invariant expressible independently. **How to fix:** Use Case gathers facts via ports and asks the Domain Entity to transition state; the repository adapter saves the outcome. Domain never creates connections, sessions, or HTTP clients.

### 8.3. Moving Responsibilities Without Creating Fake Layers

If a calculation is simply `gross - discount` yet still contains important rounding policy, a pure Domain function can replace a `TuitionPolicy` class. If an Entity already owns all relevant data and calculations, prefer methods on the Entity or Value Object. Only create a Domain service when a business behavior does not naturally belong to a single Entity or Value Object.

## 9. Unit Tests Proving the Boundaries

Clean separation lets you test **policies** without launching a database or HTTP server, while testing **orchestration** with fake ports. Examples below use Vitest.

### 9.1. Testing Domain Calculations and Invariants

~~~ts
import { describe, expect, it } from "vitest";
import { TuitionPolicy } from "../src/domain/tuition-policy";
import { Enrollment } from "../src/domain/enrollment";
import { DomainError } from "../src/domain/course-offering";

describe("Domain", () => {
  it("calculates tuition for 350,000 VND with 15% discount", () => {
    const quote = new TuitionPolicy().quote(350_000, 1_500);
    expect(quote).toEqual({
      baseVnd: 350_000,
      discountVnd: 52_500,
      amountDueVnd: 297_500,
    });
  });

  it("rejects out-of-range discounts", () => {
    expect(() => new TuitionPolicy().quote(350_000, 10_001))
      .toThrow(DomainError);
  });

  it("prevents confirming an Enrollment a second time", () => {
    const pending = Enrollment.begin({
      id: "enr-1",
      studentId: "student-1",
      courseId: "course-1",
      amountDueVnd: 297_500,
      now: new Date("2026-01-15T10:00:00.000Z"),
    });
    const confirmed = pending.confirm();
    expect(pending.snapshot().status).toBe("PENDING");
    expect(confirmed.snapshot().status).toBe("CONFIRMED");
    expect(() => confirmed.confirm()).toThrow(DomainError);
  });
});
~~~

These tests need no fake repositories, DI frameworks, or SDKs. If the formula lived in an HTTP controller, checking discount math would require spinning up a UI/transport layer unrelated to arithmetic.

### 9.2. Testing the Use Case with Fake Ports

~~~ts
import { it, expect } from "vitest";
import { EnrollLearner } from "../src/application/enroll-learner";
import { EnrollmentEligibility } from "../src/domain/enrollment-eligibility";
import { TuitionPolicy } from "../src/domain/tuition-policy";
import { CourseOffering } from "../src/domain/course-offering";
import type { Enrollment } from "../src/domain/enrollment";

it("orchestrates successfully and saves Domain-calculated amount", async () => {
  const stored: Enrollment[] = [];
  const useCase = new EnrollLearner(
    { findById: async () => new CourseOffering("course-1", 350_000, true) },
    { getStanding: async () => "ACTIVE" },
    { getDiscountBps: async () => 1_500 },
    {
      createIfAbsent: async (enrollment) => {
        stored.push(enrollment);
        return "CREATED";
      },
    },
    { now: () => new Date("2026-01-15T10:00:00.000Z") },
    { nextId: () => "enr-1" },
    new EnrollmentEligibility(),
    new TuitionPolicy(),
  );

  const output = await useCase.execute({
    studentId: "student-1",
    courseId: "course-1",
  });
  expect(output).toEqual({
    outcome: "CREATED",
    enrollmentId: "enr-1",
    amountDueVnd: 297_500,
  });
  expect(stored[0]?.snapshot().amountDueVnd).toBe(297_500);
});
~~~

Additional tests should cover missing course, closed course, inactive student, invalid discount rate, `ALREADY_ENROLLED`, promotion source errors, and repository failures. When Domain throws an error, verify that **the write port is never invoked**. When infrastructure times out, ensure errors are never translated into "student inactive" or arbitrarily zeroed discounts.

### 9.3. Integration Tests Protect Guarantees at Infrastructure Boundaries

Fake repositories only simulate contracts; they do not prove the database executes transactions properly. Integration/contract tests are needed to confirm:

- Only one enrollment exists per `(studentId, courseId)` even under two concurrent requests.
- The adapter maps only unique violations on the right business key pair to `ALREADY_ENROLLED`.
- Saved amounts and timestamps match the data produced by Domain.
- Profile and promotion APIs are mapped accurately; timeouts or malformed JSON are never interpreted as valid data.
- When policies or underlying snapshots change mid-enrollment, the application's consistency mechanism satisfies agreed requirements.

**Three complementary test levels:** Domain tests protect calculations/invariants, Application tests protect sequence and outcomes, and Integration tests protect contracts between the core and real infrastructure.

## 10. Orchestrating Transactions and Cross-Record Invariants

Placing invariants in Domain does not automatically solve **race conditions**. If two concurrent requests both check "not yet enrolled" and both write, both may create records unless the database has an appropriate constraint. That is why the example uses `createIfAbsent()` with an **atomic contract** and unique constraint.

Similarly, if a course has limited seats, two requests reading the same remaining seat count and writing concurrently can exceed capacity. Domain can assert "enrollments must not exceed capacity," but Application must define **transaction boundaries** and adapters/databases must supply safe updates (transactions with proper isolation, locking, or atomic conditional updates).

Other scenarios requiring clear separation of responsibilities:

| Scenario | Domain Policy | Application Orchestration | Infrastructure Mechanism |
| --- | --- | --- | --- |
| Duplicate enrollment | One student cannot have two enrollments in one course | Return existing or create new | Unique constraint and error mapping |
| Capacity full | Enrollments cannot exceed limit | Check/reserve seat in a consistent flow | Transaction, locking/conditional update |
| Price changes during enrollment | How effective price is determined | Lock in pricing timestamp and quote version | Versioning, optimistic concurrency |
| Payment after creating enrollment | Valid states and state transitions | Orchestrate payment request, receive outcome, finalize | Payment adapter, idempotency, outbox if needed |
| Post-commit notifications | When notifications are required by business | Request notification dispatch and recover on failure | Queue/outbox, retries, delivery adapter |

Do not inject `Prisma.TransactionClient` into Domain to achieve atomicity; express transactional needs in Application contracts or use cases, then implement the mechanism in adapters. Domain enforces rules **on the consistent facts provided**, while infrastructure enforces consistency when actors execute concurrently.

## 11. Use Case Review Checklist

- [ ] Use case name reflects a clear **application goal**, e.g., `EnrollLearner`.
- [ ] Inputs and outputs use application types, not `Request`, `Response`, or ORM models.
- [ ] Use Case performs orchestration and workflow branching; contains no duplicated business formulas.
- [ ] Entities/Value Objects/Domain policies guard invariants, rounding rules, and state transitions.
- [ ] All external data sources and I/O actions go through inner-owned ports.
- [ ] Use Case imports no controllers, ORM clients, database schemas, SDKs, or framework DI tokens.
- [ ] Adapters translate technical data/behaviors into application contracts; integration errors are never confused with business states.
- [ ] Composition root is where implementations are instantiated and wired.
- [ ] Atomicity, transaction, and concurrency requirements are documented in contracts and verified by integration tests.
- [ ] Independent Domain unit tests, fake-port Application unit tests, and adapter integration tests exist.

## 12. Practice Exercise

An existing `EnrollmentService` class currently:

1. Accepts an Express Request directly.
2. Queries Prisma for the course and discount rate.
3. Computes price via `tuition - tuition * discountPercent / 100`.
4. Rejects students with inactive standing.
5. Updates the enrollment record and sets status `CONFIRMED`.
6. Returns HTTP 201 or 409.

**Tasks:**

1. Split each line of responsibility into **orchestration**, **Domain calculation**, **Domain invariant**, or **adapter detail**.
2. Design a pure `TuitionPolicy`, choose a rounding rule, and write three boundary unit tests (0%, 100%, invalid rate).
3. Design an `Enrollment` Entity with statuses, transition behaviors, and meaningful Domain errors.
4. Define inputs/outputs of `EnrollLearner`, along with required ports for fetching courses, student standing, discount rates, and saving enrollments.
5. Draw the `A → B` import graph under the Dependency Rule; explain why the Prisma adapter depends on the port while the Use Case does not depend on the Prisma adapter.
6. Write a fake unit test verifying that when a course is closed, no save command is invoked.
7. Explain how to prevent duplicate enrollments or exceeding capacity under two concurrent requests, and why Domain unit tests alone are insufficient.

**Self-assessment hints:** If you switch HTTP to CLI, tuition calculations and state transitions remain unchanged. If rounding formulas change, the Domain policy changes and Domain unit tests detect it. If the system adds a pre-payment approval step, the Use Case may need re-orchestration. If Prisma is swapped for another driver, primarily adapters and the composition root change; Domain invariants must never be altered merely to fit a new schema.

## 13. Takeaways

**Use Cases** organize actions to fulfill application goals; **Domain** defines and protects calculations, invariants, and business decisions; **Adapters/Infrastructure** implement HTTP, queries, SDK integrations, and technical details. Boundaries are preserved via inner-owned ports and the Dependency Rule pointing source-code dependencies toward more stable policies.

A good design lets you swap UIs, databases, or vendors without rewriting business formulas; meanwhile, when business policies change, you can pinpoint the exact Entity or Domain policy to modify and retest. That is the practical purpose of **separating orchestration from domain calculations and invariants** in Clean Architecture.
