# Inverting Outward Calls Through Interfaces Owned by the Policy Layer

## 1. Lesson Objectives

In Clean Architecture, the **Dependency Rule** requires source-code dependencies to point toward business policies. However, a use case still needs to read data from a database, send notifications, call payment gateways, or access external systems. How can we **call outward at runtime** without letting **inner code depend on the outside**?

The answer is to place an **interface describing the policy's needs on the inside**, so outer infrastructure components implement that interface. The use case calls through the interface; at the application startup point (*composition root*), we pass the concrete adapter object into the use case. This organization is an application of the **Dependency Inversion Principle (DIP)**.

After this lesson, learners can:

- Distinguish **runtime control flow** from **source-code dependency**.
- Design an **outbound port** using business language and place it in the policy layer that uses the port.
- Create adapters implementing the port to access databases or external services, then wire them at the composition root.
- Test use cases with fakes without booting an HTTP server, database, or framework.
- Spot Dependency Rule violations when refactoring applications.

## 2. Problem: Business Logic Needs Infrastructure Without Being Dictated by It

Suppose a learning platform has a workflow to **activate course access**:

1. Read *enrollment* information by identifier.
2. Allow activation only when enrollment is in **pending** status and the final score is at least **80/100**.
3. Update status to **active**.
4. Send an activation notice to the learner.

An implementation that tightly couples policy with technical details:

~~~ts
// Illustrating a design that violates the desired dependency direction.
import { PrismaClient } from "@prisma/client";
import { SmtpMailer } from "../infrastructure/smtp-mailer";

export async function activateEnrollment(id: string) {
  const db = new PrismaClient();
  const mailer = new SmtpMailer();
  const row = await db.enrollment.findUnique({ where: { id } });

  if (!row || row.status !== "pending" || row.finalScore < 80) {
    throw new Error("NOT_ELIGIBLE");
  }
  await db.enrollment.update({
    where: { id },
    data: { status: "active" },
  });
  await mailer.send(row.studentEmail, "Access has been activated");
}
~~~

The example above makes the use case import the ORM and email service directly, manage connections itself, and contain business policies at the same time. When writing tests for the **80** score threshold, developers may have to mock Prisma and SMTP APIs. When switching the database or email provider, the use case file must also be edited.

What needs to change is **the dependency direction at the source-code level**, not eliminating the need to use a database or email.

## 3. Two Directions Often Confused

### 3.1. Actual Call Flow Still Goes Out to Infrastructure

When a user sends a request, the use case has to ask an adapter to fetch data. After checking rules, the use case asks adapters to save changes and send notifications. That is **runtime control flow**:

~~~mermaid
sequenceDiagram
    participant Controller as HTTP controller
    participant UseCase as ActivateEnrollment
    participant Repository as Repository adapter
    participant DB as Database
    participant Notifier as Email adapter

    Controller->>UseCase: execute({ enrollmentId })
    UseCase->>Repository: getById(id), via interface
    Repository->>DB: SELECT
    DB-->>Repository: Record
    Repository-->>UseCase: Enrollment
    Note over UseCase: Check activation policy
    UseCase->>Repository: save(activated), via interface
    Repository->>DB: UPDATE
    UseCase->>Notifier: sendActivation(message), via interface
    UseCase-->>Controller: Business result
~~~

In the diagram, the use case calling outward is normal. **The Dependency Rule does not forbid runtime calls going outward.**

### 3.2. Source-Code Dependencies Must Point Toward Policy

Clean Architecture is concerned with **which file or module must know types and import definitions from which module**. After applying DIP:

~~~mermaid
flowchart TB
    subgraph Outside["Outer circle: frameworks and adapters"]
      Controller["HTTP controller"]
      SqlAdapter["PrismaEnrollmentRepository"]
      EmailAdapter["SmtpAccessNoticeSender"]
      Root["Composition root"]
    end
    subgraph Inside["Inner circle: policies"]
      UC["ActivateEnrollment use case"]
      Ports["EnrollmentRepository<br/>AccessNoticeSender (interfaces)"]
      Domain["Enrollment + activateByPolicy"]
    end

    Controller -->|"imports, calls"| UC
    UC -->|"depends on"| Ports
    UC -->|"depends on"| Domain
    SqlAdapter -->|"implements / import type"| Ports
    EmailAdapter -->|"implements / import type"| Ports
    Root --> UC
    Root --> SqlAdapter
    Root --> EmailAdapter
