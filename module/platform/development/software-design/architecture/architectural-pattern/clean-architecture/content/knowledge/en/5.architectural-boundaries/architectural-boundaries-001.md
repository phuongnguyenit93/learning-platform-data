# Defining Boundaries by Policy, Ownership, and Reasons to Change

## 1. Why Must Architectural Boundaries Be Defined?

In a learning platform, the rule that **a student may only enroll in an open course** can remain unchanged for years; the enrollment form, HTTP library, database table structure, and student status verification API may change much more frequently. If everything lives inside the same controller or an ORM-dependent class, every technology change risks altering or breaking the enrollment policy.

An **architectural boundary** is a dividing line of responsibilities and dependencies between components that have different policies, decision-makers, or drivers of change. A boundary specifies which component **owns the decision**, which component merely **executes or translates** that decision, and through which **contracts** the components are allowed to communicate.

In **Clean Architecture**, boundaries are reinforced by the **Dependency Rule**: source code dependencies point inward, where more stable business policies reside. Entities and Use Cases do not import UI, database, framework, or SDK details. Those details are connected to inner policies through boundaries, ports, adapters, and the composition root.

This lesson focuses on **how to choose boundary placement** based on three questions:

1. **Policy:** Which business decision or invariant is the component protecting?
2. **Ownership:** Who has the authority to change the decision, and who owns the contract/data?
3. **Reason to change:** Which events force the component to be modified, and are those events actually related to one another?

The expected result is a map of responsibilities and dependencies that can be verified through source code and tests, rather than merely having folders named `domain`, `application`, and `infrastructure`.

## 2. Understanding Boundaries Correctly

A boundary can exist between functions, classes, modules, packages, processes, or systems. It **does not automatically mean** a microservice, a separate database, a network API, or a directory layer. For example, `EnrollmentService` and `PrismaEnrollmentRepository` can run in the same process yet still be separated by an interface belonging to Application.

A sufficiently clear boundary typically has four characteristics:

| Characteristic | Verification question | Example |
| --- | --- | --- |
| **Responsibility** | What task belongs to each side? | The use case decides whether to create an enrollment; the adapter performs the write command |
| **Contract** | What inputs/outputs does the inside require? | `EnrollmentWriter.addIfAbsent(...)` |
| **Ownership** | Who has the authority to modify the contract's meaning? | The team responsible for enrollment business logic defines "duplicate enrollment"; the storage team chooses how to ensure uniqueness |
| **Dependency direction** | Which side's source code must know about the other? | `PrismaEnrollmentWriter → EnrollmentWriter`; no reverse edge from the use case to Prisma |

### 2.1. A Boundary Is Not Absolute Isolation

A use case still needs to retrieve data from databases and external services. A boundary does not forbid interaction; it specifies **who defines the communication** and **which details are allowed to cross**. When a use case calls a port, the system executes that call through an adapter wired at startup. Runtime calls may flow from inside out, while source code imports and dependencies still point inward.

Similarly, a system cannot be completely independent of all changes. When **business meaning** changes, an entity or use case can and should change. The purpose of a boundary is to prevent unrelated changes, such as a table name or a provider's JSON format, from propagating into business policies.

## 3. First Axis: Defining Boundaries by Policy

**Policy** is the rule that decides what is permitted, required, or how something is calculated. In Clean Architecture, two common levels can be distinguished:

- **Core business policy (Domain/Entities):** invariants and rules tied to business concepts that must remain consistent across multiple usages. Example: enrollment is not allowed in a closed course.
- **Application policy (Use Cases):** the sequence and coordination conditions required to complete a user goal. Example: fetch the course, verify the student's status, create a unique enrollment, and return the result.

Controllers, repository adapters, and HTTP clients may contain **technical rules** such as reading URL parameters, validating payloads, mapping models, handling timeouts, or classifying transport errors. They should not re-decide business conditions on their own.

