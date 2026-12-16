# Building a Ubiquitous Language for Domain Concepts and Actions

A system may separate entities, use cases, boundaries, adapters, and the composition root properly according to Clean Architecture yet still be hard to change if each team understands **the same business term differently**. For instance, a manager says "class registration" to mean submitting a request, operations staff treat "registration" as having a reserved seat, and developers use `register()` for account creation. Three interpretations lead to three different behaviors despite sharing the name "registration."

**Ubiquitous Language** is a shared set of terms and expressions agreed upon by domain experts and the development team, used consistently across discussions, models, source code, and tests **within a defined business boundary**. While often associated with Domain-Driven Design (DDD), this concept is equally valuable in Clean Architecture: it helps distinguish **stable business policies** from UI, database, and framework details so the Dependency Rule is applied accurately.

This lesson in the **Business Analysis** chapter guides you through discovering, defining, using, and maintaining a domain language, enabling intentional naming of entities, use cases, boundaries, and adapters while catching misunderstandings before they become software defects.

## 1. Why Is a Ubiquitous Language Needed?

Consider the requirement: "A learner registers for a class; if seats are available, confirm it; if already enrolled, return an error."

This sentence contains multiple ambiguities:

- Does "**class**" mean the course curriculum or a specific scheduled session on a given date?
- Does "**register**" merely create a request or already occupy a seat?
- Are "**available seats**" calculated from total requests, confirmed registrations, or attendees present?
- Is "**enrolled**" synonymous with registered, or is it a state after staff approval?
- Does "**return an error**" mean rejecting due to duplicate enrollment, full capacity, or a closed class?

If each question is answered differently in the UI, use case, and SQL adapter, the system quickly accumulates duplicated rules, missing tests, and contradictory data. No directory structure, however tidy, can resolve disagreements over meaning by itself.

A strong domain language helps:

1. **Clarify rules:** "An enrollment request does not reserve a seat; confirming an enrollment allocates one seat" is a testable statement.
2. **Create consistent models:** `Enrollment` and `CourseOffering` hold distinct responsibilities, avoiding vague objects named `Record` or `Data`.
3. **Name behaviors accurately:** `RequestEnrollment` differs from `ConfirmEnrollment`; two use cases are not merged simply because they touch the same table.
4. **Design boundaries around real needs:** a port expresses "persist a pending enrollment" instead of exposing generic SQL or HTTP methods.
5. **Reduce change costs:** when the business says "cancel an enrollment," the team knows exactly which rules, commands, events, and tests are involved.

A ubiquitous language **is not a translation table created once and filed away**. It evolves through conversation and is refined as domain understanding deepens.

## 2. Defining Scope and Discovering Terms in Use

Do not begin by inventing class names. First, select **a specific business workflow or capability** and invite people who understand it to analyze it together. The running example in this lesson is accepting and confirming enrollments for scheduled course offerings on a training platform.

### 2.1. Gathering Language from Real Situations

Useful sources include process descriptions, business regulations, existing forms, reports, sample support tickets, customer support scripts, and conversations with domain experts. Instead of asking broadly "what entities exist?", ask:

| Clarifying Question | Information Needed |
| --- | --- |
| "When the learner clicks Register, what actually happened?" | Action name, immediate outcome, and new state |
| "When is a learner guaranteed a seat?" | Confirmation condition, commitment, and seat-count invariant |
| "What if two people compete for the last seat?" | Priority rule and consistency guarantees |
| "When someone cancels an enrollment, when is the seat returned?" | State transition, exceptions, and related side effects |
| "Can someone register twice for the same offering?" | Uniqueness rule and meaning of "active enrollment" |
| "What does the word 'course' mean to content vs. operations teams?" | Context boundaries and potential polysemy |

An effective discussion records **verbatim statements**, the speaker, real examples, and unresolved disagreements. Do not rush to turn every spoken phrase into table or screen names.

### 2.2. Categorizing What You Hear

Four main categories provide a good starting point:

- **Concepts / nouns:** Learner, Course, Course Offering, Enrollment, Allocated Seat.
- **Actions / verbs:** Request Enrollment, Confirm Enrollment, Cancel Enrollment, Close Registration.
- **States and outcomes:** Pending, Confirmed, Cancelled, Full, Registration Closed.
- **Rules and conditions:** Each learner has at most one active enrollment per offering; confirmed enrollments must not exceed capacity.