~~~

The adapter must know the interface it implements, whereas the interface **does not know the name or technology of the adapter**. For example, the core only requires **getById** and **save** operations; the outer layer may use Prisma/PostgreSQL today and another API tomorrow.

Key distinctions:

| Question | At *runtime* | At compile time / code organization (*source dependency*) |
| --- | --- | --- |
| Who initiates read/write operations? | The use case calls methods on the passed-in object | The use case knows only interface types inside core |
| Who performs actual I/O? | Adapters using database, email, or external systems | Adapters depend on core's interfaces |
| Who selects the implementation? | Composition root binds adapters to use case | Composition root is allowed to import both sides |
| What must obey the Dependency Rule? | Calls are not required to all go inward | **All source-code references across circles must point inward** |

This is the idea of **dependency inversion**: instead of writing **use case → database library**, we have **use case → interface owned by use case ← database adapter**. At runtime, calls still reach the database adapter.

## 4. Interface Ownership: Whoever Needs Behavior Defines the Contract

An **outbound port** is an interface for an external capability needed by a use case. Place the port in **the application/policy layer that uses it**, not inside an ORM package, SMTP package, or a module containing only infrastructure implementations.

Example:

~~~text
src/
  core/
    domain/
      enrollment.ts                  # Entity and business policy
    use-cases/
      activate-enrollment.ts         # Use case + outbound ports owned by core
  adapters/
    persistence/
      prisma-enrollment-repository.ts
    notification/
      smtp-access-notice-sender.ts
  bootstrap/
    main.ts                          # Composition root
test/
  activate-enrollment.test.ts
~~~

In a large project, ports can be split into separate files like **core/ports/enrollment-repository.ts**. File placement may vary, yet **contract ownership and import direction stay the same**.

### 4.1. Contracts Express Business Needs

A good port answers: "What does the use case need to do and get back?" rather than "What methods does the ORM provide?".

**Prefer:**

~~~ts
interface EnrollmentRepository {
  getById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}
~~~

**Avoid:**

~~~ts
// Do not put ORM details into an interface signature belonging to core.
interface EnrollmentRepository {
  findUnique(args: Prisma.EnrollmentFindUniqueArgs):
    Prisma.Prisma__EnrollmentClient<unknown>;
}
~~~

The second example makes the policy depend on Prisma types and APIs despite using the **interface** keyword. Merely adding an interface is not enough; the contract needs to be defined with business types or infrastructure-neutral DTOs.

Pay attention to three points when designing a port:

1. **Name after use case needs:** getById, save, sendActivation; avoid exposing internal operations like rawQuery, sessionFactory, or specific endpoint names.
2. **Define semantics:** whether not-found returns null or throws, what save completion means, and whether concurrent-overwrite protection is needed.
3. **Keep scope small:** a use case that only needs to read and save enrollments should not have to depend on a giant repository with dozens of methods.

Placing ports in the application layer does not mean pushing all I/O requests into entities. **Entities and pure domain policies** should be kept independent of even ports when they do not need them; the use case is responsible for orchestrating across that boundary.

## 5. TypeScript Example: Use Case Calling Outward Through Core Ports

### 5.1. Domain: Entity and Activation Rule

Illustrative file **src/core/domain/enrollment.ts**:

~~~ts
export type Enrollment = Readonly<{
  id: string;
  studentEmail: string;
  status: "pending" | "active" | "revoked";
  finalScore: number;
}>;

export class BusinessError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Pure policy function: imports no ORM, email SDK, or HTTP.
export function activateByPolicy(enrollment: Enrollment): Enrollment {
  if (enrollment.status !== "pending") {
    throw new BusinessError("ENROLLMENT_NOT_PENDING");
  }
  if (!Number.isInteger(enrollment.finalScore) ||
      enrollment.finalScore < 0 || enrollment.finalScore > 100) {
    throw new BusinessError("INVALID_FINAL_SCORE");
  }
  if (enrollment.finalScore < 80) {
    throw new BusinessError("SCORE_TOO_LOW");
  }

  return { ...enrollment, status: "active" };
}
~~~

