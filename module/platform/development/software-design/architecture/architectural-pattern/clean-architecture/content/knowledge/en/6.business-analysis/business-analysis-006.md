# Identifying Data to Read, Data to Write, and Systems to Interact With

## 1. Why Must Data and Interaction Analysis Precede Layer Diagrams?

A development team receives the request: **"Allow learners to enroll in a course if they have completed prerequisite courses and hold valid access."** The team might immediately create `EnrollmentController`, `EnrollmentService`, and `EnrollmentRepository`. Yet those three class names leave critical questions unanswered:

- What data must the system **read** to decide whether a learner is eligible?
- Which rules are **business policies**, and which belong to data sources?
- When enrollment succeeds, what must the system **write**, and how does it prevent duplicate writes?
- Which decisions require asking **another system**, such as a subscription entitlement service?
- If an external system is slow, unreachable, or returns an uncertain outcome, how must the use case respond?

When these questions remain murky, classes and interfaces end up mirroring SQL tables, HTTP endpoints, or existing SDKs rather than reflecting the business task.

In Clean Architecture, business analysis establishes **data, rules, outcomes, and side effects** first; only then do we design **entities/domain policies, use cases, boundaries, adapters, and the composition root**. The Dependency Rule requires source-code dependencies to point inward from outer mechanisms to inner policies. Accurately listing read, write, and communication needs enables placing ports inside the application layer and keeping SQL, HTTP, message brokers, frameworks, and SDKs out of policies.

> **Scope:** This lesson focuses on discovering a use case's I/O needs and turning them into meaningful boundaries. Reading data does not automatically mean an SQL `SELECT`; writing data does not mean an HTTP `POST`; external interaction does not necessarily mean a microservice.

## 2. Three Distinct Analytical Questions

| Question | Business Meaning | Course Enrollment Example |
| --- | --- | --- |
| **What needs to be read?** | Which facts must be known to decide, and which source is authoritative? | Prerequisite courses, completed courses, course status, existing enrollments |
| **What needs to be written?** | When the action succeeds, which business state changes and what invariants must hold? | A unique enrollment record; an enrollment event trace for notifications |
| **Who needs to be interacted with?** | Which capabilities belong to other systems, and what communication conditions affect the decision? | Subscription entitlement system, notification delivery service |

A single operation can belong to **multiple categories**. Calling an API to look up access rights is both *reading a fact* and *interacting with an external system*. Saving an event to an outbox is both *writing data* and preparing an *asynchronous interaction*. Do not force every operation into strictly one bucket.

### 2.1. Distinguishing Input Data from Queried Data

Receiving `learnerId` and `courseId` from the transport layer does not mean the use case already possesses everything needed to decide enrollment. A learner may submit a course ID, yet course status and prerequisite rules must be read from an authoritative source.

Similarly, an authenticated identity supplied by an adapter or auth mechanism differs from an arbitrary `learnerId` taken from user-submitted JSON. Analyze the **trusted source** of every field so the use case never makes policy decisions based on unverified self-reported client data.

### 2.2. Distinguishing Business Needs from Implementation Mechanisms

The requirement **"know whether the learner has completed prerequisite courses"** is a business need. Its implementation could be reading SQL, calling a learning-progress API, or reading a periodically synchronized snapshot.

Inner ports should describe what needs to be known; outer adapters decide how to retrieve it. If the application accepts `Prisma.LearningProgress` or directly invokes `GET /v2/completions?user=...`, infrastructure details have crossed the boundary.

## 3. Starting from a Use Case with Clear Acceptance Conditions

Assume a learning platform offers a **Course Enrollment** capability with confirmed rules:

1. The course must exist and be open for enrollment.
2. A learner must not have two enrollment records for the same course.
3. The learner must have completed all prerequisite courses.
4. For courses requiring a paid plan, the learner must hold valid access according to the subscription management system.
5. When a new enrollment succeeds, the system must persist the record and record an event for subsequent notification delivery.
6. If notifications are delayed or the email provider fails, the committed enrollment record must not vanish.

We intentionally **do not** assume limited seat capacity, manual approval queues, immediate checkout upon enrollment, or installment billing. Unconfirmed requirements must not sneak into the design automatically.

### 3.1. Core Scenario

**Actor:** authenticated learner.

**Business inputs:** verified learner identifier, target course ID, and a request ID for tracing.