Categorization catches naming errors: `Enrollment` is a concept, `ConfirmEnrollment` is an action, and `EnrollmentConfirmed` describes something that **has happened**. These three names serve three distinct purposes.

### 2.3. Resolving Disagreements Immediately with Concrete Examples

Rather than debating abstract definitions, propose a scenario with numbers:

> A course offering has a capacity of 20 seats; currently 19 enrollments are confirmed and 5 enrollment requests are pending. When a sixth request arrives, does the class still have seats or is it full?

Under **the illustrative rule chosen for this lesson**, pending requests *do not hold seats*. Therefore, the offering still has **1 seat available for confirmation**; additional pending requests can still be accepted if registration has not closed. Only one of the next confirmed requests can take that final seat.

This is **an illustrative business assumption for this example**, not a universal law for every training platform. Another system might hold seats upon request submission and require a different set of terms and rules. What matters is that all parties agree on **precisely how this system behaves**.

## 3. Building a Domain Glossary with Clear Examples and Boundaries

A domain glossary should include **the chosen term, its business definition, what it does not mean, examples, and related rules**. Do not simply write "đăng ký = enrollment" while ignoring states and behaviors.

The table below proposes a terminology set for the **Class Enrollment Operations** context in our example:

| Chosen Term | Definition in Context | Distinguished From |
| --- | --- | --- |
| **Course** | Training content with learning objectives and curriculum | **CourseOffering** is a specific scheduled run of the course |
| **CourseOffering** | A specific run of a course with its own schedule, capacity, and registration status | Not identical to the course catalog entry |
| **Learner** | Person recognized by the system as a training participant | A login account may belong to an admin or instructor |
| **Enrollment** | Record representing a learner's enrollment relationship with a course offering | Does not automatically prove a seat was allocated |
| **RequestEnrollment** | Action that creates an enrollment in the **Pending** state | Distinct from **ConfirmEnrollment** |
| **Pending** (`PENDING`) | Enrollment received, with no seat allocated yet | Not **Confirmed** |
| **ConfirmEnrollment** | Action that evaluates eligibility and allocates a seat to a valid enrollment | Not synonymous with sending a confirmation email |
| **Confirmed** (`CONFIRMED`) | Enrollment with an allocated seat | Not synonymous with "paid" if a separate billing system exists |
| **CancelEnrollment** | Action that terminates an enrollment per cancellation rules | Not identical to deleting a row from the database |
| **Cancelled** (`CANCELLED`) | Enrollment is no longer active; if previously confirmed, may release a seat per policy | Does not return to **Pending** without a reinstatement workflow |
| **Capacity** | Maximum number of seats allowed to be allocated in a course offering | Not the number of pending requests |
| **AvailableSeats** | `Capacity - ConfirmedCount` under the illustrative rule | Not the number of attendees absent from class |

Key conventions:

- **One term has one primary meaning within the chosen context.** Record synonyms or legacy terms like "ghi danh" (registration/matriculation) under the active entry, and state clearly when they must no longer be used.
- **Definitions must be verifiable via examples.** "Confirmed" must lead to concrete consequences: decrementing available seats and producing a confirmation outcome.
- **Do not mix technical terms into business definitions.** "An enrollment is a row in the `enrollment` table" describes persistence, not what an enrollment means.
- **Business language can be in Vietnamese while code is in English.** You only need a consistent mapping table with shared semantics, such as "Đợt mở lớp" ↔ `CourseOffering`. Avoid machine-translating ambiguous terms inconsistently across files.

A fuller glossary entry might read: **Term:** "Confirm Enrollment"; **Definition:** "Allocate one seat to a pending enrollment while the offering has available seats"; **Preconditions:** valid enrollment, offering open for confirmation; **Postconditions:** status becomes `CONFIRMED` and allocated seat count increases by one; **Exceptions:** offering full or enrollment already cancelled; **Confirmed by:** class operations representative.

## 4. Standardizing Language for Actions, Events, and Queries

Actions should use **a specific verb + domain object**. Never use a single `process()` method for everything and force readers to inspect the implementation to understand behavior.

### 4.1. Distinguishing Commands, Events, and Queries