### 3.1. Distinguishing Policy from Implementation Details

| Decision or operation | Appropriate ownership location | Why? |
| --- | --- | --- |
| A closed course cannot accept enrollments | Domain entity or domain policy | The rule holds regardless of UI or storage system |
| When to perform checks and save the enrollment | Application use case | Belongs to the enrollment workflow |
| Whether "duplicate enrollment" is treated as an error or an existing outcome | Application policy | Belongs to the semantics of the enrollment operation |
| JSON shape of the `POST /enrollments` request | HTTP adapter | Depends on the communication channel |
| Table name, column names, upsert syntax | Persistence adapter | Depends on storage technology |
| Endpoint and JSON of the student status service | Integration adapter | Depends on partner protocol |
| How to guarantee unique persistence under two concurrent requests | Port states the consistency requirement; adapter/database implements it | Business logic owns the **condition**; infrastructure provides the **mechanism** |

It is not necessary to place every `if` statement inside an Entity. A condition that only serves the orchestration of one use case can live in Application; an invariant with broad, reusable meaning that must be protected across flows should live closer to the Domain model. Where a rule belongs must be based on **meaning and scope of application**, not on line count.

### 3.2. Identify Invariants Before Designing Interfaces

Suppose the system allows course enrollment. Invariants and requirements should be written down as verifiable statements:

1. A course does not accept enrollments once closed.
2. A student must have active status to enroll.
3. A `(courseId, studentId)` pair has at most one enrollment.
4. When the status-checking service is unavailable, the system must report an integration error or handle it according to an agreed policy, rather than inferring that "the student is inactive."

These statements describe **what must be true**. They do not yet mention Express, Prisma, PostgreSQL, or REST. Separating invariants from technology choices is the first step in drawing boundaries.

## 4. Second Axis: Defining Ownership

**Ownership** is not just about who happens to be writing code. At least three kinds of ownership should be distinguished:

| Ownership type | Meaning | Example in the learning system |
| --- | --- | --- |
| **Policy ownership** | Who decides the meaning of a rule and approves changes? | The owner of enrollment business logic defines eligibility criteria for enrollment |
| **Contract/data ownership** | Which component has authority to define the schema or API that the other side must follow? | Application owns the `StudentStatus` port; the student profile service owns the API and authoritative status data |
| **Operational/deployment ownership** | Who maintains the data delivery mechanism and handles incidents? | The integration team maintains the HTTP adapter; the infrastructure team manages the database |

The three types of ownership may belong to different people or teams. For instance, a use case has the right to say **"I need to know whether the student is active,"** but it must not redefine **"active account"** if that status is a policy of the student profile system. The use case consumes facts according to a contract; the adapter translates from the external API to the application's contract.

If two teams frequently edit the same module for independent reasons, that may signal that the module holds multiple responsibilities. Conversely, multiple teams sharing a rule does not mean duplicating the rule into every module; clarify where the rule is owned and how other places use it.

### 4.1. Contracts Belong to the Side That Needs the Behavior

For operations calling out to infrastructure, a pragmatic principle is the **consumer-side port**: Application defines the port according to what it needs, and the adapter must satisfy that port.

```ts
// application/ports.ts
import type { Course } from "../domain/course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface StudentStatus {
  isActive(studentId: string): Promise<boolean>;
}

export interface EnrollmentWriter {
  // Atomic operation: true if newly created, false if already exists.
  addIfAbsent(courseId: string, studentId: string): Promise<boolean>;
}
```

These ports contain no mention of `Prisma`, `REST`, `PostgreSQL`, or vendor names. They describe needs from the use case's perspective. The adapter is free to choose the technology to implement the contract, but it must not arbitrarily change the "atomic" semantics of `addIfAbsent`.

Note: **contract ownership does not equal source data ownership**. The enrollment application owns how it asks `isActive()`; the student service remains the authority for account data. If semantic differences exist, the contract must be aligned rather than hidden behind arbitrary data mapping.