**Outputs:** a meaningful outcome such as `ENROLLED`, `ALREADY_ENROLLED`, `COURSE_NOT_FOUND`, `ENROLLMENT_CLOSED`, `MISSING_PREREQUISITE`, or `SUBSCRIPTION_REQUIRED`. Infrastructure failures and uncertain outcomes must be handled distinctly rather than masquerading as business rejections.

**Postconditions on success:** at most one enrollment record exists for the learner/course pair; if this was a newly created enrollment, a durable event trace is recorded for the notification worker to process.

### 3.2. Business Flow Before Designing Code

```mermaid
flowchart TD
    A["Receive request and verified identity"] --> B["Look up course and enrollment rules"]
    B --> C{Course exists?}
    C -- No --> X["COURSE_NOT_FOUND"]
    C -- Yes --> D["Check existing enrollment"]
    D --> E{Already enrolled?}
    E -- Yes --> Y["ALREADY_ENROLLED"]
    E -- No --> F{Open for enrollment?}
    F -- No --> Z["ENROLLMENT_CLOSED"]
    F -- Yes --> G["Read prerequisite completion records"]
    G --> H{Prerequisites met?}
    H -- No --> R["MISSING_PREREQUISITE"]
    H -- Yes --> I{Paid subscription required?}
    I -- Yes --> J["Verify access via subscription system"]
    J --> K{Has access?}
    K -- No --> S["SUBSCRIPTION_REQUIRED"]
    K -- Yes --> L["Enroll with deduplication and record event"]
    I -- No --> L
    L --> M{Already existed due to concurrent request?}
    M -- Yes --> Y
    M -- No --> N["ENROLLED"]
```

The flowchart expresses **business decisions** and **read/write needs**. It does not prescribe that nodes become individual classes or microservices. Notably, checking for duplicates before writing only yields an early response; to stay safe under two concurrent requests, **the write step itself must prevent duplicate creation**.

## 4. Building a Table of Data to Read

For each piece of read data, document: *which decision uses it, where the source of truth lives, required freshness, and what missing data means*.

| Data Read | Used to Decide | Authoritative Source | Conditions to Clarify |
| --- | --- | --- | --- |
| Course exists and is open | Can the enrollment workflow begin? | Course catalog | Does a hidden/deleted course differ from a nonexistent one? |
| List of prerequisite course IDs | Eligibility rules | Course catalog / curriculum policy | Does an empty list mean no prerequisites? |
| List of completed courses | Are prerequisites satisfied? | Learning progress system | Does "completed" require a minimum passing grade? |
| Existing enrollment record | Should a new record be created? | Enrollment store | What counts as enrolled: active, cancelled, pending? |
| Paid subscription entitlement | Allowed to enroll in paid course? | Subscription management system | As of what timestamp is access checked? Is caching allowed? |
| Caller identity and permissions | Authorized to submit request? | Authentication/authorization boundary | Who is permitted to enroll on someone else's behalf? |

This table simultaneously highlights **requirements needing clarification**. For example, whether a previously cancelled course permits re-enrollment alters both existence checks and storage invariants. When no answer exists yet, record an open question in analysis instead of silently deciding via an SQL query.

### 4.1. Source of Truth vs. Read Replicas

A system may hold multiple copies of the same fact: primary tables, caches, search indexes, read models, and synchronized events. Clearly designate which is the **source of truth** and which are speed optimizations.

For example, checking subscription rights against a lagging read model may violate a requirement to "revoke access immediately upon cancellation." Conversely, a few minutes of staleness might be acceptable on a course recommendation screen. Required freshness is a **business rule**, not purely an infrastructure preference.

### 4.2. Read Only the Fields Actually Used

The use case needs a list of completed course IDs—not necessarily an entire academic transcript containing email, home address, detailed scores, and instructor remarks. A port like:

```ts
interface LearningProgressReader {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}
```

is far more purposeful than a generic contract like `getFullStudentRecord(): Promise<OrmStudent>`. Limiting read data reduces coupling, protects privacy, and makes tests easier to understand.

## 5. Building a Table of Data to Write and Side Effects

A single business decision can trigger multiple **side effects**. Distinguish *state that must be durable immediately* from *tasks that can execute afterward*.

| Data or Side Effect | Triggered When? | Owner | Desired Guarantee |
| --- | --- | --- | --- |
| Enrollment record | When all enrollment rules pass | Enrollment module | At most one enrollment per business uniqueness rule |
| `EnrollmentRegistered` event | Only when creating a new enrollment | Enrollment module | Persisted atomically in the same transaction as the new record if zero event loss is required |
| Notification email | After the event is processed | Notification sender | May be delayed; email failure does not cancel enrollment |
| Request processing trace | Per audit/idempotency needs | Appropriate owner component | Distinguishes retries and aids incident investigation |