| Kind | Meaning | Naming Examples | Watch Out For |
| --- | --- | --- | --- |
| **Command / action request** | Asks the system to perform a state change; may be rejected | `RequestEnrollment`, `ConfirmEnrollment`, `CancelEnrollment` | Does not prove the action succeeded |
| **Domain event** | A business fact that has been recorded | `EnrollmentRequested`, `EnrollmentConfirmed`, `EnrollmentCancelled` | Usually past tense; emitted only when the corresponding state is established |
| **Query** | Requests information without intending to alter business state | `GetAvailableSeats`, `ListPendingEnrollments` | Name should reveal what information is returned |
| **Business rule** | Condition governing whether a command is valid and its outcome | "Do not confirm when capacity is full" | Use assertive phrasing that can become a test |

Note: `EnrollmentConfirmed` states that the business confirmed the enrollment; `ConfirmationEmailSent` only states that the mail mechanism processed a notification. **Successfully sending an email does not itself confirm an enrollment.**

### 4.2. Naming by Meaning Rather Than Database or Screen Details

| Ambiguous or Tech-Coupled Name | Suggested Domain Name | Why Is It Clearer? |
| --- | --- | --- |
| `UpdateEnrollmentStatus` | `ConfirmEnrollment` or `CancelEnrollment` | Each action has different preconditions and consequences |
| `InsertRegistrationRow` | `RequestEnrollment` | Users request an enrollment; they do not care about SQL statements |
| `EnrollmentManager.process()` | `ConfirmEnrollment.execute()` | Expresses an identifiable use case |
| `isValid = true` | `canConfirmEnrollment` or a typed result with reason | States "valid for what" |
| `notify()` | `NotifyLearnerOfConfirmation` | Identifies recipient and notification content |
| `GetData` | `ListPendingEnrollments` | Expresses the business question |

Every verb does not automatically require its own class. Use-case granularity depends on complexity, transaction boundaries, and reasons to change. Consistent naming helps you **make that decision deliberately**.

### 4.3. Describing Lifecycles with Agreed Terms

```mermaid
stateDiagram-v2
    [*] --> PENDING: Enrollment request received
    PENDING --> CONFIRMED: Confirm enrollment (seat available)
    PENDING --> CANCELLED: Cancel request
    CONFIRMED --> CANCELLED: Cancel enrollment (when allowed)
    CANCELLED --> [*]
```

In this example, `CANCELLED` is a terminal state of an enrollment; if a learner wants to join again, they must start **a new enrollment request**, subject to deduplication rules. The diagram does not yet address every real-world case (deadlines, waitlists, refunds...), because those policies must be confirmed before adding them to the model.

A well-written description uses exact glossary terms: "When **confirming a pending enrollment**, the system allocates one seat in the **course offering** if **available seats** is greater than 0." Avoid alternating between "approve," "finalize," and "register" for the same action unless the team has confirmed they are truly synonymous.

## 5. From Domain Language to Rules and Acceptance Scenarios

Shared language does not stop at naming. Every important concept and action should yield **preconditions, outcomes, invariants, and acceptance scenarios**.

Suppose the business confirms these rules for the example:

- **R1:** Accept enrollment requests only when the course offering is open for enrollment.
- **R2:** A learner must not have two **active** enrollments (`PENDING` or `CONFIRMED`) in the same course offering.
- **R3:** A `PENDING` request does not allocate a seat; only `CONFIRMED` counts toward `ConfirmedCount`.
- **R4:** Confirmation succeeds only when the enrollment is `PENDING` and `AvailableSeats > 0`.
- **R5:** The number of `CONFIRMED` enrollments never exceeds `Capacity`, even under concurrent confirmations.
- **R6:** When a confirmed enrollment is cancelled per policy, that seat is released; cancelling a pending request leaves allocated seats unchanged.

These rules are **specific choices for this lesson**; in a real project, they must be approved by domain experts with explicit version tracking.

### Acceptance Scenarios in Business Language

**Scenario A — Accepting a Request:**

- **Given** the course offering is open for enrollment and the learner has no active enrollment.
- **When** the learner requests enrollment in the offering.
- **Then** the system creates an `Enrollment` in `PENDING` status; allocated seats remain unchanged.

**Scenario B — Confirming the Last Seat:**

- **Given** capacity is 20, with 19 `CONFIRMED` enrollments and one `PENDING` enrollment.
- **When** staff confirms that pending enrollment.
- **Then** the enrollment becomes `CONFIRMED` and `AvailableSeats` drops from 1 to 0.

