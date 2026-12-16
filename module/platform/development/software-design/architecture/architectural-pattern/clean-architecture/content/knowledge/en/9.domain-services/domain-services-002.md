# Distinguishing Domain Services from Application Services and Infrastructure Services

## 1. Why Do Components Sharing the Word “Service” Have Different Responsibilities?

In a learning system, a **course registration** request may need to check class schedules, read course information, save the registration record, and send a notification. If everything is lumped into a single class named EnrollmentService, that class will have to be modified when schedule conflict rules change, when the database changes, when the email API changes, or when a CLI interface is added. Unrelated changes are forced to touch the same place.

**Clean Architecture** places business policies on the inside and technology decisions on the outside according to the **Dependency Rule**. In this organization, three kinds of services are commonly discussed:

- **Domain service:** expresses a business rule or calculation that does not naturally belong to a specific Entity or Value Object.
- **Application service:** orchestrates a system use goal, defines the sequence of work, manages transaction boundaries, and invokes the necessary contracts.
- **Infrastructure service:** implements technical operations such as querying a database, making HTTP calls, sending emails, storing files, or connecting to external systems.

A class name does not determine its nature. A class annotated with @Service can still be an application service or an infrastructure service; a Domain class can be named Policy, Calculator, or Specification instead of ending in Service.

**Learning objectives:** know how to classify a behavior by the *decision protected*, *reason to change*, and *dependency direction*; choose the right place for business logic; organize ports, adapters, and the composition root; and write framework-independent tests.

## 2. Map of the Three Types of Services

| Criterion | Domain service | Application service | Infrastructure service |
| --- | --- | --- | --- |
| Primary question | **What is the right business rule?** | **What needs to be done, and in what order, to achieve this goal?** | **Which technology executes that technical task?** |
| Location | Domain, near Entities and Value Objects | Application / Use Cases | Interface Adapters, Frameworks & Drivers |
| Responsibility | Calculate, evaluate, or decide a domain policy | Coordinate Entities, Domain services, ports, transactions, and use case results | Map DTOs, read/write data, call SDKs, handle protocol errors |
| Inputs | Values or business models | Input command/DTO and required ports | Boundary data/contracts; configuration, clients, drivers |
| Outputs | Domain values, decisions, Domain errors | Use case result or application error | Transformed data fulfilling a port, or integration errors |
| Appropriate dependencies | Entities, Value Objects, Domain policies/abstractions | Domain and inner-owned ports | Inner ports and infrastructure libraries |
| Driver of change | Business rules | Workflows and application policies | APIs, databases, SDKs, retry mechanisms, configuration |
| How to test | Pure unit tests with business data | Unit tests using fake ports, simulating outcomes | Integration/contract tests against the appropriate system or environment |
| Example | EnrollmentSchedulePolicy detects schedule conflicts | EnrollLearner orchestrates registration | PrismaEnrollmentStore, HttpStudentDirectory, EmailSender |

**Key distinction:** the domain service decides *whether schedules conflict under training rules*; the application service decides *when to load schedules, validate, and persist*; the infrastructure service decides *which SQL queries read the schedule and how records are written*.

### 2.1. Do Not Confuse a Service with an Entity

If a rule belongs directly to one object, prefer placing it inside the Entity/Value Object. For example, CourseOffering can enforce the rule “a course must be open to accept registrations” because it owns the open/closed status.

Conversely, the rule “do not enroll in a class whose schedule overlaps with classes the learner is already taking” examines **a chosen class** and **a set of other enrolled schedules**. No single Enrollment record owns that entire dataset. This is a reasonable candidate for a domain service or domain policy that receives the necessary facts and makes a decision.

A domain service is not “a dumping ground for business logic with no obvious home.” If there is merely a string-formatting function, JSON mapper, or API call, that is not a reason to create a domain service.

### 2.2. Distinguishing Services from Ports and Adapters

A **Port** is a contract owned by the side that needs the behavior. An **Adapter** is the component that implements or translates at the boundary. An infrastructure service can be an adapter implementing a port; however, a port is not synonymous with a specific service.

