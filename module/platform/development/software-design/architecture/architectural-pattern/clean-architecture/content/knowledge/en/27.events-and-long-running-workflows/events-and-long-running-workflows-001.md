# Distinguishing Domain Events, Application Events, and Integration Events by Scope

## 1. Why Do We Need to Distinguish Between Event Types?

When a learner registers for a course, the system may need to update the enrollment status, send a confirmation, refresh the overview screen, and notify the analytics system. These tasks are related, but they do not share the same scope:

- The business model needs to record the event **Enrollment has been registered**.
- The application may need to emit a signal that **the registration Use Case has completed** to coordinate internal steps.
- Another system needs to receive a stable contract to know **an enrollment has been created**.

If a single event object is used for all three purposes, the Domain easily becomes dependent on the message broker, public events may expose internal structures, and handlers struggle to determine who owns semantics and retries.

In **Clean Architecture**, distinguishing events by scope helps determine where they are created, where they are handled, the direction of dependencies, and the required level of reliability. The Domain preserves the business language; the Application coordinates work; integration adapters are responsible for transporting events externally.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish Domain Events, Application Events, and Integration Events by purpose, scope, and ownership.
2. Choose where to create and handle events in accordance with the Dependency Rule.
3. Translate Domain Events into Integration Events without exposing internal models.
4. Use a transactional outbox so events are not lost when a transaction commits.
5. Design idempotent consumers, handle at-least-once delivery, and manage event ordering.
6. Distinguish events from commands and coordinate long-running workflows.
7. Test events at the Domain, Application, adapter, and contract boundaries.

## 2. Three Event Types Answer Three Different Questions

| Type | Question | Scope | Example |
| --- | --- | --- | --- |
| **Domain Event** | What meaningful business occurrence just happened? | Domain/bounded context | EnrollmentRegistered |
| **Application Event** | Which application step or operation just completed, requiring what internal coordination? | Single application | RegistrationUseCaseCompleted |
| **Integration Event** | What fact or change do other systems need to know through a public contract? | Boundary between applications/services | EnrollmentRegisteredV1 |

The name Application Event is not used identically across all architectures. In this lesson, the term is defined by convention as **an internal coordination signal at the application level**, neither an independent business fact nor a contract sent to other systems. Projects should document this convention clearly to avoid confusion.

### 2.1. Domain Event: A Business Fact That Has Occurred

A Domain Event:

- Is expressed in the domain language, typically named in the past tense.
- Is raised by an aggregate/entity or domain service when a valid business change occurs.
- Contains no HTTP requests, broker messages, ORM records, or external SDKs.
- Is typically immutable; it describes what has happened, not a request for something to happen.
- Has bounded context scope. Multiple internal handlers may be interested in it, but it is not implicitly a public API.

Examples: EnrollmentRegistered, EnrollmentCancelled, CourseCapacityReached.

### 2.2. Application Event: An Internal Coordination Signal

An Application Event:

- Is emitted by an Application Use Case or application workflow.
- Signals that an application processing step has completed or reached a coordination milestone.
- May trigger internal handlers, update read models, record telemetry, or wake up a process manager.
- Should not be treated as a domain fact if it merely describes an implementation detail of the Use Case.
- Is not implicitly published to other services.

Examples: RegistrationUseCaseCompleted, EnrollmentImportBatchProcessed. These names describe application or batch operations and do not replace the Domain Event EnrollmentRegistered.

If a handler needs to perform a specific action, consider a **command** rather than naming an event like an imperative. For example, SendEnrollmentReceipt is a request to perform work; EnrollmentRegistered is a fact that has already occurred.

### 2.3. Integration Event: An Information Contract Between Systems

An Integration Event:

- Is published via a message broker, webhook, or another integration mechanism.
- Has a schema and semantics understood by external consumers.
- Is versioned and managed for compatibility.
- Publishes only the necessary data; never directly serialize a Domain Entity/Event.
- Requires clearly defined delivery/retry/idempotency semantics.

Example: EnrollmentRegisteredV1 with enrollmentId, courseId, tenantId, and occurredAt. Consumers do not need to know how many methods the internal aggregate has or which columns the ORM stores.