**Scenario C — Rejecting When Full:**

- **Given** `AvailableSeats = 0` and one `PENDING` enrollment exists.
- **When** staff requests confirmation.
- **Then** the system rejects with outcome "offering full"; the enrollment remains `PENDING` and allocated seats remain unchanged.

**Scenario D — Two Concurrent Confirmation Requests:**

- **Given** only one seat remains and two distinct enrollments are `PENDING`.
- **When** two confirmation requests execute concurrently.
- **Then** at most one enrollment transitions to `CONFIRMED`; `ConfirmedCount` does not exceed `Capacity`.

Scenario D requires an **infrastructure consistency mechanism** (such as a transaction, row lock, or optimistic concurrency), yet **invariant R5 is a business policy**, not a PostgreSQL-specific quirk. Making this distinction helps design proper ports and adapters while preserving the Dependency Rule.

## 6. Accepting Multiple Languages Across Different Business Contexts

"Ubiquitous" **does not mean the entire company must force a single model with one meaning for every word**. In DDD, each *bounded context* has its own semantics and model. Contexts may share terms when meanings genuinely align; when they diverge, translate explicitly at the boundary.

Example from the training platform:

| Context | Term Usage | What Not to Force Into Sameness |
| --- | --- | --- |
| **Training Catalog** | `Course` describes curriculum, content, and versions | A `Course` is not yet a scheduled class offering |
| **Class Enrollment Operations** | `CourseOffering` has schedule/capacity; `Enrollment` represents enrollment | Do not mix `Enrollment` with payment records |
| **Billing / Payments** | `Payment` describes transactions, collection status, and refunds | `PaymentSettled` does not mean `EnrollmentConfirmed` |
| **Identity & Access** | `UserAccount` describes accounts, authentication, and system roles | Do not assume every account is a learner |

When the billing system emits `PaymentSettled`, an integration adapter may map the message into input data so the enrollment application can **evaluate confirmation eligibility**. It should not directly mutate `Enrollment` status by bypassing the use case. In this lesson's example, payment is not a confirmation precondition; if a project has that rule, stakeholders must add it to the glossary and rules R1–R6.

Outer-ring adapters can act as **translation layers** between contexts, for example:

```text
Message from Billing context:
    PaymentSettled(paymentId, reference)

       ↓ Adapter translates / looks up mapping

Data or command in Class Enrollment context:
    PaymentEvidence(enrollmentId, paymentReference)
       ↓
    Use case decides the next step per enrollment policy
```

Translation must account for semantics, identifiers, and failure cases; do not merely rename fields to pretend two distinct concepts are identical.

## 7. Bringing the Ubiquitous Language Into Clean Architecture

Once rules are agreed upon, terms should appear consistently across components:

```mermaid
flowchart TB
    Expert["Domain experts + development team"]
    Glossary["Glossary, rules, acceptance scenarios"]
    Domain["Entity: Enrollment, CourseOffering"]
    UseCase["Use case: RequestEnrollment, ConfirmEnrollment"]
    Port["Output port: EnrollmentRepository"]
    Adapter["Adapter: SqlEnrollmentRepository"]
    UI["HTTP / UI adapter: maps UI terminology"]
    Expert --> Glossary
    Glossary --> Domain
    Glossary --> UseCase
    UseCase --> Domain
    UseCase --> Port
    Adapter --> Port
    UI --> UseCase
```

Arrows from the glossary represent **analysis/design relationships**; arrows between code components represent **source-code dependency directions**. Distinguish these two meanings if generating automated dependency graphs from imports. The core rule remains that **domain/application never imports SQL adapters, HTTP controllers, or frameworks**.

| Domain Concept | Responsibility Placement in Clean Architecture | Mapping Example |
| --- | --- | --- |
| Enrollment / Course Offering | Entity or domain model | `Enrollment`, `CourseOffering` |
| Confirm enrollment | Use case / application policy and domain behavior | `ConfirmEnrollment.execute(command)` |
| Capacity, availability, no duplicate enrollment | Domain invariants/policies coordinated by application | `offering.canConfirm()`, R2/R5 tests |
| Request to look up / save enrollment | Output port owned by the inner layer | `EnrollmentRepository` |
| Query tables and update seats atomically | Infrastructure adapter | `SqlEnrollmentRepository` |
| Request body and HTTP status | Input/output adapter | JSON `offeringId` → command; outcome → 201/409 |
| Select adapters and connection pool | Composition root | Instantiate SQL adapter and inject into use case |

