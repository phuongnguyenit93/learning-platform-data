# Distinguishing Technical Observability from Business Audit

## 1. Two Different Questions Require Two Different Kinds of Data

An administrator publishes a course. The operations team needs to know how long the request took, whether the database timed out, and whether the service threw an error. The support or compliance audit team, on the other hand, needs to answer: **who published which course, belonging to which tenant, at what time, and with what outcome?**

Those are two different purposes:

- **Technical observability** helps understand the operational state and behavior of the system through logs, metrics, and traces.
- **Business audit trail** records actions that carry meaning for accountability, security, compliance, or business history.

A log entry saying “POST /courses returned 200” is not enough to prove who changed the course status. Conversely, an audit record “course.published” does not tell you that the database took 4 seconds or that the request had to retry three times.

In Clean Architecture, the application layer defines the event/audit contract required by the business. Adapters in the outer ring emit logs, metrics, and traces and persist audit records into the appropriate system. Entities do not import logging SDKs, tracing SDKs, or database audit clients.

### Learning Objectives

After this lesson, learners can:

1. Distinguish logs, metrics, traces, and business audit.
2. Identify which actions require auditing based on business meaning and risk.
3. Design an audit record with actor, tenant, action, resource, outcome, and correlation.
4. Place the audit port at the application boundary and implement it with an adapter.
5. Ensure business changes and critical audit records are persisted consistently.
6. Test audit events, privacy, and traceability.

## 2. Comparing Observability and Business Audit

| Aspect | Technical Observability | Business Audit |
| --- | --- | --- |
| Question | How is the system behaving? | Who did what, on which resource, and with what outcome? |
| Data | Technical logs, metrics, spans, exceptions | Actor, tenant, action, resource, outcome, reason, timestamp |
| Unit | Request, span, service, dependency, host | Business action or security event |
| Audience | Developers, SREs, operations | Support, administrators, auditors, security investigators |
| Storage | Log/metrics/tracing backend, operational retention | Audit store/outbox, policy and regulatory retention |
| Integrity | May be sampled, aggregated, or expired | Requires modification/deletion controls, access control, and history |
| Sensitive data | Avoid logging unnecessary payloads/tokens/PII | Store only data needed to prove the action, with access control |

### 2.1. Logs, Metrics, and Traces

- **Logs** record technical events with context: database connection failures, retries, exceptions, or configuration warnings.
- **Metrics** aggregate measurements over time: request rate, p95 latency, error rate, queue depth. Labels must have a bounded set of values.
- **Traces** connect the spans of a request across HTTP, use cases, databases, and external services via trace/correlation context.

Example technical log:

~~~json
{
  "level": "error",
  "event": "database.query_failed",
  "service": "learning-api",
  "operation": "publish-course",
  "dependency": "course-store",
  "requestId": "req-7f21",
  "errorType": "ConnectionTimeout"
}
~~~

Example metric:

~~~text
http_server_request_duration_seconds{route="/courses/:id/publish",method="POST"}
http_server_requests_total{route="/courses/:id/publish",status="500"}
~~~

Example trace with spans:

~~~text
HTTP POST /courses/:id/publish
  ├─ Authenticate                 5 ms
  ├─ PublishCourse use case       9 ms
  ├─ CourseRepository.save        7 ms
  └─ AuditOutbox.append            2 ms
~~~

This is operational data. It does not replace an audit record proving which actor published the course.

### 2.2. Business Audit Example

~~~json
{
  "eventType": "course.published",
  "occurredAt": "2026-12-10T09:30:00.000Z",
  "actor": { "type": "user", "id": "user-17" },
  "tenantId": "school-a",
  "action": "publish",
  "resource": { "type": "course", "id": "CLEAN-101" },
  "outcome": "succeeded",
  "correlationId": "req-7f21",
  "reasonCode": null
}
~~~

The audit record answers who, in which tenant, did what, on which object, with what outcome, and linked to which request. It is unnecessary to store the entire HTTP body or access token to achieve this.

## 3. Deciding Which Actions Need Auditing