For example, Application needs to know the learner's current schedule. It defines LearnerScheduleReader with method listWindows(learnerId). A Prisma adapter executes the query. The domain service receives an already-prepared list of TimeWindow values, without needing to know where they are stored or how they are queried.

## 3. How to Choose Where a Behavior Belongs

When encountering a method named checkEligibility, calculateFee, or processEnrollment, ask these questions in order:

1. **Is this a business decision?** If not, it may be a transformation, protocol, or infrastructure operation.
2. **Is the rule tightly tied to a specific Entity/Value Object?** If yes, place it near the object that owns that invariant.
3. **Does the rule coordinate facts from multiple objects without needing to query or call external systems itself?** Consider a domain service.
4. **Is the function loading data, checking conditions, invoking multiple steps, and deciding the response for a user goal?** That is an application service/use case.
5. **Is the function building SQL, calling an SDK, sending HTTP, serializing, or managing connection lifecycles?** That is an infrastructure service/adapter.

A single function may contain all three kinds of behavior. When that happens, **separate by responsibility**: the application service fetches data through ports, the domain service evaluates the policy, and adapters perform I/O. You do not necessarily have to create three classes just to hit every layer; what matters is that business decisions are not entangled with technology.

### 3.1. Examples of Classifying Common Tasks

| Behavior | Where to place it | Reason |
| --- | --- | --- |
| Checking whether a closed course allows enrollment | Entity CourseOffering | Invariant belonging to the course |
| Determining whether two study time intervals overlap | Value Object TimeWindow | Comparison belongs to the time value |
| Determining whether a new course's schedule conflicts with selected schedules | Domain service EnrollmentSchedulePolicy | Policy spanning multiple time intervals/enrollments |
| Loading the course, loading current schedules, applying policy, then saving enrollment | Application service EnrollLearner | Use case orchestration |
| Converting an HTTP Request into EnrollInput | HTTP controller/adapter | Depends on input protocol |
| Reading learner schedules with Prisma | PrismaScheduleReader | Depends on schema and database |
| Translating a unique constraint error into “already exists” | Persistence adapter matching Application contract | ORM error codes stay outside, outcome semantics are defined inside |
| Deciding when to notify upon successful enrollment | Application policy/use case | Belongs to the application flow |
| Sending an email via a provider's API | Email adapter | Infrastructure operation |
| Initializing PrismaClient and wiring services into the use case | Composition root | Configuration and resource lifecycle management |

## 4. Running Example: Preventing Double-Booked Class Schedules

Suppose a learning platform has confirmed the following requirements:

- The course must be open for registration.
- A learner cannot enroll in two sessions with overlapping time windows.
- Two sessions that only **touch at the end/start point** are not considered overlapping: [09:00, 10:00) and [10:00, 11:00) are valid.
- A learner cannot have two enrollment records for the same course.
- The enrollment service must return a business result, not Express or Prisma objects.

The example assumes class schedules are normalized into concrete UTC time intervals for a term. If schedules recur weekly, involve holidays, or use local timezones, the conversion step and corresponding calendar rules must be analyzed separately; local date-times must never be silently treated as UTC.

### 4.1. Component and Dependency Direction Diagram

