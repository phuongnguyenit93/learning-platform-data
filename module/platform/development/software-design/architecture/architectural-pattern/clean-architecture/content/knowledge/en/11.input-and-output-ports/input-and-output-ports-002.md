# Output Ports for Persistence, Payments, Notifications, and Other Outbound Needs

## 1. What Problem Do Output Ports Solve?

In a learning platform, a **paid course enrollment** use case must interact with many things outside business policy: reading the course from a database, saving the enrollment record, creating a payment session, and requesting instructions to be sent to the learner. If the use case directly imports Prisma, a payment gateway's HTTP SDK, or an email-sending API, technology decisions become entangled with the enrollment workflow.

An **output port**, in the sense of an **outbound port / driven port**, is a contract owned by the inner architecture to state clearly: *"I need this capability from the outside world; I do not need to know which technology provides it."* Depending on the language and design, the contract may be an interface, protocol, or function type.

For example:

- The use case needs to **persist a unique enrollment**, without knowing whether the database is PostgreSQL or MongoDB.
- The use case needs to **create a payment link** for an amount determined by the domain, without knowing whether the provider uses REST or gRPC.
- The use case needs to **record a notification request** with a deduplication key, without knowing whether the adapter uses email, a message broker, or another notification service.
- The use case needs to **read the course catalog, check learner status, get the current time, and generate IDs**, which can also go through appropriate output ports.

This is part of the **Dependency Rule** in Clean Architecture: the use case depends on an inner abstraction; outer adapters depend on that abstraction to implement it. Consequently, business policy does not have to change merely because the UI, database, framework, or SDK changes.

After this lesson, the reader will be able to:

1. Distinguish input ports, output ports for external systems, and output boundaries for presenters.
2. Design outbound contracts for persistence, payments, notifications, and other needs in the language of the use case.
3. Choose appropriate data types, outcomes, errors, timing, and consistency guarantees for each port.
4. Wire implementations via adapters and a composition root without making the Application layer import technology.
5. Analyze idempotency, transactions, outbox patterns, timeouts, and testing across boundaries.

## 2. Distinguishing Three Concepts That May All Be Called "Port"

In Clean Architecture literature, the term **output port** is sometimes used with two different meanings. Recognize the context instead of applying a name mechanically.

| Concept | Who calls it? | Purpose | Example |
| --- | --- | --- | --- |
| **Input port / input boundary** | Inbound adapter calls into the use case | Exposes operations the application can perform | StartEnrollment.execute(input) |
| **Outbound port / driven port** | Use case calls an abstraction | Requests persistence, payment, notification, clock, or external services | EnrollmentStore, PaymentCheckout, NotificationDispatch |
| **Output boundary for presenter** | Use case calls a result-presentation contract | Passes application outcomes to a presenter without UI coupling | StartEnrollmentOutputBoundary.present(responseModel) |

In some presentations of Clean Architecture, **output port** mainly refers to the **output boundary** implemented by a presenter. In Ports and Adapters / Hexagonal Architecture, **output port** usually refers to an **outbound/driven port**. This lesson focuses on the second meaning per the topic: **the capabilities the Application needs from persistence, payments, notifications, and the outside world**.

A presenter output boundary is still valuable, but **never equate a presenter with a PaymentGateway**. A presenter transforms application data into display data; a PaymentGateway performs an integration action against a payment system.

### 2.1. Dependency Direction and Call Direction

In the diagram below, an arrow **A → B** means **A's source code depends on B**, not the runtime call order.

