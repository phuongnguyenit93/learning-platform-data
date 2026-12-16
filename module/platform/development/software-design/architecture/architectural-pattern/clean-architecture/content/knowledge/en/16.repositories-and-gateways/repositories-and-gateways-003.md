# Placing Interfaces at the Consumer and Implementations in Infrastructure Adapters

## 1. The Problem: Who Should Own Repository and Gateway Contracts?

Suppose a learning platform needs to implement an **enroll in course** Use Case. The workflow must read course information, fetch a learner's standing from another service, and write a new enrollment to the database. A quick implementation often has the Use Case call Prisma Client and an HTTP SDK directly:

~~~ts
// WRONG: Use Case depends directly on technology.
import { PrismaClient } from "@prisma/client";
import { StudentDirectorySdk } from "some-student-sdk";

export class EnrollLearner {
  constructor(
    private readonly db: PrismaClient,
    private readonly directory: StudentDirectorySdk,
  ) {}

  async execute(courseId: string, learnerId: string) {
    const course = await this.db.courseOffering.findUnique({
      where: { id: courseId },
    });
    const student = await this.directory.getStudent(learnerId);
    // Check conditions and call ORM directly to persist enrollment.
  }
}
~~~

When switching from Prisma to another storage mechanism or changing the student information provider, you are forced to edit the class containing the business workflow. Moreover, testing the Use Case requires setting up SDKs, a database, or mocks coupled to technical details.

**Clean Architecture** solves this with the **Dependency Rule**: source-code dependencies point toward the parts containing more stable policies. Because the Use Case is **the consumer needing** read/write capabilities and external data access, **the interface must be defined on the consumer side** (typically Application), while **the concrete implementation is placed in an infrastructure adapter**. The adapter imports and implements that contract, not the other way around.

Core principle:

> **The consumer decides what it needs. The technical provider decides how to fulfill it.**

After this lesson, learners will be able to:

1. Distinguish **Repository**, **Gateway**, **port/interface**, **adapter**, and **composition root**.
2. Explain why an interface placed in the wrong package can still violate the Dependency Rule.
3. Design contracts in the Use Case's language instead of database or SDK APIs.
4. Implement a Prisma Repository Adapter and an HTTP Gateway Adapter outside Application.
5. Verify errors, consistency, idempotency, tenant scoping, and implementation substitutability.
6. Write unit tests with fake ports, integration/contract tests for adapters, and verify the import graph.

## 2. Repository, Gateway, and Port Are Not the Same Concept

| Concept | Responsibility | Example |
| --- | --- | --- |
| **Port** | A boundary contract owned by the party needing a capability | `CourseCatalog`, `LearnerStandingGateway` |
| **Repository** | Retrieves and persists business models or aggregates per application needs | Find `CourseOffering` by ID; keep enrollments unique |
| **Gateway** | Abstracts interaction with an external system/service | Fetch learner standing from an account-management service |
| **Adapter** | Concrete implementation satisfying a port and translating data across the boundary | `PrismaCourseCatalog`, `HttpLearnerStandingGateway` |
| **Composition root** | Wires implementations into the objects that use them | Instantiate Prisma Client, HTTP client, and `EnrollLearner` |

**A Repository does not have to use SQL**, and a Gateway does not have to use HTTP. A Repository might use in-memory storage or a remote storage service; a Gateway might call RPC or a message bus. Naming should reflect its role to the Use Case, not prescribe a technology.

What they share is that **Repository/Gateway interfaces are outbound ports** when Application needs to read, write, or communicate with the outside world. Neither should expose connections, transaction objects, HTTP Responses, or internal SDK types to the Use Case.

### 2.1. A Port Differs from an Implementation

For example, Application needs:

~~~ts
export interface CourseCatalog {
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseOffering | null>;
}
~~~

It does not need to know that outside there exist classes like `PrismaCourseCatalog`, `SqlCourseCatalog`, or `FakeCourseCatalog`. Those classes are **implementations** satisfying the same contract.

Note: a TypeScript interface only describes **compile-time shape**; it does not automatically create tenant checks, transactions, or retry mechanisms. Contract semantics must be clearly documented and tested on real adapters.

## 3. Where Does "At the Consumer" Mean?

"Placing the interface at the consumer" should not be misunderstood as putting it in the same directory as every controller or copying interfaces into any random place labeled `core`. **The consumer** is the inner part containing the needs and policies to be protected.

In a typical layout:

~~~text
src/
├── domain/
│   ├── course-offering.ts
│   └── enrollment.ts
├── application/
│   ├── enroll-learner.ts
│   └── ports.ts                 <-- Contracts needed by the Use Case
├── adapters/
│   ├── db/
│   │   ├── prisma-course-catalog.ts
│   │   └── prisma-enrollment-store.ts
│   ├── external/
│   │   └── http-learner-standing-gateway.ts
│   └── http/
│       └── enrollment-controller.ts
└── bootstrap/
    └── main.ts                 <-- Composition root
~~~

- **Domain** holds Entities, Value Objects, invariants, and core policies.
- **Application** holds Use Cases and interfaces for the capabilities they need from outside.
- **Infrastructure Adapters** implement interfaces, translate data, and know concrete libraries.
- **Bootstrap** wires components, supplies configuration/credentials, and manages connection lifecycles.

In some systems, a **Domain service** genuinely needs an abstraction in domain vocabulary, such as an exchange-rate policy lookup. In that case Domain can own the corresponding contract if the dependency is needed for a Domain policy and carries no technical details. However, **do not mechanically push every Repository into Domain** if only Use Cases need them to orchestrate I/O.

### 3.1. An Interface Placed in Infrastructure Is Still a Wrong Dependency

~~~ts
// WRONG: Application imports a contract from an outer-layer package.
import type {
  EnrollmentRepository,
} from "../infrastructure/database/enrollment-repository";