### 7.1. TypeScript Example Using Proper Terminology

The following snippet illustrates **the Request Enrollment action** (R1–R3). For readability, blocks represent separate files and omit framework bootstrap details.

```typescript
// domain/CourseOffering.ts
export type OfferingStatus = "OPEN" | "CLOSED";

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly status: OfferingStatus
  ) {}

  acceptsEnrollmentRequests(): boolean {
    return this.status === "OPEN";
  }
}
```

```typescript
// domain/Enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly learnerId: string,
    public readonly offeringId: string,
    public readonly status: EnrollmentStatus
  ) {}

  static request(
    id: string,
    learnerId: string,
    offeringId: string
  ): Enrollment {
    if (!id || !learnerId || !offeringId) {
      throw new Error("ENROLLMENT_IDENTIFIERS_REQUIRED");
    }
    return new Enrollment(id, learnerId, offeringId, "PENDING");
  }
}
```

```typescript
// application/enrollment/ports.ts
import type { CourseOffering } from "../../domain/CourseOffering";
import type { Enrollment } from "../../domain/Enrollment";

export interface CourseOfferingReader {
  findById(id: string): Promise<CourseOffering | null>;
}

export interface EnrollmentRepository {
  // Ensures no second active record is created for this pair.
  createPendingIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "ALREADY_ACTIVE">;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
```

```typescript
// application/enrollment/RequestEnrollment.ts
import { Enrollment } from "../../domain/Enrollment";
import type {
  CourseOfferingReader,
  EnrollmentRepository,
  EnrollmentIdGenerator
} from "./ports";

export type RequestEnrollmentResult =
  | { kind: "REQUESTED"; enrollmentId: string }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "ENROLLMENT_CLOSED" }
  | { kind: "ALREADY_ACTIVE" };

export class RequestEnrollment {
  constructor(
    private readonly offerings: CourseOfferingReader,
    private readonly enrollments: EnrollmentRepository,
    private readonly ids: EnrollmentIdGenerator
  ) {}

  async execute(command: {
    learnerId: string;
    offeringId: string;
  }): Promise<RequestEnrollmentResult> {
    const offering = await this.offerings.findById(command.offeringId);
    if (!offering) return { kind: "OFFERING_NOT_FOUND" };

    if (!offering.acceptsEnrollmentRequests()) {
      return { kind: "ENROLLMENT_CLOSED" };
    }

    const enrollment = Enrollment.request(
      this.ids.nextId(), command.learnerId, offering.id
    );
    const result = await this.enrollments.createPendingIfAbsent(enrollment);

    if (result === "ALREADY_ACTIVE") {
      return { kind: "ALREADY_ACTIVE" };
    }
    return { kind: "REQUESTED", enrollmentId: enrollment.id };
  }
}
```

Design meaning in this example:

- `Enrollment.request()` creates the `PENDING` state, matching the definition of "Request Enrollment."
- `CourseOffering.acceptsEnrollmentRequests()` reflects the policy "offering is open."
- `RequestEnrollment` orchestrates the business flow under a name operations staff understand.
- `EnrollmentRepository.createPendingIfAbsent()` is **an application contract requiring uniqueness**; the SQL adapter must implement it **atomically** (e.g., via suitable constraints/conditions and a transaction), rather than doing an unlocked "SELECT then INSERT" and hoping duplicates won't occur concurrently.
- Only adapters need to know about ORMs, SQL, and schemas. The composition root supplies implementations for `CourseOfferingReader`, `EnrollmentRepository`, and `EnrollmentIdGenerator` at runtime.

This code illustrates R1–R3 and part of R2. It **does not yet implement the Confirm Enrollment use case**, concurrency control for R5, authorization, ID format validation, or all infrastructure error cases. Production code must add those branches. Specifically note that R1 can change while the use case is executing; if closing registration must take effect atomically with enrollment creation, the persistence contract must coordinate that condition within the same consistency unit.

### 7.2. Adapters Translate External Language at the Boundary

Suppose the public API exposes `POST /enrollment-requests` with JSON `learnerId`/`offeringId`; the HTTP adapter translates the request into a `RequestEnrollment` command and maps `ALREADY_ACTIVE` to an appropriate HTTP conflict response. The use case neither accepts an Express/Spring `Request` nor returns an `HttpResponse`.