**Convention:** arrow A → B means **source code A depends on the source code/contract of B**, not the runtime call order.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks / Drivers"]
    ROOT["Composition Root"]
    ROUTE["HTTP Controller"]
    PRISMA["Prisma Adapters"]
    DRIVER["Prisma / Database"]
  end
  subgraph APP["Application"]
    UC["EnrollLearner"]
    PORTS["CourseReader / ScheduleReader / EnrollmentStore ports"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering Entity"]
    POLICY["EnrollmentSchedulePolicy"]
    TIME["TimeWindow Value Object"]
  end
  ROOT --> ROUTE
  ROOT --> PRISMA
  ROOT --> UC
  ROOT --> POLICY
  ROUTE --> UC
  PRISMA --> DRIVER
  PRISMA --> PORTS
  PRISMA --> COURSE
  UC --> PORTS
  UC --> POLICY
  UC --> COURSE
  PORTS --> COURSE
  POLICY --> TIME
  COURSE --> TIME
~~~

Domain does not import controllers, Prisma, or SDKs. Application knows Domain and the ports it needs. Adapters depend on ports and the ORM. The composition root knows the implementations in order to wire them. Whether the Domain service lives in the same package as the Entity is an organizational choice; **dependency direction** is the verification criterion.

## 5. Domain: Time Values, Entity, and Domain Service

### 5.1. Value Object Protects Time Comparison Rules

~~~ts
// src/domain/time-window.ts
export class TimeWindow {
  constructor(
    public readonly startsAtUtcMs: number,
    public readonly endsAtUtcMs: number,
  ) {
    if (
      !Number.isSafeInteger(startsAtUtcMs) ||
      !Number.isSafeInteger(endsAtUtcMs) ||
      startsAtUtcMs >= endsAtUtcMs
    ) {
      throw new Error("INVALID_TIME_WINDOW");
    }
  }

  overlaps(other: TimeWindow): boolean {
    // Two half-open intervals [start, end); adjacent ones are not overlapping.
    return this.startsAtUtcMs < other.endsAtUtcMs &&
      other.startsAtUtcMs < this.endsAtUtcMs;
  }
}
~~~

TimeWindow knows what makes a valid time interval and when two intervals overlap. A single comparison belongs to the Value Object; there is no need for a Domain service just to wrap a call to overlaps.

### 5.2. Entity Owns Its Own Rules

~~~ts
// src/domain/course-offering.ts
import { TimeWindow } from "./time-window";

export class CourseRegistrationClosed extends Error {
  readonly code = "COURSE_REGISTRATION_CLOSED" as const;
  constructor() {
    super("COURSE_REGISTRATION_CLOSED");
  }
}

export class CourseOffering {
  private readonly windows: readonly TimeWindow[];

  constructor(
    public readonly id: string,
    private readonly registrationOpen: boolean,
    sessions: readonly TimeWindow[],
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
    this.windows = [...sessions];
  }

  assertRegistrationOpen(): void {
    if (!this.registrationOpen) throw new CourseRegistrationClosed();
  }

  get sessions(): readonly TimeWindow[] {
    return [...this.windows];
  }
}
~~~

The rule “the course is open” belongs to CourseOffering because this Entity owns the registration-open state. Do not push it into a Domain service just to have a class ending in Service.

### 5.3. Domain Service Decides Conflicts Across Multiple Objects

~~~ts
// src/domain/enrollment-schedule-policy.ts
import type { TimeWindow } from "./time-window";

export class ScheduleConflict extends Error {
  readonly code = "SCHEDULE_CONFLICT" as const;
  constructor() {
    super("SCHEDULE_CONFLICT");
  }
}

export class EnrollmentSchedulePolicy {
  assertCanAdd(
    proposed: readonly TimeWindow[],
    existing: readonly TimeWindow[],
  ): void {
    for (const candidate of proposed) {
      for (const current of existing) {
        if (candidate.overlaps(current)) {
          throw new ScheduleConflict();
        }
      }
    }
  }
}
~~~

This is a **Domain service** because it:

- Evaluates the domain policy “sessions must not conflict in schedule.”
- Operates on facts from multiple enrollments, without owning an identity or stored data of its own.
- Receives ready-made data and returns a decision via success or a Domain error.
- Does not know whether the data source is PostgreSQL, a calendar API, or a test fake.
- Has no mutable state or side effects; can be reused across multiple use cases.

For a more complex policy, the domain service can return a Value Object describing the conflicts—for instance, the list of overlapping sessions and time ranges—instead of merely throwing an error. If a future rule allows overlaps between certain course groups, the domain policy changes here without forcing the Use Case to know time-comparison details.

**Not every domain service has to be a pure function or stateless.** However, keeping rules separate from I/O generally helps protect the Dependency Rule and simplifies testing. If a domain service genuinely needs an abstraction, that abstraction must belong to the inside; pulling an HTTP client or ORM into Domain still violates the boundary.

## 6. Application Service Orchestrates the Use Case

To evaluate an enrollment, the system must fetch course details and the current schedule, use the Domain service to check, and then create the record. That is the **sequence for handling a user goal**, so it belongs in Application.

### 6.1. Ports Owned by Application

~~~ts
// src/application/ports.ts
import type { CourseOffering } from "../domain/course-offering";
import type { TimeWindow } from "../domain/time-window";

export interface CourseReader {
  findById(courseId: string): Promise<CourseOffering | null>;
}

export interface LearnerScheduleReader {
  listWindows(learnerId: string): Promise<readonly TimeWindow[]>;
}

export interface EnrollmentStore {
  exists(learnerId: string, courseId: string): Promise<boolean>;
  // An atomic creation call backed by an appropriate unique constraint/transaction.
  addIfAbsent(
    learnerId: string,
    courseId: string,
  ): Promise<"CREATED" | "ALREADY_EXISTS">;
}
~~~

These interfaces describe **capabilities Application needs**. They know nothing about table names, SQL queries, HTTP paths, or provider tokens. Outer adapters must implement the exact contracts.

### 6.2. Use Case Uses the Domain Service Without Replacing It

~~~ts
// src/application/enroll-learner.ts
import { EnrollmentSchedulePolicy } from "../domain/enrollment-schedule-policy";
import type {
  CourseReader,
  LearnerScheduleReader,
  EnrollmentStore,
} from "./ports";

export class CourseNotFound extends Error {
  readonly code = "COURSE_NOT_FOUND" as const;
  constructor() {
    super("COURSE_NOT_FOUND");
  }
}

export class EnrollLearner {
  constructor(
    private readonly courses: CourseReader,
    private readonly schedules: LearnerScheduleReader,
    private readonly enrollments: EnrollmentStore,
    private readonly policy: EnrollmentSchedulePolicy,
  ) {}

  async execute(input: { learnerId: string; courseId: string }) {
    const course = await this.courses.findById(input.courseId);
    if (!course) throw new CourseNotFound();

    if (await this.enrollments.exists(input.learnerId, course.id)) {
      return { outcome: "ALREADY_EXISTS" as const };
    }

    course.assertRegistrationOpen();

    const registeredWindows =
      await this.schedules.listWindows(input.learnerId);
    this.policy.assertCanAdd(course.sessions, registeredWindows);

    const outcome = await this.enrollments.addIfAbsent(
      input.learnerId,
      course.id,
    );
    return { outcome };
  }
}
~~~

Application code **does not implement the schedule overlap detection algorithm**. It only knows it must check the schedule before writing. It also does not write SQL or translate results into HTTP statuses. Data retrieval and storage happen through ports.

This simplified example assumes input validation and enrollment authorization have already been handled per application design. In a real system, access permissions, how existing enrollments are returned, and precedence among business errors must be clarified.

### 6.3. Who Is Responsible for Transactions and Concurrency?

An in-memory schedule check **is not enough** to prevent conflicts when two requests for the same learner run concurrently:

1. Request A reads the current schedule, which has neither course X nor Y.
2. Request B also reads the current schedule, which has neither course X nor Y.
3. Each request runs the Domain service and sees no overlap.
4. Both write two courses with overlapping times.

The Domain service computed **correctly** on the data it was given; the flaw is that the data snapshot and the write operation were not protected within the same consistency boundary. A unique constraint on `(learnerId, courseId)` only prevents enrolling in **the same course twice**; it does not prevent two different courses from **overlapping in schedule**.

In a real system, Application must define consistency requirements and transaction scope; a transaction/Unit of Work port can allow running the sequence **read schedule → check → write** under an appropriate synchronization mechanism. Infrastructure implements the transaction, isolation, locking, or other enforcement mechanism. An integration test should verify two concurrent enrollments in different courses that overlap in schedule. Never push ORM transaction APIs or transaction objects into a Domain service.

## 7. Infrastructure Services Perform Technical Operations

Infrastructure can include repository adapters, HTTP clients, email senders, file storage, cache drivers, and schedulers. They care about **how to integrate**, not deciding on their own when the business allows enrollment.

### 7.1. Persistence Adapter Maps the Database to Domain Models

For example, assume the Prisma schema has `courseOffering` and `courseSession` models; each session has `startsAt` and `endsAt` as `Date`. The snippet below only illustrates a course reader adapter:

~~~ts
// src/adapters/db/prisma-course-reader.ts
import type { PrismaClient } from "@prisma/client";
import { CourseOffering } from "../../domain/course-offering";
import { TimeWindow } from "../../domain/time-window";
import type { CourseReader } from "../../application/ports";

export class PrismaCourseReader implements CourseReader {
  constructor(private readonly db: PrismaClient) {}

  async findById(courseId: string): Promise<CourseOffering | null> {
    const row = await this.db.courseOffering.findUnique({
      where: { id: courseId },
      include: { sessions: true },
    });
    if (!row) return null;

    const slots = row.sessions.map(
      (s) => new TimeWindow(
        s.startsAt.getTime(),
        s.endsAt.getTime(),
      ),
    );
    return new CourseOffering(
      row.id,
      row.registrationOpen,
      slots,
    );
  }
}
~~~

The adapter knows Prisma, record structures, and how to map `Date` to `TimeWindow`. Entities and Domain services do not know these details. The adapter must handle malformed data and connection errors explicitly; it must not silently alter business behavior when retrieved data is invalid.

Similarly, a PrismaEnrollmentStore must satisfy the semantics of `exists` and `addIfAbsent`, for instance protecting uniqueness via a unique constraint and mapping unique errors properly to `ALREADY_EXISTS`. If the database is swapped, adapters can be rewritten while the Domain service continues operating on the same `TimeWindow` sets.

### 7.2. External Services and Sending Notifications

Suppose that after a successful enrollment, the system needs to send a notification. The question **“when to send?”** belongs to application policy; the question **“how to call the provider's API?”** belongs to an infrastructure service. Application can declare a port:

~~~ts
// application/notification-port.ts
export interface EnrollmentNotifier {
  notifyEnrollmentCreated(input: {
    learnerId: string;
    courseId: string;
  }): Promise<void>;
}
~~~

An outer EmailEnrollmentNotifierAdapter implements the port using an SDK or HTTP API. Do not put the SDK inside the Domain service. If notifications must be delivered reliably after commit, consider an outbox, bounded retries, and idempotency; making a synchronous HTTP call after database commit can fail even though the enrollment has already been recorded.

Concerns like logging, metrics, and tracing are also technical concerns. Do not inject a framework logger into an Entity just to log a rule; outcomes can be logged from Application or from adapters/observability infrastructure according to the designed boundaries.

### 7.3. Composition Root

The composition root wires concrete implementations to ports and manages technical resource lifecycles:

~~~ts
// src/bootstrap/main.ts — wiring illustration, imports omitted
const db = new PrismaClient();
const useCase = new EnrollLearner(
  new PrismaCourseReader(db),
  new PrismaLearnerScheduleReader(db),
  new PrismaEnrollmentStore(db),
  new EnrollmentSchedulePolicy(),
);

app.post("/enrollments", enrollLearnerHandler(useCase));
// Bootstrap is also responsible for closing db when the application shuts down.
~~~

Because the Domain service in the example has no dependencies and holds no state, the composition root can instantiate it once and reuse it. The Application service does not need automatic framework injection if plain constructor injection suffices. Even when using a framework DI container, tokens/decorators/configs should remain in the outer layer.

## 8. Two Boundary Violation Examples and How to Fix Them

### 8.1. DomainService Class Calls the ORM to Fetch Facts

~~~ts
// BAD example: Domain knows infrastructure
import { PrismaClient } from "@prisma/client";

export class EnrollmentScheduleService {
  constructor(private readonly prisma: PrismaClient) {}

  async canEnroll(learnerId: string, courseId: string) {
    const rows = await this.prisma.enrollment.findMany({
      where: { learnerId },
    });
    // Checks schedule inside the same method that queries data.
  }
}
~~~

This class both fetches data and evaluates rules, so changing the database forces changes to the policy. Split it so **Application** calls `LearnerScheduleReader`, **Domain service** only receives `TimeWindow`s and evaluates them, and the **Prisma adapter** handles querying.

### 8.2. Infrastructure Service Decides Business Rules

~~~ts
// BAD example: policy locked inside an adapter
async function createEnrollmentViaPrisma(input: EnrollmentInput) {
  if (input.courseId.startsWith("ADV-") && input.learnerLevel < 3) {
    throw new Error("LEARNER_NOT_ELIGIBLE");
  }
  // Perform write via Prisma...
}
~~~

The rule “advanced courses require a minimum level” may be exercised via web, CLI, or data import. If it lives in the persistence adapter, other write paths can easily bypass the condition. Move the rule into the appropriate Entity/Domain policy; the Use Case ensures the policy is invoked before writing.

Not all validation belongs in Domain. Checking “is the request body valid JSON?” is the HTTP adapter's job; checking “what level does an advanced course require?” is a domain rule. Format validation and business validation can coexist without duplicating roles.

## 9. Testing Each Kind of Service

### 9.1. Domain Service: Pure Data, No I/O

~~~ts
import { describe, expect, it } from "vitest";
import { TimeWindow } from "../src/domain/time-window";
import {
  EnrollmentSchedulePolicy,
  ScheduleConflict,
} from "../src/domain/enrollment-schedule-policy";

describe("EnrollmentSchedulePolicy", () => {
  const policy = new EnrollmentSchedulePolicy();

  it("does not treat two adjacent sessions as overlapping", () => {
    expect(() => policy.assertCanAdd(
      [new TimeWindow(10, 20)],
      [new TimeWindow(20, 30)],
    )).not.toThrow();
  });

  it("rejects two overlapping intervals", () => {
    expect(() => policy.assertCanAdd(
      [new TimeWindow(10, 21)],
      [new TimeWindow(20, 30)],
    )).toThrow(ScheduleConflict);
  });
});
~~~

The test uses integers representing UTC timestamps on the same scale; it only checks the overlap rule. For real data, test containment, exact overlap, touching boundaries, multiple sessions, and timezone regions according to the agreed policy.

### 9.2. Application Service: Fake Ports, Verify Orchestration

~~~ts
import { it, expect } from "vitest";
import { EnrollLearner } from "../src/application/enroll-learner";
import { CourseOffering } from "../src/domain/course-offering";
import { TimeWindow } from "../src/domain/time-window";
import { EnrollmentSchedulePolicy } from "../src/domain/enrollment-schedule-policy";

it("enrolls in an open course when schedules do not conflict", async () => {
  let saved = false;
  const useCase = new EnrollLearner(
    {
      findById: async () =>
        new CourseOffering("course-1", true, [new TimeWindow(10, 20)]),
    },
    { listWindows: async () => [new TimeWindow(30, 40)] },
    {
      exists: async () => false,
      addIfAbsent: async () => {
        saved = true;
        return "CREATED";
      },
    },
    new EnrollmentSchedulePolicy(),
  );

  expect(await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-1",
  })).toEqual({ outcome: "CREATED" });
  expect(saved).toBe(true);
});
~~~