export class EnrollLearner {
  constructor(private readonly repo: EnrollmentRepository) {}
}
~~~

Even though `EnrollmentRepository` is a TypeScript interface, Application still imports a package owned by Infrastructure. If the infrastructure package is removed or replaced, Application must change its imports. Using **`import type`** does not eliminate the architectural dependency at the source/compile level.

The right design places the interface in **`application/ports`** or an **inner package** owned by the consumer, and lets the implementation import that interface:

~~~ts
// src/application/ports.ts
export interface EnrollmentStore {
  reserveIfAbsent(enrollment: Enrollment): Promise<ReservationResult>;
}

// src/adapters/db/prisma-enrollment-store.ts
import type { EnrollmentStore } from "../../application/ports";
export class PrismaEnrollmentStore implements EnrollmentStore {
  // Implemented with Prisma, residing outside Application.
}
~~~

## 4. Dependency Inversion Diagram

**Convention:** A -> B means **source code A depends on B**, not the runtime call order when the program executes.

~~~mermaid
flowchart TB
  subgraph OUT["Outer layer: Adapters / Frameworks"]
    HTTP["HTTP Controller"]
    PRISMA_C["PrismaCourseCatalog"]
    PRISMA_E["PrismaEnrollmentStore"]
    STUDENT_HTTP["HttpLearnerStandingGateway"]
    ROOT["Composition Root"]
    ORM["Prisma / Database"]
    REMOTE["Student Directory HTTP API"]
  end
  subgraph APPLICATION["Application: Use Cases + outbound ports"]
    USE["EnrollLearner"]
    CPORT["CourseCatalog interface"]
    EPORT["EnrollmentStore interface"]
    GPORT["LearnerStandingGateway interface"]
    TIME["Clock / IdGenerator interfaces"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering Entity"]
    ENROLLMENT["Enrollment Entity"]
    POLICY["EnrollmentPolicy"]
    STANDING["LearnerStanding type"]
  end
  HTTP --> USE
  USE --> CPORT
  USE --> EPORT
  USE --> GPORT
  USE --> TIME
  USE --> POLICY
  USE --> ENROLLMENT
  CPORT --> COURSE
  EPORT --> ENROLLMENT
  GPORT --> STANDING
  POLICY --> COURSE
  POLICY --> STANDING
  PRISMA_C --> CPORT
  PRISMA_C --> ORM
  PRISMA_E --> EPORT
  PRISMA_E --> ORM
  STUDENT_HTTP --> GPORT
  STUDENT_HTTP --> REMOTE
  ROOT --> HTTP
  ROOT --> USE
  ROOT --> PRISMA_C
  ROOT --> PRISMA_E
  ROOT --> STUDENT_HTTP
~~~

A common point of confusion: the Use Case **calls** methods on the Repository/Gateway at runtime and the adapter actually performs I/O. Yet the Use Case **does not import** any concrete implementation; it only knows the contract. That is the **Dependency Inversion Principle**, which enables adherence to the **Dependency Rule**.

**There is no such thing as the database "depending at runtime" on Domain.** The diagram describes **source-code references**, not the database engine instantiating Domain objects itself. The adapter is where records are transformed into inner models.

## 5. Designing Contracts Around Use Case Needs

An interface should not be a thin wrapper renaming Prisma Client. Start from the business goal.

### 5.1. What Must a Proper Contract Answer?

| Design question | Example for the enrollment Use Case |
| --- | --- |
| Which data actually needs to be fetched? | `CourseOffering` within the learner's tenant |
| Which write operation is needed? | Create an `Enrollment` if one does not yet exist |
| Which outcomes are meaningful? | `CREATED` or `ALREADY_EXISTS` with `enrollmentId` |
| What does "not found" mean? | `null` at the read port; Use Case decides the error |
| Which consistency guarantee is needed? | No two enrollments for the same tenant/learner/course |
| How should integration failures be represented? | `DependencyUnavailable`, never returning HTTP 503 from the port |
| Is data partitioned by user/tenant? | Yes; queries must receive `tenantId` from trusted context |
| What information must not leak? | ORM rows, SQL, connection strings, HTTP access tokens |

### 5.2. Avoid Interfaces That Merely Mirror Technical CRUD

~~~ts
// Easily makes Use Cases depend on database concepts more than necessary.
interface GenericRepository<T> {
  findMany(where: Record<string, unknown>): Promise<T[]>;
  update(where: unknown, data: unknown): Promise<void>;
  rawQuery(sql: string): Promise<unknown>;
}
~~~

A `GenericRepository` can be useful for simple CRUD if it genuinely leaks no technology, but methods like **`rawQuery`, `where`, `include`, `transactionClient`** usually indicate the interface reflects the ORM's needs rather than the Use Case's.

For critical business flows, prefer **narrow, meaningful contracts**:

~~~ts
interface EnrollmentStore {
  reserveIfAbsent(
    enrollment: Enrollment,
  ): Promise<ReservationResult>;
}
~~~

The name `reserveIfAbsent` expresses the "do not create duplicates" intent far more clearly than a `save` command with unspecified semantics. The contract can specify the uniqueness condition and expected outcome under concurrent calls.

### 5.3. Interface Segregation and Reusability

You do not have to create **differently named yet identical** repository interfaces for every Use Case. Use cases sharing the same need and semantics can share a stable interface. Conversely, an `EnrollmentRepository` interface with 30 query/report/CRUD methods can force multiple Use Cases to depend on operations they do not need.

Choose granularity based on **independent reasons for needs to change**, rather than chasing "more interfaces equals cleaner". A reporting query may need a **separate read model/port** instead of pulling every SQL aggregation into the enrollment-creation repository.

## 6. Running Example: Enrolling in a Course with an External Student Service

Assumed rules:

1. Each `CourseOffering` belongs to a tenant and has an enrollment-open status.
2. Only learners with status **`ACTIVE`** may enroll.
3. Learner standing is provided by an external Student Directory; error responses or timeouts **must not default to `ACTIVE`**.
4. Do not create two Enrollments for the same **`tenantId + learnerId + courseId`** triple.
5. A new Enrollment starts in **`PENDING`** status using the injected server time.
6. Actor and tenant come from a verified authentication boundary, not self-declared client JSON.

The example chooses Repositories to read/write application-owned data and a Gateway to query the external Student Directory. The focus is **interface and implementation placement**: Domain enforces invariants, Use Case orchestrates, Adapters perform I/O.

## 7. Domain: Policies Know Nothing of Prisma or HTTP

### 7.1. `CourseOffering` and `EnrollmentPolicy`

~~~ts
// src/domain/course-offering.ts
export type LearnerStanding = "ACTIVE" | "SUSPENDED";

export type EnrollmentDomainErrorCode =
  | "INVALID_COURSE"
  | "COURSE_CLOSED"
  | "LEARNER_INELIGIBLE"
  | "INVALID_ENROLLMENT";

export class EnrollmentDomainError extends Error {
  constructor(public readonly code: EnrollmentDomainErrorCode) {
    super(code);
    this.name = "EnrollmentDomainError";
  }
}

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    private readonly registrationOpen: boolean,
  ) {
    if (
      typeof id !== "string" || !id.trim() ||
      typeof tenantId !== "string" || !tenantId.trim()
    ) {
      throw new EnrollmentDomainError("INVALID_COURSE");
    }
  }

  assertRegistrationOpen(): void {
    if (!this.registrationOpen) {
      throw new EnrollmentDomainError("COURSE_CLOSED");
    }
  }
}