~~~mermaid
flowchart TB
  subgraph OUTER["Outer Layers: Interface Adapters / Frameworks & Drivers"]
    WEB["HTTP Controller / Presenter"]
    DATABASE["Prisma Enrollment Adapter"]
    PAYMENT["Payment Provider Adapter"]
    NOTIFY["Notification Queue Adapter"]
    BOOT["Composition Root"]
  end
  subgraph APP["Application / Use Case"]
    INPUT["StartEnrollment Input Port"]
    UC["StartEnrollment Interactor"]
    STORAGE["EnrollmentStore Outbound Port"]
    PAYPORT["PaymentCheckout Outbound Port"]
    MESSAGE["NotificationDispatch Outbound Port"]
    COURSEPORT["CourseReader Outbound Port"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering Entity"]
  end
  WEB --> INPUT
  UC --> INPUT
  UC --> STORAGE
  UC --> PAYPORT
  UC --> MESSAGE
  UC --> COURSEPORT
  UC --> COURSE
  DATABASE --> STORAGE
  PAYMENT --> PAYPORT
  NOTIFY --> MESSAGE
  BOOT --> WEB
  BOOT --> DATABASE
  BOOT --> PAYMENT
  BOOT --> NOTIFY
  BOOT --> UC
  COURSEPORT --> COURSE
~~~

At runtime, StartEnrollment may call `createCheckout` on a reference typed as PaymentCheckout. The actual object executing is the payment provider's adapter **injected** at the composition root. Calls may flow outward; **source-code dependencies** still point inward toward inner contracts.

## 3. Principles for Designing a Good Outbound Port

### 3.1. The Side Needing the Behavior Owns the Contract

A use case that must record an enrollment only needs a meaningful capability such as **reservePendingEnrollment**. If the interface requires `PrismaClient`, `TransactionClient`, `Model`, or table names, the use case has been forced to know persistence details.

Similarly, when initiating payment, the contract should speak in terms of **enrollmentId, amountVnd, idempotencyKey** rather than forcing the use case to know the provider's request types. The adapter's job is to translate data between the two worlds.

The contract ownership rule can be stated concisely:

> The Application decides **what behavior and guarantees it needs**; the adapter decides **which technology satisfies them**.

Not every interface automatically obeys the Dependency Rule. If the PaymentCheckout interface lives in an infrastructure package and the Application must import that package, the dependency direction is still wrong.

### 3.2. Name After Capabilities and Business Language

| Technology-coupled contract | Need-oriented contract | Why is it better? |
| --- | --- | --- |
| PrismaEnrollmentRepository | EnrollmentStore | Not tied to an ORM |
| StripePaymentClient | PaymentCheckout | Not tied to one provider |
| SendGridEmailApi | NotificationDispatch | Not tied to a specific SDK |
| HttpCourseService | CourseReader | Does not force reading via HTTP |
| RedisClockCache | Clock or TimeSource | States a time need, not a technical mechanism |

A generic interface named GenericRepository<T> with dozens of methods is not automatically good design. **Ports narrowed to use-case needs** are usually easier to understand, mock, and contract-test than oversized CRUD ports.

### 3.3. Pass Only Data Types Owned by the Inner Layers

Port input/output types must fit the language of the Application or Domain:

- Good: EnrollmentId, LearnerId, AmountVnd, payment reference, checkout URL, normalized outcomes, application error codes.
- Avoid: Express.Request, HTTP.Response, Prisma row, raw webhook payload, SDK payment session object, SMTP transport, or database transaction context.
- For money: specify the **unit** (whole VND, minor units, or decimal), **currency**, rounding rules, and valid bounds. Never let an adapter assume cents while the use case assumes VND.
- For time: specify timestamps, timezones, expiration windows, and time sources whenever they affect business logic.

**Passing a neutral DTO into a port does not make it a Domain Entity.** The Application may define request/result DTOs to keep contracts concise. When a Domain Entity carries important behavior, a persistence port may return the Entity or a mapped snapshot, but it must never leak ORM models.

### 3.4. A Contract Includes Semantics, Not Just Signatures

Two implementations with the exact same TypeScript signature are not necessarily interchangeable. For example:

~~~ts
interface EnrollmentStore {
  reserve(input: ReserveInput): Promise<ReserveResult>;
}
~~~

A real contract must also clarify:

1. **Uniqueness:** how many enrollments may one learner have for the same course?
2. **Atomicity:** can two concurrent requests create two records?
3. **Price immutability:** if the same request is retried after tuition changes, is the amount due the locked-in price or the new price?
4. **Idempotency:** does repeating the call return the same result without creating new side effects?
5. **Errors:** if the database is unavailable or disconnects after commit, can the caller know the final outcome?

These guarantees should be documented alongside the port and verified with contract/integration tests. **An interface does not create atomicity by itself**; the adapter and real system must provide the appropriate mechanisms.

## 4. Three Major Categories of Output Ports

| Category | Application need | Suggested contract | What infrastructure is allowed to know |
| --- | --- | --- | --- |
| **Persistence** | Read courses, reserve seats, create unique enrollments, update state | CourseReader, EnrollmentStore | SQL/ORM/schema, locks, transactions, indexes |
| **Payment** | Create checkout sessions, reconcile status, refund per application decision | PaymentCheckout, PaymentStatusReader, RefundGateway | API keys, SDKs, endpoints, retries, provider error codes |
| **Notification** | Request message delivery or reliably record notification jobs | NotificationDispatch, NotificationOutbox | Email/SMS/push provider, transport templates, queues |

Beyond these three categories, a use case may need other ports: StudentDirectory for learner status, Clock for time, IdGenerator for ID generation, FileStorage, SearchIndex, FraudCheck, AuditLog, or digital signature services. Not every technical dependency needs its own interface; add a port only when there is a **clear need to protect a boundary**.

### 4.1. Persistence Ports

A persistence port should state what the application needs: **look up information, create uniquely, update state conditionally, ensure transactions**. It should not expose SQL queries or ORM include/join syntax.

A generic `save` method can hide risks:

~~~ts
// Ambiguous contract:
save(enrollment: Enrollment): Promise<void>;

// Clearer semantics:
reservePendingEnrollment(
  input: ReservePendingInput,
): Promise<ReservePendingResult>;
~~~

In the second example, the contract can specify **preserving the locked-in price** and **at most one enrollment per learner/course pair**. Infrastructure can use unique constraints and transactions to uphold these requirements.

### 4.2. Payment Ports

PaymentCheckout should not directly accept Card objects, card numbers, sensitive tokens, or SDK models if the use case only needs to create a payment session. The payment adapter must manage credentials, convert currency units, authenticate with the provider, and handle errors per contract.

**Distinguish these points in time:**

- **Creating checkout:** only produces payment instructions/links; **cannot conclude payment succeeded**.
- **Payment confirmed:** information from a verified webhook or trustworthy reconciliation proves the transaction status.
- **Recording paid status in business state:** the Application updates Enrollment status after checking that the event matches the order, amount, transaction, and has not been processed before.

A successful HTTP redirect or a provider returning a checkout URL **is not** proof that funds were collected.

### 4.3. Notification Ports

These two contracts carry different meanings:

~~~ts
// Request immediate send; may fail if the provider is unavailable.
send(message: Notification): Promise<void>;

// Accept a notification job for asynchronous processing.
enqueue(message: NotificationJob): Promise<void>;
~~~

**Successful enqueueing** proves only that the system accepted the job per contract; it does **not** prove the email reached the recipient's inbox. You must clarify who manages retries, dedupe keys, dead-letter queues, and delivery deadlines.

If a notification must be reliably requested after updating payment status, a **transactional outbox** is often appropriate: write the state change and the event to publish **in the same database transaction**, then have a worker forward the event to the queue or provider. Making two separate I/O calls inside a use case **does not automatically** create a distributed transaction.

## 5. End-to-End Example: Starting a Paid Course Enrollment

Suppose a learner enrolls in a paid course. Product policy:

1. Only open courses may create a **new enrollment**.
2. Tuition uses **whole VND**, non-negative, and must be a safe integer.
3. One learner has at most one enrollment for the same course. An enrollment awaiting payment can be accessed again.
4. On initial reservation, the system **locks in the amount** on the enrollment record. Retries do not automatically change that amount.
5. The use case can create a checkout for a pending enrollment and request instructions to be sent.
6. Creating checkout **does not** transition enrollment status to **PAID**. Payment status is confirmed by a separate workflow.

This example illustrates how to design output ports. It is **not yet a complete production payment flow**: transactions, reconciliation, idempotency, and notification guarantees are analyzed separately in later sections.

### 5.1. Domain Entity Enforces Course Policy

~~~ts
// src/domain/course-offering.ts
export class DomainError extends Error {
  constructor(
    public readonly code: "INVALID_COURSE" | "REGISTRATION_CLOSED",
  ) {
    super(code);
    this.name = "DomainError";
  }
}

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly tuitionVnd: number,
    private readonly acceptingEnrollment: boolean,
  ) {
    if (
      typeof id !== "string" || !id.trim() ||
      !Number.isSafeInteger(tuitionVnd) || tuitionVnd < 0
    ) {
      throw new DomainError("INVALID_COURSE");
    }
  }

  assertCanEnroll(): void {
    if (!this.acceptingEnrollment) {
      throw new DomainError("REGISTRATION_CLOSED");
    }
  }
}
~~~