### 4.2. API Ownership Does Not Automatically Determine Domain Boundaries

One team may be responsible for both the database and the API, yet that does not turn ORM data types into Domain types. Team organization can change; source code boundaries should be based on responsibilities and policies. Architecture diagrams should explicitly document **who approves contract changes**, rather than turning the current org chart into the entire module structure.

## 5. Third Axis: Grouping Parts with the Same Reason to Change

**Reason to change** is the type of decision or event that causes a component to require modification. This is a concrete expression of the Single Responsibility Principle: a module should have one cohesive responsibility aligned with a clear set of actors or decision sources, rather than absorbing unrelated change requests.

Example for the enrollment feature:

| Change event | Decision source | Ideal component affected |
| --- | --- | --- |
| Courses only accept enrollments within an allowed time window | Training policy | Domain policy and possibly the use case |
| Must record duplicate enrollment as "already exists" instead of throwing an error | Enrollment business rule | Application use case / output contract |
| Web screen moves to mobile | Experience design and input channel | Inbound adapter, presenter |
| Student profile API renames the `active` field to `enabled` | Service provider | Corresponding outbound adapter |
| Switching from Prisma to another query driver | Storage technical decision | Persistence adapter, configuration |
| Changing how the connection pool is allocated | Infrastructure operations | Driver configuration / composition root |

If one class must be modified for **all** of the reasons above, the boundary is too broad. If two classes always change together because of **the same business decision** and have no independent reason to split, subdividing further may only increase data-passing and coordination overhead.

One should not infer that "rarely changes" means "belongs to Domain." Some components rarely change yet are still external drivers; conversely, some business policies change frequently. **The source and meaning of change** matter more than commit frequency.

### 5.1. Heuristic: Test Changing One Thing

Pose the following scenarios before finalizing boundaries:

- If a CLI interface is added, **must enrollment rules be edited?**
- If the ORM is replaced while business requirements stay the same, **must the use case import the new API?**
- If the student profile provider changes, **must entities understand the new provider's JSON?**
- If a condition is added that "only students who completed the onboarding course may enroll," **who has the authority to update the condition and add the input data?**

The first three should primarily affect adapters and the composition root. The last one is a genuine policy change that may affect Domain, Use Case, and ports. This is the desired outcome, not a failure of Clean Architecture.

## 6. Step-by-Step Process for Defining Boundaries

A team can follow this process when designing a new feature or refactoring a module that mixes business logic with technology.

### Step 1: Pick a Business Goal with a Clear Start and End

Write an observable behavior statement: **"A student enrolls in a course and receives an outcome."** Identify the actor, input data, output result, and failures with business meaning. Avoid starting with decisions like "we need three packages and a message broker."

### Step 2: List Decisions and Invariants

Write down what must hold true, who can change them, and which flows the policies apply to. If a rule holds across every way of enrolling, consider placing it in Domain. If a rule governs the coordination order of services to fulfill a request, consider Application.

### Step 3: Classify Reasons to Change

Label each behavior: **business**, **application workflow**, **UI/transport**, **storage**, **external integration**, **operations**. Two behaviors connected at runtime do not necessarily belong to the same module; examine whether they change due to the same decision or different decisions.

### Step 4: Record Decision and Data Owners

For each piece of data, identify the authoritative source. For example, course details and enrollment-open conditions belong to the course domain area; account status comes from the student profile system. If ownership is unclear, mark it as an open question to confirm. Do not copy data and implicitly turn the copy into the source of truth.

### Step 5: Place Boundaries and Define Contracts

Separate Entity/Domain policy, Use Case, inbound adapter, outbound ports, outbound adapters, and the composition root. A port should describe **the capability the inside needs**, using types owned by the inside. Place mappers at the boundary so ORM models, HTTP requests, and SDK responses do not enter Domain/Application.