If a legacy system calls a "course session" `class_run` in its table, the SQL adapter can map `class_run_id` to `offeringId`. **You do not have to rename database schemas before using domain terms in the application**; the adapter is the controlled translation point.

### 7.3. Good Class Names Do Not Prove Clean Architecture

A well-named use case like `ConfirmEnrollment` that imports `PrismaClient` to query directly still violates the Dependency Rule. Likewise, a port named `EnrollmentRepository` that returns `PrismaEnrollmentModel` leaks infrastructure details into the core. Domain language produces **meaningful boundaries**, while the Dependency Rule governs **where source-code dependencies may point**. Both principles reinforce each other.

## 8. Testing the Language with Concrete Examples

Business stakeholders should be able to read scenarios and agree they represent expected behavior. Developers should turn those exact scenarios into use-case/entity tests rather than writing tests that merely assert ORM call details.

For `RequestEnrollment`, a test using fake ports:

```typescript
// tests/RequestEnrollment.test.ts (Vitest example)
import { expect, it } from "vitest";
import { CourseOffering } from "../domain/CourseOffering";
import { RequestEnrollment } from "../application/enrollment/RequestEnrollment";
import type {
  CourseOfferingReader, EnrollmentRepository, EnrollmentIdGenerator
} from "../application/enrollment/ports";
import type { Enrollment } from "../domain/Enrollment";

class FakeOfferingReader implements CourseOfferingReader {
  constructor(private readonly offering: CourseOffering | null) {}
  async findById(): Promise<CourseOffering | null> {
    return this.offering;
  }
}

class FakeEnrollmentRepository implements EnrollmentRepository {
  readonly saved: Enrollment[] = [];
  async createPendingIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "ALREADY_ACTIVE"> {
    if (this.saved.some(x => x.learnerId === enrollment.learnerId &&
                              x.offeringId === enrollment.offeringId &&
                              x.status !== "CANCELLED")) {
      return "ALREADY_ACTIVE";
    }
    this.saved.push(enrollment);
    return "CREATED";
  }
}

class FixedIds implements EnrollmentIdGenerator {
  nextId(): string { return "ENR-001"; }
}

it("accepts enrollment request in pending status", async () => {
  const store = new FakeEnrollmentRepository();
  const useCase = new RequestEnrollment(
    new FakeOfferingReader(new CourseOffering("O-01", "OPEN")),
    store,
    new FixedIds()
  );

  const result = await useCase.execute({
    learnerId: "L-01", offeringId: "O-01"
  });

  expect(result).toEqual({
    kind: "REQUESTED", enrollmentId: "ENR-001"
  });
  expect(store.saved[0].status).toBe("PENDING");
});

it("rejects enrollment request when offering is closed", async () => {
  const store = new FakeEnrollmentRepository();
  const useCase = new RequestEnrollment(
    new FakeOfferingReader(new CourseOffering("O-01", "CLOSED")),
    store,
    new FixedIds()
  );

  expect(await useCase.execute({
    learnerId: "L-01", offeringId: "O-01"
  })).toEqual({ kind: "ENROLLMENT_CLOSED" });
  expect(store.saved).toHaveLength(0);
});
```

These tests verify that **"requesting enrollment" does not mean "confirmed,"** and a closed offering rejects requests. They do not prove that the database adapter actually enforces uniqueness under concurrent requests. Additional **integration tests** against a real database and constraints are required for R2 and concurrency scenario R5.

A test named `shouldInsertRow()` only talks about storage mechanics; `shouldRejectEnrollmentRequestWhenOfferingIsClosed()` states the business rule directly and generally provides much higher communication and maintenance value.

## 9. Maintaining the Shared Language as Requirements Evolve

The domain language can evolve as the business is explored more deeply. Maintain it with a lightweight workflow:

1. **Capture disputed terms:** quote the phrase or example and list the competing meanings in use.
2. **Identify the context:** does the term belong to enrollment operations, training content, or billing? Who has authority to confirm meaning in that context?
3. **Choose definitions via counterexamples:** does the new definition distinguish `PENDING` from `CONFIRMED`, or course from course offering?
4. **Link definitions to rules and data:** add states, invariants, concurrency requirements, cancellation conditions, and error outcomes.
5. **Update consistently across layers:** glossary, domain model, use cases, ports, events, acceptance scenarios, API docs, and UI labels where appropriate.
6. **Assess compatibility:** renaming API fields, messages, or database columns changes external contracts; evaluate versioning, compatibility mappings, and migrations.
7. **Verify with new examples:** ask domain experts to review before/after scenarios, and check tests and source dependency graphs.