The entity knows what makes a course open and tuition valid, without importing HTTP, Prisma, email libraries, or payment SDKs.

### 5.2. Outbound Ports Defined by the Application

~~~ts
// src/application/outbound-ports.ts
import type { CourseOffering } from "../domain/course-offering";

export interface CourseReader {
  findById(courseId: string): Promise<CourseOffering | null>;
}

export type ReservePendingInput = Readonly<{
  learnerId: string;
  courseId: string;
  amountVnd: number;
}>;

export type ReservePendingResult = Readonly<{
  enrollmentId: string;
  amountVnd: number; // Price locked at reservation time.
  state: "PENDING_PAYMENT" | "PAID";
}>;

export interface EnrollmentStore {
  /**
   * Creates or returns an existing enrollment for the learner/course pair.
   * Atomic under concurrent calls. If already present, preserves amountVnd.
   */
  reservePending(
    input: ReservePendingInput,
  ): Promise<ReservePendingResult>;
}

export type CheckoutDetails = Readonly<{
  checkoutUrl: string;
  providerReference: string;
}>;

export interface PaymentCheckout {
  /**
   * With the same idempotencyKey and same payload, does not unintentionally
   * create a new payment session on retries.
   */
  createCheckout(input: {
    enrollmentId: string;
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<CheckoutDetails>;
}

export interface NotificationDispatch {
  /**
   * Accepts a notification job. dedupeKey prevents duplicate creation
   * per contract; does not guarantee email delivery.
   */
  enqueuePaymentInstructions(input: {
    learnerId: string;
    enrollmentId: string;
    checkoutUrl: string;
    dedupeKey: string;
  }): Promise<void>;
}
~~~

Notable points:

- **EnrollmentStore** locks in the price and ensures uniqueness in one business-meaningful operation; the use case does not manually perform a separate SELECT followed by INSERT.
- **PaymentCheckout** has no `getStripeSession` method and takes no SDK objects. It speaks in terms of checkout by enrollment ID and amount.
- **NotificationDispatch** speaks of a notification job and a deduplication key; it is not coupled to SMTP or any provider.
- All three interfaces reside on the Application side, so adapters implement them from the outside.

**`idempotencyKey` semantics must be enforced by the adapter/provider.** If the provider does not support idempotency natively, the adapter must implement lookup/recording and safe recovery strategies. A method signature alone does not provide that guarantee.

### 5.3. Input Port / Use Case Orchestrates via Output Ports

~~~ts
// src/application/start-enrollment.ts
import type {
  CourseReader,
  EnrollmentStore,
  PaymentCheckout,
  NotificationDispatch,
} from "./outbound-ports";

export type StartEnrollmentInput = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type StartEnrollmentResult =
  | Readonly<{
      outcome: "PAYMENT_REQUIRED";
      enrollmentId: string;
      checkoutUrl: string;
    }>
  | Readonly<{
      outcome: "ALREADY_PAID";
      enrollmentId: string;
    }>;

export interface StartEnrollmentInputPort {
  execute(input: StartEnrollmentInput): Promise<StartEnrollmentResult>;
}

export class StartEnrollment implements StartEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentStore,
    private readonly payments: PaymentCheckout,
    private readonly notifications: NotificationDispatch,
  ) {}