### Step 6: Verify Dependency Direction and Hypothetical Changes

Draw an import graph `A → B` meaning "A depends on B's code/contract." Look for edges leaving Domain or Use Case toward frameworks, databases, or vendor SDKs. Use unit tests with fake ports and integration tests for adapters to prove that implementations behind contracts can be swapped.

### Step 7: Increase Boundary Rigidity Only When Clearly Justified

A boundary can start as files/modules with import rules, or escalate to separate packages, libraries, or even separate services when independent deployment and operations are required. Every layer of separation carries costs: mapping, API versioning, error handling, debugging, and transactions. **Boundary strength should be proportional to the value of protecting against change.**

## 7. Walkthrough Example: Designing Boundaries for Course Enrollment

Suppose the learning platform receives a `POST /enrollments` request, needs to read the course's enrollment-open status from the database, verify the student's account via another service, and persist a unique enrollment. The goal is to preserve business rules if Express, Prisma, or the student data provider is replaced.

### 7.1. Responsibility and Ownership Map

| Component | Owned policy/behavior | Primary reason to change |
| --- | --- | --- |
| `Course` | Whether the course allows enrollment | Course business conditions |
| `EnrollStudent` | Orchestrates account verification and enrollment creation, decides duplicate outcome | Enrollment workflow |
| `CourseReader` | Contract to read a course by ID | Use case needs |
| `StudentStatus` | Contract returning usable status for enrollment | Use case information needs |
| `EnrollmentWriter` | Contract to create a unique enrollment | Business consistency requirement |
| `HttpEnrollmentController` | Maps HTTP request/response | UI/transport |
| `PrismaCourseReader`, `PrismaEnrollmentWriter` | Converts and persists data using Prisma | Schema/ORM/driver |
| `HttpStudentStatusAdapter` | Translates student profile API to the contract | External API/protocol |
| `CompositionRoot` | Selects and wires implementations | Environment config, wiring |

**Arrow legend in the diagram below:** `A → B` means **source code A knows or imports B**. The diagram does not depict execution order.

```mermaid
flowchart TB
  subgraph OUT["Frameworks & Drivers / Composition"]
    ROOT["Composition Root"]
    HTTP["HTTP Controller / Router"]
    ORM["Prisma Course/Enrollment Adapters"]
    SDK["HTTP Student Adapter"]
  end
  subgraph APP["Application: workflow policy"]
    UC["EnrollStudent"]
    CR["CourseReader port"]
    EW["EnrollmentWriter port"]
    SS["StudentStatus port"]
  end
  subgraph DOMAIN["Domain: core policy"]
    COURSE["Course + assertEnrollmentOpen"]
  end
  ROOT --> HTTP
  ROOT --> ORM
  ROOT --> SDK
  ROOT --> UC
  HTTP --> UC
  ORM --> CR
  ORM --> EW
  SDK --> SS
  UC --> CR
  UC --> EW
  UC --> SS
  UC --> COURSE
  CR --> COURSE
```

Key point: `EnrollStudent` depends only on Application ports and Domain policy. Although the use case **calls** `StudentStatus.isActive()` and `EnrollmentWriter.addIfAbsent()` at runtime, it does not import concrete HTTP or Prisma adapters.

### 7.2. Domain Policy Owns the Semantics of "Open Course"

```ts
// domain/course.ts
export type Course = Readonly<{
  id: string;
  registrationOpen: boolean;
}>;

export class CourseClosedError extends Error {
  constructor() {
    super("COURSE_CLOSED");
  }
}

export function assertEnrollmentOpen(course: Course): void {
  if (!course.registrationOpen) throw new CourseClosedError();
}
```

This code does not know whether the course is displayed via web or mobile, or whether data comes from SQL or a mock file. Changing the criteria for "open" is a business change and belongs in Domain, not inside an HTTP callback.

### 7.3. Use Case Orchestrates Across Application Boundaries