The **activateByPolicy** function takes a domain state and returns a new domain state. It does not read SQL, send email, or mutate the input object. Therefore, this rule can be tested with plain data without any fakes.

### 5.2. Application: Use Case and Two Outbound Ports

Illustrative file **src/core/use-cases/activate-enrollment.ts**:

~~~ts
import {
  activateByPolicy,
  BusinessError,
  type Enrollment,
} from "../domain/enrollment";

// Data access port: use case defines the operations it needs.
export interface EnrollmentRepository {
  getById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

// External effect port: sends notification, unaware of SMTP.
export interface AccessNoticeSender {
  sendActivation(message: {
    enrollmentId: string;
    recipientEmail: string;
  }): Promise<void>;
}

export type ActivateEnrollmentCommand = Readonly<{
  enrollmentId: string;
}>;

export class ActivateEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly notices: AccessNoticeSender,
  ) {}

  async execute(
    command: ActivateEnrollmentCommand,
  ): Promise<{ enrollmentId: string; status: "active" }> {
    const enrollment = await this.enrollments.getById(command.enrollmentId);
    if (!enrollment) {
      throw new BusinessError("ENROLLMENT_NOT_FOUND");
    }

    const activated = activateByPolicy(enrollment);
    await this.enrollments.save(activated);
    await this.notices.sendActivation({
      enrollmentId: activated.id,
      recipientEmail: activated.studentEmail,
    });

    return { enrollmentId: activated.id, status: "active" };
  }
}
~~~

Notice:

- **ActivateEnrollment** imports only domain code at the same or inner layer. It does not import **PrismaClient**, **SmtpMailer**, HTTP request/response, or a dependency injection framework.
- Both interfaces live in core because **core owns the requirements**: "find/save an Enrollment" and "notify activation".
- Constructor injection is plain TypeScript. The use case does not need to know which DI container is used, or even whether one exists.
- The **ActivateEnrollmentCommand** input type and output are application data, not HTTP status codes or ORM records.
- Ports state external effects without dictating providers; adapters are responsible for translating specific technology data and errors.

**Reliability note:** The illustrative snippet saves state first and then sends email. If sending email fails, the enrollment is **already active** while execute may throw. This is a consistency issue between the database and external systems, not automatically solved by the Dependency Rule. In a real system, a **transactional outbox** can be used: save state and the notification event in the same transaction, then have a worker send notifications with retry/idempotency. Success/failure contracts must be clearly defined, especially when clients retry.

### 5.3. Infrastructure: Adapters Depend on Inner Ports

Example of an adapter using Prisma. Illustrative file **src/adapters/persistence/prisma-enrollment-repository.ts**:

~~~ts
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../../core/domain/enrollment";
import type { EnrollmentRepository } from
  "../../core/use-cases/activate-enrollment";

function parseStatus(value: string): Enrollment["status"] {
  if (value === "pending" || value === "active" || value === "revoked") {
    return value;
  }
  throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
}

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: PrismaClient) {}

  async getById(id: string): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findUnique({ where: { id } });
    if (!row) return null;

    return {
      id: row.id,
      studentEmail: row.studentEmail,
      status: parseStatus(row.status),
      finalScore: row.finalScore,
    };
  }

  async save(enrollment: Enrollment): Promise<void> {
    await this.db.enrollment.update({
      where: { id: enrollment.id },
      data: { status: enrollment.status },
    });
  }
}
~~~

The example assumes the Prisma schema has an **enrollment** model with matching fields. When integrating into a project, model names, enum types, and persistence rules must match the real schema. **The key point is import direction:** the adapter imports types from core, while core does not import the adapter or Prisma at all. The **parseStatus** function also shows that data conversion/validation belongs to the adapter, rather than forcing core to understand a database type.

The notification adapter has the same dependency direction. Illustrative file **src/adapters/notification/smtp-access-notice-sender.ts**:

~~~ts
import type { AccessNoticeSender } from
  "../../core/use-cases/activate-enrollment";