## 3. One Action, Three Event Scopes

When the course registration Use Case succeeds:

~~~mermaid
flowchart TB
  UC["RegisterLearner Use Case"]
  AGG["Enrollment Aggregate"]
  DE["Domain Event: EnrollmentRegistered"]
  APP["Application Event: RegistrationUseCaseCompleted"]
  MAP["Integration Event Mapper"]
  OUTBOX["Transactional Outbox"]
  BROKER["Message Broker"]
  CONSUMER["Analytics / Notification Service"]
  UC --> AGG
  AGG --> DE
  DE --> UC
  UC --> APP
  DE --> MAP
  MAP --> OUTBOX
  OUTBOX --> BROKER
  BROKER --> CONSUMER
~~~

Conceptual flow:

1. The aggregate changes state and records the Domain Event.
2. The Use Case saves the aggregate and writes the corresponding Integration Event to the outbox in the same transaction.
3. After commit, the application may emit an internal Application Event to coordinate in-process work.
4. The outbox dispatcher sends the Integration Event to the broker; consumers process it according to the contract.

An Application Event does not necessarily have to exist if there is no need for internal coordination. Do not create extra events just to have all three types. A Domain Event can be handled directly by an application handler; some systems do not use separate Application Events.

## 4. Domain Events Belong to the Domain

Example of an Enrollment aggregate raising an event after a valid registration:

~~~ts
// src/domain/enrollment.ts
export type EnrollmentRegistered = Readonly<{
  type: "EnrollmentRegistered";
  enrollmentId: string;
  learnerId: string;
  courseId: string;
  occurredAt: string;
}>;

export type EnrollmentDomainEvent = EnrollmentRegistered;

export class Enrollment {
  private pendingEvents: EnrollmentDomainEvent[] = [];

  private constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private status: "PENDING" | "CONFIRMED" | "CANCELLED",
  ) {}

  static register(input: {
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    courseIsOpen: boolean;
    hasCapacity: boolean;
    occurredAt: Date;
  }): Enrollment {
    if (!input.courseIsOpen) throw new Error("COURSE_CLOSED");
    if (!input.hasCapacity) throw new Error("COURSE_FULL");

    const enrollment = new Enrollment(
      input.enrollmentId,
      input.learnerId,
      input.courseId,
      "PENDING",
    );
    enrollment.pendingEvents.push({
      type: "EnrollmentRegistered",
      enrollmentId: input.enrollmentId,
      learnerId: input.learnerId,
      courseId: input.courseId,
      occurredAt: input.occurredAt.toISOString(),
    });
    return enrollment;
  }

  domainEvents(): readonly EnrollmentDomainEvent[] {
    return [...this.pendingEvents];
  }

  clearDomainEvents(): void {
    this.pendingEvents = [];
  }
}
~~~

This is a simplified example illustrating how an aggregate records an event. In a real system, capacity and course status conditions must be verified safely with concurrency control; do not rely on a stale boolean read before the transaction. The event is created only after the aggregate's invariants are satisfied.

The aggregate does not send events to the broker itself. It only records the business event; the Application/Unit of Work decides how to persist and forward it.

### 4.1. When Should a Domain Event Be Raised?

Only raise an event when a business fact has occurred. If registration is rejected because the course is full, do not raise EnrollmentRegistered. If a request is accepted for later processing, there may be another event such as RegistrationRequestAccepted if that is a genuine domain concept.

An event should be immutable and contain the facts needed for handlers to understand the event at the time it occurred. Avoid storing references to a mutable Entity and letting handlers read new state at handling time; doing so can distort historical meaning.

## 5. Application Events Belong to the Application

An Application Event describes the progress of the application. For example, after the registration Use Case completes, the application may emit a signal to refresh an internal read model:

~~~ts
// src/application/events/registration-use-case-completed.ts
export type RegistrationUseCaseCompleted = Readonly<{
  type: "RegistrationUseCaseCompleted";
  enrollmentId: string;
  completedAt: string;
}>;

export interface ApplicationEventPublisher {
  publish(event: RegistrationUseCaseCompleted): Promise<void>;
}
~~~

The publisher is an Application port. The implementation may be an in-process dispatcher, but the Application does not import a specific framework event emitter.

