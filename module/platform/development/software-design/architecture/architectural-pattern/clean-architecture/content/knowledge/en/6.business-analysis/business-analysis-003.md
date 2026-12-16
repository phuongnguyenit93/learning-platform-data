# Separating Business Requirements from UI, Persistence, and Framework Choices

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **business goals**, **business rules**, **use-case behavior**, **quality requirements**, and **technical implementation decisions** within a single requirement statement.
2. Turn a UI or technology proposal into testable business requirements without losing critical information from stakeholders.
3. Identify entities, use cases, input/output boundaries, output ports, adapters, and the composition root based on responsibilities and reasons to change.
4. Write acceptance criteria and tests that express business policies without depending on HTTP, databases, or frameworks.
5. Analyze the impact of changing delivery channels, databases, or frameworks, and recognize when a technology constraint is genuinely a requirement that must be recorded.

## 1. From Feature Requests to Business Requirements

A stakeholder might present a request such as:

> "In the mobile app, add a **Renew** button. When the button is tapped, call a REST API and update the book borrowing table in MySQL."

This statement mixes several types of information:

- **Goal to achieve:** borrowers can renew an eligible book loan.
- **Unspecified business behavior:** who may renew, when it is allowed, how many times, how the new due date is calculated, and when it must be rejected.
- **Delivery choices:** mobile screen, Renew button, REST API.
- **Storage choices:** data table, MySQL.

If the entire sentence is treated as a "business specification," teams easily place rules like "at most two renewals" inside button callbacks, HTTP controllers, or database triggers/stored procedures. When adding a self-service kiosk, switching to a request queue, or changing database engines, business policies end up entangled with technical details.

**Business analysis for Clean Architecture** starts by uncovering *what the system must guarantee* before deciding *how users interact with it and how the system implements it*. This boundary shields entities and use cases from changes in UI, databases, and frameworks according to the **Dependency Rule**.

That does not mean UI or technology cannot be requirements. Accessibility for users with disabilities, response latency, offline operation, data residency regulations, or mandatory integration with an existing system can be **real constraints**. They must be recorded and verified, but never confused with core business policies.

## 2. Classifying Information Before Designing

A pragmatic classification uses the following categories:

| Information Category | Analytical Question | Book Renewal Example | Expected Output |
| --- | --- | --- | --- |
| **Business goal / value** | Why is the feature needed? Who benefits? | Reduce overdue returns without blocking waiting readers | Goals, measurable outcomes |
| **Business rule / invariant** | What is always true or must be rejected? | No renewal if returned, overdue, or a reader is waiting | Rule catalog and edge cases |
| **Workflow / use case** | Who triggers it? Which steps must the system coordinate? | Locate loan, check conditions, update due date | Main flow, exception flows |
| **Business-meaningful data** | Which concepts must be tracked? | Loan, due date, renewal count, waitlist | Glossary, domain model |
| **Communication contract** | What does the actor send and need back? | Loan ID, requester, new due date or rejection reason | Input/output models, application error codes |
| **Quality requirements / constraints** | How well must the system behave? | No double renewal on double-tap; audit trail of changes | Consistency, security, performance criteria |
| **Technical solution** | Which tools implement it? | React, REST, Spring, PostgreSQL/MySQL | Adapter design, config, architectural decisions |

**Rule of thumb:** if switching from a mobile app to a librarian desk or from MySQL to PostgreSQL leaves a statement true, that statement is likely a technology-independent business or quality requirement. If a statement only describes operations on a specific framework, it is usually an implementation detail. This is a mental test, not an absolute law: a legal mandate might explicitly reference technology while remaining binding.

### Do Not Start From the Database Schema

Table names like `LOAN`, columns like `is_renewable`, or foreign-key relationships can be useful during implementation. However, asking "which columns should the table add?" before asking "when is renewal allowed?" leads teams to build CRUD APIs without grasping policy.

For example, a pre-stored `is_renewable` flag becomes stale the instant another reader places a hold on the book. Renewability is a **point-in-time decision** derived from multiple events and rules; it is not inherently a standalone, static attribute for the UI to decide on its own.