**Not every change requires its own dedicated table.** Events can live in an outbox inside the database managing enrollments or use another mechanism satisfying the durability guarantee. What matters is defining *invariants and side-effect ordering*, not starting from table names.

### 5.1. Defining "Write Succeeded"

For this use case, `ENROLLED` should mean the enrollment record was committed and the notification intent was durably recorded per design. It **does not** mean the email has reached an inbox or been read.

If enrollment succeeds while the email API errors out, notifications can be handled asynchronously. When the system requires recording both the enrollment and the event in one transaction, a **transactional outbox** is typically appropriate: insert both in one transaction, then let a worker deliver and mark processed. This does not make email delivery exactly-once; downstream consumers still need deduplication when necessary.

### 5.2. Distinguishing Pre-Write Checks from Write-Time Guarantees

Two concurrent requests may both read "not yet enrolled." If both then issue `INSERT`, pre-checks fail to block duplicates. You need a unique constraint or an equivalent transaction/synchronization mechanism matching the storage model. The write command can return `CREATED` or `ALREADY_EXISTS` so the use case responds accurately.

A unique key on `(learnerId, courseId)` only makes sense if policy truly forbids multiple enrollments over time. If the business allows cancelling and re-enrolling while retaining session history, both the key and invariant must adjust to that model.

## 6. Listing External Systems to Interact With

Communicating with other systems warrants dedicated analysis because it introduces **ownership boundaries, latency, partial failures, and data contracts**.

| System or Component | Needed Capability | Interaction Style | Dependencies and Risks |
| --- | --- | --- | --- |
| Course catalog | Read enrollment conditions | In-process, database, or API depending on system | Course rules change mid-enrollment |
| Learning progress | Read completion records | Reader/port; SQL or API adapter | Stale or missing data; needs consistent meaning of "completed" |
| Enrollment store | Check and create unique enrollment | Persistence port, controlled transaction | Write races, lost response after commit |
| Subscription system | Verify paid course access | Outbound port → API adapter | Timeouts, revoked rights, rate limits |
| Notification system | Send email after new creation | Event/outbox → consumer/adapter | Delays, retries, mail provider outages |
| Authentication/authorization | Establish identity and action rights | Inbound boundary, app policies as needed | Spoofed IDs or proxy-enrollment permissions |

An "external" component in Clean Architecture **need not live on another server**. An SQL adapter and a PDF library running in the same process are still outer-ring mechanisms. Conversely, an independent subscription service introduces both **contract coupling** and **operational coupling**, even with zero direct code imports.

### 6.1. Choosing Synchronous vs. Asynchronous by Outcome Needs

If the use case must verify subscription rights **before enrolling**, the check belongs in the synchronous decision flow or must read from a contractually trusted replica. If email merely notifies after completion, asynchronous delivery keeps email availability from gating enrollment success.

This is a decision about **business correctness and user experience**. Do not default to queues for everything just to lower latency, nor call every service synchronously merely because it is simpler to code.

### 6.2. When an External System Does Not Respond

Never infer that "unable to reach subscription service" equals "learner lacks access." Two states must stay separate:

- **Negative business result:** the entitlement service answers that the learner does not qualify; the use case returns `SUBSCRIPTION_REQUIRED`.
- **Indeterminate technical failure:** timeout, network error, open circuit breaker; the use case must return a transient failure or execute an approved retry/fallback policy.

A port like `hasPaidAccess(): Promise<boolean>` suffices only if the contract stipulates `false` strictly means *confirmed unauthorized*, while retrieval failures propagate distinctly via exceptions or result types. Never collapse both into `false` inside the adapter.

## 7. From Analysis Tables to Port and Adapter Design

We can derive **minimal contracts** from the confirmed needs:

| Business Need | Application-Owned Port | Candidate Adapter |
| --- | --- | --- |
| Read course and admission criteria | `CourseAdmissionCatalog.findById` | SQL course catalog adapter |
| Know completed courses | `LearningProgressReader.completedCourseIds` | SQL or learning API adapter |
| Check existing enrollment and safely create | `EnrollmentRecords.exists / registerOnce` | Transactional enrollment store |
| Verify paid course entitlement | `SubscriptionEntitlementChecker.hasAccess` | Subscription API adapter |
| Record notification intent on new enrollment | Guarantee of `EnrollmentRecords.registerOnce` | Transactional outbox inside persistence adapter |