### 5.1. An Application Event Is Not a Renamed Domain Event

Ask what the event is describing:

- An Enrollment being successfully created is a business fact → Domain Event.
- The Use Case completing after persisting and performing coordination steps → Application Event.
- Another service needing to know an enrollment was created to update its system → Integration Event.

One event can lead to another, but not every layer needs a copy. If there is no clear consumer or coordination need, there is no need to emit an Application Event merely because a Domain Event exists.

### 5.2. Durability of Application Events

In-process Application Events typically exist only in memory. If the process stops after commit but before handlers run, the signal can be lost. Therefore:

- Use them for non-critical internal coordination or work that can be reconstructed when appropriate.
- If a handler must run reliably, persist the work to be done in the transaction/outbox or durable workflow state.
- Do not treat a successful in-memory publish as a guarantee of durable delivery.

If the work is a specific request that needs to be executed, model it as a stateful command/job with retries rather than an event without a recovery mechanism.

## 6. Integration Events Are Public Contracts

Do not serialize a Domain Event directly and send it externally. Create an independent contract:

~~~ts
// src/application/integration/enrollment-registered-v1.ts
export type EnrollmentRegisteredV1 = Readonly<{
  eventId: string;
  eventType: "enrollment.registered";
  schemaVersion: 1;
  occurredAt: string;
  aggregateVersion?: number;
  tenantId: string;
  data: Readonly<{
    enrollmentId: string;
    courseId: string;
  }>;
}>;
~~~

The contract above does not expose learnerId if consumers do not need it. If a consumer needs subject identity, include only the minimal identifier according to data protection policies. Do not habitually put access tokens, emails, phone numbers, or the entire aggregate snapshot into an event.

### 6.1. Mapping Is an Intentional Boundary

~~~ts
import type { EnrollmentDomainEvent } from
  "../../domain/enrollment";
import type { EnrollmentRegisteredV1 } from
  "./enrollment-registered-v1";

export function toEnrollmentRegisteredV1(
  event: EnrollmentDomainEvent,
  metadata: {
    eventId: string;
    tenantId: string;
    aggregateVersion?: number;
  },
): EnrollmentRegisteredV1 {
  return {
    eventId: metadata.eventId,
    eventType: "enrollment.registered",
    schemaVersion: 1,
    occurredAt: event.occurredAt,
    aggregateVersion: metadata.aggregateVersion,
    tenantId: metadata.tenantId,
    data: {
      enrollmentId: event.enrollmentId,
      courseId: event.courseId,
    },
  };
}
~~~

The mapper can live in the Application integration boundary or an adapter depending on module organization. What matters is that the public contract does not pull transport/schema registry dependencies into the Domain, and Domain changes do not accidentally break consumers.

### 6.2. Event Envelope and Payload

An envelope typically contains metadata for transport and observability:

| Field | Meaning |
| --- | --- |
| eventId | Unique identifier for deduplication |
| eventType | Stable event type name |
| schemaVersion | Schema version |
| occurredAt | Timestamp when the business event occurred |
| tenantId | Tenant scope if consumers need it |
| correlationId | Links steps within a single journey |
| causationId | Identifier of the command/event that caused the current event |
| data | Minimal business payload |

Not every event needs every field. Define the semantics and access permissions of each field; do not use correlationId instead of eventId for deduplication.

## 7. Saving State and Outbox in the Same Transaction

A common mistake is saving an Enrollment and immediately publishing a message afterward:

1. The database commit succeeds.
2. The process crashes before publishing.
3. The Enrollment exists, but other systems never receive the event.

The reverse is also dangerous: publishing first and then having the database transaction roll back causes consumers to receive an event about data that was never committed.

**Transactional Outbox** closes this gap by saving the business change and the record to be published within the same database transaction.

~~~mermaid
sequenceDiagram
  participant U as Use Case
  participant DB as Database transaction
  participant O as Outbox dispatcher
  participant B as Broker
  U->>DB: Save Enrollment
  U->>DB: Insert Integration Event into outbox
  DB-->>U: Commit
  O->>DB: Read pending outbox rows
  O->>B: Publish event
  B-->>O: Acknowledge publish
  O->>DB: Mark row delivered