// Adapter's internal contract with the actual email-sending library.
type MailClient = {
  send(input: {
    to: string;
    subject: string;
    text: string;
  }): Promise<void>;
};

export class SmtpAccessNoticeSender implements AccessNoticeSender {
  constructor(private readonly mail: MailClient) {}

  async sendActivation(message: {
    enrollmentId: string;
    recipientEmail: string;
  }): Promise<void> {
    await this.mail.send({
      to: message.recipientEmail,
      subject: "Learning access has been activated",
      text: "Enrollment " + message.enrollmentId +
        " has been successfully activated.",
    });
  }
}
~~~

If later switching from SMTP to another provider's email API, only the adapter and relevant wiring need to change when the **AccessNoticeSender** contract stays unchanged.

### 5.4. Composition Root: Wiring Ports to Implementations

At application startup, outer-layer code is allowed to know both the use case and adapters:

~~~ts
// Pseudocode in bootstrap/main.ts; dbClient and mailClient
// are dependencies already initialized in the outer layer.
const enrollmentRepository = new PrismaEnrollmentRepository(dbClient);
const noticeSender = new SmtpAccessNoticeSender(mailClient);

const activateEnrollment = new ActivateEnrollment(
  enrollmentRepository,
  noticeSender,
);

// The controller receives the use case, rather than creating PrismaClient itself.
const controller = new ActivateEnrollmentHttpController(activateEnrollment);
router.post("/enrollments/activate", controller.handle);
~~~

The composition root selects and configures implementations, then passes the created objects into constructors. **DIP does not mean you must use a DI framework**. A plain initialization function is enough to wire dependencies. Only here do concrete adapter names need to be known.

## 6. Testing Without Booting Infrastructure

Because the use case depends on interfaces, tests can supply in-memory implementations:

Illustrative file **test/activate-enrollment.test.ts**, using Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import type { Enrollment } from "../src/core/domain/enrollment";
import {
  ActivateEnrollment,
  type AccessNoticeSender,
  type EnrollmentRepository,
} from "../src/core/use-cases/activate-enrollment";

const eligible: Enrollment = {
  id: "enr-1",
  studentEmail: "learner@example.test",
  status: "pending",
  finalScore: 86,
};

class FakeEnrollments implements EnrollmentRepository {
  private readonly rows = new Map<string, Enrollment>();
  saveCalls = 0;

  constructor(...initial: Enrollment[]) {
    for (const enrollment of initial) {
      this.rows.set(enrollment.id, { ...enrollment });
    }
  }

  async getById(id: string): Promise<Enrollment | null> {
    const value = this.rows.get(id);
    return value ? { ...value } : null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    this.rows.set(enrollment.id, { ...enrollment });
    this.saveCalls += 1;
  }

  snapshot(id: string): Enrollment | null {
    const value = this.rows.get(id);
    return value ? { ...value } : null;
  }
}

class FakeNotices implements AccessNoticeSender {
  readonly sent: Array<{
    enrollmentId: string;
    recipientEmail: string;
  }> = [];

  async sendActivation(message: {
    enrollmentId: string;
    recipientEmail: string;
  }): Promise<void> {
    this.sent.push({ ...message });
  }
}

function fixture(...initial: Enrollment[]) {
  const enrollments = new FakeEnrollments(...initial);
  const notices = new FakeNotices();
  return {
    enrollments,
    notices,
    useCase: new ActivateEnrollment(enrollments, notices),
  };
}