  async execute(input: StartEnrollmentInput): Promise<StartEnrollmentResult> {
    if (
      typeof input?.learnerId !== "string" || !input.learnerId.trim() ||
      typeof input?.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");
    course.assertCanEnroll();

    const reservation = await this.enrollments.reservePending({
      learnerId: input.learnerId,
      courseId: course.id,
      amountVnd: course.tuitionVnd,
    });

    if (reservation.state === "PAID") {
      return {
        outcome: "ALREADY_PAID",
        enrollmentId: reservation.enrollmentId,
      };
    }

    // Stable key per enrollment record; do not generate a new key on every retry.
    const key = "checkout:" + reservation.enrollmentId;
    const checkout = await this.payments.createCheckout({
      enrollmentId: reservation.enrollmentId,
      amountVnd: reservation.amountVnd,
      idempotencyKey: key,
    });

    await this.notifications.enqueuePaymentInstructions({
      learnerId: input.learnerId,
      enrollmentId: reservation.enrollmentId,
      checkoutUrl: checkout.checkoutUrl,
      dedupeKey: "payment-instructions:" + reservation.enrollmentId,
    });

    return {
      outcome: "PAYMENT_REQUIRED",
      enrollmentId: reservation.enrollmentId,
      checkoutUrl: checkout.checkoutUrl,
    };
  }
}
~~~

The Application decides the **order**: read course, reserve seat, create checkout, enqueue notification, and return result. The Domain decides **whether enrollment is open and tuition is valid**. Infrastructure decides **how to write to the database, call the provider, and accept the notification job**.

The use case does not return an Express `Response` and does not import Prisma/SDKs. An HTTP controller can map `PAYMENT_REQUIRED` to HTTP 200 or 201 depending on the API contract, but **must never conclude payment is already completed**.

The example treats **StartEnrollment** as requesting enrollment while the course is open, including retries. If learners need to **look up or resume payment for an existing enrollment after the course closes**, specify that business rule separately and provide an appropriate lookup/resume use case rather than imposing "course open for new enrollment" on all queries for existing enrollments.

**Important limitation:** The four read/write/checkout/notification calls above do not form a distributed transaction. If `PaymentCheckout` succeeds but `enqueue` fails, the use case throws after having created the record and checkout. Retrying with a stable key reduces duplicate risk; ensuring notifications are never lost requires an explicitly designed outbox/worker and recovery flow (Section 8).

### 5.4. Sequence Diagram of Runtime Invocation Flow

~~~mermaid
sequenceDiagram
  participant A as HTTP Controller
  participant U as StartEnrollment Use Case
  participant C as CourseReader
  participant S as EnrollmentStore
  participant P as PaymentCheckout
  participant N as NotificationDispatch
  A->>U: execute(learnerId, courseId)
  U->>C: findById(courseId)
  C-->>U: CourseOffering
  Note over U: Domain checks course is open
  U->>S: reservePending(input)
  S-->>U: enrollmentId, amountVnd, state
  alt Already paid
    U-->>A: ALREADY_PAID
  else Pending payment
    U->>P: createCheckout(stable key)
    P-->>U: checkoutUrl
    U->>N: enqueuePaymentInstructions(dedupeKey)
    N-->>U: accepted
    U-->>A: PAYMENT_REQUIRED
  end
~~~

This is a **runtime call diagram**. Do not infer that the use case imports the concrete adapters; CourseReader, EnrollmentStore, PaymentCheckout, and NotificationDispatch are all inner interfaces.

## 6. Adapters Implementing the Three Output Ports

### 6.1. Persistence Adapter: Atomicity and Locked-In Price

A Prisma adapter must implement `reservePending` so that two concurrent requests for the same learner/course never create two enrollments. It can use a unique constraint on **(learnerId, courseId)**, transactions, and a create-or-fetch approach appropriate for the ORM version and database engine in use.

*Technical illustration* example, omitting provider-specific error mapping:

~~~ts
// src/adapters/db/prisma-enrollment-store.ts (illustration)
import type { PrismaClient } from "@prisma/client";
import type {
  EnrollmentStore,
  ReservePendingInput,
  ReservePendingResult,
} from "../../application/outbound-ports";

export class PrismaEnrollmentStore implements EnrollmentStore {
  constructor(private readonly db: PrismaClient) {}