### Checklist for Code Reviews and Business Analysis

| Question | Passing Signal |
| --- | --- |
| Do business stakeholders understand and clearly distinguish entity/use-case names? | Clear definitions and usage scenarios; no generic names |
| Does one word carry two different meanings in the same context? | Conflicting meanings have been split or renamed |
| Do commands, outcomes, and events express the right point in time? | `ConfirmEnrollment` is distinct from `EnrollmentConfirmed` |
| Does every state have clear entry/exit conditions and consequences? | Rule tables, state diagrams, and acceptance tests exist |
| Do ports speak the language of the inner layer? | No ORM, HTTP, or SDK types leak into ports |
| Is translation between contexts transparent? | Explicit mappings, source of truth, and error-handling rules exist |
| Are concurrency constraints represented? | Business invariants and adapter-level verification mechanisms exist |
| Are synonyms and legacy names handled? | Glossary marks preferred terms, history, and confirmer |

### Common Mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Letting developers invent names solely from table names | Model becomes schema-driven and misses rules | Analyze alongside business operations staff |
| Using "register," "enroll," and "confirm" interchangeably | States and consequences get mixed together | Define each action and state with concrete examples |
| Creating a glossary while code and tests still use `processData` | Language has no impact on design decisions | Use the agreed terms in entities, use cases, and tests |
| Forcing every department to share one `Course` model | Model bloats and meanings collide | Separate contexts and translate explicitly at boundaries |
| Defining terms around screens or HTTP endpoints | Behavior gets locked to one interface | Describe business outcomes before selecting adapters |
| Putting all rules in SQL triggers or controllers | Hard to test independently, breaks boundaries | Place policies in domain/application; adapters enforce mechanisms |
| Renaming external fields without checking compatibility | Breaks API/event/database consumers | Design mappings, versioning, or migrations as needed |
| Building an overly elaborate glossary that goes stale | Documentation loses credibility | Keep it concise and tied to scenarios and code reviews |

## 10. Hands-On Exercise

**Context:** A training platform has 100 people enrolled in a course, yet that course is run as two separate course offerings on different dates. Staff say "3 seats left"; one developer calculates this from newly created accounts, while another calculates it from pending enrollment requests.

Perform the following steps in order:

1. Write definitions for **Course**, **CourseOffering**, **Enrollment**, **AvailableSeats**, and **ConfirmEnrollment**; list common points of confusion for each term.
2. Specify which offering "3 seats left" must belong to and which status is counted. Ask business questions where facts are missing.
3. Classify `ConfirmEnrollment`, `EnrollmentConfirmed`, and `GetAvailableSeats` into command, event, and query.
4. Write two acceptance scenarios for the case with one seat remaining and two concurrent confirmation requests.
5. Propose the necessary entities, use cases, output ports, and adapters; draw dependency arrows following the Dependency Rule.
6. If the billing module calls `PaymentSettled` "enrollment succeeded," explain why that statement can be wrong in the Class Enrollment Operations context and where translation should occur.

**Self-assessment hints:** A strong solution clarifies that **Course** differs from **CourseOffering**; **Enrollment(`PENDING`)** does not guarantee a seat; "seats left" must be calculated per **specific course offering**; confirmed enrollments do not exceed capacity under concurrency; and UI/SQL adapters only translate data rather than redefining rules.

## 11. Conclusion

Building a ubiquitous language for a domain is a process of **discovering and negotiating business meaning**, not merely renaming variables. Start from real quotes and concrete situations; align on nouns, verbs, states, invariants, and exceptions; record them in a glossary with acceptance scenarios; and use that exact language in entities, use cases, ports, and tests.

In Clean Architecture, this practice keeps **meaningful business policies** inside the core while outer-ring adapters and frameworks handle technical details. The **Dependency Rule** governs source-code dependency direction; **domain language** helps decide *which meanings and behaviors* belong on the inside. Combining both yields models that are easy to understand, tests that protect what matters, and refactorings with fewer misunderstandings.