The `CourseReader`, `StudentStatus`, and `EnrollmentWriter` interfaces were defined in `application/ports.ts` in Section 4.1. The use case uses them without knowing concrete classes.

```ts
// application/enroll-student.ts
import { assertEnrollmentOpen } from "../domain/course";
import type { CourseReader, StudentStatus, EnrollmentWriter } from "./ports";

export class EnrollmentError extends Error {
  constructor(
    public readonly code: "COURSE_NOT_FOUND" | "STUDENT_INACTIVE",
  ) {
    super(code);
  }
}

export class EnrollStudent {
  constructor(
    private readonly courses: CourseReader,
    private readonly students: StudentStatus,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(input: { courseId: string; studentId: string }) {
    const course = await this.courses.findById(input.courseId);
    if (!course) throw new EnrollmentError("COURSE_NOT_FOUND");
    assertEnrollmentOpen(course);

    const active = await this.students.isActive(input.studentId);
    if (!active) throw new EnrollmentError("STUDENT_INACTIVE");

    const created = await this.enrollments.addIfAbsent(
      input.courseId,
      input.studentId,
    );
    return {
      courseId: input.courseId,
      studentId: input.studentId,
      outcome: created ? "ENROLLED" : "ALREADY_ENROLLED",
    } as const;
  }
}
```

Here, Application owns **handling an existing enrollment** via the `ALREADY_ENROLLED` outcome. Domain enforces the open-course rule. The `active` fact comes from an external system, yet that system's API and retry logic do not appear in the use case. If the API fails, the adapter must raise an appropriate integration error; it must not arbitrarily return `false`, as doing so corrupts the meaning of "student inactive."

In a real product, you still need input validation and normalization, caller authorization checks, persistence error handling, and transactions if multiple records must update together. Those concerns do not alter the boundary ownership principles above.

### 7.4. Adapters Implement Contracts; Composition Root Wires Everything

A Prisma implementation of `EnrollmentWriter` must guarantee that `addIfAbsent` is **atomic**. Checking `exists` then calling `create` is insufficient under two concurrent requests. You can use a unique constraint `(courseId, studentId)` with an appropriate write operation, or an atomic transaction/primitive provided by the storage engine. The adapter translates unique constraint errors into `false`; other errors continue to be propagated.

```ts
// adapters/prisma-enrollment-writer.ts
import { Prisma } from "@prisma/client";
import type { PrismaClient } from "@prisma/client";
import type { EnrollmentWriter } from "../application/ports";

export class PrismaEnrollmentWriter implements EnrollmentWriter {
  constructor(private readonly db: PrismaClient) {}

  async addIfAbsent(courseId: string, studentId: string): Promise<boolean> {
    try {
      await this.db.enrollment.create({
        data: { courseId, studentId },
      });
      return true;
    } catch (error) {
      if (
        error instanceof Prisma.PrismaClientKnownRequestError &&
        error.code === "P2002"
      ) {
        return false;
      }
      throw error;
    }
  }
}
```

The example assumes the Prisma schema already defines a unique constraint on `(courseId, studentId)`; otherwise, the code does not enforce duplicate prevention. Prisma is an adapter-only detail; Domain/Application neither imports `PrismaClient` nor handles `P2002`.

In the composition root, the system wires adapters into the use case:

```ts
// bootstrap/composition-root.ts (abbreviated; required classes imported)
const useCase = new EnrollStudent(
  new PrismaCourseReader(prisma),
  new HttpStudentStatusAdapter(studentApiClient),
  new PrismaEnrollmentWriter(prisma),
);

const controller = new HttpEnrollmentController(useCase);
```

This is an example of **dependency injection**: inner objects receive contract-compliant implementations at construction time instead of instantiating `PrismaClient` or HTTP clients themselves. Concrete Prisma/HTTP imports exist only in adapters and the composition root. The controller can translate `ENROLLED` into HTTP 201 and `ALREADY_ENROLLED` into an API-contract-appropriate response; the use case has no knowledge of HTTP status codes.

