# Encapsulating Stable Rules and Isolating Volatile Details

## 1. Why Separate the Stable Part from the Volatile Part?

In Clean Architecture, a core goal is to **protect business policies from the ripple effects of technical decisions**. When the UI, database, or framework changes, the system must still enforce the defined business rules accurately.

Suppose a learning platform has a certificate issuance feature. The business rule is:

> Issue a certificate only to learners who have completed all required lessons and passed the final assessment.

In a tightly coupled design, this rule might sit directly inside an HTTP controller, interleaved with SQL queries and email-sending calls. If PostgreSQL is swapped for another storage service, REST is replaced with queue processing, or the email library changes, the development team must reopen the code deciding who receives a certificate. Every time business code is touched like that, the risk of unintended bugs increases.

Clean Architecture solves this problem with two complementary decisions:

1. **Encapsulate business policies** in units with clear responsibilities that can be read and tested independently.
2. **Isolate volatile implementation details** behind appropriate boundaries and interfaces; detail code depends on contracts owned by the inside.

This is how the **Dependency Rule** is applied: source-code dependencies must point toward the side containing policies, without letting policies directly import UI libraries, database drivers, or frameworks.

## 2. How Are "Stable" and "Volatile" Understood?

**Stable** does not mean "never changes". A rule can be updated according to product requirements, yet it remains the business's reason for existing. **Volatile** is the likelihood that a component is replaced or modified due to a separate set of decisions, such as choosing a vendor, communication style, storage technology, or user interface.

| Component | Example in a learning system | Common causes of change | Appropriate location |
| --- | --- | --- | --- |
| **Entity / domain policy** | Eligibility criteria for a learner to receive a certificate | Training regulations, product policies | Domain core |
| **Use case / application policy** | Read progress, check eligibility, request one-time certificate issuance | Changes in application workflow | Application layer |
| **Interface adapter** | Convert HTTP JSON into an issue-certificate command; map errors to HTTP codes | Changes in REST API, protocol, data representation | Outer side |
| **Persistence adapter** | Query progress, persist certificates using PostgreSQL/ORM | Changes in database, schema, ORM | Outer side |
| **Delivery/infrastructure** | HTTP server, connection pool, message broker, email service | Changes in framework or vendor | Outermost ring |

Distinguish the **nature of a rule** from its **frequency of change**. For example, the passing threshold of an assessment might change every semester; it is still a *business policy* and should be managed in the domain or an application policy. Changing often does not mean moving pass/fail decision logic into SQL, controllers, or framework configuration. Policies can be organized as strategies, controlled configurations, or versioned rules, but the place that enforces and verifies their meaning still belongs on the inside.

A useful question when layering is: **"If we replace the library/framework while business requirements stay the same, does this code have to change too?"** If yes, technical details may have crossed the boundary.

## 3. Using the Dependency Rule to Protect Policies

The concentric concerns in Clean Architecture are commonly represented as:

- **Entities:** hold business objects and invariants; as few dependencies as possible.
- **Use cases:** orchestrate an application goal, using entities and required contracts.
- **Interface adapters:** convert data and communication between external forms and use cases; implement appropriate interfaces.
- **Frameworks & drivers:** HTTP server, database, file system, third-party systems.

The diagram below illustrates **source code dependency direction** (an arrow A → B means A knows about or imports B):

~~~mermaid
flowchart TB
    subgraph Outer["Outside: technical details"]
      HTTP["HTTP controller"]
      SQL["PostgreSQL adapter"]
      ROOT["Composition root"]
    end

    subgraph Inner["Inside: policies"]
      UC["IssueCertificate use case"]
      PORT["ProgressReader / CertificateWriter (port)"]
      DOMAIN["LearningProgress (entity)"]
    end

    HTTP --> UC
    UC --> PORT
    UC --> DOMAIN
    PORT --> DOMAIN
    SQL --> PORT
    ROOT --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

A use case **calls** a port to fetch data; at runtime, that call may proceed to the PostgreSQL adapter. Yet at **compile time**, the use case class only knows the interface defined on the inside. This is the key point of **Dependency Inversion**: *execution flow* can go from inside to outside, while *source code dependencies* still point inward.

Boundaries have value when the inside does not need to know whether the outside partner uses HTTP or a queue, PostgreSQL or MongoDB, which library or which version. The **Composition root** is where concrete implementations are wired into ports at application startup; it belongs on the outside because it knows concrete classes.

## 4. Running Example: Issuing Learning Certificates

The following TypeScript snippets focus on dependency structure. They omit user authentication, transaction management, and SQL details to clarify each layer's responsibility.

### 4.1. Domain: Keeping Eligibility Rules in an Entity

~~~typescript
// domain/LearningProgress.ts
export class LearningProgress {
  constructor(
    public readonly allRequiredLessonsCompleted: boolean,
    public readonly finalAssessmentPassed: boolean
  ) {}

  canReceiveCertificate(): boolean {
    return (
      this.allRequiredLessonsCompleted &&
      this.finalAssessmentPassed
    );
  }
}
~~~