~~~

### 7.1. Ports Expressing the Transaction Boundary

~~~ts
// src/application/registration-unit-of-work.ts
import { Enrollment } from "../domain/enrollment";
import type { EnrollmentRegisteredV1 } from
  "./integration/enrollment-registered-v1";

export interface RegistrationTransaction {
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  appendOutbox(events: readonly EnrollmentRegisteredV1[]): Promise<void>;
}

export interface RegistrationUnitOfWork {
  execute<T>(
    work: (tx: RegistrationTransaction) => Promise<T>,
  ): Promise<T>;
}
~~~

Use Case coordination:

~~~ts
const enrollment = Enrollment.register(input);
const domainEvents = enrollment.domainEvents();
const integrationEvents = domainEvents.map((event) =>
  toEnrollmentRegisteredV1(event, {
    eventId: idGenerator.next(),
    tenantId: input.tenantId,
  })
);

await unitOfWork.execute(async (tx) => {
  await tx.saveEnrollment(enrollment);
  await tx.appendOutbox(integrationEvents);
});

// Only clear events after the transaction has committed successfully.
enrollment.clearDomainEvents();

await applicationEvents.publish({
  type: "RegistrationUseCaseCompleted",
  enrollmentId: enrollment.id,
  completedAt: clock.now().toISOString(),
});
~~~

This is pseudocode; in a real implementation, the Repository and Outbox must use the **same transaction/connection** owned by the Unit of Work. If the commit fails, do not clear pending events as if they had been saved. If a post-commit Application Event represents mandatory work that must not be lost, persist it durably in the outbox/workflow state instead of only publishing in memory.

If the in-process Application Event publisher throws an error after commit, the business transaction has already succeeded and cannot be rolled back by returning an error to the caller. Clearly define whether this is a best-effort notification (log/metric, without changing the Use Case outcome) or durable work that must be persisted in the outbox/workflow before commit.

The Event ID must be stable for the same logical event. A dispatcher retrying to publish an outbox row must reuse the exact stored eventId. If a client retries a command after a timeout with an uncertain commit outcome, the Application needs idempotency by command key to return the recorded result rather than creating another Enrollment and new events for the same intent.

### 7.2. Dispatcher and Delivery Semantics

An outbox dispatcher typically:

1. Reads unsent rows using a lock/claim so multiple workers do not process duplicates uncontrollably.
2. Publishes the event along with eventId.
3. Marks it delivered only after the broker acknowledges.
4. Retries transient errors with backoff.
5. Monitors pending row age, attempt counts, and publish errors.

If publishing succeeds but the process crashes before marking the row delivered, the row may be sent again. Thus, an outbox typically provides **at-least-once delivery**, not end-to-end exactly-once.

## 8. Consumers Must Be Idempotent

A consumer may receive the same event multiple times. Use eventId and an inbox/deduplication record in the same transaction as the internal side effect.

~~~ts
// src/adapters/messaging/registration-consumer.ts
import type { EnrollmentRegisteredV1 } from
  "../../application/integration/enrollment-registered-v1";

export interface ConsumerTransaction {
  inbox: {
    has(eventId: string): Promise<boolean>;
    record(eventId: string): Promise<void>;
  };
  analytics: {
    incrementEnrollmentCount(input: {
      tenantId: string;
      courseId: string;
    }): Promise<void>;
  };
}

export interface ConsumerUnitOfWork {
  execute<T>(work: (tx: ConsumerTransaction) => Promise<T>): Promise<T>;
}

export async function handleEnrollmentRegistered(
  event: EnrollmentRegisteredV1,
  uow: ConsumerUnitOfWork,
): Promise<void> {
  await uow.execute(async (tx) => {
    const alreadyHandled = await tx.inbox.has(event.eventId);
    if (alreadyHandled) return;

    await tx.analytics.incrementEnrollmentCount({
      tenantId: event.tenantId,
      courseId: event.data.courseId,
    });
    await tx.inbox.record(event.eventId);
  });
}
~~~

If the side effect calls a system outside the current transaction, an inbox alone is not enough to guarantee atomicity. Record a subsequent job/outbox entry or use a target API that supports idempotency.