describe("ActivateEnrollment", () => {
  it("activates and requests notification when eligible", async () => {
    const { enrollments, notices, useCase } = fixture(eligible);

    await expect(useCase.execute({ enrollmentId: "enr-1" }))
      .resolves.toEqual({ enrollmentId: "enr-1", status: "active" });

    expect(enrollments.snapshot("enr-1")?.status).toBe("active");
    expect(enrollments.saveCalls).toBe(1);
    expect(notices.sent).toEqual([{
      enrollmentId: "enr-1",
      recipientEmail: "learner@example.test",
    }]);
  });

  it("rejects low score and produces no external side effects", async () => {
    const { enrollments, notices, useCase } = fixture({
      ...eligible,
      finalScore: 79,
    });

    await expect(useCase.execute({ enrollmentId: "enr-1" }))
      .rejects.toThrow("SCORE_TOO_LOW");

    expect(enrollments.saveCalls).toBe(0);
    expect(notices.sent).toEqual([]);
  });

  it("rejects invalid status", async () => {
    const { enrollments, notices, useCase } = fixture({
      ...eligible,
      status: "active",
    });

    await expect(useCase.execute({ enrollmentId: "enr-1" }))
      .rejects.toThrow("ENROLLMENT_NOT_PENDING");

    expect(enrollments.saveCalls).toBe(0);
    expect(notices.sent).toEqual([]);
  });

  it("reports not found and performs neither write nor send", async () => {
    const { enrollments, notices, useCase } = fixture();

    await expect(useCase.execute({ enrollmentId: "unknown" }))
      .rejects.toThrow("ENROLLMENT_NOT_FOUND");

    expect(enrollments.saveCalls).toBe(0);
    expect(notices.sent).toEqual([]);
  });
});
~~~

The test above runs with **npx vitest run test/activate-enrollment.test.ts** in a TypeScript project with Vitest installed. It does not need to instantiate Prisma, open a database connection, or connect to an SMTP server. The fakes simulate only **contracts defined by core**, so they are small and easy to control.

Three aspects should be verified:

- **Outcome:** the use case returns active status when conditions are met and throws errors when not.
- **Side effects via ports:** save and sendActivation are called only for valid cases.
- **Input isolation:** the fake returns copies of data; tests observe the saved result rather than accidentally relying on sharing the same object reference.

Do not conclude that fakes prove an SQL adapter or SMTP adapter works properly. Connection handling, data mapping, UPDATE statements, timeouts, and provider contracts belong to **integration tests / contract tests**; user journeys through HTTP/UI belong to **end-to-end tests**.

## 7. Port Design Scenarios to Consider

| Scenario | Design under Dependency Rule | Notes |
| --- | --- | --- |
| Use case needs order data | **OrderReader/OrderRepository** interface in core | Do not return annotated models or ORM types |
| Use case needs to process payment | **PaymentGateway** interface in core | Define idempotency, transaction states, and error translation |
| Use case needs current time | **Clock** interface or time-provider function in core | Tests use a fixed clock, independent of machine time |
| Use case needs to send email / publish event | **Notifier/EventPublisher** interface in core | Clarify synchronous sending vs. via outbox |
| Use case needs to return data to web/mobile | Return neutral output DTO or call output boundary in core | Outer presenter/controller converts to JSON/ViewModel |
| Multiple database adapters exist | Each adapter implements the same required contract | Contract tests help catch semantic drift between adapters |

### 7.1. Same Principle for Output Boundaries / Presenters

Some Clean Architecture variations, especially following *Input/Output Boundary*, have the use case invoke an **output port/presenter** interface:

~~~ts
// Interface defined in the use case layer
interface ActivationOutputBoundary {
  presentSuccess(output: { enrollmentId: string }): void;
  presentFailure(output: { code: string }): void;
}

// Use case calls outputBoundary.presentSuccess(...) at runtime.
// Outer presenter implements the interface and converts output to ViewModel.
~~~

The use case calls a presenter object in the outer circle, yet **the presenter interface is still declared in the inner circle**. Thus, call direction and dependency direction still differ just as with repositories. However, if the use case only needs to return a simple DTO as in the main example, adding a presenter interface is not mandatory.

### 7.2. Ports Do Not Necessarily Imply Mocks

A port is an **architectural boundary**; fakes, stubs, and mocks are merely testing implementations:

- **Stub:** returns pre-prepared data, e.g., a repository returning an Enrollment with finalScore = 86.
- **Fake:** keeps simple working state, e.g., a repository backed by a Map.
- **Mock/spy:** records significant calls to verify external interactions, e.g., how many times notification sending was requested.

Do not create ports just to "mock a class". A port is useful when it represents a dependency core needs to control, especially for I/O, time, ID generation, or third-party services. A pure scoring function usually does not need its own interface.

## 8. Common Mistakes and How to Spot Them

### Mistake 1: Interface Exists But Lives on the Wrong Side