export class EnrollmentPolicy {
  assertCanEnroll(
    course: CourseOffering,
    standing: LearnerStanding,
  ): void {
    course.assertRegistrationOpen();
    if (standing !== "ACTIVE") {
      throw new EnrollmentDomainError("LEARNER_INELIGIBLE");
    }
  }
}
~~~

`CourseOffering` holds the open/closed rule of the course itself. `EnrollmentPolicy` combines course facts and learner standing to make a decision. **The policy receives normalized status values** rather than calling an HTTP client.

If the system has `VERIFIED`, `ON_HOLD`, or `EXPELLED` statuses, determine what they mean and update the domain model accordingly. Never map unknown statuses to `ACTIVE` just to "make it work".

### 7.2. `Enrollment` Entity

~~~ts
// src/domain/enrollment.ts
import { EnrollmentDomainError } from "./course-offering";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: "PENDING";
  createdAtIso: string;
}>;

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static create(input: {
    id: string;
    tenantId: string;
    learnerId: string;
    courseId: string;
    now: Date;
  }): Enrollment {
    if (
      typeof input.id !== "string" || !input.id.trim() ||
      typeof input.tenantId !== "string" || !input.tenantId.trim() ||
      typeof input.learnerId !== "string" || !input.learnerId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim() ||
      !(input.now instanceof Date) ||
      Number.isNaN(input.now.getTime())
    ) {
      throw new EnrollmentDomainError("INVALID_ENROLLMENT");
    }

    return new Enrollment({
      id: input.id,
      tenantId: input.tenantId,
      learnerId: input.learnerId,
      courseId: input.courseId,
      status: "PENDING",
      createdAtIso: input.now.toISOString(),
    });
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

The Entity imports no Prisma types, SQL drivers, URLs, SDKs, DI frameworks, or HTTP Requests. The example only illustrates **creating a new enrollment**. If reloading an `Enrollment` is needed, design a `restore` factory that checks invariants; never bypass the constructor to mutate private fields from the ORM.

## 8. Application Owns the Repository/Gateway Interfaces

### 8.1. Declaring Outbound Ports

~~~ts
// src/application/ports.ts
import type {
  CourseOffering,
  LearnerStanding,
} from "../domain/course-offering";
import type { Enrollment } from "../domain/enrollment";

export interface CourseCatalog {
  // Never returns a course belonging to another tenant.
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseOffering | null>;
}

export type ReservationResult = Readonly<{
  outcome: "CREATED" | "ALREADY_EXISTS";
  enrollmentId: string;
}>;

export interface EnrollmentStore {
  /**
   * Creates an Enrollment if none exists for the triple
   * (tenantId, learnerId, courseId); guaranteed atomic.
   * If already present, returns existing ID without creating a second record.
   */
  reserveIfAbsent(enrollment: Enrollment): Promise<ReservationResult>;
}

export interface LearnerStandingGateway {
  /**
   * null means learner does not exist / is not visible.
   * Connection/timeout errors must not become null or ACTIVE.
   */
  getStanding(input: Readonly<{
    learnerId: string;
    tenantId: string;
  }>): Promise<LearnerStanding | null>;
}

export interface Clock {
  now(): Date;
}

export interface EnrollmentIdGenerator {
  nextEnrollmentId(): string;
}

export class DependencyUnavailable extends Error {
  constructor() {
    super("DEPENDENCY_UNAVAILABLE");
  }
}
~~~

**Why are these interfaces in Application?** The `EnrollLearner` Use Case is the party needing to read courses, fetch learner standing, and persist enrollments. It determines the signatures and operational meanings. Neither the Prisma adapter nor the HTTP adapter **may own** the contracts that the Use Case must import to operate.

**Why separate `CourseCatalog`, `EnrollmentStore`, and `LearnerStandingGateway`?** These are three capabilities with different reasons to change. `CourseCatalog` and `EnrollmentStore` are fulfilled by persistence adapters; `LearnerStandingGateway` is fulfilled by an external-service adapter. Both are outbound ports, yet their technical scopes differ.

**`Clock` and `EnrollmentIdGenerator`** are also outbound abstractions when Application needs a controllable time source and ID generator in tests. In very small applications, they can be injected functions instead of interface classes, as long as Domain is not forced to depend on a framework.

### 8.2. Describing Contracts Beyond TypeScript

| Port | Contract to guarantee | What must not leak into Application |
| --- | --- | --- |
| `CourseCatalog` | Reads by `courseId` and `tenantId`, returns `null` if out of scope | Prisma select/include, SQL rows |
| `EnrollmentStore` | Atomic creation, no duplicate triple, returns newly created or existing ID | Unique constraint error codes, transaction client |
| `LearnerStandingGateway` | Normalized standing, distinguishes non-existent from system unavailable | HTTP 404/503, raw JSON, access tokens |
| `Clock` | Time following an explicit convention | Framework scheduler APIs |
| `EnrollmentIdGenerator` | Generates IDs with required format and uniqueness scope | Specific UUID library implementation |

An interface containing only methods and data types **is insufficient**. If another backend implements `reserveIfAbsent` with two non-atomic **SELECT -> INSERT** statements, it violates the contract even though TypeScript reports it implements the interface.

## 9. Use Case Uses Only Inner Interfaces

~~~ts
// src/application/enroll-learner.ts
import {
  EnrollmentPolicy,
} from "../domain/course-offering";
import { Enrollment } from "../domain/enrollment";
import type {
  CourseCatalog,
  EnrollmentStore,
  LearnerStandingGateway,
  Clock,
  EnrollmentIdGenerator,
  ReservationResult,
} from "./ports";

export type EnrollLearnerInput = Readonly<{
  actor: Readonly<{
    learnerId: string;
    tenantId: string;
  }>;
  courseId: string;
}>;

export class EnrollmentApplicationError extends Error {
  constructor(
    public readonly code: "INVALID_INPUT" |
      "COURSE_NOT_FOUND" | "LEARNER_NOT_FOUND",
  ) {
    super(code);
  }
}

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly standings: LearnerStandingGateway,
    private readonly enrollments: EnrollmentStore,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator,
    private readonly policy: EnrollmentPolicy,
  ) {}

  async execute(input: EnrollLearnerInput): Promise<ReservationResult> {
    if (
      !input || !input.actor ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new EnrollmentApplicationError("INVALID_INPUT");
    }

    const course = await this.courses.findForTenant(
      input.courseId,
      input.actor.tenantId,
    );
    if (!course || course.tenantId !== input.actor.tenantId) {
      throw new EnrollmentApplicationError("COURSE_NOT_FOUND");
    }

    const standing = await this.standings.getStanding({
      learnerId: input.actor.learnerId,
      tenantId: input.actor.tenantId,
    });
    if (standing === null) {
      throw new EnrollmentApplicationError("LEARNER_NOT_FOUND");
    }

    this.policy.assertCanEnroll(course, standing);
    const enrollment = Enrollment.create({
      id: this.ids.nextEnrollmentId(),
      tenantId: input.actor.tenantId,
      learnerId: input.actor.learnerId,
      courseId: course.id,
      now: this.clock.now(),
    });

    return this.enrollments.reserveIfAbsent(enrollment);
  }
}
~~~