### 8.1. Event Ordering

A broker may deliver events late or out of global order. If a consumer requires per-aggregate ordering:

- Send aggregateId as the partition key when the broker supports it.
- Include aggregateVersion/sequence in the contract.
- Have the consumer detect older versions, missing next versions, or duplicate events.
- Clearly define gap handling: wait, load a fresh snapshot, or request a replay.

Do not assume events arrive in order merely because the producer publishes them sequentially.

## 9. Events, Commands, and Queries Are Not the Same

| Message Type | Meaning | Example |
| --- | --- | --- |
| Command | Requests a party to perform an action | RegisterLearner, SendReceipt |
| Event | Announces something that has happened | EnrollmentRegistered |
| Query | Requests to read data | GetEnrollmentDetails |

A command has a recipient/handler responsible for executing it; an event describes a fact and can have multiple subscribers; a query expects data in return. Naming an event like an imperative easily misleads consumers regarding ownership and semantics.

For example, SendEnrollmentReceipt is a command/job; EnrollmentRegistered is an event that may cause a notification workflow to decide to send a receipt.

## 10. Events in Long-Running Workflows

A process can span minutes or days: registering for a course, awaiting payment, confirming a seat, sending notifications. A database transaction should not be kept open throughout the entire process.

A process manager/saga typically:

- Receives Domain/Application/Integration Events.
- Persists workflow state and correlation IDs.
- Dispatches commands to the next step.
- Handles success/failure events or timeouts.
- Retries transient failures; executes compensating actions when permitted by business rules.

Example:

~~~mermaid
flowchart LR
  A["EnrollmentRegistered"] --> S["Registration Process Manager"]
  S --> C["RequestPayment"]
  C --> P["PaymentCaptured"]
  P --> E["ConfirmEnrollment"]
  E --> D["EnrollmentConfirmed"]
  P --> F["PaymentFailed"]
  F --> X["ReleaseReservedSeat"]
~~~

A process manager is Application orchestration, not a monolithic Domain Entity holding every state across multiple bounded contexts. Each step needs durable state, timeouts, retries, and correlation. Compensation is a new business action, not a rollback of a long-committed transaction.

## 11. Versioning and Schema Ownership

An Integration Event is a contract between teams/services. Before changing a schema:

- Adding optional fields with clear defaults/fallbacks is usually more compatible than removing or renaming fields.
- Do not change the meaning of an existing field while keeping the same version.
- Consumers should ignore unknown fields when the schema allows it.
- Breaking changes require a new version or a time-bounded migration plan.
- Maintain contract/schema tests in CI and managed payload examples.
- Identify the team owning the event type and establish a deprecation process.

Internal Domain Events can change alongside the Domain model if all handlers within the bounded context are updated. Integration Events need greater stability because independent consumers may deploy slowly.

## 12. Security and Data in Events

Events may be stored for a long time in outboxes, brokers, retry queues, DLQs, and logs. Therefore:

- Include only the data consumers genuinely need.
- Never send tokens, passwords, session cookies, or secrets.
- Avoid payloads containing sensitive personal data; use IDs and authorized queries when additional data is required.
- Enforce publish/subscribe permissions by event type and tenant.
- Have retention, encryption, and DLQ handling procedures.
- Do not treat the event bus as a place where every service is entitled to read all data.

If a consumer needs detailed data, consider calling an authorized API or emitting a dedicated event with an approved minimal payload.

## 13. Testing by Event Scope

Each test proves a specific guarantee:

| Test | What to Verify |
| --- | --- |
| Domain unit | Event is recorded accurately on valid state transitions; no event when rejected |
| Application unit | Use Case maps Domain Events properly, calls ports correctly, and does not publish before commit |
| Outbox integration | Aggregate and outbox commit together or roll back together |
| Dispatcher integration | Publish can be retried; duplicate delivery does not lose data |
| Consumer integration | Inbox and side effect commit atomically; redelivery is not applied twice |
| Contract test | Integration Event schema is compatible with consumers |
| Workflow test | Timeouts, retries, compensation, and late events are handled |

### 13.1. Domain Unit Test