~~~text
core/use-case.ts  -->  infrastructure/repository-interface.ts
                                    ^
infrastructure/prisma-repository.ts-+
~~~

Even though the use case only imports an interface, the interface still belongs to the infrastructure module. This **has not inverted the dependency**: core still has to reference the outside. Move the required contract into core and let the adapter import inward into core.

### Mistake 2: Port Exposes External Library Data/Types

Returning **PrismaPromise**, **ResultSet**, **HttpResponse**, or SDK-bound DTOs from a port pulls infrastructure dependencies into policies. Adapters should convert them into neutral entities/DTOs. Also avoid letting database-specific exceptions surface throughout use cases if they do not belong to the application contract.

### Mistake 3: Core Uses a Service Locator to Fetch Implementations Itself

~~~ts
// Wrong direction: use case must know container and adapter name.
const repository = globalContainer.resolve("PrismaEnrollmentRepository");
~~~

This shifts the dependency from direct import to runtime configuration dependency, while still tying core to the service lookup mechanism and infrastructure names. Use **constructor injection**, and have the composition root perform resolution and wiring.

### Mistake 4: Assuming Dependency Inversion Solves Transactions Automatically

Interfaces do not automatically guarantee atomicity, consistency, or retries. For example, **save then send email** can partially succeed. When business rules require multiple changes to happen together, design an appropriate transaction/UnitOfWork or outbox contract and test that property against real infrastructure.

### Mistake 5: Circular Dependencies or Overly Broad Abstractions

If **core → adapters → core**, the design has created a dependency cycle and risks violating the Dependency Rule. If a single interface holds every database operation, the use case gets coupled to many capabilities it does not use. Keep ports small around each use case's needs and establish module import checks.

## 9. Refactoring and Verifying Dependency Direction

When splitting an existing system into Clean Architecture, proceed in order:

1. **Identify business decisions**: conditions, invariants, input/output data of the use case; extract into entities or pure policies.
2. **List outward calls**: repositories, APIs, email, clock, payment gateways, message buses. Each call needs a corresponding contract if core currently depends on technical details.
3. **Place ports where the need is owned**: interfaces and DTOs state only what the use case needs, without ORM/SDK types.
4. **Move I/O into adapters**: adapters implement ports and convert data and technical errors; replace core's imports with interfaces.
5. **Wire at the composition root**: instantiate concrete implementations and pass them via constructor to the use case.
6. **Test by layer**: unit/use-case tests with fakes, adapter integration tests with appropriate infrastructure; check module import rules to prevent reverse dependencies from reappearing.

For example, static rules can enforce: **core/** must not import anything from **adapters/**, **bootstrap/**, or infrastructure SDKs. ESLint boundaries or dependency-graph analyzers can be configured for automated CI checks; tool choice depends on the ecosystem.

### Self-Check Questions

1. If Prisma is replaced with raw SQL, which files need to change? **Do the use case and entity need edits?**
2. If you need to run the 80-score-threshold test without a database/email server, can you instantiate the use case using only fakes?
3. If the repository interface lives in the infrastructure module and the use case imports that interface, is the Dependency Rule satisfied?
4. If the use case calls the adapter at runtime, does that automatically violate the Dependency Rule?
5. If email fails after a successful save, does the port or a transaction/outbox need to change to meet business commitments?

**Suggested answers:** (1) ideally only the adapter and composition root change; (2) yes, as in the test in section 6; (3) no, because the import direction still goes outward; (4) no, as long as the depended-upon types remain owned by the inner circle; (5) semantics must be clarified and consistency addressed—inverting imports alone cannot solve it.

## 10. Conclusion

In Clean Architecture, **outward calls do not mean outward source-code dependencies**. Use cases still need databases, email, and external systems, yet should know only **interfaces owned by the policy layer**. Outer adapters fulfill those contracts; the composition root chooses implementations; tests replace adapters with fakes to verify core logic without running infrastructure.

This is how the Dependency Rule and Dependency Inversion are practiced to separate **business policies** from **UI, databases, and frameworks**. The benefit lies not in adding lots of interface layers, but in placing dependency boundaries accurately: when technical details change, rules and use cases can stay intact, easier to test, and easier to refactor.