Ports reflect **what the use case must accomplish**, not an interface mirroring every ORM CRUD method or every subscription service endpoint. Grouping `exists` and `registerOnce` on one port makes sense because they share capability and ownership; you do not have to create one interface per query.

```mermaid
flowchart LR
    HTTP["HTTP/CLI adapter"] --> APP["Application<br/>EnrollLearner + ports"]
    SQL["SQL adapters<br/>course/progress/enrollment"] --> APP
    SUB["Subscription API adapter"] --> APP
    APP --> DOMAIN["Domain<br/>EnrollmentEligibilityPolicy"]
    BOOT["Composition root"] --> HTTP
    BOOT --> SQL
    BOOT --> SUB
    BOOT --> APP
    EVENT["Outbox publisher"] --> MSG["Notification adapter"]
    SQL -. "Persist event in same tx" .-> EVENT
```

This diagram shows **primary source-code dependencies** along the enrollment flow; dashed lines depict post-commit event flow. In production, the publisher and notification adapter also connect via configuration and event-handling contracts. Do not misread event arrows as synchronous calls from the domain.

## 8. TypeScript Example: Code from Policy to External Interaction

The following example uses a feature-oriented folder layout:

```text
src/
  enrollment/
    domain/
      eligibility.ts
    application/
      enroll-learner.ts
    adapters/
      http/enrollment-controller.ts
      persistence/sql-course-catalog.ts
      persistence/sql-progress-reader.ts
      persistence/sql-enrollment-records.ts
      subscription/subscription-api-checker.ts
  bootstrap/main.ts
```

Paths are illustrative. You do not need this exact folder count to follow the Dependency Rule; what matters is that inner modules never import concrete adapters or frameworks.

### 8.1. Domain Policy: Prerequisite Completion Rule

```ts
// enrollment/domain/eligibility.ts
export function hasCompletedPrerequisites(
  requiredCourseIds: readonly string[],
  completedCourseIds: readonly string[]
): boolean {
  const completed = new Set(completedCourseIds);
  return requiredCourseIds.every((id) => completed.has(id));
}
```

This pure function reads no SQL and calls no subscription API. It protects only the rule "must complete all prerequisites." An empty required list returns `true`, meaning no prerequisites exist.

In a richer system, the domain may own additional entities, value objects, and eligibility policies such as cohort rules or certificate validity. Add them only when actual business needs arise.

### 8.2. Application: Contracts Built Around Real Read/Write Needs

```ts
// enrollment/application/enroll-learner.ts
import { hasCompletedPrerequisites } from "../domain/eligibility";

export type CourseAdmission = Readonly<{
  courseId: string;
  openForEnrollment: boolean;
  requiredCourseIds: readonly string[];
  requiresPaidSubscription: boolean;
}>;

export interface CourseAdmissionCatalog {
  findById(courseId: string): Promise<CourseAdmission | null>;
}

export interface LearningProgressReader {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}

export interface SubscriptionEntitlementChecker {
  // false means CONFIRMED no access;
  // network/transient errors must not be converted to false.
  hasAccess(learnerId: string, courseId: string): Promise<boolean>;
}

export type Registration = Readonly<{
  learnerId: string;
  courseId: string;
  requestId: string;
}>;

export interface EnrollmentRecords {
  exists(learnerId: string, courseId: string): Promise<boolean>;

  // Must prevent duplicates atomically; when CREATED,
  // enrollment and event trace persist durably in the same transaction.
  registerOnce(registration: Registration):
    Promise<"CREATED" | "ALREADY_EXISTS">;
}

export type EnrollInput = Registration;

export type EnrollResult =
  | "COURSE_NOT_FOUND"
  | "ALREADY_ENROLLED"
  | "ENROLLMENT_CLOSED"
  | "MISSING_PREREQUISITE"
  | "SUBSCRIPTION_REQUIRED"
  | "ENROLLED";

export class EnrollLearner {
  constructor(
    private readonly courses: CourseAdmissionCatalog,
    private readonly progress: LearningProgressReader,
    private readonly entitlements: SubscriptionEntitlementChecker,
    private readonly enrollments: EnrollmentRecords
  ) {}

  async execute(input: EnrollInput): Promise<EnrollResult> {
    const course = await this.courses.findById(input.courseId);
    if (course === null) return "COURSE_NOT_FOUND";

    if (await this.enrollments.exists(input.learnerId, input.courseId)) {
      return "ALREADY_ENROLLED";
    }
    if (!course.openForEnrollment) return "ENROLLMENT_CLOSED";

    const completed = await this.progress.completedCourseIds(input.learnerId);
    if (!hasCompletedPrerequisites(course.requiredCourseIds, completed)) {
      return "MISSING_PREREQUISITE";
    }

    if (course.requiresPaidSubscription) {
      const hasAccess = await this.entitlements.hasAccess(
        input.learnerId,
        input.courseId
      );
      if (!hasAccess) return "SUBSCRIPTION_REQUIRED";
    }

    const writeResult = await this.enrollments.registerOnce(input);
    return writeResult === "CREATED" ? "ENROLLED" : "ALREADY_ENROLLED";
  }
}
```