~~~ts
import { it, expect } from "vitest";
import { Enrollment } from "../src/domain/enrollment";

it("records EnrollmentRegistered after valid registration", () => {
  const enrollment = Enrollment.register({
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    courseIsOpen: true,
    hasCapacity: true,
    occurredAt: new Date("2026-12-10T08:00:00Z"),
  });

  expect(enrollment.domainEvents()).toEqual([{
    type: "EnrollmentRegistered",
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    occurredAt: "2026-12-10T08:00:00.000Z",
  }]);
});

it("does not emit event when course is closed", () => {
  expect(() => Enrollment.register({
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    courseIsOpen: false,
    hasCapacity: true,
    occurredAt: new Date("2026-12-10T08:00:00Z"),
  })).toThrow("COURSE_CLOSED");
});
~~~

### 13.2. Application Test: Outbox Is Written Only Inside the Transaction

~~~ts
import { Enrollment } from "../src/domain/enrollment";
import type { EnrollmentRegisteredV1 } from
  "../src/application/integration/enrollment-registered-v1";
import type {
  RegistrationTransaction,
  RegistrationUnitOfWork,
} from "../src/application/registration-unit-of-work";

async function persistRegistration(
  unitOfWork: RegistrationUnitOfWork,
  enrollment: Enrollment,
  events: readonly EnrollmentRegisteredV1[],
): Promise<void> {
  await unitOfWork.execute(async (tx) => {
    await tx.saveEnrollment(enrollment);
    await tx.appendOutbox(events);
  });
}

it("saves aggregate and integration event in the same unit of work", async () => {
  const calls: string[] = [];
  const unitOfWork = {
    execute: async <T>(
      work: (tx: RegistrationTransaction) => Promise<T>,
    ): Promise<T> => {
      calls.push("begin");
      const result = await work({
        saveEnrollment: async () => { calls.push("save"); },
        appendOutbox: async (events) => {
          calls.push("outbox:" + events.length);
        },
      });
      calls.push("commit");
      return result;
    },
  };

  const enrollment = Enrollment.register({
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    courseIsOpen: true,
    hasCapacity: true,
    occurredAt: new Date("2026-12-10T08:00:00Z"),
  });
  const event: EnrollmentRegisteredV1 = {
    eventId: "evt-1",
    eventType: "enrollment.registered",
    schemaVersion: 1,
    occurredAt: "2026-12-10T08:00:00.000Z",
    tenantId: "school-1",
    data: { enrollmentId: "enr-1", courseId: "course-1" },
  };
  await persistRegistration(unitOfWork, enrollment, [event]);
  expect(calls).toEqual(["begin", "save", "outbox:1", "commit"]);
});
~~~

This test illustrates port call ordering. Integration tests against a real database are still needed to prove simultaneous rollback when saving or appending to the outbox fails.

### 13.3. Consumer Test: Duplicate Events Are Not Applied Twice

~~~ts
import type { EnrollmentRegisteredV1 } from
  "../src/application/integration/enrollment-registered-v1";
import {
  handleEnrollmentRegistered,
  type ConsumerTransaction,
} from "../src/adapters/messaging/registration-consumer";

const eventFixture: EnrollmentRegisteredV1 = {
  eventId: "evt-1",
  eventType: "enrollment.registered",
  schemaVersion: 1,
  occurredAt: "2026-12-10T08:00:00.000Z",
  tenantId: "school-1",
  data: { enrollmentId: "enr-1", courseId: "course-1" },
};

it("ignores events already present in inbox", async () => {
  const calls = { increment: 0, record: 0 };
  const uow = {
    execute: async <T>(
      work: (tx: ConsumerTransaction) => Promise<T>,
    ): Promise<T> =>
      work({
        inbox: {
          has: async () => true,
          record: async () => { calls.record += 1; },
        },
        analytics: {
          incrementEnrollmentCount: async () => {
            calls.increment += 1;
          },
        },
      }),
  };

  await handleEnrollmentRegistered(eventFixture, uow);
  expect(calls).toEqual({ increment: 0, record: 0 });
});