Not every data read needs an audit record. Writing an audit entry for every health check request or every image load makes the audit store grow large with little value. Determine actions based on meaning and risk.

| Action | Should audit? | Reason |
| --- | --- | --- |
| Publish/hide a course | Yes | Changes state visible to others |
| Grant/revoke admin role | Yes | Changes access permissions |
| Export learner data | Usually yes | Action accessing/processing sensitive data |
| Payment/refund | Yes | Financial and dispute impact |
| Failed login | Depends on security policy | Can be a signal for investigating unauthorized access |
| GET public thumbnail image | Usually no | Produces no significant change or decision |
| Health check | No | High frequency, not a user action |

An audit policy should answer:

1. Which events serve as evidence that must be retained?
2. Can the actor be a user, service account, or system process?
3. Which tenant and resource scope must be recorded?
4. Do both succeeded and rejected attempts need to be recorded?
5. Who may read audit records, for how long, and under what process?
6. Is proof required that records have not been altered or deleted without authorization?

Audit failures should not be conflated with technical logs. For example, a user lacking permission to export data is a meaningful security outcome; a database timeout while writing an audit record is an infrastructure error.

## 4. Designing an Audit Record with a Stable Schema

An audit record should have a clear, versioned schema so it can evolve:

~~~ts
// src/application/ports/audit-recorder.ts
export type AuditActor = Readonly<{
  type: "user" | "service" | "system";
  id: string;
}>;

export type AuditOutcome = "succeeded" | "rejected";

export type AuditRecord = Readonly<{
  schemaVersion: 1;
  eventType: string;
  occurredAt: string;
  actor: AuditActor;
  tenantId: string;
  action: string;
  resource: Readonly<{
    type: string;
    id: string;
  }>;
  outcome: AuditOutcome;
  correlationId: string;
  reasonCode?: string;
  metadata?: Readonly<Record<string, string | number | boolean>>;
}>;

export interface AuditOutbox {
  append(record: AuditRecord): Promise<void>;
}
~~~

Core fields:

- **schemaVersion:** allows consumers to read multiple schema versions.
- **occurredAt:** timestamp of the action according to the application's trusted clock.
- **actor:** the performing subject; do not accept actor ID from the client body.
- **tenantId:** data scope of the action.
- **action/eventType:** stable names following a naming convention.
- **resource:** type and ID of the affected object.
- **outcome:** whether it succeeded or was rejected.
- **correlationId:** links to the request/trace for investigation.
- **reasonCode:** controlled business reason, not an arbitrary exception message.
- **metadata:** contains only necessary, allowlisted attributes.

Do not put passwords, tokens, cookies, card information, entire request bodies, or unnecessary personal data into audit records. Avoid using free-form messages as event types; consumers should rely on stable codes.

## 5. Placing the Audit Contract at the Application Boundary

The application owns the port because the use case needs the ability to record business-meaningful actions. The adapter may persist to a SQL outbox, an audit service, or a message broker.

Example publish-course use case:

~~~ts
// src/application/use-cases/publish-course.ts
import type { AuditOutbox, AuditRecord } from "../ports/audit-recorder";

export interface CourseRepository {
  findById(tenantId: string, courseId: string): Promise<Course | null>;
  save(tenantId: string, course: Course): Promise<void>;
}

export interface UnitOfWork {
  execute<T>(work: () => Promise<T>): Promise<T>;
}

export interface Clock {
  now(): Date;
}

export type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "closed";
  publish(): void;
};

export type PublishResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" };

export class PublishCourse {
  constructor(
    private readonly courses: CourseRepository,
    private readonly audit: AuditOutbox,
    private readonly unitOfWork: UnitOfWork,
    private readonly clock: Clock,
  ) {}