The use case captures exact decisions and needs:

- **Reads:** course, existing enrollment, learning progress, and subscription entitlement if paid.
- **Writes:** one deduplicated enrollment plus an event trace on new creation.
- **External interactions:** application-owned ports; implementations may hit SQL or external APIs.
- **Policies:** domain function decides prerequisites; application coordinates step order and outcomes.

If the subscription API times out, the port must propagate an appropriate error. The use case must not mistakenly return `SUBSCRIPTION_REQUIRED` on a connection error. Mapping failures to HTTP 503, retries, or user messages belongs to application boundaries and adapters per agreed policy.

**Note on read order:** to satisfy chosen idempotency behavior, the example checks existing enrollment before checking the enrollment window. Thus an already-enrolled learner still receives `ALREADY_ENROLLED` even if registration later closes. If the product requires a different precedence, decide from acceptance criteria and update use case and tests rather than letting query order decide implicitly.

### 8.3. Outbound Adapter: Technical Data Never Leaks Into the Use Case

The subscription system adapter can wrap a generic client with typed responses:

```ts
// enrollment/adapters/subscription/subscription-api-checker.ts
import {
  type SubscriptionEntitlementChecker
} from "../../application/enroll-learner";

type SubscriptionApi = {
  getEntitlement(
    learnerId: string,
    courseId: string
  ): Promise<{ state: "ACTIVE" | "INACTIVE" }>;
};

export class SubscriptionApiChecker
  implements SubscriptionEntitlementChecker {
  constructor(private readonly api: SubscriptionApi) {}

  async hasAccess(learnerId: string, courseId: string): Promise<boolean> {
    const entitlement = await this.api.getEntitlement(
      learnerId,
      courseId
    );
    return entitlement.state === "ACTIVE";
  }
}
```

This shows only basic status mapping. A real client must define schemas, authentication, timeouts, error handling, and invalid-response handling. On network failures, `getEntitlement` must throw/fail so upper layers know the outcome is indeterminate. Never blindly catch all errors and return `false`.

In the SQL adapter, `registerOnce` must enforce the uniqueness constraint and record the event inside the same transaction if zero event loss is required. Implementation mechanics depend on the database; never put `INSERT ON CONFLICT` syntax or ORM transaction objects into application interfaces.

### 8.4. Inbound Adapter: Which Information Is Trusted?

Suppose an HTTP controller reads the course ID from the route and learner identity from an authenticated session. It maps inputs to the application contract:

```ts
// enrollment/adapters/http/enrollment-controller.ts
import { type EnrollLearner } from "../../application/enroll-learner";

type AuthenticatedRequest = Readonly<{
  authenticatedLearnerId: string;
  routeCourseId: string;
  requestId: string;
}>;

export class EnrollmentController {
  constructor(private readonly useCase: EnrollLearner) {}

  async handle(request: AuthenticatedRequest) {
    return this.useCase.execute({
      learnerId: request.authenticatedLearnerId,
      courseId: request.routeCourseId,
      requestId: request.requestId
    });
  }
}
```

A production adapter must validate ID formats, access permissions, and map outcomes/errors to HTTP statuses. Notice the deliberate omission of `Express.Request`, `Prisma.Model`, or framework-specific types in domain/application. A system supporting proxy enrollment by staff requires explicit authorization rules—never simply swap to reading `learnerId` from JSON.

### 8.5. Composition Root: Wiring Concrete Dependencies

