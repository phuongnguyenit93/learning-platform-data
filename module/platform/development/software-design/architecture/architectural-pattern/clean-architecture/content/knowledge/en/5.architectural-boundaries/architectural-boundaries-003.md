# Choosing Interfaces, Function Calls, or Messages for Each Boundary

## 1. The Problem: How Should Components Communicate Across Boundaries?

A learning platform has a course enrollment feature. When a learner clicks **Enroll**, the system must confirm the course is open, check eligibility conditions, save the enrollment, and possibly send a confirmation email. If all of this lives in one controller, database or email system changes will easily affect business policy directly.

Clean Architecture places policies on the inside (entities, use cases) and moves communication mechanisms, storage, and frameworks to the outside. The **Dependency Rule** requires source code dependencies to point inward. However, even after dividing responsibilities into proper layers, we still have to decide **how components communicate with one another**:

- Call a function or method directly?
- Define an interface/port and call through the port?
- Send a message for another component to process?

No single mechanism fits every boundary. Choosing a communication style depends on immediate result requirements, deployment scope, mechanism replaceability, failure cost, consistency, and scaling needs.

Objectives of this lesson in the **Architectural Boundaries** chapter:

1. Distinguish **interfaces**, **function calls**, and **messages** across different design axes.
2. Select appropriate mechanisms for domain–use case, use case–adapter, and inter-service boundaries.
3. Uphold the Dependency Rule when control flow goes from a use case to external systems.
4. Recognize requirements for synchronous, asynchronous, transaction, idempotency, and error handling behavior.
5. Write contracts and tests that allow changing UI, database, or frameworks with a clear blast radius.

## 2. Three Concepts Not Entirely on the Same Level

A **function/method call** is an execution mechanism: the caller passes arguments, the callee executes, and it may return a result or raise an error. Components in the same process typically call directly; calls may be synchronous or return a `Promise`.

An **interface** is a **source-code contract**: it describes operations, data types, and behavioral expectations required by the consumer. An interface neither executes nor transmits data by itself. Once given an implementation, the use case still normally invokes a method. In Clean Architecture, the interface lives on the inside so outer adapters depend on this contract.

A **message** is a unit of data/meaning sent to a handler or receiving system. It can travel via a queue, broker, event bus, or even an in-process dispatcher. Messages often decouple when sending and processing occur, though they only achieve durability and post-crash recovery when the transport infrastructure provides the necessary guarantees.

| Question | Function/method call | Interface/port | Message |
| --- | --- | --- | --- |
| Primary nature | Execution mechanism for an interaction | Contract between consumer and implementation | Request data or notification of an action/event |
| What does it solve? | Perform behavior, get result/error | Control dependencies, allow swapping implementations | Decouple sender–receiver, potentially decouple time and place of execution |
| Must caller know concrete implementation? | Possibly yes or no | No, when properly depending on the port | Usually only needs schema/logical destination or publisher port |
| Inherently asynchronous? | No; `async` can still be a direct call | No | No; brokers are usually async, while in-process dispatch can be synchronous |
| Automatically guarantees delivery and durability? | No | No | No; depends on broker, configuration, and handling |
| Can combine with other mechanisms? | Yes: calling a method on an interface | Yes: a method can send a message inside an adapter | Yes: application calls an `EventPublisher` port to emit messages |

Key point: **"interface or function call" is not a mutually exclusive choice**. A function call can go through an interface. Similarly, a message publisher can be implemented behind an application port.

### Minimal Example

~~~typescript
// Direct call to a domain rule.
const decision = enrollmentPolicy.canEnroll(course, student);

// Method call through an application-owned port.
interface EnrollmentStore {
  createIfAbsent(studentId: string, courseId: string): Promise<boolean>;
}
const created = await enrollmentStore.createIfAbsent(studentId, courseId);

// Message passed into an event-publishing port.
interface EnrollmentEventPublisher {
  publish(event: EnrollmentCreatedV1): Promise<void>;
}
await eventPublisher.publish(event);
~~~

All three lines can coexist in one system. The problem to solve is **when the third line is called and what reliability guarantees it carries**, rather than blindly replacing `createIfAbsent` with `publish`.

## 3. Identify Boundaries Before Choosing the Mechanism

A boundary can arise from **differences in responsibility**, **differences in technology**, **data ownership**, or **independent operability**:

- **Within the same domain:** entities call value objects or domain policies; pure functions exchange business objects.
- **Use case → domain:** the use case asks an entity to check a policy; typically a direct method call.
- **HTTP/CLI adapter → use case:** the controller converts input into application types and calls `execute`; the call can be direct.
- **Use case → storage/external service:** the use case defines a port; an outer adapter implements the port and calls the real database/API.
- **Between services or bounded contexts:** weigh synchronous request/response vs. asynchronous messaging based on goals and fault tolerance, not solely on having two processes.

~~~mermaid
flowchart LR
    H["HTTP Controller<br/>Inbound adapter"]
    U["EnrollStudent<br/>Use case"]
    D["Course / EnrollmentPolicy<br/>Domain"]
    P["EnrollmentStore<br/>Port in application"]
    A["PostgresEnrollmentStore<br/>Outbound adapter"]
    DB[("PostgreSQL")]

    H -->|"calls execute"| U
    U -->|"calls rule"| D
    U -->|"calls method via port"| P
    A -.->|"implements port"| P
    A -->|"queries"| DB
~~~

The diagram depicts **source code dependencies** through a port. At runtime, `EnrollStudent` invokes a method on the injected object, which may be `PostgresEnrollmentStore`; yet the use case's source code only knows `EnrollmentStore`. This is dependency inversion to keep policies isolated from frameworks and databases.

**Do not equate architectural boundaries with network boundaries.** Two classes in the same process can still sit on opposite sides of a vital boundary (use case and database adapter). Conversely, two services exchanging messages can still be tightly coupled if messages directly expose table schemas or one service knows too many internals of the other.

## 4. Decision Criteria

When choosing how to communicate, answer these questions first:

| Criterion | Question to answer | Impact on choice |
| --- | --- | --- |
| **Immediate result needed?** | Must the current action know success/failure before returning a response? | Favor direct calls or controlled request/response. |
| **Same process?** | Do the two components share memory and lifecycle, or deploy independently? | Same process usually starts with functions; cross-process requires handling network, retries, and versioning. |
| **Dependency boundary?** | Is the inside importing database/SDK or outer implementations? | Use a port/interface defined on the inside. |
| **Acceptable latency?** | Can notifications be processed later under eventual consistency? | Asynchronous messages may fit if appropriate. |
| **Consistency?** | Must multiple changes succeed or fail together? | Local transaction; or design a distributed workflow without assuming messages create transactions automatically. |
| **Resilience?** | If the receiver is temporarily down, how should the sender behave? | Durable queues, retries, and idempotency may fit. |
| **Number of receivers?** | Is there one immediate result needed, or multiple independent consumers interested in an event? | Events can serve multiple subscribers; request/response suits single tasks requiring results. |
| **Operational cost?** | Can the team monitor brokers, retries, dead-letter queues, and schema versioning? | Avoid messages if operational overhead outweighs decoupling execution timing. |

Avoid shortcuts like "every boundary needs an interface" or "microservices always use queues." An interface does not solve network timeouts; a queue does not automatically enforce business invariants.

### Reference Decision Tree

~~~mermaid
flowchart TD
    S["Need to communicate across a boundary"] --> Q1{"Immediate result needed<br/>to complete operation?"}
    Q1 -->|"Yes"| Q2{"In the same process?"}
    Q2 -->|"Yes"| C["Function / method call<br/>add port if dependency inversion needed"]
    Q2 -->|"No"| R["Request/response via adapter<br/>timeouts, bounded retries, clear errors"]
    Q1 -->|"No"| Q3{"Deferred processing allowed<br/>and eventual consistency acceptable?"}
    Q3 -->|"Yes"| M["Asynchronous message / event<br/>define delivery and idempotency"]
    Q3 -->|"No"| C2["Keep call in current workflow<br/>or clarify requirements"]
    C --> B["Verify Dependency Rule<br/>and data contract"]
    R --> B
    M --> B
    C2 --> B
~~~

This is an **initial design guide**, not a rigid algorithm. For example, an application might return `202 Accepted` upon accepting a heavy job and process it via a queue; in that case, business requirements accept an incomplete result. Conversely, a command sent via a message still needs a feedback mechanism if the caller genuinely needs the final outcome.

## 5. When to Use Direct Function Calls?

**Direct calls are a sensible default** between components in the same process that share a lifecycle and require immediate results. They provide a clear path, minimal operational machinery, and straightforward call-stack debugging.

Example of an entity enforcing its own rules:

~~~typescript
// domain/course.ts
export class Course {
  constructor(
    public readonly id: string,
    private readonly published: boolean,
    private readonly enrollmentDeadlineMs: number
  ) {}

  ensureCanEnroll(nowMs: number): void {
    if (!this.published) throw new Error("COURSE_NOT_PUBLISHED");
    if (nowMs > this.enrollmentDeadlineMs) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}

// application/use-case.ts (decision excerpt)
course.ensureCanEnroll(nowMs);
~~~

Here, creating `ICoursePolicyInterface` just to call one method on `Course` typically adds no value. The use case **is allowed to depend on domain** under the Dependency Rule. Keeping the call concise keeps the rule's intent clear.

Direct calls also suit:

- Pure functions calculating fees, evaluating conditions, or constructing value objects.
- A use case calling a domain service within the same layer of responsibility.
- A controller converting a request into input and calling a use case wired by the composition root.
- A presenter converting an output DTO into a JSON response within the same processing flow.

### When Do Direct Calls Become Problematic?

- A use case calls `new PrismaClient()` or SQL directly: **violates dependency direction**.
- A controller duplicates business policies: **misplaces decision ownership**.
- A synchronous function inside a request makes multiple network calls: **couples response time to other services' latency and failures**.
- The flow must run a task not needed for the immediate result, such as sending an email: **increases latency and adds unnecessary failure points**.

The solution is not necessarily messaging. If the issue is solely source-code dependency, **a port/interface with direct calls** is often enough. Messages add value only when requirements around execution timing, durability, lifecycle separation, or event distribution genuinely emerge.

## 6. When to Create an Interface/Port?

Place an interface at a boundary when **the inner layer needs a capability fulfilled by the outer layer**, such as querying data, saving an enrollment, sending notifications, calling a payment gateway, or reading system time.

Example of a use case needing to look up a course and save an enrollment:

~~~typescript
// application/ports.ts
import type { Course } from "../domain/course";

export interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

export type SaveEnrollmentOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-exists"; enrollmentId: string };

export interface EnrollmentRegistration {
  registerOnce(
    studentId: string,
    courseId: string
  ): Promise<SaveEnrollmentOutcome>;
}
~~~

Both interfaces are phrased in **application needs**. `CourseCatalog` does not mention PostgreSQL; `EnrollmentRegistration` expresses the semantics of "register once per learner–course pair" rather than a generic `save()`.

An adapter can implement the contract:

~~~typescript
// adapters/postgres-enrollment-registration.ts
import type {
  EnrollmentRegistration,
  SaveEnrollmentOutcome
} from "../application/ports";

export class PostgresEnrollmentRegistration
  implements EnrollmentRegistration {
  constructor(private readonly db: SqlDatabase) {}

  async registerOnce(
    studentId: string,
    courseId: string
  ): Promise<SaveEnrollmentOutcome> {
    // Use a transaction/unique constraint to prevent duplicate writes.
    return this.db.registerEnrollmentAtomically(studentId, courseId);
  }
}
~~~

In the example, `SqlDatabase` is an adapter helper type with a matching method; the concrete implementation must enforce the contract, such as a unique constraint on `(student_id, course_id)` and an atomic operation. Connection setup and SQL queries are omitted for clarity.

The composition root instantiates `PostgresEnrollmentRegistration` and passes it into the use case. **The use case does not import the adapter class.** If changing databases, a new implementation with the same semantics can be written. In tests, an in-memory fake port can be supplied.

### When Is an Interface Valuable?

An interface is usually beneficial if:

1. Dependency inversion between policy and infrastructure is needed.
2. Multiple valid implementations exist (real, fake, in-memory, alternative provider).
3. The contract must be tested or kept stable while outer details evolve.
4. You want to express a clear use case requirement rather than exposing a library API.

You do not need interfaces for every entity, value object, or pure function. If an interface merely mirrors a single implementation without protecting any boundary, it adds indirection and makes code harder to read.

### Where Should Interfaces Be Placed?

For **outbound ports** (the use case needs to persist data or send an external request), the interface usually belongs in **application** or an inner area aligned with the consuming need. Adapters depend on this contract.

For **inbound ports**, the use case itself can be the class called by the controller, or expose an application-declared interface if multiple entry points share a contract. A separate `IUseCase` is not always mandatory. What must be preserved is that the controller lives in the outer ring and domain/application holds no back-references to the controller.

## 7. When to Choose Messages?

Messages are useful when a component needs to announce **something that happened** or request **work that can be processed later**, especially when the receiver has an independent lifecycle and the sender does not need an immediate result.

Example: after a course enrollment succeeds, the system must send a welcome email and update reports. These two tasks can run after the enrollment response returns. They should not cause enrollment to fail merely because the email server is temporarily down.

### Distinguishing Three Common Interaction Types

| Type | Meaning | Example | How to interpret the result |
| --- | --- | --- | --- |
| **Command** | Requests the receiver to perform an action; has a primary responsible handler. | `SendEnrollmentConfirmation` | Enqueueing only means the system accepted the job; it does not prove the email was sent. |
| **Event** | Announces a business fact that already occurred. | `EnrollmentCreated` | Receivers may update read models, send emails, or run analytics. |
| **Query/request–response** | Asks for data or requires an immediate outcome. | "Does this course still have seats?" | Usually fits synchronous calls; may use RPC/HTTP via an adapter. |

An **event** should be named in the past tense, such as `EnrollmentCreated`, without commanding a specific consumer. A **command** such as `SendEnrollmentConfirmation` expresses delegation intent. The distinction matters because it determines contract ownership, retry mechanisms, and failure handling.

### Messages Do Not Automatically Guarantee "Processed"

`publish(event)` returning successfully may only mean the publisher or broker accepted the message, depending on the specific contract. It **does not inherently** mean consumers finished processing it. If the user must receive an outcome before completing a transaction, design an explicit response/acknowledgement or choose a synchronous call.

Using queues also brings additional design decisions:

- Whether late, duplicate, or out-of-order messages are acceptable.
- How senders and receivers can reprocess safely.
- Whether retries, dead-letter queues, and backlog monitoring are needed.
- When message schemas change, whether old consumers can still read them or require a new version.
- How a business workflow spanning multiple services coordinates state and compensation.

## 8. Complete Example: Synchronous for Enrollment, Messaging for Notification

Build the **Course Enrollment** feature around two independent requirements:

**Requirement A:** The learner must know immediately whether they were enrolled or already enrolled. Duplicate records are not allowed.

**Requirement B:** The confirmation email is sent afterward and can be retried if the email provider fails. Email delivery does not block returning the result of A.

### 8.1. Domain Decides Policy Only

~~~typescript
// domain/course.ts
export type CourseStatus = "draft" | "published" | "archived";

export class Course {
  constructor(
    public readonly id: string,
    private readonly status: CourseStatus,
    private readonly closeAtMs: number
  ) {}