## 3. Eliciting Requirements Through Concrete Scenarios

Suppose a library wants to offer a loan renewal feature. For illustration, we agree on **assumed policies for this specific library**, without treating them as universal rules for all libraries:

1. Only the member who owns the loan may request renewal through self-service channels.
2. The loan must be in **ACTIVE** status and not overdue on the processing date.
3. Each loan may be renewed at most **twice**.
4. Do not renew if another reader is waiting for that book copy.
5. For each valid renewal, the new due date equals **the current due date plus 7 calendar days**, not calculated from the date the user clicks renew.
6. The system records one successful renewal and the new due date; rejected requests leave the due date and renewal count unchanged.

To clarify these rules, an analyst can ask:

- How is the "borrower" identified—account, library card, or delegation? May librarians renew on someone's behalf?
- In **which time zone's business date** is "overdue" evaluated? Can a loan still be renewed on its due date?
- Is the waitlist tracked per **book title** or **physical copy**? Is a hold placed by the current borrower ignored?
- If two requests arrive simultaneously, may the system renew once or twice?
- If the app loses connectivity after the server saves, does retrying renew a second time?
- Are there exceptions or manual override permissions? Who may approve them?

These questions aim to establish **business semantics and consistency**, not pick technical tools. Whenever stakeholders have not decided yet, record it as an **open issue** requiring confirmation rather than silently turning assumptions into facts.

### Defining Domain Terms

| Term | Definition in Example |
| --- | --- |
| **Member** | Person authorized to borrow and renew books under library regulations |
| **Loan** | Record of a member holding a specific book copy with a due date |
| **Due Date** | Last calendar date on which the loan is not considered overdue |
| **Renewal Count** | Number of successful renewals recorded for the loan |
| **Waitlist** | Valid reservation request from another reader for the currently borrowed copy |
| **Successful Renewal** | Due date increases by exactly 7 days, renewal count increments by one, change is persisted consistently |

Such a domain glossary eliminates vague debates across business, backend, frontend, and data teams. It provides strong inputs for entity names, domain methods, and output ports.

## 4. Writing Technology-Independent Requirements and Acceptance Criteria

Once clarified, the business requirement can be stated as:

> **BR-01:** A member who owns an active, non-overdue loan with fewer than two prior renewals and no other reader waiting for the copy may extend the loan by 7 calendar days. Each successful request increments the renewal count by exactly one; invalid requests must be rejected without modifying the loan.

This statement is verifiable without needing to know whether it will run on the web, a mobile app, a self-service kiosk, Spring, or any specific database.

### Decision Table

Rows are evaluated top-to-bottom; if multiple conditions fail simultaneously, the team must agree on error priority for the user.

| Valid Owner | ACTIVE Status | Not Overdue | Renewals < 2 | No Waiting Reader | Outcome |
| --- | --- | --- | --- | --- | --- |
| No | Any | Any | Any | Any | Reject: unauthorized |
| Yes | No | Any | Any | Any | Reject: loan not active |
| Yes | Yes | No | Any | Any | Reject: overdue |
| Yes | Yes | Yes | No | Any | Reject: renewal limit reached |
| Yes | Yes | Yes | Yes | No | Reject: waiting reader exists |
| Yes | Yes | Yes | Yes | Yes | Extend due date by 7 days, increment renewal count by one |

**Date boundary:** if the processing date equals the due date, the loan is *not yet overdue* under our assumed policy. If real regulations set a cutoff at a specific time (e.g., 18:00), switch from a "calendar day" model to a timestamp rule and specify the exact time zone.

### Behavior-Driven Acceptance Criteria