```ts
// bootstrap/main.ts — illustrative wiring; concrete vars created at bootstrap
const enrollLearner = new EnrollLearner(
  new SqlCourseAdmissionCatalog(courseDb),
  new SqlLearningProgressReader(progressDb),
  new SubscriptionApiChecker(subscriptionClient),
  new SqlEnrollmentRecords(enrollmentDb)
);

const controller = new EnrollmentController(enrollLearner);
```

This wiring illustration cannot execute standalone without defining the SQL classes and infrastructure clients. The composition root knows ports, adapters, and configuration; the application knows only its own contracts. Swapping the subscription provider or database does not require changing the domain as long as business semantics remain unchanged.

## 9. Testing Based on Data-Need Tables, Not SDKs

Every business decision from the analysis table should have a test **without starting SQL, an HTTP server, or the subscription API**. Fake ports return only the facts the use case actually reads.

```ts
// enrollment/application/enroll-learner.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EnrollLearner,
  type CourseAdmissionCatalog,
  type LearningProgressReader,
  type SubscriptionEntitlementChecker,
  type EnrollmentRecords
} from "./enroll-learner";

test("missing prerequisite neither writes nor queries subscription", async () => {
  const courses: CourseAdmissionCatalog = {
    findById: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: ["intro"],
      requiresPaidSubscription: true
    })
  };
  const progress: LearningProgressReader = {
    completedCourseIds: async () => []
  };

  let entitlementChecked = false;
  const entitlements: SubscriptionEntitlementChecker = {
    hasAccess: async () => {
      entitlementChecked = true;
      return true;
    }
  };

  let registered = false;
  const enrollments: EnrollmentRecords = {
    exists: async () => false,
    registerOnce: async () => {
      registered = true;
      return "CREATED";
    }
  };

  const result = await new EnrollLearner(
    courses, progress, entitlements, enrollments
  ).execute({
    learnerId: "learner-1",
    courseId: "advanced",
    requestId: "request-1"
  });

  assert.equal(result, "MISSING_PREREQUISITE");
  assert.equal(entitlementChecked, false);
  assert.equal(registered, false);
});

test("eligible learner creates enrollment and returns ENROLLED", async () => {
  const courses: CourseAdmissionCatalog = {
    findById: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: ["intro"],
      requiresPaidSubscription: false
    })
  };
  const progress: LearningProgressReader = {
    completedCourseIds: async () => ["intro"]
  };
  const entitlements: SubscriptionEntitlementChecker = {
    hasAccess: async () => {
      throw new Error("Should not call entitlement for free course");
    }
  };
  let writes = 0;
  const enrollments: EnrollmentRecords = {
    exists: async () => false,
    registerOnce: async () => {
      writes++;
      return "CREATED";
    }
  };
  const result = await new EnrollLearner(
    courses, progress, entitlements, enrollments
  ).execute({
    learnerId: "learner-1",
    courseId: "basic",
    requestId: "request-2"
  });

  assert.equal(result, "ENROLLED");
  assert.equal(writes, 1);
});
```

These two tests verify orchestration branches; they **do not prove** real SQL enforces unique constraints or outbox transactions properly. Integration tests are required for:

- Two concurrent enrollment requests: creating only one enrollment record and one matching business event.
- Enrollment write succeeds while outbox event write fails: rolling back the entire transaction if atomic commitment is required.
- Subscription service timeout: application does not falsely return "no access."
- Publisher redelivers event: notification handling applies idempotency/deduplication per defined policy.
- SQL adapter returns accurate types without inadvertently leaking sensitive fields.

## 10. Analytical Dimensions Often Overlooked

### 10.1. Consistency and Transaction Boundaries

Ask **which data must change together**. The enrollment record and outbox event can share one transaction in the enrollment data store. However, that transaction typically cannot span an external network subscription API or email provider.

When a business decision depends on another system's state, specify acceptable staleness and what happens if state changes between checking and committing. For example, if a subscription is cancelled right after the check, policy must state whether the accepted enrollment stands. No interface alone eliminates this issue.

### 10.2. Idempotency and Duplicate Requests

Double-clicking, client retries after timeouts, or gateway retries can all produce duplicate requests. A `requestId` aids tracing and can serve as an idempotency key if processing-state storage is designed explicitly. However, **merely adding a request ID field does not automatically provide idempotency**.

In our example, `registerOnce` and a unique constraint protect against duplicate enrollments. The case "committed on server, response lost before reaching client" needs deterministic retry behavior. If cancellation and re-enrollment are supported, distinguish the idempotency key from the business uniqueness key.