  assertOpenForEnrollment(nowMs: number): void {
    if (this.status !== "published") {
      throw new Error("COURSE_NOT_PUBLISHED");
    }
    if (nowMs > this.closeAtMs) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}
~~~

Domain takes a timestamp and decides whether enrollment is allowed. It does not import queues, email libraries, web frameworks, or ORMs.

### 8.2. Use Case Coordinates Through Ports

~~~typescript
// application/enroll-student.ts
import type { Course } from "../domain/course";

export interface CourseCatalog {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  // If newly created, must persist the enrollment record and an
  // EnrollmentCreated event to the outbox in the SAME transaction.
  // If already exists, do not record a new creation event.
  saveIfAbsentAndRecordEvent(input: {
    studentId: string;
    courseId: string;
  }): Promise<
    | { status: "created"; enrollmentId: string }
    | { status: "already-exists"; enrollmentId: string }
  >;
}

export interface Clock {
  nowMs(): number;
}

export class EnrollStudent {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: { studentId: string; courseId: string }) {
    if (!input.studentId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");

    course.assertOpenForEnrollment(this.clock.nowMs());

    return this.enrollments.saveIfAbsentAndRecordEvent({
      studentId: input.studentId,
      courseId: course.id
    });
  }
}
~~~

The use case is still invoked by a direct method call from the controller and still receives an immediate result. `CourseCatalog` and `EnrollmentWriter` are application-defined ports. The **outbox** technique appears as an **atomic contract** requirement on the port, without making the use case aware of brokers or specific SQL statements.

### 8.3. Persistence Adapter Protects Transaction and Outbox

~~~text
BEGIN TRANSACTION
    INSERT enrollment IF ABSENT
    IF created:
        INSERT outbox_event(type="EnrollmentCreated", payload=...)
COMMIT

RETURN { status: "created" or "already-exists", enrollmentId }
~~~

This is **pseudocode**: the adapter implements it using the database's transaction mechanism. A unique constraint on `(student_id, course_id)` prevents two concurrent requests from creating duplicate enrollments. The outbox record is created only when a new enrollment is saved successfully.

**Why not "write DB then publish event" as two separate operations?** If the process crashes right after committing the DB transaction but before sending the message, the enrollment exists while the event may be lost. A transactional outbox writes the event to be published in the same transaction as the business data. After commit, an independent publisher/relay reads the outbox and sends to the broker, retrying on failure.

Outbox reduces the risk of **losing events between commit and publish**, yet it does not automatically provide exactly-once delivery: the relay may resend if it published before marking the outbox row complete. Consumers must handle duplicates safely.

### 8.4. Versioned Message Schema

~~~json
{
  "eventId": "evt-7b",
  "eventType": "EnrollmentCreated",
  "version": 1,
  "occurredAt": "2026-12-10T10:00:00Z",
  "data": {
    "enrollmentId": "enr-42",
    "studentId": "stu-17",
    "courseId": "course-9"
  }
}
~~~

The message carries only the data sufficient for consumers to identify the event and perform their responsibilities. If the email service needs the recipient address, it can query an authorized source; avoid defaulting to copying all personal data or full ORM records into messages.

`eventId` supports **deduplication**, `eventType` distinguishes meaning, and `version` manages schema evolution. If a consumer must preserve ordering per enrollment, design a partition key or state-version check; **do not assume all messages across the system always arrive in order**.

### 8.5. Overall Flow

~~~mermaid
sequenceDiagram
    actor S as Learner
    participant H as HTTP Controller
    participant U as EnrollStudent
    participant D as Domain Course
    participant P as EnrollmentWriter / Adapter
    participant DB as Database + Outbox
    participant R as Outbox Relay
    participant B as Broker
    participant C as Email Consumer