~~~gherkin
Feature: Book loan renewal

  Scenario: Valid renewal
    Given member A is borrowing book copy X
    And the loan is ACTIVE with due date 20/05
    And it has been renewed 0 times with no other reader waiting for X
    When A requests renewal on 19/05
    Then the new due date is 27/05
    And the renewal count becomes 1

  Scenario: Request on the exact due date
    Given the loan is ACTIVE with due date 20/05
    And all other conditions are satisfied
    When the owning member requests renewal on 20/05
    Then the request is accepted and the new due date is 27/05

  Scenario: Another reader is waiting
    Given the book copy has a valid waiting request
    When the owning member requests renewal
    Then the system rejects with reason HAS_WAITING_READER
    And the due date and renewal count remain unchanged

  Scenario: Different member submits request
    Given the loan belongs to member A
    When member B requests renewal of that loan
    Then the system rejects the request
    And does not modify loan data
~~~

Given/When/Then scenarios describe **behavior observable from a business perspective**. They mention no REST routes, HTTP status codes, SQL statements, frameworks, or buttons. UI and infrastructure teams can still add separate tests for those layers.

## 5. From Business Requirements to Clean Architecture Boundaries

Business analysis does not mechanically generate a fixed class hierarchy. However, once responsibilities are clear, we can establish boundaries as follows:

| Responsibility | Component | Reason to Change |
| --- | --- | --- |
| Define loan state and renewal rules | **Loan entity / domain policy** | Library policy changes |
| Coordinate loan lookup, ownership check, and policy application | **RenewLoan use case** | Renewal workflow changes |
| Read/save loans, check waitlist, get business date | **Output boundary / port** | Use case's external coordination needs change |
| Receive requests and format channel-specific responses | **Inbound adapter / presenter** | HTTP, CLI, mobile app, or kiosk changes |
| Execute SQL/ORM access, integrate waitlist system | **Outbound adapter** | Database, schema, SDK, or external service changes |
| Select implementations and wire dependencies | **Composition root** | Deployment technology or runtime config changes |

~~~mermaid
flowchart LR
    subgraph delivery["Inbound Adapters"]
        WEB["Web/mobile HTTP"]
        KIOSK["Kiosk / CLI"]
    end
    subgraph core["Business and Application Core"]
        UC["RenewLoan use case"]
        DOMAIN["Loan + renewal policy"]
        PORTS["LoanRepository, Waitlist, BusinessCalendar"]
    end
    subgraph infra["Outbound Adapters"]
        STORE["ORM / SQL adapter"]
        QUEUE["Waitlist adapter"]
        CLOCK["Calendar adapter"]
    end
    WEB --> UC
    KIOSK --> UC
    UC --> DOMAIN
    UC --> PORTS
    STORE -->|implements port| PORTS
    QUEUE -->|implements port| PORTS
    CLOCK -->|implements port| PORTS
~~~

The **Dependency Rule** governs **source-code dependency** direction: adapters know and implement the core's contracts, whereas the core never imports adapters, HTTP frameworks, or ORMs. At runtime, the use case still invokes persistence behavior through the object implementing the port. These two directions do not contradict each other.

A sensible input boundary can be a renewal command containing the loan ID and authenticated actor identity. The output boundary returns the new due date and renewal count, or a meaningful application error. This data belongs to the use-case contract; HTTP 200/403/409 codes and JSON formatting belong to inbound/outbound adapters.

## 6. TypeScript Example: Policy Independent of UI and Database

The example below uses **a business day represented as an integer incremented by one per calendar day**, converted by an adapter from local dates in the library's official time zone. This simplifies the lesson: production systems must explicitly define time zones, conversion rules, and value bounds. Never read the current system clock directly inside the domain.

### 6.1. Domain Describing Loan and Policy

~~~typescript
// domain/Loan.ts
export type Loan = Readonly<{
  id: string;
  readerId: string;
  copyId: string;
  status: "ACTIVE" | "RETURNED";
  dueDay: number;
  renewalCount: number;
  version: number;
}>;

export type RenewalViolationCode =
  | "NOT_ACTIVE"
  | "OVERDUE"
  | "RENEWAL_LIMIT_REACHED"
  | "HAS_WAITING_READER";

export class RenewalViolation extends Error {
  constructor(public readonly code: RenewalViolationCode) {
    super(code);
  }
}