### 10.3. Privacy and Data-Level Authorization

Learning progress data can be personal information. For every read operation, determine who may read it, whether only completed course IDs are needed rather than full records, what must stay out of logs, and what may cross to external systems.

Never let an HTTP adapter accept an arbitrary `learnerId` and pass it directly to the use case if policy restricts learners to viewing or enrolling only themselves. Authenticated identity must stay separate from client-declared fields.

### 10.4. Observability and Error Handling

A business data table should add **failure paths**: source not found, malformed response, slow response, rejected request, or lost connection. Specify which states represent business outcomes and which represent infrastructure errors.

Use correlation/request IDs to trace flows across HTTP, application, and adapters, avoiding sensitive details in logs. When retrying external API calls, bound retries, enforce timeouts, and monitor error rates; never convert failures into false business data.

### 10.5. Data Derived from Pure Computation

Not every piece of data needs a repository. `hasCompletedPrerequisites` is **computed** from two read datasets; it is pure policy. Creating an `EligibilityServiceApi` solely to wrap `.every()` adds abstraction overhead without creating a real boundary.

### 10.6. Batching Needs and System Load

Fetching each prerequisite course via separate API calls can trigger N+1 problems, high latency, or quota exhaustion. Ports should reflect **needed data capabilities** such as `completedCourseIds(learnerId)` or a batch query, giving adapters freedom to optimize retrieval without tying the application to pagination or specific SQL queries.

Do not design one giant port covering every hypothetical future query; equally, do not fragment into chatty micro-calls to an external service when the current business flow needs a consistent snapshot.

## 11. Analytical Workflow Applicable to Other Use Cases

### Step 1. Write Actor, Trigger, Goal, and Postconditions

Example: "An authenticated learner requests enrollment in course X; if eligible, the system holds one unique enrollment and records a pending notification." This reveals what is genuinely a goal versus technical detail.

### Step 2. Convert Acceptance Conditions into Decisions

List every business question: is the course open, has the learner met prerequisites, does the learner have subscription access, is it a duplicate enrollment? Never start with endpoint or table names.

### Step 3. For Each Decision, List Required Data and Source of Truth

Note fields to read, owner, required freshness, read permissions, and behavior when data is absent. A field unused by any decision may not belong in the contract.

### Step 4. For Each Success Outcome, List Durable Changes

Record which state must persist, which uniqueness invariants must hold, which events are emitted, and which actions occur post-commit. Separate mandatory postconditions from auxiliary notification work.

### Step 5. Map External Interactions and Failure Paths

Identify contract owners, synchronous calls vs. events, timeouts, retries, lagging data, and indeterminate states. Never fold technical errors into business rejection outcomes.

### Step 6. Design Domain, Use Case, and Ports from Analysis Tables

Put calculation rules in the domain. Place input/output ports on the inner side sized to needed behaviors, without copying full SDK/ORM APIs. Adapters implement queries, protocols, and mappings; the composition root wires them.

### Step 7. Write Tests for Decisions and Key Contracts

Unit tests use fake ports to verify orchestration logic. Integration tests verify SQL transactions, serialization, API contracts, permissions, and event delivery. Business tests cannot replace integration tests; each proves a different part of the promise.

### Step 8. Revisit When Requirements Change

When the business adds seat caps, manual approvals, or refund policies, update the read/write/interaction tables before creating classes. If a new invariant emerges, identify where it is enforced and what consistency mechanism is needed. Do not automatically introduce a microservice or interface simply because feature count grows.

## 12. Table Template for Analysis Sessions

A compact template suitable for product, business, and engineering alignment:

| ID | Step / Condition | Data Needed | Operation Type | Source / Owner | Rules / Errors to Clarify | Architectural Impact |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | Course open for enrollment? | Course status | Read | Course catalog | Closed vs. nonexistent course | `CourseAdmissionCatalog` |
| R2 | Prerequisites met? | Required IDs, completed IDs | Read + compute | Catalog + learning progress | Freshness, completion semantics | Reader ports + domain policy |
| R3 | Subscription access? | Course access entitlement | Read + external system | Subscription service | Timeout ≠ "no access" | Entitlement port + API adapter |
| W1 | Create enrollment | Learner, course, request ID | Write | Enrollment store | Uniqueness, concurrency, retries | `registerOnce` + transaction |
| W2 | Record notification | New enrollment event | Write + async publish | Enrollment + notification | Zero event loss, deduplication | Outbox + publisher |