Application tests do not need an HTTP server, database, or DI framework. You should also add cases for closed course, non-existent course, already enrolled, and the domain policy raising `SCHEDULE_CONFLICT`, while asserting that the write port is not called when a business error occurs.

### 9.3. Infrastructure Service: Integration and Contract Testing

For adapters, merely faking an interface and proving a class accepts that interface is not enough to verify query behavior, SQL errors, transactions, or mapping. Write integration/contract tests for:

- Converting course/session records into `CourseOffering` and `TimeWindow` accurately, including UTC handling.
- Database errors, anomalous data, missing records, and unique constraint error mapping.
- Two concurrent requests for the **same learner**, on the same or different courses with overlapping schedules; verify the chosen consistency mechanism.
- Timeouts, retries, error responses, and idempotency of external email/API providers.

**Separate the three test groups along boundaries:** Domain unit tests protect policies; Application unit tests protect sequencing and outcomes; Infrastructure integration tests protect technical contracts. No test group fully replaces the others.

## 10. Common Misconceptions

| Statement | Analysis |
| --- | --- |
| “All business logic must live in Domain services.” | Many invariants naturally belong in Entities/Value Objects; Use Cases hold application orchestration policies. |
| “A Domain service must call repositories because it needs multiple Entities.” | Application can load facts through ports and pass them into the Domain service; only introduce abstractions in Domain when there is a real domain reason. |
| “An Application service must not contain any conditionals.” | It can decide sequencing, workflow branching, application authorization, and use case outcomes; avoid duplicating domain rules. |
| “Infrastructure services are also named Service, so they can be imported into Domain.” | Naming does not determine dependency direction; concrete HTTP clients, ORMs, or SDKs belong in outer layers. |
| “Just having an interface satisfies Clean Architecture.” | If the interface lives in Infrastructure and Application must import an outer package, the dependency direction is still wrong. |
| “A Domain service is just a helper function.” | A Domain service represents a meaningful domain concept or policy, with a business name and domain tests. |
| “Passing Domain unit tests guarantees data will never conflict.” | Concurrency also depends on isolation, transactions, and adapters; it must be integration-tested. |
| “The more services in a layer, the cleaner it is.” | Abstractions without a real need increase complexity; prioritize clear responsibilities and independent reasons to change. |