**Look at the imports:** the Use Case only knows Domain and the ports in Application. It does not import Prisma, an HTTP client, connections, Express Controller, or a dependency injection framework.

The Use Case decides **the order: gather facts -> evaluate policy -> create Entity -> request persistence**. Domain decides whether the course is open and the learner is eligible. Adapters decide how to fetch data/persist.

The example assumes **the actor has been authenticated** by an inbound authentication boundary and the use case only allows enrolling the actor themselves. If a workflow allows staff to enroll on a learner's behalf, an explicit authorization policy is needed rather than letting clients swap `learnerId` in the request body.

**Product-level alignment needed:** the Use Case above checks eligibility before returning `ALREADY_EXISTS`; once the course closes, a repeated call may return `COURSE_CLOSED` instead of the existing enrollment. If business requirements dictate that retries always return the existing record even if the course status changes, design a separate lookup/recovery path or place checks in the appropriate order. Do not let retry behavior be an accidental side effect of port call ordering.

## 10. Persistence Adapters: Implementing Repositories with Prisma

Adapters sit in the outer layer. They may import Prisma and Application interfaces, but must not push `PrismaClient` or ORM records into the Use Case.

### 10.1. `PrismaCourseCatalog`

Assume the schema has a `courseOffering` model with fields **`id`, `tenantId`, `registrationOpen`**.

~~~ts
// src/adapters/db/prisma-course-catalog.ts
import type { PrismaClient } from "@prisma/client";
import { CourseOffering } from "../../domain/course-offering";
import type { CourseCatalog } from "../../application/ports";

export class PrismaCourseCatalog implements CourseCatalog {
  constructor(private readonly db: PrismaClient) {}

  async findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseOffering | null> {
    const row = await this.db.courseOffering.findFirst({
      where: { id: courseId, tenantId },
      select: {
        id: true,
        tenantId: true,
        registrationOpen: true,
      },
    });
    if (!row) return null;

    return new CourseOffering(
      row.id,
      row.tenantId,
      row.registrationOpen,
    );
  }
}
~~~

**Why query by `tenantId` as well?** A syntactically valid course ID does not prove the actor is permitted to view or enroll in that course. The adapter applies **tenant scoping** in the query and returns `null` when out of scope; Application re-checks `tenantId` on the Domain object as defense in depth.

**Why map explicitly?** An ORM row may contain administrative columns, internal timestamps, or tokens. Selecting a minimal projection ensures Domain only receives suitable data and does not couple to the database layout.