it("applies new event and records inbox in the same transaction", async () => {
  const calls = { increment: 0, record: 0 };
  const uow = {
    execute: async <T>(
      work: (tx: ConsumerTransaction) => Promise<T>,
    ): Promise<T> => work({
      inbox: {
        has: async () => false,
        record: async () => { calls.record += 1; },
      },
      analytics: {
        incrementEnrollmentCount: async () => {
          calls.increment += 1;
        },
      },
    }),
  };

  await handleEnrollmentRegistered(eventFixture, uow);
  expect(calls).toEqual({ increment: 1, record: 1 });
});
~~~

Fixtures and transaction interfaces should be declared according to the actual codebase; the test focuses on deduplication behavior.

## 14. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Domain Entity publishes directly to Kafka | Domain depends on transport | Record Domain Event; adapter/outbox transports it |
| Sending Domain Event objects externally | Exposes internal model, fragile contract | Map to an Integration Event |
| Calling email/APIs inside the aggregate | Side effects outside transaction, hard to test | Handlers/workers in outer layers |
| Using Application Event as an alias for every Domain Event | Unclear ownership and semantics | Create only when distinct app coordination is needed |
| Publishing before database commit | Consumers see data that does not exist | Transactional outbox |
| Committing then publishing directly without durability | Events lost if the process crashes | Outbox |
| Assuming exactly-once | Duplicate side effects | At-least-once + idempotent consumer |
| Consumer ACKs before committing | Lost work on crash | Commit before ACK |
| Not versioning integration schemas | Old consumers break | Versioning and contract tests |
| Using events instead of commands | Unclear who must perform the action | Distinguish notifications from requests |

## 15. Review Checklist

- [ ] Domain Events describe business facts that have occurred and are created in the Domain.
- [ ] Application Events exist only when there is a clear internal coordination need.
- [ ] Integration Events are separate contracts, never directly serialized Domain Entities/Events.
- [ ] Name, payload, owner, and consumers of each event are defined.
- [ ] Domain/Application do not depend on brokers or frameworks.
- [ ] State changes and outbox records share the same transaction.
- [ ] Dispatcher retries are bounded and pending/failed events are monitored.
- [ ] Consumers deduplicate by eventId in the same transaction as side effects.
- [ ] Ordering/version semantics are defined when needed by consumers.
- [ ] Integration schemas have versions, compatibility rules, and owners.
- [ ] Payloads are minimal and contain no credentials/secrets/unnecessary data.
- [ ] Appropriate unit, outbox, consumer, contract, and workflow tests are in place.

## 16. Practical Exercise

A course registration system needs to update a read model, send an email, sync analytics data, and request payment. Currently, the aggregate directly calls the broker and email client after changing state.

**Requirements:**

1. Classify which pieces of information are Domain Events, Application Events, Integration Events, commands, or queries.
2. Design the EnrollmentRegistered Domain Event and explain when the event is created.
3. Determine which Application Events are genuinely needed for internal workflows; eliminate events that merely repeat the same meaning.
4. Design the EnrollmentRegisteredV1 contract containing only data consumers need.
5. Draw the transaction saving Enrollment and the outbox, then describe the dispatcher.
6. Design inbox/deduplication for the analytics consumer.
7. Analyze the case where publishing succeeds but the process crashes before marking the outbox row delivered.
8. Design a process manager for payment timeout/failure and compensation if needed.
9. Write a domain unit test, an outbox integration test, and a consumer idempotency test.
10. Propose versioning, retention, publish/subscribe permissions, and allowed data in events.

**Self-assessment hint:** Domain only records business facts; Application coordinates use cases/workflows; Integration Events are public contracts. Aggregates do not call brokers. Outbox closes the gap between commit and publish; consumers must still tolerate duplicate delivery.

## 17. Summary

**Domain Events, Application Events, and Integration Events differ primarily in scope and responsibility.** Domain Events express facts within the business model. Application Events signal that an internal coordination step has occurred. Integration Events publish a stable contract for other systems.

Maintaining these boundaries keeps the Domain free of infrastructure dependencies, lets the Application coordinate workflows intentionally, and delegates transport to adapters. With a transactional outbox, idempotent consumers, schema versioning, and testing at every boundary, event-driven workflows can scale while preserving consistency and the **Dependency Rule** of Clean Architecture.