  execute(input: {
    actorId: string;
    tenantId: string;
    courseId: string;
    correlationId: string;
  }): Promise<PublishResult> {
    return this.unitOfWork.execute(async () => {
      const course = await this.courses.findById(
        input.tenantId,
        input.courseId,
      );
      if (!course) return { kind: "not_found" };

      if (course.status !== "draft") {
        const rejected: AuditRecord = {
          schemaVersion: 1,
          eventType: "course.publish_rejected",
          occurredAt: this.clock.now().toISOString(),
          actor: { type: "user", id: input.actorId },
          tenantId: input.tenantId,
          action: "publish",
          resource: { type: "course", id: input.courseId },
          outcome: "rejected",
          correlationId: input.correlationId,
          reasonCode: "COURSE_NOT_DRAFT",
        };
        await this.audit.append(rejected);
        return { kind: "invalid_state" };
      }

      course.publish();
      await this.courses.save(input.tenantId, course);

      const succeeded: AuditRecord = {
        schemaVersion: 1,
        eventType: "course.published",
        occurredAt: this.clock.now().toISOString(),
        actor: { type: "user", id: input.actorId },
        tenantId: input.tenantId,
        action: "publish",
        resource: { type: "course", id: input.courseId },
        outcome: "succeeded",
        correlationId: input.correlationId,
        metadata: { previousStatus: "draft", newStatus: "published" },
      };
      await this.audit.append(succeeded);
      return { kind: "published" };
    });
  }
}
~~~

In this example, actor ID and tenant ID come from the authenticated/authorized context at the inbound adapter, not from an arbitrary payload. The clock is injected so tests do not depend on wall-clock time. The application does not know whether the audit is stored via SQL or sent over a broker.

### 5.1. Why Use an Outbox in the Same Transaction?

If the course update commits successfully but writing the audit fails, the history no longer reflects all changes accurately. If the audit is written first and then the course update fails, the audit claims the action succeeded even though the state did not change.

For actions that require reliable auditing, persist the business change and the outbox record in the **same database transaction**:

~~~mermaid
sequenceDiagram
  participant U as Use case
  participant T as Unit of Work
  participant C as Course repository
  participant O as Audit outbox
  participant D as Database
  U->>T: execute transaction
  U->>C: save published course
  C->>D: UPDATE courses
  U->>O: append audit event
  O->>D: INSERT audit_outbox
  T->>D: COMMIT
  Note over D: Course and outbox commit together
~~~

An outbox publisher delivers records to the audit store/broker after commit. The publisher must retry and consumers should be idempotent because messages may be redelivered. Do not call an external audit API synchronously inside a long database transaction; doing so holds locks for a long time and still does not achieve an atomic transaction across two systems.

Important condition: the repository and outbox adapter must use the **same transaction context** provided by the Unit of Work. Simply placing two calls inside a callback does not automatically guarantee atomicity if each adapter opens its own connection/transaction.

## 6. Distinguishing Audit Records from Domain Events

Both kinds of events may be produced from the same action, yet serve different purposes:

| | Domain event | Audit event |
| --- | --- | --- |
| Purpose | Notify what happened in the domain so other parts can react | Store evidence of an accountable action |
| Consumer | Projections, workflows, integration handlers | Support, compliance audit, security investigation |
| Content | Domain language, sufficient for consumers | Actor, tenant, resource, outcome, correlation |
| Retention | Per processing/event integration needs | Per audit and regulatory policy |
| Modify/delete rights | Depends on event store/transport | Typically strictly controlled, append-only or tamper-evident |

For example, `CoursePublished` may trigger sending notifications and updating the catalog. The audit event `course.published` records who published it, for which tenant, and at what time. Do not assume every domain event is an audit record; a domain event may lack an actor or tenant, whereas an audit record requires accountability metadata.

## 7. Protecting Audit Integrity and Privacy

An audit is only useful if unauthorized parties cannot silently modify or delete history.

- Use separate database permissions: the application may only append, and cannot arbitrarily update or delete audit records.
- Restrict audit read permissions by role and purpose; querying audits may itself need auditing.
- Set retention according to organizational policy and applicable regulations; do not keep indefinitely by default.
- Synchronize system clocks and store UTC timestamps; do not rely on timestamps as a strict total order across multiple nodes.
- Use unique event IDs and correlation IDs; consumers must handle duplicates.
- For strict tamper-resistance requirements, consider hash chains, digital signatures, WORM storage, or independent replicas. These mechanisms require key management, integrity verification, and operational procedures; merely adding a hash column does not automatically create a tamper-proof audit.
- Redact/allowlist metadata; do not log raw payloads or secrets.