### 10.2. `PrismaEnrollmentStore` and Uniqueness

Assume the database has a **unique constraint** on the triple `(tenantId, learnerId, courseId)`. When two concurrent requests create an enrollment, one operation can succeed; the other must return an outcome equivalent to **`ALREADY_EXISTS`** without creating a second row.

~~~ts
// src/adapters/db/prisma-enrollment-store.ts
import { Prisma } from "@prisma/client";
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../../domain/enrollment";
import type {
  EnrollmentStore,
  ReservationResult,
} from "../../application/ports";

function isBusinessKeyConflict(error: unknown): boolean {
  if (
    !(error instanceof Prisma.PrismaClientKnownRequestError) ||
    error.code !== "P2002"
  ) return false;

  // Illustrates provider returning column names in meta.target.
  const target = error.meta?.target;
  return Array.isArray(target) && target.length === 3 &&
    ["tenantId", "learnerId", "courseId"].every(
      (field) => target.includes(field),
    );
}

export class PrismaEnrollmentStore implements EnrollmentStore {
  constructor(private readonly db: PrismaClient) {}

  async reserveIfAbsent(
    enrollment: Enrollment,
  ): Promise<ReservationResult> {
    const data = enrollment.snapshot();
    try {
      await this.db.enrollment.create({
        data: {
          id: data.id,
          tenantId: data.tenantId,
          learnerId: data.learnerId,
          courseId: data.courseId,
          status: data.status,
          createdAt: new Date(data.createdAtIso),
        },
      });
      return { outcome: "CREATED", enrollmentId: data.id };
    } catch (error) {
      if (!isBusinessKeyConflict(error)) throw error;

      const existing = await this.db.enrollment.findFirst({
        where: {
          tenantId: data.tenantId,
          learnerId: data.learnerId,
          courseId: data.courseId,
        },
        select: { id: true },
      });
      if (!existing) {
        throw new Error("RESERVATION_CONFLICT_UNRESOLVED");
      }
      return {
        outcome: "ALREADY_EXISTS",
        enrollmentId: existing.id,
      };
    }
  }
}
~~~

**What must be understood correctly about this example:**

- Model names, Prisma schema, and unique index are **illustrative assumptions**. Verify the real schema before using.
- Some providers report the constraint name as a string instead of an array of column names. `isBusinessKeyConflict` must be adapted to the provider; **do not** treat every `P2002` error as "already enrolled", because it could be another unique ID collision.
- Returning a duplicate-triple result depends on a real DB unique constraint. Checking in the application and then running `INSERT` without atomic protection is insufficient.
- If the conflicting record is deleted before the re-read step, the adapter needs a retry/transaction strategy per contract; the example **does not silently assume** the record definitely still exists.
- Returning the existing ID is a **contract decision**. Some systems need to check status or apply a separate re-enrollment policy before returning an outcome.

**Do not make the Domain Entity open transactions itself.** When a transaction across multiple operations is needed, Application defines the appropriate consistency capability/semantics; the adapter and database implement transactions/isolation/locking. Details like `Prisma.TransactionClient` must not appear in Domain.

## 11. Gateway Adapter: Implementing the External Service Call Contract

Suppose the Student Directory has an HTTP endpoint returning JSON:

~~~json
{
  "standing": "ACTIVE"
}
~~~

The Gateway must convert external API data into **`LearnerStanding`** that Domain understands. It must also distinguish **non-existent learner** from **unreachable service**. HTTP errors, timeouts, or malformed JSON must never automatically turn into `ACTIVE` or `SUSPENDED`.

~~~ts
// src/adapters/external/http-learner-standing-gateway.ts
import { z } from "zod";
import type {
  LearnerStandingGateway,
} from "../../application/ports";
import { DependencyUnavailable } from "../../application/ports";
import type { LearnerStanding } from "../../domain/course-offering";

const UpstreamStandingSchema = z.object({
  standing: z.enum(["ACTIVE", "SUSPENDED"]),
}).strict();

export class HttpLearnerStandingGateway
  implements LearnerStandingGateway {
  constructor(
    private readonly baseUrl: URL,
    private readonly serviceToken: string,
  ) {}

  async getStanding(input: {
    learnerId: string;
    tenantId: string;
  }): Promise<LearnerStanding | null> {
    const path = "learners/" +
      encodeURIComponent(input.learnerId) + "/standing";
    const url = new URL(path, this.baseUrl);

    try {
      const response = await fetch(url, {
        method: "GET",
        headers: {
          Authorization: "Bearer " + this.serviceToken,
          "X-Tenant-Id": input.tenantId,
        },
        signal: AbortSignal.timeout(3000),
      });

      if (response.status === 404) return null;
      if (!response.ok) throw new DependencyUnavailable();

      const raw: unknown = await response.json();
      const result = UpstreamStandingSchema.safeParse(raw);
      if (!result.success) throw new DependencyUnavailable();

      return result.data.standing;
    } catch (error) {
      if (error instanceof DependencyUnavailable) throw error;
      // Network, timeout, parse error: never default learner to eligible.
      throw new DependencyUnavailable();
    }
  }
}
~~~

The example uses **`fetch`, `AbortSignal.timeout`, and `Zod`** in the adapter, assuming the runtime supports those APIs. The endpoint, authentication mechanism, and tenant-partition header are illustrative only and do not represent a specific vendor.

**Rules for real integrations:**

1. Base URL and token must come from **validated** configuration at the composition root, never constructing target URLs from arbitrary client input.
2. The upstream service must **authenticate the service token and enforce real tenant scoping**; a header named `X-Tenant-Id` alone does not guarantee authorization.
3. Response JSON must be validated at runtime; TypeScript type assertions are not enough to trust network data.
4. Timeouts, retries, and circuit breakers must respect the Use Case's time budget. Never retry infinitely.
5. Do not log tokens, authentication headers, or unnecessary personal data.
6. Upstream status codes must be mapped according to **agreed API semantics**. Only treat 404 as "learner does not exist" if the upstream contract explicitly specifies it.