export function renewLoan(
  loan: Loan,
  today: number,
  hasWaitingReader: boolean
): Loan {
  if (loan.status !== "ACTIVE") {
    throw new RenewalViolation("NOT_ACTIVE");
  }
  if (today > loan.dueDay) {
    throw new RenewalViolation("OVERDUE");
  }
  if (loan.renewalCount >= 2) {
    throw new RenewalViolation("RENEWAL_LIMIT_REACHED");
  }
  if (hasWaitingReader) {
    throw new RenewalViolation("HAS_WAITING_READER");
  }

  return {
    ...loan,
    dueDay: loan.dueDay + 7,
    renewalCount: loan.renewalCount + 1
  };
}
~~~

This policy layer **knows nothing** about HTTP requests, React events, MySQL tables, JPA entities, or Spring services. It knows only the state and conditions required for the renewal decision. Integer bounds and invalid-data checks should be enforced at entity creation/restoration or via value objects in a full system; this example focuses on business boundaries.

### 6.2. Application Owns Ports and Coordinates the Use Case

~~~typescript
// application/RenewLoan.ts
import { Loan, renewLoan } from "../domain/Loan";

export interface LoanRepository {
  findById(id: string): Promise<Loan | null>;
  saveIfVersionMatches(next: Loan, expectedVersion: number): Promise<boolean>;
}

export interface Waitlist {
  hasWaitingReader(copyId: string): Promise<boolean>;
}

export interface BusinessCalendar {
  today(): number;
}

export type RenewLoanInput = Readonly<{
  loanId: string;
  actorReaderId: string;
}>;

export type RenewLoanOutput = Readonly<{
  loanId: string;
  newDueDay: number;
  renewalCount: number;
}>;

export type RenewalApplicationCode =
  | "LOAN_NOT_FOUND"
  | "NOT_LOAN_OWNER"
  | "CONCURRENT_CHANGE";

export class RenewalApplicationError extends Error {
  constructor(public readonly code: RenewalApplicationCode) {
    super(code);
  }
}

export class RenewLoan {
  constructor(
    private readonly loans: LoanRepository,
    private readonly waitlist: Waitlist,
    private readonly calendar: BusinessCalendar
  ) {}

  async execute(input: RenewLoanInput): Promise<RenewLoanOutput> {
    const loan = await this.loans.findById(input.loanId);
    if (!loan) throw new RenewalApplicationError("LOAN_NOT_FOUND");
    if (loan.readerId !== input.actorReaderId) {
      throw new RenewalApplicationError("NOT_LOAN_OWNER");
    }

    const hasWaitingReader = await this.waitlist.hasWaitingReader(
      loan.copyId
    );
    const next = renewLoan(
      loan, this.calendar.today(), hasWaitingReader
    );
    const saved = await this.loans.saveIfVersionMatches(next, loan.version);
    if (!saved) throw new RenewalApplicationError("CONCURRENT_CHANGE");

    return {
      loanId: next.id,
      newDueDay: next.dueDay,
      renewalCount: next.renewalCount
    };
  }
}
~~~

Role of each component:

- **Loan** holds domain facts and renewal policies.
- **RenewLoan** coordinates the use case, checks ownership, and invokes policy at request time.
- **LoanRepository** states that the application needs conditional read/save by version, without exposing SQL, ORM, or schema.
- **Waitlist** expresses only information about waiting readers; the implementation could use the current database or another service.
- **BusinessCalendar** controls the business notion of "today" so boundary dates can be tested deterministically.

This example uses optimistic concurrency to detect two concurrent requests modifying the same loan. **Checking the waitlist and saving the loan here cannot be considered atomic**: if another reader places a hold between those two operations, the policy could be violated. In a production system, if strict correctness at commit time is required, you need transaction/locking mechanisms or an atomic check-and-update operation implemented by the adapter per the application contract; implementation choices depend on data ownership and consistency capabilities.

Likewise, optimistic concurrency **does not automatically solve retries after commit**. If the business requires each user action to renew only once even when the network drops, add an *idempotency key* and a corresponding stored-result constraint.

### 6.3. Adapters Translate Data and Protocols

An HTTP adapter can:

1. Authenticate the member's identity, obtaining `actorReaderId` from the verified context instead of trusting a client-supplied value.
2. Read `loanId` from the route and build `RenewLoanInput`.
3. Call `RenewLoan.execute`.
4. Map `RenewLoanOutput` to a JSON response with UI-formatted dates, and map business errors to appropriate HTTP status codes.

Outer mapping example:

~~~typescript
// adapters/http/renewLoanHandler.ts (illustrative)
export async function renewLoanHandler(
  request: { params: { loanId: string }; authenticatedReaderId: string },
  useCase: RenewLoan
) {
  const result = await useCase.execute({
    loanId: request.params.loanId,
    actorReaderId: request.authenticatedReaderId
  });

  return {
    statusCode: 200,
    body: {
      loanId: result.loanId,
      dueDay: result.newDueDay,
      renewalCount: result.renewalCount
    }
  };
}
~~~

This handler illustrates the success branch and assumes the request has already been authenticated and validated. A real adapter must add error mapping, conversion from business day to display date, and access protection. For sensitive information, security policies sometimes forbid distinguishing "not found" from "not owned" in external error messages; the use case can still distinguish internal causes.

A persistence adapter can implement `LoanRepository` using:

- Conditional SQL update by `id` and `version`, incrementing `version` upon successful commit.
- ORM mapping from storage columns/entities to `Loan`, never returning ORM entities into the application.
- Transactions and data constraints to prevent concurrent writes from overwriting each other.

When switching from MySQL to PostgreSQL or from SQL to another storage engine, the queries and mappers stay inside the adapter. The rule "at most twice, extend due date by 7 days" remains in the domain. The composition root instantiates concrete adapters, the calendar, and the use case, wiring them to HTTP handlers, kiosks, or message consumers.

## 7. Tracing Requirements to Design and Tests

A single requirement may span multiple components. A traceability table ensures every rule has a clear enforcement point and verification method.

| ID | Rule / Requirement | Primary Enforcement | Verification |
| --- | --- | --- | --- |
| BR-01 | Only the owner may self-renew | `RenewLoan` use case and actor identification in adapter | Unit test actors A/B; adapter auth tests |
| BR-02 | ACTIVE loans only | `Loan` domain policy | Unit test `RETURNED` state |
| BR-03 | No renewal past due date | `Loan` domain policy + `BusinessCalendar` | Unit test before, on, and after due date |
| BR-04 | Maximum two renewals | `Loan` domain policy | Unit test `renewalCount` = 0, 1, 2 |
| BR-05 | Reject when another reader waits | `Loan` domain policy + `Waitlist` port | Unit test fake waitlist; integration test waitlist data |
| BR-06 | New due date = old due date + 7 calendar days | `Loan` domain policy | Unit test and date conversion checks |
| NFR-01 | No lost updates under concurrency | Use case + conditional save contract + adapter | Integration test version contention |
| NFR-02 | Retried requests do not double-renew (if agreed) | Idempotency contract and result persistence | Integration test retry with same key |
| UX-01 | Renew button exists on mobile | Mobile adapter/UI | UI tests and usability testing |
| INF-01 | Persist state in chosen database | Persistence adapter | Integration test schema/mapping/transaction |

The two NFR rows require confirmation of guarantee levels and scope before being treated as completion criteria. **Do not turn a vague quality requirement into an absolute technical promise.**

### Testing the Core Without Starting HTTP or a Database

A unit test for the domain policy can be written as:

~~~typescript
import assert from "node:assert/strict";
import { renewLoan, type Loan } from "./domain/Loan";

const loan: Loan = {
  id: "L-100",
  readerId: "R-1",
  copyId: "COPY-8",
  status: "ACTIVE",
  dueDay: 20_000,
  renewalCount: 1,
  version: 4
};

const renewed = renewLoan(loan, 20_000, false);
assert.equal(renewed.dueDay, 20_007);
assert.equal(renewed.renewalCount, 2);
assert.equal(loan.dueDay, 20_000); // does not mutate input
~~~

Next, test rejection branches, ownership checks, and version conflicts using fake ports in the application layer. Integration tests focus on mappers, persistence, waitlists, and consistency constraints. UI tests focus on dispatching commands and displaying results. Each test group has a distinct purpose and complements the others.