This template does not replace detailed contract docs. It traces from *a business decision* to *a data or interaction need* and *a boundary choice*. Whenever a port is proposed, ask which row in the table it serves. If no need exists, the abstraction may be speculative.

## 13. Exercise: Analyze an Order Cancellation Use Case

An online store allows customers to cancel unshipped orders. Confirmed requirements:

- Only the order owner or authorized staff may cancel.
- Orders already handed over to the carrier cannot be cancelled automatically.
- If the customer has already paid, a refund workflow must run.
- Cancelled status must be saved and a notification sent afterward.
- The payment gateway can time out after accepting a refund request.

**Tasks:**

1. Build a table of **data to read**: order ID, order owner, shipping status, payment status, and caller permissions.
2. Build a table of **data to write**: order status, refund request, and related notifications/events.
3. List **systems to interact with**: order store, payment gateway, shipping system, and notification service; determine which systems truly must be called under current requirements.
4. Propose ports by **use-case needs**, without mirroring `PaymentSdk` or the shipping API.
5. Define at least three failure scenarios, including "indeterminate refund due to timeout."
6. Describe unit tests using fake ports and integration tests required for side-effecting operations.

### A Reference Solution Approach

| Capability | Data & Outcomes the Use Case Needs | Contract to Place in Application |
| --- | --- | --- |
| Verify cancellation permission | Caller, order owner, order status | `OrderCancellationPolicy` (domain), order data via `OrderReader` |
| Check if already shipped | Authoritative shipping status | Use order field if source of truth; if status lives with carrier, add corresponding reader port |
| Save cancellation request | Order ID, new status, current version | `OrderCancellationWriter` enforcing concurrency check |
| Request refund | Transaction ID, amount, idempotency key | `RefundRequester` with explicit success/pending/uncertain outcomes |
| Publish notification | Order-cancelled event | Outbox/event adapter and notification consumer |

The ordering of cancellation and refund must be decided explicitly: you cannot assume an HTTP refund call and a SQL transaction belong to one atomic transaction. One option is persisting a **cancellation/refund request in progress** with an idempotency key, executing the refund via a worker, and updating the final status after reconciling results. If business requirements choose a different flow, intermediate states and matching recovery mechanisms must be described.

Key tests include: unauthorized callers rejected before writes; shipped orders never auto-cancelled; two concurrent cancellations never issuing two refunds; timeouts represented as **indeterminate** for reconciliation rather than arbitrarily dispatching a second refund; and cancellation events emitted strictly per committed rules.

## 14. Pre-Coding Review Checklist

- **Sources of truth:** Does every piece of information affecting decisions have a clearly accountable source?
- **Minimal data:** Are we reading or passing full ORM entities or HTTP requests when only a few fields are needed?
- **Rules:** Which acceptance conditions belong in domain policies, and which are use-case workflows?
- **Writes and invariants:** Which states must endure, and which uniqueness/transaction guarantees are needed at the write point?
- **Interactions:** Which systems are external, synchronous vs. asynchronous, and who owns each contract?
- **Uncertain outcomes:** Are timeouts, lagging data, and lost responses after commit distinguished from negative business outcomes?
- **Access control:** Are identity sources, authorization, and personal-data limits clear?
- **Side effects:** Are emails, events, and post-processing properly separated from core business outcomes per requirements?
- **Dependency Rule:** Do ports belong to the side needing the capability; do domain/application avoid importing adapters, SDKs, ORMs, and frameworks?
- **Verification:** Does every key decision have a business test and every I/O commitment have a corresponding integration test?

## 15. Conclusion

Business analysis for Clean Architecture must start with **decision criteria**, **data to read**, **state to write**, and **capabilities of systems to interact with**. Only after identifying sources of truth, invariants, failure modes, and side effects do we have solid footing to place entities/domain policies, use cases, boundaries, and adapters.

Small, semantically clear ports like `completedCourseIds` or `registerOnce` protect policy far better than generic gateways mirroring an entire database or SDK. The composition root wires concrete implementations on the outside; unit tests verify decisions with fakes, while integration tests prove real transactions and interactions.

Whenever you prepare to design a use case, ask: **"To make one business decision accurately, what facts must I know, what must I change, and what must I ask another system to do?"** Answering those three questions concretely lays the foundation for obeying the Dependency Rule and building systems that are easier to change, test, and refactor.