If the Student Directory switches to gRPC, `HttpLearnerStandingGateway` is replaced by a new adapter implementing **the same `LearnerStandingGateway`** when the business contract stays unchanged. The Use Case and Domain still do not need to know the protocol changed.

## 12. Composition Root Wires All Implementations Together

The outer part is allowed to know concrete classes to instantiate objects and inject them. Abbreviated bootstrap example:

~~~ts
// src/bootstrap/main.ts (wiring illustration, imports omitted)
const prisma = new PrismaClient();
const studentServiceUrl = new URL(
  "https://student-directory.example/api/",
);
const token = loadRequiredSecret("STUDENT_DIRECTORY_TOKEN");

const enrollLearner = new EnrollLearner(
  new PrismaCourseCatalog(prisma),
  new HttpLearnerStandingGateway(studentServiceUrl, token),
  new PrismaEnrollmentStore(prisma),
  { now: () => new Date() },
  { nextEnrollmentId: () => crypto.randomUUID() },
  new EnrollmentPolicy(),
);

app.post(
  "/enrollments",
  verifiedAuthMiddleware,
  enrollLearnerController(enrollLearner),
);

// Bootstrap manages shutdown and closes the Prisma connection.
~~~

`loadRequiredSecret`, `verifiedAuthMiddleware`, and `enrollLearnerController` represent configuration and inbound adapters outside the example's scope. In real deployment, verify tokens/sessions, validate input DTOs, and pass the verified actor into the Use Case.

**Dependency Injection** is the mechanism of passing concrete instances into a constructor. **Dependency Inversion** is the principle determining source-code reference direction. Having a DI container does not automatically mean adhering to Clean Architecture if Application still imports the Prisma implementation.

In a project using NestJS or another DI framework, decorators and provider tokens should reside in the outer layer or an appropriate composition root. Application still only needs the inner interfaces/contracts.

## 13. Errors and Guarantees Across Boundaries

A good contract does not merely declare signatures—it classifies failures to avoid turning infrastructure states into wrong business decisions.

| Situation | Meaning | Where handled |
| --- | --- | --- |
| `CourseCatalog` returns `null` | Course does not exist within tenant scope | Use Case raises `COURSE_NOT_FOUND` |
| Student Directory returns `SUSPENDED` | Learner is ineligible | Domain policy decides `LEARNER_INELIGIBLE` |
| Student Directory returns 404 per contract | Learner does not exist / not visible | Gateway returns `null`; Use Case raises `LEARNER_NOT_FOUND` |
| Student Directory times out / 503 / malformed JSON | Cannot obtain reliable data | Gateway throws `DependencyUnavailable`; outer layer maps to 503 |
| `EnrollmentStore` creates successfully | New enrollment recorded | Adapter returns `CREATED` |
| `EnrollmentStore` hits unique conflict on triple | Business enrollment already exists | Adapter queries and returns `ALREADY_EXISTS` |
| `EnrollmentStore` hits another technical ID collision | Not "already enrolled" | Adapter must not swallow the error |
| Database failure or uncertain post-commit outcome | Write state may be unknown | Requires key-based reconciliation/retry and operational observability |

### 13.1. Atomicity and Idempotency Must Be Explicit

Suppose two requests enroll simultaneously:

~~~text
Request A                       Request B
   |                               |
read Course                     read Course
   |                               |
read Standing                   read Standing
   |                               |
reserveIfAbsent(...)            reserveIfAbsent(...)
   |                               |
DB unique constraint: only one record for tenant + learner + course
   |                               |
CREATED                         ALREADY_EXISTS
~~~

**The DB uniqueness condition** is the technical mechanism implementing the invariant "one enrollment per learner/course pair within a tenant". If the business also caps seat capacity, an explicit consistency contract protecting capacity must be added; a duplicate-enrollment unique constraint does not prevent exceeding capacity.

Idempotency also means **resending the same request does not create new side effects**. If a use case records an enrollment, emits an event, sends an email, or charges a payment, you must define keys, scope, and result storage. A simple Repository interface cannot automatically guarantee the entire flow across multiple systems.

### 13.2. When Is a Transaction Port or Unit of Work Needed?

If a Use Case must update multiple tables within **the same data source** and needs an atomic commit, you can define a port with a combined business operation or a `UnitOfWork`/transaction abstraction on the Application side. The adapter implements the concrete transaction.

Do not let Application receive **`Prisma.TransactionClient`** directly and write queries inside the callback: even with a Repository interface, ORM details creep back into the Use Case. When multiple independent systems participate, a local transaction does not automatically cover HTTP APIs or message brokers; outbox, sagas, or corresponding recovery mechanisms are required.

### 13.3. External Data Is a Fact, Not an Authorization Decision

Learner standing returned by a Gateway is **a fact** for Domain to evaluate. Even if the Student Directory reports `ACTIVE`, that does not mean the Course is open or the actor is permitted to enroll in another tenant's course.

Authorization must rely on the authenticated actor, data scope, and application policy. Repository queries need tenant scoping; Gateways must never trust arbitrary `learnerId`/`tenantId` from an unverified HTTP body.

## 14. Testing Each Side of the Interface

### 14.1. Unit Testing the Use Case with Fake Repository/Gateway

~~~ts
// tests/application/enroll-learner.test.ts
import { describe, it, expect } from "vitest";
import { CourseOffering, EnrollmentPolicy } from
  "../../src/domain/course-offering";
import { EnrollLearner } from
  "../../src/application/enroll-learner";
import type { EnrollmentSnapshot } from
  "../../src/domain/enrollment";