    S->>H: POST /enrollments
    H->>U: execute(input)
    U->>D: assertOpenForEnrollment(nowMs)
    D-->>U: OK or domain error
    U->>P: saveIfAbsentAndRecordEvent(input)
    P->>DB: transaction: enrollment + outbox
    DB-->>P: commit / outcome
    P-->>U: created / already-exists
    U-->>H: enrollment result
    H-->>S: 201 or 200
    R->>DB: read unpublished outbox
    DB-->>R: EnrollmentCreated
    R->>B: publish event
    B-->>C: receive event (may repeat)
    C->>C: dedup eventId + send email
~~~

In this example, the response to the learner returns after the enrollment transaction commits, **not after the email succeeds**. When the "enrolled" status must take effect immediately, the DB commit is the consistency point. Emails and reports can synchronize afterward under **eventual consistency**.

### 8.6. When Should Messaging Not Be Used Here?

If the business requirement is "only confirm enrollment completion after a payment service has approved it," the application must determine the payment outcome first or explicitly manage a pending state and compensation workflow. Merely emitting `PaymentRequested` and returning `enrolled` immediately misrepresents true state.

If the system is small and email sending does not require reliable retries, a direct call via a `NotificationSender` port may be simpler. When operational requirements evolve, you can swap the adapter or introduce messaging while preserving the domain–application boundary.

## 9. Choose Contracts Based on What the Caller Needs

Boundary design starts by asking **what must the caller understand in order to proceed?** Do not select a mechanism just because a technology name is popular.

### 9.1. Synchronous Contracts

A use case needing data to make a decision should have a contract representing the result:

~~~typescript
interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

type EnrollmentOutcome =
  | { status: "enrolled"; enrollmentId: string }
  | { status: "already-enrolled"; enrollmentId: string };
~~~

In this interface, `Promise` merely indicates the caller awaits a result that may be asynchronous at runtime. It **does not mean the call became a message**. If the implementation calls a remote API, specify timeouts, retryable errors, and consistency of returned data.

### 9.2. Message Contracts

An event should describe **what happened**, with a stable name and necessary payload:

~~~typescript
type EnrollmentCreatedV1 = {
  eventId: string;
  eventType: "EnrollmentCreated";
  version: 1;
  occurredAt: string;
  data: {
    enrollmentId: string;
    studentId: string;
    courseId: string;
  };
};
~~~

Consumers should not need to know SQL table names or publisher internal classes. Putting raw ORM entities into messages can cause a single database refactor to break multiple consumers.

### 9.3. Command Messages vs. Event Messages Differ in Ownership

For example, a command `IssueCertificate` requests an authoritative unit to issue a certificate; an event `CertificateIssued` announces that the certificate has been issued. These two names should not be treated as equivalent:

- A command can fail due to **ineligibility** or processing errors; status and reporting mechanisms are needed if the sender cares.
- An event announces **what already happened**; consumers do not "reject" that fact, though they may handle their own errors.
- Both require duplicate handling and schema evolution management when transmitted through a broker.

## 10. Changing Communication Mechanisms While Preserving the Dependency Rule

Suppose a use case initially calls a synchronous API via a port:

~~~typescript
interface NotificationSender {
  sendEnrollmentEmail(input: EnrollmentEmail): Promise<void>;
}
~~~

If the product decides to move email sending to background processing, two valid paths exist:

1. **Keep the contract when semantics are unchanged from the use case's perspective:** a new adapter accepts the request and durably enqueues the task; `sendEnrollmentEmail` should then be renamed or clearly documented as confirming **enqueued**, avoiding the misconception that the email was already sent.
2. **Change the contract to express new semantics:** application records `EnrollmentCreated` via outbox; the email consumer reacts to the event. This works well when multiple independent features care about the event.

What must be protected is **contract meaning**. Keeping the exact interface signature while changing "email sent" to "added to queue" without updating names, docs, or tests creates subtle business bugs even though imports still obey the Dependency Rule.

### Boundaries Are Where Data Conversion Happens

When an HTTP request enters a use case, the controller converts the body into an input DTO. When the use case calls a database port, the adapter converts application types into persistence records. When emitting an event, the publisher converts domain/application events into a public, versioned schema.

~~~mermaid
flowchart LR
    Req["HTTP JSON"] --> Ctrl["HTTP Adapter"]
    Ctrl --> Input["EnrollInput"]
    Input --> UC["EnrollStudent"]
    UC --> Output["EnrollResult"]
    Output --> Pres["HTTP Presenter"]
    Pres --> Resp["HTTP JSON"]
    UC --> Port["EnrollmentWriter Port"]
    Impl["Persistence Adapter"] -.-> Port
    Impl --> Store[("Database / Outbox")]
~~~

**Do not pass** `Express.Request`, `Prisma.Model`, SQL transaction objects, or broker message handles directly into entities/use cases just to save a mapping step. Those types couple policies to outer-ring details.

## 11. Recommendation Matrix by Boundary Type

| Boundary and scenario | Typically suitable choice | Rationale | Watch out for |
| --- | --- | --- | --- |
| Entity → value object/domain policy in same process | **Direct function call** | Simple; rule needs immediate result; same layer of responsibility | Keep functions pure, protect invariants |
| Use case → entity | **Direct method call** | Inward dependency into domain is valid | Domain must not import use cases |
| HTTP controller → use case | **Direct `execute` call** on injected object | Same process, current result needed | Controller only converts DTOs and responses |
| Use case → database | **Port/interface + method call** | Dependency inversion; swap DB or fake in tests | Save semantics, transactions, errors |
| Use case → payment gateway needing immediate result | **Port + request/response adapter** | Workflow requires approval outcome | Timeouts, retries, idempotency, uncertain states |
| Enrollment succeeded → send email later | **Event/outbox + consumer** when reliability is needed | Does not block main flow; retryable | At-least-once, dedup, backlog monitoring |
| Unit A asks B to run a background job | **Command message** | Decouples timing and processing capacity | Command ownership, acks, job status |
| Another system needs data for an immediate decision | **Query/request–response via adapter** | Needs current answer | Network failures, caching, availability |
| Multiple bounded contexts care about "course published" | **Versioned domain/integration event** with schema | Reduces direct coupling between publisher and consumers | Versioning, data ownership, eventual consistency |
| Pure function computing values from existing facts | **Direct call** | No I/O or reason to decouple execution time | Avoid unnecessary abstractions |

This matrix does not forbid other options; it requires concrete justification for choosing them.

## 12. Technical Risks and Guarantees That Must Be Stated Explicitly

### 12.1. Synchronous Does Not Mean Simple Over a Network

A local function call has a clear stack and cost; an adapter calling a remote API also faces timeouts, connection drops, lost responses, and retries. After a timeout, the caller may **not know** whether the receiver processed the request successfully.

Therefore, networked commands with side effects should consider **idempotency keys**, status queries, or reconciliation mechanisms. Blindly retrying a payment operation can cause duplicate processing.

### 12.2. Asynchronous Messaging Implies Eventual Consistency

When consumers process later, the data reflected on the receiving side can lag behind state committed at the source. UIs and APIs should accurately represent statuses such as `pending`, `completed`, or `failed` when users need to track progress.

Do not return a "completed" outcome merely because a message was enqueued if the actual business process is still pending.

### 12.3. Delivery, Duplicates, Ordering, and Transactions

Some brokers support acknowledgements and retries, though exact rules vary by product and configuration. Designs usually need to prepare for **at-least-once delivery**:

- Assign a stable `eventId` or business idempotency key.
- Have consumers record processed IDs or use safe upsert operations.
- Retry with backoff and limits; route persistently failing messages to a dead-letter queue or incident workflow.
- Enforce per-entity ordering if the workflow requires order; do not assume global ordering.
- Use a transactional outbox if business state and event-publishing intent must be persisted in one transaction.

"Exactly once" is rarely a simple end-to-end guarantee across databases, brokers, and external services. Design **business outcomes to remain correct under duplicate processing**.

### 12.4. Observability and Contract Evolution

When messages are processed outside the originating request, the system needs logs with `correlationId`/`eventId`, queue latency metrics, retry counts, and consumer error tracking. When changing schemas, prefer backward-compatible changes or new versions; do not rename/alter fields assuming all subscribers update simultaneously.

With port interfaces, signature changes can be caught by the compiler or tests on adapters within the same repository. With messages across independently deployed services, runtime compatibility and producer–consumer contract testing must be managed.

## 13. Testing Matched to Each Boundary Type

The three communication options lead to different kinds of tests:

| What must be proved | Appropriate test |
| --- | --- |
| Domain rejects enrollment when course is closed | Unit test calling entity method directly, no database |
| Use case calls save port after valid checks | Unit test with fake `CourseCatalog` and fake `EnrollmentWriter` |
| PostgreSQL adapter implements `registerOnce` accurately | Integration test with real database, including concurrent calls |
| Outbox emits event only when enrollment is newly created | Transaction/integration test verifying enrollment and outbox commit/rollback together |
| Consumer handles same event twice without duplicate side effects | Consumer test delivering the same `eventId` twice |
| Event schema evolution does not break consumers | Contract test against supported versions |
| Import direction obeys Dependency Rule | Architecture test/lint checking application/domain do not import adapters/frameworks |

### Unit Test for the Use Case Boundary

~~~typescript
// Illustration: no real database or broker required.
import { strict as assert } from "node:assert";

const calls: string[] = [];
const courseCatalog = {
  async findById(id: string) {
    calls.push("find-course");
    return new Course(id, true, 2000);
  }
};
const enrollmentWriter = {
  async saveIfAbsentAndRecordEvent(input: {
    studentId: string;
    courseId: string;
  }) {
    calls.push("save-enrollment");
    return { status: "created" as const, enrollmentId: "enr-42" };
  }
};
const clock = { nowMs: () => 1000 };

const useCase = new EnrollStudent(courseCatalog, enrollmentWriter, clock);
const result = await useCase.execute({
  studentId: "student-17",
  courseId: "course-9"
});

assert.deepEqual(result, { status: "created", enrollmentId: "enr-42" });
assert.deepEqual(calls, ["find-course", "save-enrollment"]);
~~~

This snippet assumes `Course` and `EnrollStudent` from earlier sections are imported. It demonstrates orchestration without booting a framework. However, fake-based tests **do not verify transactions/outbox inside adapters**; that requires integration tests.

### Message Testing Must Focus on Behavior

Do not merely assert "handler was called." For messages, higher-value test cases include: receiving the same event twice; consumer failing then retrying; receiving an unexpected version; publisher crashing after commit; consumer receiving an older event after a newer event. These tests validate the real boundary and the guarantees the system claims to provide.

## 14. Common Design Mistakes

| Practice | Consequence | Fix |
| --- | --- | --- |
| Creating an interface for every class, including pure internal functions | Extra abstractions protecting no dependency | Use direct calls within the same domain; create ports at real boundaries |
| Use case imports `PostgresEnrollmentStore` | Infrastructure details enter application | Place interface on the inside; adapter implements it |
| Routing every step of a simple workflow through an event bus | Hard-to-trace flow, extra intermediate states and error handling | Keep direct calls for steps needing immediate outcomes |
| Sending email inside the enrollment transaction | Long-held transactions, network errors trigger unwanted rollbacks | Write outbox inside transaction, then publish after commit |
| Writing DB and publishing message separately without handling failure between them | Events can be lost even though business state committed | Transactional outbox or an explicitly designed consistency mechanism |
| Treating "publish succeeded" as "consumer completed" | Returns misleading status to user | Distinguish accepted, pending, and completed |
| Event contains raw ORM objects | Consumers become coupled to database schema and implementation | Use versioned integration event schemas with minimal data |
| Consumer does not handle duplicate messages | Sends notifications or updates data multiple times | Idempotency/dedup by event ID or business key |
| Making remote RPC calls like local calls without timeouts | Hanging requests, cascading failures | Timeouts, bounded retries, circuit breakers where appropriate |
| Changing port semantics from "executed" to "queued" while keeping old name | Code compiles but business contract is misunderstood | Update naming and output to match new semantics; update tests |

## 15. Process for Choosing a Mechanism for a New Feature

1. **Describe the business goal:** what outcome does the user or system need, and when?
2. **Identify policy owners:** entities/domain policies decide rules; use cases orchestrate steps.
3. **Map responsibility and deployment boundaries:** which layers share a process, and which components use databases/APIs or deploy independently?
4. **Choose direct calls where simple enough:** especially for pure domain logic and operations needing immediate outcomes.
5. **Add ports for outward dependencies:** define interfaces and semantics on the consumer side; outer adapters implement them.
6. **Choose messaging only when deferred processing is acceptable:** confirm eventual consistency, retries, acks, and processing ownership.
7. **Specify consistency rules:** local transactions, unique constraints; if events follow commit, consider outbox and idempotency.
8. **Design boundary data:** dedicated DTOs/schemas, meaningful error codes, versioning when crossing services.
9. **Test contracts and failure modes:** fake ports for use cases, integration tests for adapters, duplicate/ordering tests for messages.
10. **Review the Dependency Rule:** no imports from domain/application into adapters or concrete outer technologies.

## 16. Practice Scenarios

**Scenario 1 — Checking learning eligibility.** A use case has already loaded `Course` and `StudentProgress`. It needs to decide whether the next lesson can unlock. Use an interface, direct method call, or event?

**Hint:** Domain policy or direct method call since the facts are already available and an immediate outcome is needed. There is no reason for a message; a port is only needed if the policy must access an external data source.

**Scenario 2 — Swapping databases.** `EnrollStudent` currently calls the Prisma client directly. What must change to follow the Dependency Rule?

**Hint:** Application defines an `EnrollmentWriter` port with clear semantics; a Prisma adapter implements the port; the composition root injects the implementation into the use case. It remains a method call, yet source dependencies now point inward.

**Scenario 3 — Issuing a certificate upon eligibility.** A user clicks "Issue Certificate" and must immediately receive either a valid outcome or a rejection. Should we just emit `CertificateIssueRequested` and return "issued"?

**Hint:** No. Either process synchronously and return the true outcome, or change the UI contract to "request accepted, processing" if a queue is needed. Reported status must match business meaning.

**Scenario 4 — Multiple post-enrollment notifications.** Email, analytics, and the course recommendation service all need to know when a learner successfully enrolls, without their results blocking enrollment completion.

**Hint:** An `EnrollmentCreated` integration event emitted after commit via outbox is a strong candidate. Each consumer processes independently with deduplication and a stable schema.

**Scenario 5 — Email consumer receives the same event twice.** Why can this happen and what should be done?

**Hint:** The broker/relay can redeliver after an error or missed ack; design an idempotent consumer, tracking `eventId` or using a business key to avoid repeating unwanted side effects.

**Scenario 6 — Interface signature stays identical, meaning changes.** The old adapter returned after sending the email; the new adapter returns as soon as it enqueues the job. Must the use case be updated?

**Hint:** Re-examine the business contract. If the use case relied on "already sent," the new adapter breaks the contract even with matching types. You can move to a `queued` result, rename the port, or introduce an event/outbox design reflecting the new state.

## 17. Key Takeaways

**Function calls** fit executing behavior and receiving clear outcomes, especially among components in the same process. **Interfaces/ports** control dependencies and shield the inside from external implementations; they can certainly be invoked via direct method calls. **Messages** fit decoupling processing time or location when the business accepts an asynchronous completion model.

The right choice depends not only on "same process vs. different process," but also on **outcome semantics, responsibility boundaries, consistency, failures, and operability**. Clean Architecture keeps policies stable through the Dependency Rule, while strong boundary design ensures every call or message honors the exact contract the system truly promises.