The **business invariant** lives in the *canReceiveCertificate* method. This code does not know whether the object came from SQL, an API, a file, or memory; nor does it know whether eligibility will be presented on web or mobile.

If learning rules change—for example, adding a "completed practical lab" condition—the team can adjust the domain policy and corresponding tests at one clear spot, instead of editing multiple controllers.

### 4.2. Application: Orchestrating the Use Case Through Ports

~~~typescript
// application/IssueCertificate.ts
import { LearningProgress } from "../domain/LearningProgress";

export interface ProgressReader {
  load(
    learnerId: string,
    courseId: string
  ): Promise<LearningProgress | null>;
}

export interface CertificateWriter {
  // Write once, returning the same ID if the request is repeated.
  issueOnce(learnerId: string, courseId: string): Promise<string>;
}

export class IssueCertificate {
  constructor(
    private readonly progress: ProgressReader,
    private readonly certificates: CertificateWriter
  ) {}

  async execute(learnerId: string, courseId: string): Promise<string> {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const learningProgress = await this.progress.load(
      learnerId,
      courseId
    );

    if (!learningProgress?.canReceiveCertificate()) {
      throw new Error("NOT_ELIGIBLE");
    }

    return this.certificates.issueOnce(learnerId, courseId);
  }
}
~~~

The use case decides the **order and conditions of execution**: validate input at the application level, load progress, apply domain policy, and then request certificate persistence. It does not accept an HTTP request, does not return an HTTP response, and does not import a database driver.

The two interfaces *ProgressReader* and *CertificateWriter* are **output ports**, i.e., contracts the use case needs to interact with the outside world. They reside on the inside because the use case's language and needs determine the shape of the contract.

### 4.3. Adapter: Swapping Storage Without Editing the Core

~~~typescript
// adapters/PostgresProgressReader.ts
import { LearningProgress } from "../domain/LearningProgress";
import { ProgressReader } from "../application/IssueCertificate";

type Row = {
  required_lessons_completed: boolean;
  final_assessment_passed: boolean;
};

type QueryClient = {
  queryOne(sql: string, params: string[]): Promise<Row | null>;
};

export class PostgresProgressReader implements ProgressReader {
  constructor(private readonly db: QueryClient) {}

  async load(
    learnerId: string,
    courseId: string
  ): Promise<LearningProgress | null> {
    const row = await this.db.queryOne(
      "SELECT required_lessons_completed, final_assessment_passed " +
        "FROM learning_progress " +
        "WHERE learner_id = $1 AND course_id = $2",
      [learnerId, courseId]
    );

    return row
      ? new LearningProgress(
          row.required_lessons_completed,
          row.final_assessment_passed
        )
      : null;
  }
}
~~~

Here, the adapter **maps data** from SQL columns to the domain object. It contains no certificate eligibility conditionals. *QueryClient*, table names, and SQL appear only on the outside. If storage technology changes, *PostgresProgressReader* can be replaced by another adapter implementing the same *ProgressReader*.

*CertificateWriter* also has an outer implementation. In a real system, the *issueOnce* method must enforce anti-duplication guarantees at the storage level (for example, a unique constraint on learner + course and an atomic write), rather than relying on a "check-then-write" sequence prone to race conditions.

### 4.4. Composition Root: Wiring Components Together

~~~typescript
// bootstrap.ts — illustrative wiring code
const progressReader = new PostgresProgressReader(db);
const certificateWriter = new PostgresCertificateWriter(db);
const issueCertificate = new IssueCertificate(
  progressReader,
  certificateWriter
);

const controller = new CertificateHttpController(issueCertificate);
router.post("/courses/:id/certificates", controller.handle);
~~~

*PostgresCertificateWriter*, *CertificateHttpController*, *db*, and *router* here are illustrative implementations, not a complete application example. The controller is responsible for reading the authenticated identity, extracting the course ID, invoking the use case, and converting results/errors into HTTP responses. **Do not put HTTP codes or SQL directly into entities/use cases** just because outer-layer wiring needs to know them.

### 4.5. Testing Policies Without a Database

~~~typescript
import assert from "node:assert/strict";
import { LearningProgress } from "../domain/LearningProgress";
import {
  IssueCertificate,
  ProgressReader,
  CertificateWriter
} from "../application/IssueCertificate";

const reader: ProgressReader = {
  async load() {
    return new LearningProgress(true, true);
  }
};

let writeCount = 0;
const writer: CertificateWriter = {
  async issueOnce() {
    writeCount++;
    return "certificate-001";
  }
};

const useCase = new IssueCertificate(reader, writer);
const certificateId = await useCase.execute("learner-1", "course-1");

assert.equal(certificateId, "certificate-001");
assert.equal(writeCount, 1);
assert.equal(
  new LearningProgress(false, true).canReceiveCertificate(),
  false
);
~~~