describe("EnrollLearner", () => {
  it("uses only ports and persists Enrollment when eligible", async () => {
    const saved: EnrollmentSnapshot[] = [];
    const useCase = new EnrollLearner(
      {
        findForTenant: async () =>
          new CourseOffering("course-1", "school-1", true),
      },
      { getStanding: async () => "ACTIVE" },
      {
        reserveIfAbsent: async (enrollment) => {
          const data = enrollment.snapshot();
          saved.push(data);
          return { outcome: "CREATED", enrollmentId: data.id };
        },
      },
      { now: () => new Date("2026-01-15T10:00:00.000Z") },
      { nextEnrollmentId: () => "enr-1" },
      new EnrollmentPolicy(),
    );

    const result = await useCase.execute({
      actor: { learnerId: "learner-1", tenantId: "school-1" },
      courseId: "course-1",
    });

    expect(result).toEqual({
      outcome: "CREATED",
      enrollmentId: "enr-1",
    });
    expect(saved).toEqual([{
      id: "enr-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      courseId: "course-1",
      status: "PENDING",
      createdAtIso: "2026-01-15T10:00:00.000Z",
    }]);
  });

  it("does not persist if learner is suspended", async () => {
    let writes = 0;
    const useCase = new EnrollLearner(
      {
        findForTenant: async () =>
          new CourseOffering("course-1", "school-1", true),
      },
      { getStanding: async () => "SUSPENDED" },
      {
        reserveIfAbsent: async () => {
          writes += 1;
          return { outcome: "CREATED", enrollmentId: "wrong" };
        },
      },
      { now: () => new Date() },
      { nextEnrollmentId: () => "enr-1" },
      new EnrollmentPolicy(),
    );

    await expect(useCase.execute({
      actor: { learnerId: "learner-1", tenantId: "school-1" },
      courseId: "course-1",
    })).rejects.toThrow("LEARNER_INELIGIBLE");
    expect(writes).toBe(0);
  });
});
~~~

Use Case tests instantiate no `PrismaClient`, HTTP server, or fake requests. Fake ports let you actively simulate **`ACTIVE`/`SUSPENDED`/not found/integration error** states to verify sequencing and policies; fake `Clock`/`IdGenerator` make tests deterministic.

### 14.2. Contract/Integration Tests for the Prisma Repository

With a test database, verify:

1. `findForTenant` returns the right `CourseOffering` for a valid tenant and `null` for another tenant.
2. Records are never mapped as raw ORM objects inside Domain.
3. `reserveIfAbsent` under two concurrent calls creates only **one** record.
4. The second outcome returns the exact existing ID on a triple collision.
5. Collisions on another technical unique key are **not** misreported as `ALREADY_EXISTS`.
6. Detecting `meta.target` or constraint names works on the real database/provider.
7. Failed transactions and access errors are classified per contract, without leaking SQL into HTTP responses.

### 14.3. Contract Tests for the HTTP Gateway

Use a stub/mock server or suitable sandbox environment to test:

| Upstream response | Gateway outcome |
| --- | --- |
| 200 + `{standing: ACTIVE}` | `ACTIVE` |
| 200 + `{standing: SUSPENDED}` | `SUSPENDED` |
| 404 per contract | `null` |
| 200 + unknown standing | `DependencyUnavailable`, never defaults to `ACTIVE` |
| 401/403/500/503 | Appropriate integration error |
| Timeout/network loss/malformed JSON | Integration error, never interpreted as ineligible |
| Request to another tenant | Gateway passes proper context; upstream enforces authorization per contract |

Tests should also verify timeouts and **not logging tokens**. Never use real learner PII or production credentials for testing.

### 14.4. Architecture Checks in CI

A simple rule set can be described as:

~~~text
domain/*                    MUST NOT import application/*, adapters/*, prisma, express
application/*               MUST NOT import adapters/*, prisma, http SDK
adapters/db/*               MAY import application/ports and domain
adapters/external/*         MAY import application/ports and SDK/fetch
bootstrap/*                 MAY import and wire implementations
~~~

You can use ESLint import restrictions, `dependency-cruiser`, or stack-appropriate module boundary checks. A project compiling cleanly in TypeScript does not guarantee the **Dependency Rule** is respected.

## 15. Anti-Examples and Fixes

| Anti-example | Why it is wrong | Fix |
| --- | --- | --- |
| Application imports `PrismaEnrollmentRepository` | Coupled to infrastructure implementation | Application imports only `EnrollmentStore` port |
| `EnrollmentStore` interface resides in infrastructure package | Source-code dependency still points outward | Move contract to Application/consumer side |
| Interface has `getPrismaClient` or `beginPrismaTransaction` | Leaks ORM API across boundary | Define pure persistence/transaction semantics |
| Gateway returns `Response` or `AxiosResponse` | Use Case must understand HTTP | Adapter parses and returns Domain/Application types |
| Repository returns ORM entity with decorators | Domain/Application depend on ORM model | Mapper converts rows into pure Entities/snapshots |
| All CRUD shares a large `GenericRepository` | Depends on many unnecessary operations | Small contracts tailored to Use Case needs |
| Gateway turns timeout into `ACTIVE` | May enroll unverified learners | Distinguish unavailable from business outcomes |
| Check-then-insert without DB constraint | Race condition creates duplicate enrollments | Unique constraint/atomic operation |
| Adapter changes "course open" rule | Policy placed in infrastructure | Domain Entity/Policy decides |
| Having a DI container means no need to check imports | DI does not invert source-code dependencies automatically | Inspect packages and import graph |

### 15.1. Do Not Create Interfaces Just to Mock

Creating an interface is valuable when **Application needs to protect itself from an external variation** or wants to express a meaningful boundary. A pure Domain calculation does not need an interface just to be tested. An adapter with a single implementation may still need a port because of **dependency direction and business contracts**; conversely, creating hundreds of unclear abstractions makes the system harder to understand.

### 15.2. When to Share an Interface

If multiple Use Cases need the same **find `CourseOffering` within tenant** operation, they can share `CourseCatalog`. If a reporting screen needs completely different aggregate queries, consider a separate `QueryPort`. Do not force the domain model to adopt reporting APIs just because both query the same table.

## 16. Refactoring Process from ORM/SDK-Coupled Business Logic

1. **Choose a concrete Use Case:** e.g., `EnrollLearner`.
2. **Record goal, input/output, invariants, and consistency constraints:** tenant, open course, learner standing, unique enrollment.
3. **Categorize lines of code:** Domain rules, Application orchestration, database queries, external APIs, HTTP presentation.
4. **Write contracts per Use Case needs:** `CourseCatalog`, `EnrollmentStore`, `LearnerStandingGateway` with pure types and clear guarantees.
5. **Place contracts in Application/consumer**, not in Prisma/SDK packages.
6. **Extract invariants into Entity/Domain policy**, without asking Domain to open connections.
7. **Refactor the Use Case to use only ports**, adding `Clock`/`IdGenerator` injection if deterministic testing is needed.
8. **Implement adapters** with mappers, response validation, timeouts, scoped queries, and unique constraints.
9. **Wire at the composition root**, never instantiating concrete adapters inside the Use Case.
10. **Write tests at each boundary:** Domain/Application unit tests; adapter contract/integration tests; concurrency/failure tests.
11. **Inspect the import graph** to verify no `Application -> Infrastructure` remains.
12. **Test swapping adapters with fakes or another implementation** to confirm the contract preserves semantics.

Refactoring does not require changing the ORM or actual database system. The goal is **separating reasons to change**: schema/SDK changes affect only adapters and wiring when business contracts stay intact; policy changes affect only Domain/Application and related tests.

## 17. Review Checklist for Repositories and Gateways

- [ ] Interfaces are owned by the party **needing the behavior** (usually Application), not by infrastructure implementations.
- [ ] Port names reflect business capabilities, not mirroring SDK/ORM classes.
- [ ] Port inputs/outputs consist solely of Domain/Application types; no Prisma rows or HTTP Responses leak.
- [ ] Repositories are defined by usage needs, containing no raw SQL/query builders in the contract.
- [ ] Gateways normalize external responses, distinguishing missing data, business rejections, and integration errors.
- [ ] Use Cases import interfaces, never `PrismaClient` or HTTP SDKs.
- [ ] Adapters import/implement inner interfaces and translate data explicitly.
- [ ] Queries enforce tenant/object scoping and never trust self-declared client IDs for authorization decisions.
- [ ] Uniqueness, concurrency, transactions, and idempotency are stated in the contract and genuinely tested.
- [ ] Database/provider errors are never arbitrarily converted into valid Domain outcomes.
- [ ] Credentials/config and resource lifecycles are managed by the composition root/adapters.
- [ ] Use Case unit tests exist using fake ports, alongside adapter contract/integration tests.
- [ ] Dependency Rule checks exist via linting or architecture tests.

## 18. Practice Exercise

An `EnrollmentService` class directly imports `PrismaClient` and `StudentApiClient`. It uses `findUnique` to read the course, calls HTTP `getStudent`, then checks remaining seats and creates an enrollment. The team wants to replace the Student API with another system and add a CLI interface.

**Requirements:**

1. Draw **import directions before/after** applying Dependency Inversion; clearly note the `A -> B` convention.
2. Design `CourseCatalog`, `EnrollmentStore`, and `LearnerStandingGateway` around **`EnrollLearner`'s needs**, not Prisma/Student SDK APIs.
3. Place each interface and implementation in the proper module; explain why `import type` from infrastructure is still wrong when Application owns business orchestration.
4. Write the Use Case receiving only interfaces via its constructor; point out where Domain policy checks open course and learner standing.
5. Write an adapter converting a Prisma record into `CourseOffering`, with tenant scoping.
6. Propose a contract and mechanism protecting atomicity when two requests enroll concurrently; explain why **`SELECT -> INSERT`** is insufficient.
7. Describe how the Gateway handles 404, 503, timeouts, and malformed JSON without inferring `ACTIVE`.
8. Write unit tests using fake ports; identify the integration/contract tests needed to verify unique constraints, mappers, and upstream error semantics.
9. Identify what must change when replacing Prisma with another SQL driver, Student Directory with gRPC, or the HTTP Controller with a CLI.
10. Add the rule "do not exceed course capacity": specify which changes belong to Domain and which consistency contract must be added to the Repository/transaction adapter.

**Evaluation hints:** if the Use Case knows only `CourseCatalog`, `EnrollmentStore`, and `LearnerStandingGateway`, it will run with in-memory fakes. If swapping the Student Directory provider, changes are mainly in the Gateway adapter and composition root. If changing eligibility rules, edit Domain policy rather than putting logic into the HTTP client. No infrastructure guarantee can be merely declared by an interface without testing.

## 19. Summary

**Placing interfaces at the consumer** means letting Use Cases/Domain own the contracts needed for their policies, while **implementations live in infrastructure adapters**. Both Repositories and Gateways can be outbound ports: Repositories express needs to read/write business models; Gateways express needs to interact with external systems. Adapters implement querying, networking, data mapping, error handling, and technical guarantees.

When the Dependency Rule is maintained, changing UI, databases, or frameworks does not force rewriting business policies. A design is valuable when contracts are **small, clear, and technology-independent**, while also stating real guarantees such as tenant scoping, transactions, uniqueness, and integration failures. Unit tests on the consumer side and contract/integration tests on the implementation side jointly prove the boundary operates as intended.