Do not use metric labels containing actor ID, tenant ID, or resource ID. The audit store may need these IDs for traceability, but it must have proper access control, retention, and query auditing. The two systems have different data policies.

## 8. Testing Use Cases That Produce Meaningful Audits

Unit tests verify that a successful action records the right actor, tenant, resource, outcome, and correlation ID:

~~~ts
import { describe, expect, it, vi } from "vitest";
import { PublishCourse } from
  "../src/application/use-cases/publish-course";
import type { Course } from
  "../src/application/use-cases/publish-course";

describe("PublishCourse audit", () => {
  it("records successful audit with business context", async () => {
    const course: Course = {
      id: "CLEAN-101",
      tenantId: "school-a",
      status: "draft" as const,
      publish() {
        this.status = "published";
      },
    };
    const save = vi.fn(async () => {});
    const append = vi.fn(async () => {});
    const useCase = new PublishCourse(
      {
        async findById() { return course; },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { now: () => new Date("2026-12-10T09:30:00.000Z") },
    );

    await expect(useCase.execute({
      actorId: "user-17",
      tenantId: "school-a",
      courseId: "CLEAN-101",
      correlationId: "req-7f21",
    })).resolves.toEqual({ kind: "published" });

    expect(save).toHaveBeenCalledWith("school-a", course);
    expect(append).toHaveBeenCalledWith(expect.objectContaining({
      eventType: "course.published",
      actor: { type: "user", id: "user-17" },
      tenantId: "school-a",
      action: "publish",
      resource: { type: "course", id: "CLEAN-101" },
      outcome: "succeeded",
      correlationId: "req-7f21",
      occurredAt: "2026-12-10T09:30:00.000Z",
    }));
  });

  it("does not record success audit when course does not exist", async () => {
    const save = vi.fn();
    const append = vi.fn();
    const useCase = new PublishCourse(
      { async findById() { return null; }, save },
      { append },
      { async execute(work) { return work(); } },
      { now: () => new Date("2026-12-10T09:30:00.000Z") },
    );

    await expect(useCase.execute({
      actorId: "user-17",
      tenantId: "school-a",
      courseId: "MISSING",
      correlationId: "req-7f22",
    })).resolves.toEqual({ kind: "not_found" });

    expect(save).not.toHaveBeenCalled();
    expect(append).not.toHaveBeenCalled();
  });

  it("records reason when action is rejected by policy", async () => {
    const course: Course = {
      id: "CLEAN-101",
      tenantId: "school-a",
      status: "published" as const,
      publish() {
        throw new Error("should not publish");
      },
    };
    const save = vi.fn();
    const append = vi.fn(async () => {});
    const useCase = new PublishCourse(
      { async findById() { return course; }, save },
      { append },
      { async execute(work) { return work(); } },
      { now: () => new Date("2026-12-10T09:30:00.000Z") },
    );

    await expect(useCase.execute({
      actorId: "user-17",
      tenantId: "school-a",
      courseId: "CLEAN-101",
      correlationId: "req-7f23",
    })).resolves.toEqual({ kind: "invalid_state" });

    expect(save).not.toHaveBeenCalled();
    expect(append).toHaveBeenCalledWith(expect.objectContaining({
      eventType: "course.publish_rejected",
      outcome: "rejected",
      reasonCode: "COURSE_NOT_DRAFT",
    }));
  });
});
~~~

A fake Unit of Work in a unit test only executes the callback; it **does not prove transaction rollback**. This tests use case behavior and the audit contract, not database atomicity.

## 9. Integration Testing Audit Outbox Atomicity

With a real test database, verify that if appending the audit fails, the business change is not committed:

~~~ts
it("rolls back course changes when appending audit outbox fails", async () => {
  await seedDraftCourse({
    tenantId: "school-a",
    courseId: "CLEAN-101",
  });
  const app = createApplication({
    database: testDatabase,
    auditOutbox: failingAuditOutbox,
  });

  await expect(app.publishCourse.execute({
    actorId: "user-17",
    tenantId: "school-a",
    courseId: "CLEAN-101",
    correlationId: "req-failure",
  })).rejects.toThrow("AUDIT_STORAGE_UNAVAILABLE");

  const stored = await testDatabase.findCourse("school-a", "CLEAN-101");
  expect(stored?.status).toBe("draft");
  expect(await testDatabase.countAuditOutbox("req-failure")).toBe(0);
});
~~~

This is integration test pseudocode: the harness must use the same transaction connection for both the course repository and the outbox adapter; the test adapter is configured to fail on append. The test must assert the database state after rollback, not merely check that a mock was called.

## 10. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Treating access logs as audits | Cannot identify meaningful actor/action/resource/outcome | Create a dedicated audit schema |
| Writing audits as free-form log lines | Hard to query, version, and audit | Use typed event types and fields |
| Recording only successes | Rejected sensitive actions go unseen | Audit rejections by policy when appropriate |
| Writing audit before/after a separate transaction | History may be missing or inaccurate | Transactional outbox in the same transaction |
| Calling audit service synchronously in a transaction | Holds locks long, not atomic across services | Outbox and retrying publisher |
| Logging the entire request body | Leaks tokens/PII and increases cost | Allowlist purposeful fields |
| Granting the application edit/delete rights on audits | Trails can be erased | Append-only permissions, retention, and integrity controls |
| Using audits as metrics | Unsuitable cardinality and querying | Metrics aggregate; audits store individual actions |
| Assuming mock unit tests prove atomicity | Real rollback is never verified | Integration tests with a real database |

## 11. Process for Designing Audit in a Use Case

1. Identify actions with business, security, or compliance significance.
2. Define actor, tenant, action, resource, outcome, and reason codes.
3. Determine which data must be stored and which data must be excluded.
4. Place the `AuditOutbox`/`AuditRecorder` port at the application boundary.
5. Wire the adapter at the composition root; use a transaction/outbox if auditing is mandatory.
6. Create separate logs/metrics/traces for operational health and link via correlation ID.
7. Define read permissions, append-only constraints, retention, and investigation workflows.
8. Unit test semantics and integration test transactions, persistence, and access control.

### Review Checklist

- Does the audit answer who did what, on which resource/tenant, when, and with what outcome?
- Is the actor taken from an authenticated identity rather than an arbitrary request body?
- Are the event type, reason code, and schema version stable?
- Does the audit record include a correlation ID to link with traces/logs?
- Is metadata allowlisted and free of unnecessary secrets/PII?
- Are the business change and critical audit inside the same transaction/outbox?
- Does the publisher retry and are consumers idempotent?
- Are read/write permissions, retention, and integrity defined?
- Do logs/metrics/traces serve operations without replacing audits?

## 12. Practice Exercises

**Scenario A — Exporting learner data:** Design an audit record for an administrator exporting a list of learners. What information must be stored for investigation, and what data should not be copied into the audit?

**Scenario B — Database timeout:** A publish-course request times out while writing to the outbox. Why should the system not return success if the business state committed without the audit?

**Scenario C — Investigating a slow request:** The audit record shows who published the course, but does not explain why the request took 5 seconds. Which data should you use?

**Hints:** (A) actor, tenant, action, export scope, outcome, timestamp, and correlation ID; avoid storing file contents/tokens; (B) if auditing is mandatory, state and outbox must be atomic; (C) use traces, logs, metrics, and profilers to pinpoint the slow dependency/span.

## 13. Conclusion

Technical observability and business audit complement each other but do not replace each other. Logs, metrics, and traces help engineering teams understand system operations; the audit trail records actions significant for accountability, security, and business history.

In Clean Architecture, the application defines the audit contract and the use case creates records containing actor, tenant, action, resource, outcome, and correlation ID. Adapters are responsible for storage and publishing; a transactional outbox ensures critical changes and audits commit consistently. Keep audit data minimal, enforce access controls, and verify with both unit tests and integration tests.