Additional scenarios—**incomplete lessons**, **failed assessment**, **missing progress**, and **missing input**—can be written using only fakes/stubs; they do not require an HTTP server or PostgreSQL. Separate integration tests then verify that the adapter maps data properly and *issueOnce* genuinely prevents duplicates under concurrent requests.

## 5. How to Spot Breached Boundaries

Compare the two code patterns below:

| Sign of tight coupling | Appropriate isolation |
| --- | --- |
| Controller writes certificate eligibility conditions itself | Controller calls *IssueCertificate*; rule belongs to domain |
| Use case imports ORM models and runs SQL statements | Use case accepts *ProgressReader*/*CertificateWriter* |
| Entity knows *HttpRequest*, *Response*, *EntityManager* | Move data conversion to adapter |
| System computes "eligibility" independently in three places | Centralize policy into one testable representation |
| Use case contains email provider names, connection strings | Hide behind a port using business language |
| Core code must boot the entire framework just to be tested | Isolate I/O and inject fakes via constructor |

A complementary perspective is examining the **reason to change**. If changing a JSON format forces editing certificate eligibility conditions, the HTTP boundary is being breached. If changing certificate policy forces editing statements across multiple controllers and background jobs, business logic is scattered.

However, **not every class needs an interface**. Only create a boundary when there is a real difference in responsibility, testing environment, nondeterminism, or need for substitution. Creating dozens of pass-through classes for a simple workflow also makes the system hard to read.

## 6. Process for Refactoring a Tightly Coupled Feature

1. **Rewrite the rule in business language.** For example: "Issue a certificate only when all required lessons are completed and the final assessment is passed."
2. **Identify external details.** Note HTTP routes, ORM/SQL, email, queues, cache, and runtime config appearing inside the logic.
3. **Extract domain policy first.** Move decision expressions into pure domain objects or functions; test edge cases.
4. **Extract an orchestrating use case.** Name it after the business behavior; let this class invoke the policy and declare what data must be read/written.
5. **Define ports from the use case's needs.** Prefer meaningful operations like *loadProgress* or *issueOnce* rather than exposing a generic ORM API.
6. **Move I/O to adapters and wire at the composition root.** Keep data translation and protocol handling outside, replacing direct concrete dependencies with injection.
7. **Verify previous behavior.** Run unit tests for policies/use cases, integration tests for adapters, and key end-to-end flows.

During migration, proceed one use case at a time to minimize blast radius. A temporary adapter can wrap the legacy repository; there is no need to rewrite the entire database layer from the start.

## 7. Limitations and Trade-offs to Understand Properly

**Boundaries protect source code; they do not automatically solve every runtime issue.** For instance, reading progress and then writing a certificate can face race conditions or data changes between the two operations. Production design must consider transactions, isolation, idempotency, unique constraints, or suitable consistency mechanisms. Those guarantees belong to coordination between the use case and the adapter's contract, and cannot rely solely on creating interfaces.

**Do not "push out" everything that changes frequently.** Tuition pricing rules, certificate criteria, and business permission checks may all change. Because they carry business meaning, encapsulate them clearly and manage versions or policies if needed. Only platform dependencies and storage/communication mechanisms should be pushed outward.

**Do not turn entities into behaviorless data bags.** If all eligibility checks sit in controllers or SQL, entities risk becoming plain data structures while rules scatter across the system. Conversely, entities should not send emails or open database connections either.

**Balance the cost of abstraction.** Every port and adapter adds files, mapping, and wiring overhead. For a small script, short-lived tool, or simple CRUD operation, too many layers may bring no benefit. Prioritize valuable business logic, risk of technology change, or genuine independent testing needs.

## 8. Self-Check and Practice

### Self-Check Questions

1. If switching from REST to message queue processing, must *LearningProgress* and *IssueCertificate* change? Why or why not?
2. Why is *ProgressReader* placed on the application side while *PostgresProgressReader* belongs on the outside?
3. If the certificate rule changes to "must score at least 80% on the assessment", which part do you edit and what tests should you add?
4. Why does importing an ORM model directly in a use case violate the Dependency Rule even when the feature works correctly?
5. Do interfaces automatically make a design Clean Architecture? What conditions prove a boundary is truly useful?

### Practical Exercise

An HTTP controller currently: reads JSON, queries the progress table, checks certificate eligibility, inserts a certificate record, and returns HTTP 201. Tasks:

- Sketch the components belonging to **domain**, **application**, **adapter**, and **framework**.
- Write minimal interfaces for reading progress and issuing a certificate.
- Move eligibility logic into the domain, then write three tests: eligible, missing required lesson, failed assessment.
- Explain where to guarantee no duplicate certificates are created when two requests arrive concurrently.

**Completion criteria:** swapping PostgreSQL or the HTTP framework forces changes only in adapters and the composition root; business policy remains verified by unit tests running independently of external systems.

---

**Key Takeaway:** In Clean Architecture, the stable part consists of the policies the system must protect. Volatile details are plugged in via ports and adapters so technical decisions can be replaced without dragging core logic along. The inward-pointing Dependency Rule is the mechanism that enforces that separation in source code.