### 7.5. An Example of Misplaced Boundaries

```mermaid
flowchart LR
  UI["HTTP Controller"] --> DB["PrismaClient"]
  UI --> POLICY["Enrollment rules right inside controller"]
  POLICY --> EXT["External Student SDK"]
  POLICY --> DB
  DOMAIN["Domain Course"] --> ORM["Prisma Course Model"]
```

In this design, enrollment conditions and error handling are embedded in the controller or a class accepting `Request`/ORM entities. When a CLI triggers enrollment, the team must duplicate the rules or simulate HTTP. If Prisma or the SDK changes, policy-bearing code must be edited even though enrollment behavior did not change.

**Fix:** move course invariants into Domain, coordination workflow into the use case, place ports on the Application side, move Prisma/SDK into adapters, and wire classes in the composition root. When drawing boundaries, look for reasons why code changes rather than merely splitting files by technology names.

## 8. Common Mistakes When Drawing Boundaries

### 8.1. Technical Layering Without Separating Decision Authority

A project with `controllers/`, `services/`, and `repositories/` folders can still violate Clean Architecture if `services/` imports Prisma and returns `Response`. Folder names alone do not prove a boundary. Inspect **import direction** and **who makes business decisions**.

### 8.2. Placing Interfaces in Infrastructure and Forcing Application to Import Them

Declaring `EnrollmentWriter` inside the `infrastructure` package just because the repository adapter lives there forces Application to depend outward on infrastructure. Move contracts consumed by Application into the Application module or appropriate inner area so adapters depend on the contract.

### 8.3. Dumping Everything into "shared" or "common"

A `shared` library containing HTTP DTOs, entities, and ORM helpers creates hidden cross-boundary dependencies. Only place items with **stable semantics and clear ownership** in shared areas; separate mappers per boundary. If two areas use identical terms with different meanings, they do not necessarily share a single model.

### 8.4. Equating Data Ownership with Policy Ownership

The database stores `Course` records, but that does not mean all course rules belong in stored procedures or repositories. Conversely, if an external service is the authoritative source for account status, the application's Domain does not redefine the meaning of that status. Distinguish where data is **stored**, where facts are **defined**, and where facts are **used** to make decisions.

### 8.5. Splitting Every Boundary into a Separate Service

A boundary separates change drivers and dependencies; processes and networks are deployment decisions. Splitting into microservices prematurely can complicate transactions, versioning, error observability, and operations. Establish clean module boundaries within a single application first; split services only when independent deployment, operational scale, or ownership genuinely demands it.

### 8.6. Creating a Port for Every Class Without a Boundary to Protect

A pure internal helper function does not automatically need an `IHelper` interface. A port adds value when the inside **needs a behavior fulfilled by the outside world**, or when there are distinct variants for testing/substitution. Too many abstractions without concrete responsibilities make code harder to trace without increasing independence.

## 9. Verifying Boundaries with Tests and Change Scenarios

### 9.1. Unit Testing Policies with Fake Ports

Use case unit tests can supply objects implementing the interfaces without starting Express, opening a database connection, or calling external APIs:

```ts
import { describe, expect, it } from "vitest";
import { EnrollStudent } from "../application/enroll-student";

describe("EnrollStudent", () => {
  it("returns ALREADY_ENROLLED if the write contract reports existing record", async () => {
    const useCase = new EnrollStudent(
      { findById: async () => ({ id: "course-1", registrationOpen: true }) },
      { isActive: async () => true },
      { addIfAbsent: async () => false },
    );

    const result = await useCase.execute({
      courseId: "course-1",
      studentId: "student-1",
    });

    expect(result.outcome).toBe("ALREADY_ENROLLED");
  });
});
```