## 11. Process for Extracting Services from Existing Code

Suppose an existing `EnrollmentService` class calls Prisma, checks schedules, and sends emails:

1. **List the rules and business cases:** closed class, schedule conflict, duplicate enrollment, external service failures, retries, concurrent requests.
2. **Assign ownership of each decision:** `CourseOffering` owns open status; `EnrollmentSchedulePolicy` owns schedule overlap rules; `EnrollLearner` owns sequencing; adapters own queries and protocols.
3. **Write unit tests for schedule comparison** before moving code to preserve behavior.
4. **Move the Domain service to the domain:** inputs are `TimeWindow`s or pure business facts; outputs are domain results or domain errors.
5. **Define outbound ports in Application:** `CourseReader`, `LearnerScheduleReader`, `EnrollmentStore`, and `EnrollmentNotifier` if needed.
6. **Create adapters implementing the ports:** mappers between Prisma models and Domain; HTTP/email code stays outside.
7. **Keep orchestration in the Use Case:** fetch data → apply Domain policy → execute action → return result; manage consistency as required.
8. **Wire in the composition root and run tests:** unit tests for policy/use case, integration tests for database/concurrency and integration contracts.
9. **Check the import graph:** Domain does not import Application/Adapters; Application does not import ORM, SDK, or web framework; Adapters reference inner ports.