  async reservePending(
    input: ReservePendingInput,
  ): Promise<ReservePendingResult> {
    // Assumes a unique index on (learnerId, courseId).
    // Must verify upsert is truly atomic on the target provider.
    const row = await this.db.enrollment.upsert({
      where: {
        learnerId_courseId: {
          learnerId: input.learnerId,
          courseId: input.courseId,
        },
      },
      create: {
        learnerId: input.learnerId,
        courseId: input.courseId,
        amountVnd: input.amountVnd,
        state: "PENDING_PAYMENT",
      },
      update: {}, // Do not overwrite the locked-in price on retries.
    });

    if (row.state !== "PENDING_PAYMENT" && row.state !== "PAID") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATE");
    }
    return {
      enrollmentId: row.id,
      amountVnd: row.amountVnd,
      state: row.state,
    };
  }
}
~~~

This code assumes a matching Prisma schema and only two states within the scope of this lesson. **Do not assume every upsert configuration offers the same race-safety guarantees**: inspect the query strategy generated by the ORM/provider, real unique indexes, and run concurrency tests. If the ORM requires catching unique constraint errors to fetch the existing record, handle that inside the adapter—never leak `P2002` or `SQLSTATE` errors to the use case.

If the application has `CANCELLED`, `EXPIRED`, or `REFUNDED` states, the `reservePending` contract must specify the corresponding behavior: whether a new attempt can be initiated, whether the old price is kept, or which result is returned. Never force every state to behave like `PENDING_PAYMENT` just because an example omits them.

### 6.2. Payment Adapter: Translating the Provider Contract

A hypothetical provider has a `createSession` API returning a URL and transaction ID. Only the adapter knows the provider's payload and field names:

~~~ts
// src/adapters/payment/provider-checkout-adapter.ts
import type {
  PaymentCheckout,
  CheckoutDetails,
} from "../../application/outbound-ports";