Additional test cases are needed for closed courses, missing courses, inactive students, and status-service errors. For the Prisma adapter, use integration tests to verify the unique constraint and **two concurrent writes**. Unit tests prove the use case runs independently of frameworks and drivers; they are insufficient to confirm the adapter fulfills the atomic contract.

### 9.2. Change Impact Matrix

After designing, estimate which parts of the codebase need edits under various scenarios:

| Change | What should change | What should remain intact |
| --- | --- | --- |
| Web form → CLI | Input adapter and presenter | Domain rules, use cases, and outbound ports |
| PostgreSQL/Prisma → another storage technology | Persistence adapters, schema/migrations, wiring | Enrollment policy, `EnrollmentWriter` contract |
| Status service moves from REST to gRPC | `StudentStatus` adapter, config, technical error handling | Status check and enrollment creation flow |
| Open-course rule changes to schedule-based | Domain policy and possibly additional ports/data needed | Unrelated adapters, input channels |
| "Duplicate enrollment" policy changes to return an error | Use case/output contract, presentation mapping | Storage driver if atomic contract still fits |

This is an **impact forecast**, not an absolute promise. Business changes may require new data, migrations, and adapter updates as well. Technology changes can still affect performance or transactions. The question is whether **the modified parts align with the reason to change** and whether the codebase preserves the Dependency Rule.

### 9.3. Boundary Review Checklist

- [ ] Business rules are stated clearly with valid/invalid examples and named decision owners.
- [ ] Domain/Use Cases do not depend on HTTP, ORM, database schemas, or concrete SDKs.
- [ ] Outbound contracts reside on the side needing the behavior; adapters implement the contracts faithfully.
- [ ] Data crossing boundaries is converted into types owned by the inside.
- [ ] Authoritative sources for external facts are documented; integration failures are not mistaken for business states.
- [ ] Each module has a coherent reason to change; unrelated decisions are not forced to change together.
- [ ] The composition root contains wiring, not business decision rules.
- [ ] Unit tests use fakes and integration tests verify technical guarantees of adapters.
- [ ] Module/process splitting costs match change, deployment, and operational needs.

## 10. Practice Exercise

A development team has an `EnrollmentManager` class containing these behaviors:

1. Checking whether the course is open and the student is eligible.
2. Calling the student profile service's REST endpoint.
3. Creating a record with Prisma.
4. Mapping the outcome to HTTP status 201/409.
5. Sending a confirmation email using a vendor SDK.

**Tasks:**

- Classify the five behaviors by **policy**, **ownership**, and **reason to change**.
- Sketch boundaries for Entity, Use Case, inbound adapter, outbound ports, and outbound adapters.
- Draw an `A → B` diagram representing imports; mark which edges would violate the Dependency Rule if `EnrollmentManager` implemented everything.
- Propose how to test enrollment business logic without a database, SMTP/email SDK, or HTTP server.
- Suppose the email vendor changes its SDK; identify what must change and under what condition a use case might also need changes.

**Reference guide:** The open-course condition belongs to Domain; the use case orchestrates the enrollment decision and (if required by business logic) requests notification; the HTTP controller only maps request/response; separate adapters handle Prisma, the student profile API, and the email SDK. If sending email must be reliable after a successful write, consider transactions/outbox and failure recovery; if the rule for **when to send a notification** changes, that is an application/business change, not merely an SDK swap.

## 11. Conclusion

Defining architectural boundaries requires more than dividing a project into technical layers. Start with the **policies to protect**, clarify **who owns decisions, contracts, and data sources**, and separate parts that have **independent reasons to change**. Then apply the Dependency Rule to keep imports pointing toward Entities, Use Cases, and inner-owned abstractions; adapters and the composition root handle connecting real technologies.

Good boundaries enable swapping UIs, databases, frameworks, or external services without rewriting business policies. At the same time, when business rules genuinely evolve, the architecture makes it clear where to make edits, write tests, and assess impact.