## 8. Distinguishing Policy Changes from Solution Changes

| Change Scenario | Areas to Review | Areas Kept Stable If Contract Holds |
| --- | --- | --- |
| Extend by 14 instead of 7 days | Domain policy, tests, rule docs | HTTP controller, ORM mapping |
| Only librarians may renew overdue loans | Permission rules, use case or separate use case, tests | SQL mechanics and button rendering if unrelated |
| Add a self-service kiosk | Inbound adapter, bootstrap wiring, channel tests | Existing domain policy and output ports |
| Switch React to Flutter | UI/transport adapter, error and date presentation | Entities, use cases, repository ports |
| Switch MySQL to PostgreSQL | Persistence adapter, migrations, integration tests | Renewal policy and input/output boundaries |
| Switch Spring to another framework | Adapters, DI/composition root, configuration | Domain model and use cases |
| Add requirement to store renewal history | Requirement elicitation, use case, history port/adapter, transactions | Unrelated parts once new contract is satisfied |
| Must handle 10,000 requests/minute | Infrastructure design, profiling, load tests, possible coordination redesign | Business rules if semantics are unchanged |

A change does not necessarily touch only one file. If a business rule alters the output contract, presentation adapters may also need updates. Clean Architecture's goal is **to prevent technology choices from forcing arbitrary policy changes**, not to promise that every change touches only a single file.

### Recording Justified Technical Decisions

After defining behavior, the team evaluates implementation options:

- Does REST or a message queue fit the channel's characteristics and response expectations?
- Can a local transaction protect both waitlist conditions and the loan concurrently?
- Do we need to store idempotency keys or rely on unique constraints?
- Is tracing who renewed, when, and from which channel an operational need or a legal mandate?
- Is switching databases worth the migration, operational, and consistency-mechanism costs?

Significant decisions should be recorded in Architecture Decision Records (ADRs): **context, options, rationale, consequences**. An ADR explains why a solution was chosen under current constraints; it does not replace the business rule catalog.

## 9. Common Analysis and Delegation Mistakes

### 9.1. Writing User Stories Around UI Actions

"As a user, I want a green Renew button" describes an interaction mechanism. The "why" and eligibility conditions remain unclear. A good user story says: "As a member, I want to renew an eligible loan so I have more time to finish reading," accompanied by acceptance criteria. Color, placement, and accessibility belong in a separate UX specification.

### 9.2. Equating Entities with Database Tables

The `Loan` domain model must protect status, due date, and renewal count rules. The `loan_records` table is merely a storage layout. Persisting one aggregate may span multiple tables, documents, or events; conversely, one table might serve multiple read models. Design the database for query needs and data integrity, without letting table names dictate domain structure.

### 9.3. Putting Core Rules in Controllers or Stored Procedures

If only the HTTP controller knows renewal rules, a kiosk may behave differently. If only a stored procedure knows the rules, domain unit testing and database swaps become harder. Business rules should have a single primary expression in the core; the database can still use constraints to reinforce consistency.

### 9.4. Thinking "Framework-Independent" Means "No Libraries Allowed"

Use cases may use stable types and libraries aligned with core semantics after weighing dependencies. The issue is forcing the core to accept HTTP/ORM/SDK types or import adapters. A universal data format does not automatically violate the Dependency Rule, but check who owns the contract and how likely it is to change.

### 9.5. Creating Excessive Ceremonial Layers

You do not need an interface for every class, redundant DTOs everywhere, or pass-through services that merely forward calls without responsibility. Boundaries are valuable when there are **different reasons to change**, policies to protect, or ports interfacing with external mechanisms. Keep the design small enough to follow and clear enough to test.

### 9.6. Ignoring Contention and Verification Cases

Saying "the system updates the due date" is insufficient to decide whether two concurrent requests may both succeed. Confirm idempotency, precedence, waitlist consistency, authorization, and historical data. These are often far more serious sources of defects than which framework was chosen.

## 10. A Practical Analysis Workflow You Can Apply Immediately