type ProviderClient = {
  createSession(input: {
    merchantReference: string;
    currency: "VND";
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<{ url: string; transactionId: string }>;
};

export class ProviderCheckoutAdapter implements PaymentCheckout {
  constructor(private readonly client: ProviderClient) {}

  async createCheckout(input: {
    enrollmentId: string;
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<CheckoutDetails> {
    const result = await this.client.createSession({
      merchantReference: input.enrollmentId,
      currency: "VND",
      amountVnd: input.amountVnd,
      idempotencyKey: input.idempotencyKey,
    });
    return {
      checkoutUrl: result.url,
      providerReference: result.transactionId,
    };
  }
}
~~~

This is a **hypothetical provider interface** to illustrate the adapter, not an API specification of a real payment gateway. In a real integration, the adapter must strictly follow currency formatting, amount limits, idempotency policies, checkout expiration times, authentication, and provider errors. Avoid logging secret keys, payloads with sensitive payment details, or full checkout URLs if they contain access tokens.

### 6.3. Notification Adapter: Accepting Jobs and Deduplicating

~~~ts
// src/adapters/notification/queue-notification-adapter.ts
import type { NotificationDispatch } from "../../application/outbound-ports";

type MessageQueue = {
  publish(input: {
    topic: string;
    dedupeKey: string;
    payload: Record<string, string>;
  }): Promise<void>;
};

export class QueueNotificationAdapter implements NotificationDispatch {
  constructor(private readonly queue: MessageQueue) {}

  async enqueuePaymentInstructions(input: {
    learnerId: string;
    enrollmentId: string;
    checkoutUrl: string;
    dedupeKey: string;
  }): Promise<void> {
    await this.queue.publish({
      topic: "enrollment.payment-instructions",
      dedupeKey: input.dedupeKey,
      payload: {
        learnerId: input.learnerId,
        enrollmentId: input.enrollmentId,
        checkoutUrl: input.checkoutUrl,
      },
    });
  }
}
~~~

The `MessageQueue` above is an illustrative abstraction. Not every broker natively supports `dedupeKey` or automatic deduplication. The adapter must implement or coordinate with consumers to achieve the promised semantics; if it cannot, adjust the contract and retry workflow rather than documenting "idempotent" merely because a field is named `dedupeKey`.

If notification content is sensitive, pass reference IDs rather than long-lived checkout URLs, secrets, or payment data. The worker can fetch needed information at send time through an appropriate contract and check permissions/validity.

## 7. Composition Root and Proper Dependency Direction

The use case knows only interfaces. The composition root in the outer layer instantiates concrete implementations and passes them via the constructor:

~~~ts
// src/bootstrap/main.ts — wiring illustration; imports omitted
const prisma = new PrismaClient();
const useCase = new StartEnrollment(
  new PrismaCourseReader(prisma),
  new PrismaEnrollmentStore(prisma),
  new ProviderCheckoutAdapter(paymentProviderClient),
  new QueueNotificationAdapter(notificationQueue),
);

app.post("/enrollments/start", startEnrollmentHandler(useCase));
// Bootstrap is responsible for configuration, lifecycle, and shutdown.
~~~

Replacing Prisma with another database adapter, swapping payment gateways, or changing notification providers affects mainly **adapters and the composition root**. Domain and Use Case only need edits when **contract semantics or business policies** actually change.

In architectures with a DI framework, decorators, provider tokens, and container-specific lifetimes should stay in the outer layer. A TypeScript interface is erased when compiled to JavaScript; if a container needs runtime tokens, the composition root or adapter manages those tokens—never force the Domain to import the DI framework.

## 8. Consistency: No Automatic Transaction Across Three Ports

This is the most critical point when using multiple output ports to interact with the outside world.

Suppose the flow is:

1. Save an enrollment record in `PENDING_PAYMENT` state.
2. Call the payment provider to create a checkout.
3. Ask the queue to send a notification.

The three steps can succeed or fail independently. No ordinary database transaction can automatically roll back a checkout session created in an external system.

### 8.1. Failure Points to Identify Upfront

| Failure | Risk if poorly designed | Approach to consider |
| --- | --- | --- |
| Pending save succeeds, payment call fails | Pending enrollment exists with no checkout | Retry with stable `idempotencyKey`; provide recovery state |
| Provider creates checkout but response times out | Unknown if created; retry may create duplicate | Look up/reconcile via reference and idempotency key |
| Checkout succeeds, notification enqueue fails | Learner never receives instructions | Outbox, job retry, ability to view checkout again |
| Notification sent, client times out | Retry may send duplicates | Dedupe key, idempotent consumer design |
| Provider reports payment via duplicate webhook | Records payment or sends notification multiple times | Event ID dedupe, conditional state update |
| Transaction succeeds, webhook arrives late | Learner still sees pending | Status reconciliation, timeout policy, eventual consistency |
| Course or price changes after reservation | Checkout mismatches locked-in amount | Use amount from reservation, version/expiry policy |

**End-to-end exactly-once** cannot be achieved merely by naming a method `enqueue` or making one API call. In many systems, the practical approach is **at-least-once delivery + idempotent processing + consistent source of truth + reconciliation**.

### 8.2. Reservation and Payment Processing Are Two Separate Lifecycles

An enrollment state machine may look like:

~~~text
PENDING_PAYMENT --[valid payment confirmed]--> PAID
       |
       +--[expired/cancelled per policy]--> EXPIRED

PAID --[refunded/cancelled per policy]--> REFUND_PENDING / REFUNDED
~~~

Creating a checkout only enables the learner to pay; it **does not** transition the enrollment to `PAID`. Payment webhooks must pass through an **inbound adapter** that verifies signatures or equivalent authentication, normalizes the event, and invokes a **separate Use Case** such as `RecordPaymentResult`.

The payment-confirmation use case must verify the matching enrollment ID, amount, currency, reference, current state, and that the event has not already been processed. A browser redirect to a "payment successful" page should never by itself be treated as conclusive proof of a transaction.

### 8.3. Transactional Outbox for Confirmation Notifications

Once payment is confirmed, we typically want to **update Enrollment to PAID and record the confirmation notification request together**. Both operations should be committed in the same storage transaction whenever possible.

~~~mermaid
sequenceDiagram
  participant Provider as Payment Provider
  participant Webhook as Inbound Webhook Adapter
  participant UC as RecordPaymentResult Use Case
  participant Store as EnrollmentStore Port
  participant DB as Database + Outbox
  participant Worker as Outbox Worker
  participant N as Notification Adapter
  Provider->>Webhook: payment event
  Note over Webhook: Verify signature + normalize data
  Webhook->>UC: record(validated event)
  UC->>Store: markPaidAndAppendNotification(...)
  Store->>DB: transaction: state + outbox row
  DB-->>Store: committed / already processed
  Store-->>UC: result
  UC-->>Webhook: acknowledged
  Worker->>DB: read unsent outbox rows
  Worker->>N: send with dedupe key
  N-->>Worker: acknowledged
  Worker->>DB: mark outbox row sent
~~~

An appropriate contract might be:

~~~ts
// Another port example for the payment-confirmation use case:
export interface PaymentCompletionStore {
  markPaidAndQueueConfirmation(input: {
    enrollmentId: string;
    paymentReference: string;
    paymentEventId: string;
    amountVnd: number;
  }): Promise<"PAID_NOW" | "ALREADY_PROCESSED" | "REJECTED">;
}
~~~

**Note:** This contract intentionally combines **persisting state and writing to the outbox** in one atomic capability. Splitting them into two output ports backed by two independent databases called sequentially cannot guarantee they share a transaction.

The worker can retry on failure. Notification delivery must be idempotent (or duplicate risk accepted and managed per product requirements). If an outbox row is sent but the worker crashes before marking it sent, the system may send again; deduplication is an essential part of the contract.

### 8.4. Payment Ports and Performing High-Risk Actions

Payments, refunds, and actual captures are operations with financial consequences. Output ports must separate **business intent**, **execution authorization**, and **outcome confirmation**:

- Distinguish create checkout, authorize, capture, void, and refund according to the provider's lifecycle.
- Use stable reference/idempotency keys and store transaction evidence for reconciliation.
- Do not make the use case receive raw card details when using hosted checkout.
- Do not treat every timeout as a confirmed failure; the outcome may be **unknown**.
- For refunds, keep Domain/Application policy on amount and eligibility, while the adapter invokes the SDK.

Output port design is part of protecting business rules and controlling side effects, not just "making things easy to mock".

## 9. Designing Errors and Return Values at the Boundary

The use case must distinguish **business outcomes** from **integration failures**.

| Case | Nature | Appropriate handling |
| --- | --- | --- |
| Course is closed | Domain rule | Domain error; do not create a new enrollment |
| Course does not exist | Query/use-case outcome | Return appropriate application error |
| Enrollment is already PAID | Business state | Return ALREADY_PAID; do not create new checkout |
| Database rejects duplicate learner/course | Storage enforcing invariant | Adapter returns existing record or contract outcome |
| Database times out after write | Write outcome may be uncertain | Look up/reconcile by key before blind retries |
| Provider declines transaction per rules | Business outcome of payment flow | Normalize into meaningful status/rejection |
| Provider times out or disconnects | Integration failure, possibly unknown | Retriable/unknown outcome, reconciliation |
| Notification enqueue fails | Infrastructure failure | Retry/outbox; do not flip PAID back to failed |

One design approach uses a **Result union** for expected outcomes and clearly categorized exceptions/errors for operational failures. Not every port must return a Result; what matters is **defining a consistent, verifiable contract**.

Avoid turning "unreachable payment gateway" into "invalid learner" or "tuition is 0". That corrupts business truth, not clever error handling.

## 10. Testing Output Ports at Three Levels

### 10.1. Unit-Testing the Use Case with Fake Ports

To test the use case, supply fake CourseReader, EnrollmentStore, PaymentCheckout, and NotificationDispatch implementations. No database connection or real provider call is needed.

~~~ts
import { describe, expect, it } from "vitest";
import { CourseOffering } from "../src/domain/course-offering";
import { StartEnrollment } from "../src/application/start-enrollment";

describe("StartEnrollment", () => {
  it("uses locked-in price and stable key when creating checkout", async () => {
    const payments: Array<{
      enrollmentId: string;
      amountVnd: number;
      idempotencyKey: string;
    }> = [];
    const notices: Array<{ dedupeKey: string }> = [];

    const useCase = new StartEnrollment(
      {
        findById: async () => new CourseOffering(
          "course-1", 350_000, true,
        ),
      },
      {
        // Locked-in price may differ from current catalog price on retries.
        reservePending: async () => ({
          enrollmentId: "enr-1",
          amountVnd: 300_000,
          state: "PENDING_PAYMENT",
        }),
      },
      {
        createCheckout: async (input) => {
          payments.push(input);
          return {
            checkoutUrl: "https://checkout.example/pay/enr-1",
            providerReference: "payment-1",
          };
        },
      },
      {
        enqueuePaymentInstructions: async (input) => {
          notices.push({ dedupeKey: input.dedupeKey });
        },
      },
    );

    const result = await useCase.execute({
      learnerId: "learner-1",
      courseId: "course-1",
    });

    expect(result.outcome).toBe("PAYMENT_REQUIRED");
    expect(payments).toEqual([{
      enrollmentId: "enr-1",
      amountVnd: 300_000,
      idempotencyKey: "checkout:enr-1",
    }]);
    expect(notices).toEqual([{
      dedupeKey: "payment-instructions:enr-1",
    }]);
  });

  it("does not call payment or notification when already PAID", async () => {
    let paymentCalled = false;
    let notificationCalled = false;
    const useCase = new StartEnrollment(
      {
        findById: async () => new CourseOffering(
          "course-1", 350_000, true,
        ),
      },
      {
        reservePending: async () => ({
          enrollmentId: "enr-1",
          amountVnd: 350_000,
          state: "PAID",
        }),
      },
      {
        createCheckout: async () => {
          paymentCalled = true;
          throw new Error("SHOULD_NOT_CALL_PAYMENT");
        },
      },
      {
        enqueuePaymentInstructions: async () => {
          notificationCalled = true;
        },
      },
    );

    expect(await useCase.execute({
      learnerId: "learner-1",
      courseId: "course-1",
    })).toEqual({ outcome: "ALREADY_PAID", enrollmentId: "enr-1" });
    expect(paymentCalled).toBe(false);
    expect(notificationCalled).toBe(false);
  });
});
~~~

Additional tests should verify that **a closed course never calls side-effecting ports**, **a failed reserve never calls payment**, and **a notification failure after checkout is observable/recoverable**. For the same enrollment ID, the key sent to the provider must remain stable across use-case retries.

### 10.2. Contract Tests for Each Adapter

To ensure adapters are interchangeable, test **behavioral guarantees**, not merely TypeScript interface conformance:

- **EnrollmentStore:** two concurrent reservation calls do not create duplicate records; locked-in price is not overwritten; PAID records are handled properly.
- **PaymentCheckout:** creates checkout with exact currency/amount; repeated key does not accidentally create another transaction; timeouts are classified and never reported as paid.
- **NotificationDispatch:** queue receives exact payload and dedupe key; publish failures surface per contract; consumers handle duplicate messages.
- **CourseReader:** mapper does not leak Prisma records; returns valid data/domain entities.

At the real payment boundary, maintain sandbox/contract tests against the provider with dedicated test data—never use real cards or live transactions outside controlled processes. Secrets and tokens must never be written to logs or test artifacts.

### 10.3. Integration Tests for Transactions and Asynchronous Flows

Unit tests with fakes cannot prove:

- Real unique constraints and transactions protect concurrent enrollments.
- The outbox row and PAID state change commit in the same transaction.
- Restarting the worker does not lose unsent jobs.
- Delayed or duplicate webhooks do not cause double confirmations.
- Payment provider returning a timeout when the transaction was actually created.

These scenarios require integration, concurrency, provider-contract, and controlled fault-injection tests. Define clear pass/fail criteria for every **port guarantee**.

## 11. Common Mistakes

| Mistake | Why it is problematic | How to fix it |
| --- | --- | --- |
| Use case imports PrismaClient, Stripe SDK, or email library | Inner layer depends on outer layers | Place outbound ports in Application; implement in adapters |
| Placing PaymentGateway interface in the infrastructure package | Application still has to import outward | Move the contract to the consumer needing the behavior |
| Port uses raw JSON or SDK response | Provider schema leaks into policy | Adapter maps to Application DTOs |
| GenericRepository with too many CRUD methods | Obscures use-case intent and atomicity | Design narrow ports by business capability |
| Marking PAID as soon as `createCheckout` succeeds | Confuses checkout creation with confirmed payment | Use verified webhooks/reconciliation and a status-update use case |
| Retrying payment with a new key every time | Can create duplicate sessions or transactions | Stable key, idempotency, and reconciliation |
| Sending email and assuming it was received | Provider/queue may fail or deliver duplicates | Define delivery contract, retry/outbox/dedupe |
| Separating save and enqueue and calling it a transaction | Two side effects do not commit together automatically | Atomic state + outbox write or explicit recovery orchestration |
| Wrapping every dependency in an interface without reason | Unnecessary design overhead | Create ports where a clear boundary needs protection |

## 12. Workflow for Designing Output Ports from a Use Case

1. **State the business goal:** a learner starts enrollment and receives payment instructions.
2. **Identify Domain policies:** course is open, amount is valid, permitted enrollment state transitions.
3. **List outbound needs:** read course, persist pending record, create checkout, record notification request.
4. **Name ports after needs:** CourseReader, EnrollmentStore, PaymentCheckout, NotificationDispatch.
5. **Design tech-agnostic inputs/outputs:** IDs, VND amounts, normalized results, idempotency keys.
6. **Document non-functional contracts:** atomicity, error states, timeouts, locked-in price, security, and retryability.
7. **Write Use Case orchestration via interfaces**, before choosing an ORM or SDK.
8. **Implement adapters** for the chosen technologies and wire them in the composition root.
9. **Test each boundary:** pure Domain, Use Case with fakes, adapters with contract/integration tests, and async flows with fault injection.
10. **Review the Dependency Rule:** Domain/Application import no framework, database, payment gateway, or notification provider code.

If you replace a provider while preserving the contract, the Use Case should not need to change. If business requirements change from **create checkout** to **charge immediately**, that is a meaningful change likely requiring a different port, different states, new security guarantees, and new Use Case orchestration.

## 13. Practice Exercise

A team is building paid course enrollment. The current `EnrollmentService` class instantiates `PrismaClient` directly, calls the payment API, sends an email, and returns `Express.Response`. When the provider times out, the code retries with a new request ID; when email fails, it marks the enrollment as `FAILED` even though payment succeeded.

**Tasks:**

1. List all outer-layer dependencies leaking into Application and explain their consequences.
2. Design at least three outbound ports for **persisting enrollment**, **payments**, and **notifications**. Specify inputs, outputs, errors, and required guarantees.
3. Draw an import-direction diagram using the `A → B` convention showing where ports and adapters reside.
4. Distinguish checkout creation results from completed payment results. Propose a Use Case to handle valid webhooks.
5. Propose how to use stable idempotency keys, unique constraints, and a transactional outbox.
6. Write a unit test with fake ports proving that when an enrollment is already `PAID`, no new checkout or payment notification is created.
7. Write at least four integration test scenarios covering concurrency, timeouts, duplicate webhooks, and outbox worker mid-flight crash.
8. Explain what responsibilities change when replacing PostgreSQL with another store, swapping the payment provider, and replacing email with push notifications.

**Self-check hints:** Domain knows nothing about fetching data or charging money; Application owns contracts and orchestration; adapters implement technology. A checkout does not prove payment; enqueueing does not prove delivery. Write state + outbox in the same transaction when zero lost notifications is required, and handle retries/duplicates according to published contracts.

## 14. Summary

Output ports for persistence, payments, notifications, and other outbound needs let a Use Case **describe what the application needs** rather than being tied to frameworks, databases, or SDKs. A good contract has a business-meaningful name, inner-owned data types, explicit outcomes and errors, plus guarantees around idempotency, transactions, timeouts, and consistency.

Under the **Dependency Rule**, adapters depend on ports to implement them; the Use Case depends on ports to orchestrate; Domain enforces invariants and policies. The composition root wires implementations together. When dealing with payments and notifications, remember that an interface alone does not make external systems atomic: design recovery flows, webhooks, outboxes, and integration tests commensurate with the risks.