If only a small Domain function is needed, use a clearly named pure function instead of creating dummy classes and interfaces. Separation has value when it decouples reasons to change, protects the Dependency Rule, and aids testing.

## 12. Practice Exercise

A learning platform has a `StudentEnrollmentService` class with methods that:

- Read classes and schedules using Prisma.
- Check whether the course is closed and whether two sessions overlap in time.
- Check whether the learner is already enrolled in the course.
- Persist the enrollment, send an email using an SDK, and return HTTP status 201 or 409.

**Tasks:**

1. Classify each behavior as Entity/Value Object, Domain service, Application service, or Infrastructure service. Explain by **policy and reason to change**, not merely by method name.
2. Draw a diagram using the convention A → B for import direction, ensuring Domain and Application do not import Prisma or Express.
3. Design the domain service signature for detecting schedule conflicts so it can be called directly in unit tests.
4. Define the ports the Use Case needs and their corresponding adapters.
5. Describe how to handle two concurrent requests to enroll in **two different courses with the same schedule**, clearly separating domain policy responsibility from database consistency enforcement.
6. Give an example of one change affecting only the Domain service, one affecting only the Application service, and one affecting only an Infrastructure service.

**Self-assessment guide:** If Prisma is replaced with another SQL driver, the overlap calculation rule does not change. If the policy changes to “allow two sessions to overlap by 15 minutes,” the change belongs to Domain. If the enrollment flow adds a new admin approval step, Application orchestrates the addition. If the email provider changes its endpoint, the notification adapter needs modification. Different changes should have proportional blast radii.

## 13. Key Takeaways

A **Domain service** expresses a business policy that does not naturally belong to a single Entity or Value Object. An **Application service** organizes the steps to fulfill a user goal and uses Domain to make decisions. An **Infrastructure service** implements how data is fetched/stored and how technology integrations work. They collaborate across boundaries/ports/adapters and are wired in the composition root.

What determines the soundness of Clean Architecture is the **Dependency Rule**: inner code owns the policies and required contracts; outer code knows and implements those contracts. Placing responsibilities properly lets you change business policies without touching unrelated drivers, and change technologies without rewriting business algorithms.