1. **Capture the stakeholder's original statement**, including goals, context, intended channels, and stated constraints.
2. **Ask "why" and "when"** to identify actors, value, preconditions, rejection cases, and observable outcomes.
3. **Group concerns** into business policy, application workflow, contract, NFRs, and technology decisions; mark unconfirmed items as assumptions.
4. **Define domain terms and decision tables** to clarify states, thresholds, exceptions, timing, permissions, and side effects.
5. **Write acceptance criteria** using Given/When/Then or input/output examples covering boundaries and contention cases.
6. **Shape use-case boundaries** with inner-owned inputs/outputs and ports. Place UI and storage mapping in adapters; wire them in the composition root.
7. **Design tests** per requirement group: policy unit tests, use-case tests with fakes, infrastructure integration tests, UI tests, and quality tests.
8. **Evaluate hypothetical changes:** swap UI, database, framework, and policies; check which changes genuinely touch the core. Document key technical decisions.

Minimum outputs from an analysis session include: goal description, glossary, rules/exceptions, acceptance criteria, use-case boundaries, open issues, and non-functional constraints. Teams do not need every technical detail finalized before validating the business logic.

## 11. Practice Exercise

An enterprise proposes:

> "On the Angular admin page, create an **Approve Expense Request** button. Clicking it calls a Spring Boot API; the system updates the `approved` column in PostgreSQL's `expense_request` table and sends an email."

Through discussion, the team confirms:

- Only the requester's direct manager may approve.
- Only requests in `PENDING` status may be approved.
- Requests exceeding 20,000,000 VND require additional approval from the finance department.
- Once all required approval steps finish, the status transitions to `APPROVED` and the requester is notified.

**Tasks:**

1. Split the initial statement into goals, rules, use cases, missing quality requirements, and technical choices.
2. Write three acceptance criteria without mentioning Angular, Spring Boot, or PostgreSQL.
3. Propose entities, one or more use cases, input/output boundaries, and necessary output ports.
4. Describe what changes if a mobile app replaces Angular and storage moves to MySQL.
5. List at least two unconfirmed questions regarding approval authority, concurrency, or notifications.

### Suggested Solution

The **goal** is to process expense requests with proper authority, clear status tracking, and notifications. **Rules** cover the direct-manager relationship, `PENDING` status, and the extra approval threshold above 20 million VND. The **use case** identifies the actor, validates eligibility, executes the approval step, transitions status once conditions are met, and triggers notification requests. **Technical choices** include Angular, Spring Boot, PostgreSQL, and the email mechanism.

Illustrative acceptance criteria:

- Given a `PENDING` request for 5,000,000 VND and the approver is the direct manager; When that manager approves; Then the request becomes `APPROVED` and the result is recorded.
- Given a `PENDING` request for 25,000,000 VND where the direct manager has approved but finance has not; When the manager step finishes; Then the request remains awaiting finance approval, not `APPROVED`.
- Given someone other than the direct manager requests approval; When the system processes it; Then the request is rejected and status does not change.

Entities may be `ExpenseRequest` and `ApprovalDecision`; the use case is `ApproveExpense` or a multi-step approval workflow. Output ports may include `ExpenseRepository`, `OrganizationDirectory`, and `NotificationPublisher`. Adapters implement HTTP, ORM/SQL, and email; the composition root wires implementations into the use case. When changing the UI or database, threshold and authority rules remain intact if business requirements do not change.

Important open questions: whether a delegate acting for an absent manager may approve; how duplicate approvals are prevented if two approvers act concurrently; whether an approved request rolls back if notification fails; whether "exceeding 20 million" includes taxes and fees; and how currency, exchange rates, and threshold timing are determined.

## Key Takeaway

**Good business analysis protects requirement meaning before implementation choices are made.** Start with goals, actors, rules, invariants, outcomes, and acceptance criteria; then design entities, use cases, and boundaries using domain language. UI, databases, and frameworks plug into adapters via the composition root following the **Dependency Rule**. When boundaries are placed properly, teams can change technologies with controlled impact and test business policies independently.
