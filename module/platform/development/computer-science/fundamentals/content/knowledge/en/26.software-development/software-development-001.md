# The Lifecycle from Requirements to Design, Implementation, Verification, and Maintenance

A team wants to add an **online assignment submission** feature to a learning platform. The manager says: "Learners should be able to submit assignments, teachers should see the results, and the system must be reliable." If the engineering team immediately starts with a **Submit** button and a `POST` endpoint, the product will very likely soon hit unresolved questions: Who is allowed to submit? Is there a deadline? What if a user clicks twice? If the network drops right when the server saves successfully, what should the UI display? When grading rules change, will legacy data still be readable? How do we know a new release will not break existing submissions?

**Software development** is not merely turning requirements into source code. It is an iterative sequence of activities: **understanding the problem → specifying requirements → designing a solution → implementing → verifying → releasing and operating → maintaining and learning from feedback**. Each stage generates information and evidence for the others; changes late in the lifecycle may force revisiting initial requirements or architecture.

This lesson belongs to the **Software Development** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. Foundations in computational thinking, information representation, algorithms, data structures, logic, operating systems, networking, and databases connect here to the process of **turning a real-world need into a system that can evolve and be maintained over the long term**. The running example uses an online learning service; learner names, data, and API addresses are hypothetical.

**Key point:** the lifecycle does not have to be a one-way track going left to right once. Good products are typically built with **short feedback loops**, verification evidence at each step, and plans for change after entering service.

## Learning objectives

After studying this lesson, you can:

1. Explain the main activities of the **software development life cycle (SDLC)** and how they relate to one another.
2. Distinguish **user problems, business goals, functional requirements, quality requirements, and technical constraints**.
3. Write **user stories**, **acceptance criteria**, and a **Definition of Done** at a verifiable level.
4. Translate requirements into a domain model, interfaces/APIs, data model, component design, and reasoned technical decisions.
5. Understand the impact of **cohesion, coupling, boundaries, invariants, contracts, and trade-offs** in architecture.
6. Organize implementation into small changes that can be read, reviewed, tested, rebuilt, and integrated safely.
7. Distinguish **verification** from **validation**, and choose appropriate unit, integration, contract, end-to-end, exploratory, and non-functional tests.
8. Understand the roles of CI/CD, versioning, progressive rollout, feature flags, migrations, rollback, and monitoring.
9. Analyze **corrective, adaptive, perfective, and preventive** maintenance, technical debt, and software modifiability.
10. Build **traceability** from need → requirement → design → code → test → operational metrics → post-release change.
11. Analyze a case of building an assignment submission feature from vague request to planned operations and maintenance.
12. Recognize common misconceptions such as "code runs so we're done," "tests pass so it must be right," and "deployed successfully means users received value."

## 1. Software is a living system, not a one-time code drop

A small program can be written and run during a single class session. Yet software serving real users typically involves:

- **Needs:** solving the right problem for the right audience.
- **People:** users, sponsors, engineering teams, operations teams, and impacted stakeholders.
- **Data:** state to persist, structure, access permissions, and data lifecycle.
- **Infrastructure:** servers, devices, operating systems, networks, and dependent services.
- **Quality:** functional correctness, usability, security, adequate speed, availability, and observability.
- **Change:** new requirements, emerging bugs, growing load, new regulations, and aging technologies.

That is why engineers must care simultaneously about **system behavior today** and **its ability to change in the future**.

### 1.1. Three core questions

**What to build?** — Understand needs, scope, output contracts, and acceptance conditions.

**How to build it?** — Choose appropriate architecture, algorithms, data models, APIs, and deployment strategies.

**How do we know it is right and sustainable?** — Verify, measure, observe, gather feedback, and maintain.

Answering **"how?"** well while misunderstanding **"what?"** can lead to a system that is **technically sophisticated yet delivers no value**.

### 1.2. The SDLC is a set of activities, not a fixed toolset

One team uses Git, another uses a different source control system; one team uses Kubernetes, another deploys to a single server. Tools differ, yet the questions around **requirements, design, verification evidence, and operational responsibility** remain.

### 1.3. Product, project, and service

A **project** typically has a defined scope and delivery milestones. A **product** keeps evolving to serve needs. An **operational service** persists across many releases and carries responsibility for real-world experience. Finishing a project milestone does not mean the product has no remaining maintenance work.

## 2. Big picture of the lifecycle

```mermaid
flowchart LR
    A["Understand context and problem"] --> B["Requirements and acceptance criteria"]
    B --> C["Solution design"]
    C --> D["Implementation and integration"]
    D --> E["Verification and evaluation"]
    E --> F["Release and operations"]
    F --> G["Observation, maintenance, improvement"]
    G --> B
    E --> C
    D --> B
```

The backward arrows are not process failures. For instance, during design it might emerge that **"submit once"** conflicts with **"allow editing before the deadline"**; the team must clarify requirements before forcing code into an inconsistent design.

### 2.1. Each stage produces a form of evidence

| Activity | Question | Verifiable output |
| --- | --- | --- |
| Problem discovery | Who has difficulty, and where? | Context, needs, hypotheses, target metrics |
| Requirements analysis | What must the system do and under what conditions? | Requirements with IDs, acceptance criteria, constraints |
| Design | How do components and data coordinate? | Architecture, API contracts, schemas, ADRs, threat model |
| Implementation | Is the solution realized per conventions? | Source code, migrations, configuration, tests |
| Verification | Does it satisfy specifications and needs? | Test results, reviews, user testing |
| Release | Do changes reach users safely? | Artifacts, deploy plan, rollback, announcements |
| Operations and maintenance | Post-release, are quality promises upheld? | SLOs, logs/metrics/traces, incidents, improvement backlog |

Not every document needs to be hundreds of pages long. A small change may need only a clear ticket, a few tests, and a review. An exam system affecting academic outcomes requires a **higher level of control and evidence**.

### 2.2. Cross-cutting activities

- **Security and privacy:** from threat modeling to production configuration.
- **Quality control:** from acceptance definitions to regression testing.
- **Risk management:** assessing impact, likelihood, and mitigation options.
- **Change management:** what does a new requirement affect?
- **Collaboration:** reviews, shared decisions, and ownership handover.
- **Data observation:** gathering evidence rather than relying on intuition.

## 3. Common lifecycle organization models

### 3.1. Waterfall: relatively sequential phases

A project with stable requirements, clear approval gates, or compliance obligations may organize **requirements → design → implementation → testing → handover** with formal sign-off milestones.

**Advantages:** clear phase scope and deliverables, easy planning when assumptions hold steady. **Risks:** when initial needs are misunderstood, user feedback can arrive very late; changes require revisiting many decisions.

Waterfall does not mean **completely banning all iteration**, though strict phase organization can increase the cost of changing direction.

### 3.2. Iterative and incremental

**Iterative:** revisiting and refining a solution over multiple cycles to improve quality or understanding.

**Incremental:** building and delivering small functional slices, adding new capabilities each time.

These two concepts are often combined: developing in parts **and** improving based on feedback. Example:

```text
Increment 1: learners submit a text assignment and receive a receipt.
Increment 2: teachers view the list of submissions.
Increment 3: learners edit/resubmit before the deadline per policy.
Increment 4: grading and notifications.
```

### 3.3. Agile: adapting based on feedback

Agile is a set of principles and practices emphasizing **working software, collaboration, and responding to change**. Frameworks like Scrum or Kanban can help organize work, but **do not replace engineering design, testing, reviews, or operations**.

A team running regular sprints without checking user behavior or integrating code until the end of the quarter does not automatically become fast-responding.

### 3.4. V-model: mapping design phases to verification evidence

```mermaid
flowchart LR
    R["Needs and requirements"] --> S["System design"]
    S --> M["Module design"]
    M --> I["Implementation"]
    I --> U["Unit test"]
    U --> IT["Integration test"]
    IT --> ST["System test"]
    ST --> AT["Acceptance test"]
```

The V-model perspective emphasizes that **verification activities should be planned right from requirements and design**, rather than waiting until code exists to think about testing. The diagram above is a conceptual workflow, not a rule that all testing waits until the end.

### 3.5. DevOps and continuous delivery

DevOps emphasizes **collaboration between development and operations**, automating the path to change, observability, and production feedback. Continuous integration/delivery can shorten the time from reviewed code to a reliable release.

**Fast deployment lacking tests, rollback, monitoring, and access control** is not DevOps success.

### 3.6. Choose a model by risk, not by label

An exam-grading system may require formal review for grading rules while the team still delivers progress UI in small increments. You do not have to force a single model onto every component.

## 4. Start with the problem and desired outcomes

The initial request **"Build an assignment submission feature"** is far too vague. Ask:

- Who needs to submit: enrolled learners, trial users, or teachers?
- Inputs: text, files, images, URLs, or multiple types?
- When is submission allowed? Are there late-submission exception rules?
- How many times can one person submit? Which attempt gets graded?
- Confirmation semantics: how do "received," "saved," and "graded" differ?
- If the network drops, is data kept on the client or server?
- Who may view submissions? How must personal data be protected?
- How is product success measured?

### 4.1. Distinguish output from outcome

**Output:** built the submit button, API, database table, and list screen.

**Outcome:** learners submit reliably on time, teachers receive complete submissions, and support tickets asking "did my submission go through?" drop.

If a team ships all outputs yet submission failures remain high, **the product problem is unsolved**.

### 4.2. Target metrics must be definable

Hypothetical examples:

- Percentage of valid submission requests **committed with a receipt**.
- Number of "cannot see my submitted work" tickets per thousand submissions.
- Time from click to confirmation state at p95.
- Duplicate submission rate caused by retries or multiple clicks.

**Note:** do not automatically equate "HTTP 200" with "submission committed"; metrics must rest on an explicit confirmation contract.

## 5. Stakeholders and differing perspectives

| Stakeholder | Primary concern | An easily forgotten requirement |
| --- | --- | --- |
| Learner | Submit on time, get a receipt, never lose work | Clear status display on timeout |
| Teacher | Receive all submissions, know the official attempt | Filter by class, assignment, deadline |
| Academic admin | Reports and audits during grade disputes | Submission history, data retention policy |
| Support staff | Diagnose complaints quickly | Request ID, processing status |
| Backend engineer | Data/API contracts, consistency | Idempotency and transactions |
| Frontend engineer | Interaction, loading/error states | Recovery after connection drop |
| Operations/SRE | Reliability, cost, deployment | Metrics, alerts, rollback |
| InfoSec | Access control, sensitive data | Never leak other learners' work |
| Product owner | Scope, value, priority | Shipping measurable increments |

Consulting only one stakeholder can lead a team to polish learner UI while overlooking **auditing, teacher permissions, and support workflows**.

### 5.1. Gather evidence

Use interviews, observing current submission workflows, reviewing complaints/tickets, testing prototypes, and analyzing data. Do not infer needs solely from the designer's assumptions.

### 5.2. Hypotheses differ from requirements

"Learners need a receipt with a code" may be a value hypothesis. It becomes a requirement once **scope, acceptance conditions, and priority are agreed upon**. Teams should record uncertainties to test rather than turning them into hidden assumptions.

## 6. Functional, quality, and constraint requirements

### 6.1. Functional requirements

Describe **behaviors the system must support**. Examples:

- `FR-01`: Enrolled learners can submit text assignments before the deadline.
- `FR-02`: The system issues a receipt for an accepted submission.
- `FR-03`: Learners can view their own list of submissions.
- `FR-04`: Authorized teachers can view submissions for courses they teach.
- `FR-05`: Repeated requests with the same idempotency key do not create two separate submissions.

### 6.2. Quality attributes (*non-functional requirements*)

Describe attributes such as **security, performance, availability, recoverability, accessibility, maintainability, observability**.

| Category | Weak example | Verifiable example |
| --- | --- | --- |
| Performance | "Must be fast" | "At a hypothetical load of 50 req/s, p95 text submission processing does not exceed 800 ms at the API, excluding file upload time" |
| Security | "Must be secure" | "An account cannot read another account's submission without teacher authorization" |
| Availability | "Must never error" | "Submission API SLO of 99.9% valid requests completed per contract over a rolling 30 days" |
| Usability | "Easy-to-understand UI" | "Users can distinguish Sending, Received, Unknown Result, and Failed" |
| Data | "Never lose work" | "Receipts are issued only after durable commit per storage contract, and remain queryable" |
| Maintainability | "Easy to edit" | "Changing submission size limits does not require editing scattered logic across many files" |

Numbers in this table are **hypothetical targets** to teach how to write requirements; they are not official SLOs for every platform.

### 6.3. Constraints are not synonymous with quality

Example constraints:

- Data must be stored in a policy-approved region.
- The system must integrate with the existing database.
- The API must stay compatible with active client versions.
- The MVP implementation timeline is a milestone agreed by the team.

A constraint limits **which solutions may be chosen**; it is not necessarily directly observed user behavior.

### 6.4. Business requirements differ from design decisions

"A learner must not create two submissions from one request" is a requirement; "use Redis for deduplication" is **one design option** that might be right or insufficient. Do not lock into a solution prematurely while atomicity, durability, and data boundaries still need evaluation.

## 7. User stories, use cases, and acceptance criteria

### 7.1. User story

> As an enrolled learner, I want to submit a text assignment and receive a receipt, so that I know my work was accepted by the system before the deadline.

User stories connect **user – need – value**. They are **not enough** to write code because edge cases and exact rules are still missing.

### 7.2. Acceptance criteria (AC)

Examples for `FR-01`/`FR-02`:

1. **AC-01:** When the learner is authorized, the assignment is open, and content is valid, the request creates a committed submission and returns `submission_id`.
2. **AC-02:** When the learner is not enrolled, the API creates no submission, returns the agreed error, and does not leak unauthorized course data.
3. **AC-03:** When the request lacks content or exceeds limits, the API rejects it with an appropriate message without creating a record.
4. **AC-04:** When the same account resends the same `idempotency_key` with the same payload, the server returns the previously accepted result instead of creating another submission.
5. **AC-05:** When reusing the same key with a different payload, the server returns a **conflict** per contract.
6. **AC-06:** After a confirmed submission, the learner can look up the receipt by ID within authorized scope.
7. **AC-07:** Actions right near the deadline follow an explicit rule regarding **server confirmation time**.

### 7.3. Given–When–Then

```gherkin
Feature: Text assignment submission

  Scenario: Valid submission
    Given learner 42 is enrolled in course 10
      And assignment 501 is open
    When the learner submits valid content with request ID req-001
    Then the system creates a committed submission
      And returns a receipt containing submission_id
      And the learner can look up the receipt

  Scenario: Resending an already succeeded request
    Given request req-001 has been committed for content A
    When the same learner resends req-001 with content A
    Then no new submission is created
      And the same recorded business result is returned
```

This is a **behavior description**, not yet an executable script without a framework and step definitions. Its greatest value is a **shared specification** across product, engineering, and QA.

### 7.4. Criteria must not be ambiguous

"Submitted on time" must specify which moment counts: when the user clicks the button, when the API finishes reading the body, when the transaction commits, or when file upload completes. This choice affects **server clocks, network latency, retries, data, and UX**.

### 7.5. "Testable" does not mean automated tests only

Some criteria are verified by automated tests; others require **user testing**, accessibility reviews, failure drills, or measurement in staging/production. Verifiability means **knowing what evidence will be collected**.

## 8. Scope, prioritization, and MVP

A **minimum viable product (MVP)** is the subset of a solution sufficient to learn something important and deliver value within a controlled scope. It does **not** mean **skipping security, skipping error handling, or shipping broken software to production**.

### 8.1. Illustrative scope breakdown

| Group | Capabilities |
| --- | --- |
| Must have in MVP | Text submission, learner permissions, deadline enforcement, receipt, view submitted work, safe retries |
| Can follow later | Large file uploads, multiple drafts, offline mode, automated grading feedback |
| Out of scope for now | ML grading, large-scale plagiarism checks, integrated payments |

### 8.2. Prioritize by risk and dependencies

A feature with low visual appeal like **idempotency** may belong in the MVP because without it, a learner retrying after a timeout can create two records and spark grade disputes. Conversely, fancy animations can wait without threatening correctness.

### 8.3. Transparent trade-offs

If deadlines are tight, the team can narrow supported file types or concurrent submission quotas; never silently drop access-control checks and call it a reasonable trade-off. Separate **droppable scope** from **non-negotiable safety invariants**.

### 8.4. Researching uncertainty (*spike*)

When unsure whether a technology supports large-file storage under security policies, run a **short spike** to reduce uncertainty. A spike's output is **conclusions and evidence**, not automatically production-grade code.

## 9. Traceability from requirements to evidence

**Traceability** answers: where is a requirement implemented, how is it tested, and which post-release metrics monitor it?

| Requirement ID | Design | Code/Artifact | Verification evidence | Production observability |
| --- | --- | --- | --- | --- |
| FR-01 Valid submission | `POST` API + domain rule | Submission service, DB schema | Unit + integration + E2E | Submission success rate |
| FR-02 Receipt | Submission ID/commit contract | API response + query | Integration receipt lookup | Missing receipt incidents |
| FR-05 Deduplication | Unique idempotency key + transaction | DB constraint/service | Concurrent retry test | Duplicate attempts |
| NFR-SEC-01 Authorization | Auth boundary, object-level access | Auth policy + handler | Negative auth tests | Access denied anomalies |
| NFR-PERF-01 Latency | Indexes/queues/size bounds | DB index + config | Load test | p95/p99 latency |

### 9.1. Why is traceability needed?

When a new requirement **"allow editing before deadline"** arrives, the team immediately sees what must be revisited:

- Relationship between submissions and assignment versions.
- Idempotency/retry rules.
- Receipt UI and official submission indicator.
- Tests `AC-01`, `AC-04`, and related metrics.

Without traceability, changes easily drop "hidden" constraints from the backlog.

### 9.2. Traceability is not a mandatory giant spreadsheet

You can link issue → PR → test names → dashboards/runbooks or keep a concise table like above. The goal is **tracing rationale and evidence in reasonable time**, not creating paperwork nobody updates.

## 10. Clarifying edge cases before designing

A helpful exercise is enumerating **input states** and **system behaviors**:

| Case | Expectation | Needs further agreement |
| --- | --- | --- |
| Valid content, before deadline, authorized | Submission succeeds | What defines commit and receipt? |
| Learner not enrolled | Reject | Hide assignment existence? |
| Empty content | Reject or save draft | Are drafts supported? |
| Exact duplicate request | No second record created | How long is the idempotency window? |
| Same request ID, different body | Conflict | Which error payload is returned? |
| Network drops after commit | Result can be queried | Which ID does the client retry with? |
| Two tabs submit simultaneously | Business state stays valid | Are two submissions with different IDs allowed? |
| Assignment expires mid-upload | Follows clear timing policy | Counted at upload start or completion? |
| DB temporarily unavailable | Never claim submitted if uncommitted | How are retries and unknown states handled? |
| Learner enrollment revoked | Deny further access | How are stale permission caches handled? |

### 10.1. Complexity arises from state combinations

With 3 deadline states, 2 permission states, 3 network states, and 2 content types, the theoretical combinations total `3×2×3×2=36`. There is no need to write 36 mechanically identical tests, yet we must apply **equivalence partitioning and cover high-risk boundaries**.

### 10.2. Failure cases are part of requirements

A design is incomplete if it describes only the **happy path**. In production, timeouts, retries, malformed inputs, and concurrent contention usually determine product reliability.

## 11. Domain model and invariants

Before picking frameworks, identify business concepts and relationships:

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : joins
    COURSE ||--o{ ENROLLMENT : has
    COURSE ||--o{ ASSIGNMENT : contains
    STUDENT ||--o{ SUBMISSION : creates
    ASSIGNMENT ||--o{ SUBMISSION : receives
    SUBMISSION ||--o{ SUBMISSION_EVENT : records
```

### 11.1. Entities and value objects

- `Student`: learner, identified by `student_id`.
- `Course`: course containing assignments.
- `Enrollment`: student–course relationship.
- `Assignment`: assignment with deadline, policies, status.
- `Submission`: a submission attempt, with an independent ID.
- `SubmissionEvent`: audit history such as created, graded, withdrawn if needed.

Two submissions with different IDs are still two distinct **entities** even when carrying identical content. A `SubmissionContent` can be an **immutable value object**, compared by content if the model chooses.

### 11.2. States and state transitions

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: confirm submit
    SUBMITTED --> GRADED: teacher grades
    SUBMITTED --> WITHDRAWN: policy allows withdrawal
    GRADED --> REVISED: regrade request
    REVISED --> GRADED: republished
```

This is an **illustrative model**; if the MVP lacks drafts or withdrawals, do not implement those states speculatively. What matters is defining **which states exist and which transitions are legal**.

### 11.3. Invariants

An **invariant** is a condition that must hold across all valid states:

- Each `submission_id` uniquely identifies one submission attempt.
- Within scope `(student_id, assignment_id)`, one `idempotency_key` represents only one payload and business outcome.
- The submitter must be authorized under policy at acceptance time.
- A graded submission must not have its content silently altered by unauthorized parties.
- When `status=GRADED`, the score and grader must obey defined rules.

Invariants must be enforced through appropriate **code, transactions/constraints, tests, and access controls**—they do not enforce themselves merely by appearing in documents.

### 11.4. A domain model is not a schema copy

A `submissions` table may have columns for efficient storage, yet the concept of a "confirmed receipt" carries **business meaning**, not merely a Boolean column value. Avoid turning every domain decision into SQL queries scattered across HTTP handlers.

## 12. Architecture and responsibility boundaries

```mermaid
flowchart LR
    FE["Web/Mobile UI"] --> API["HTTP API + Auth"]
    API --> APP["Submission service"]
    APP --> POL["Domain policy"]
    APP --> REP["Repository / Transaction"]
    REP --> DB[("Relational DB")]
    APP --> OUT["Transactional outbox"]
    OUT --> W["Notification worker"]
    W --> MAIL["Email provider"]
```

### 12.1. User interface

Displays the form, sending/received/error states, supports accessibility, and preserves request IDs across retries. The UI does not hold final authority over whether a learner may submit.

### 12.2. API boundary

Authenticates identity, validates size and format, enforces rate limits, invokes the use case, and returns contract-compliant responses.

### 12.3. Application service

Orchestrates permission checks, deadline checks, idempotency, transactions, and events. Never send a confirmation email **before committing** the submission if the email announces a persisted outcome.

### 12.4. Domain policy

Encapsulates volatile rules such as `can_submit(now, deadline, enrolled, status)` in one testable place. Full domain-driven design machinery is unnecessary for a small feature.

### 12.5. Repository and outbox

The repository provides read/write boundaries; transactions still need clear understanding to uphold invariants. A **transactional outbox** records event-publishing intent within the same transaction, letting a worker process it post-commit. Because delivery may repeat, consumers still need idempotency.

### 12.6. Cohesion and coupling

**High cohesion:** modules keep related responsibilities together. **Moderately low coupling:** changing DB internals does not force UI rewrites if the API contract holds. Avoid creating 15 speculative abstraction layers without clear need, because complexity itself is a cost.

## 13. Designing APIs as contracts

Sample request:

```http
POST /api/v1/assignments/501/submissions
Authorization: Bearer <redacted-token>
Idempotency-Key: req-001
Content-Type: application/json

{
  "content": "Learner's solution"
}
```

Hypothetical response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "submission_id": "sub-9001",
  "assignment_id": 501,
  "status": "SUBMITTED",
  "submitted_at": "2026-11-29T10:00:00Z"
}
```

This is an **illustrative design**, not a deployed endpoint.

### 13.1. What the contract must state

- Types, length bounds, required fields.
- Who may call it, within which learner/course/assignment scope.
- When a response counts as a **committed receipt**.
- Scope and TTL of `Idempotency-Key`; handling of same key with differing payload.
- How clients re-check outcomes after timeouts or lost responses.
- Stable status codes and error codes.
- Backward-compatible changes for older clients.

### 13.2. Machine-readable error responses

```json
{
  "error": {
    "code": "ASSIGNMENT_CLOSED",
    "message": "The assignment deadline has passed",
    "request_id": "req-trace-1001"
  }
}
```

Never force clients to infer errors by substring-matching prose inside `message`; use machine codes like `ASSIGNMENT_CLOSED` and clear HTTP conventions.

### 13.3. Meaningful status codes

`400` usually denotes invalid request data; `401` relates to HTTP authentication; `403` relates to authorization; `404` indicates missing or policy-hidden resources; `409` indicates state/idempotency conflicts; `201` indicates resource creation. Choosing codes must follow the API spec and disclosure policy rather than changing arbitrarily per endpoint.

### 13.4. Queries, pagination, and permissions

`GET /submissions?assignment_id=501` needs permission checks, page size bounds, and deterministic ordering such as `submitted_at DESC, submission_id DESC`. Never run `SELECT *` returning submissions from other classes just because a query executes cleanly.

### 13.5. API versioning

Contract-breaking changes (changing field meaning, dropping enums, altering retry semantics) require compatibility strategies, deprecation schedules, or API versioning like `/v2` when appropriate. Not every code edit warrants a new API version.

## 14. Data design and transactions

An illustrative PostgreSQL schema:

```sql
CREATE TABLE submissions (
    submission_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    assignment_id BIGINT NOT NULL REFERENCES assignments(assignment_id),
    request_key TEXT NOT NULL,
    payload_digest TEXT NOT NULL,
    content TEXT NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('SUBMITTED', 'GRADED')),
    UNIQUE (student_id, assignment_id, request_key)
);
```

This is a **single related table**, assuming `students` and `assignments` already exist; it is not complete DDL for an entire platform.

### 14.1. Primary keys, foreign keys, UNIQUE

`submission_id` identifies each row. `UNIQUE(student_id, assignment_id, request_key)` prevents duplicates within the same scope, even when two API instances write concurrently. Simply checking "key does not exist yet, then insert" in application code without a constraint risks a **race condition**.

### 14.2. Payload digest and format

`payload_digest` compares requests when a key is resent with different data. You must define **canonicalization/versioning** for the data (Unicode, JSON formatting, which fields participate). A digest does not replace submitter identity authentication.

### 14.3. Transactions

Within an appropriate transaction:

1. Verify identity, permissions, and that the assignment is open.
2. Check/claim the request key under concurrency rules.
3. Write the submission or return the recorded outcome for the same key and payload.
4. Write an outbox event if notification is needed.
5. Commit before publishing a success receipt.

If a teacher locks an assignment at the exact moment a learner submits, **defining acceptance ordering** and suitable transaction/isolation mechanisms is part of the design.

### 14.4. Deadline timestamp

If the deadline is `2026-11-30T17:00:00Z`, define which moment applies: when the server finishes receiving the body, when the transaction checks, or at commit. Client clocks can be wrong and requests face network delay; countdown UIs must not make the final decision.

### 14.5. Migrations

When adding a column to a large table, consider defaults for old rows, nullability during transition, indexing, table locks, coexisting app versions, and rollback/forward-fix options. A **syntactically valid** migration can still cause downtime or break compatibility if rollout is ignored.

## 15. Security and privacy by design

Security and privacy must be considered from the requirements phase, not bolted on via token middleware after release.

### 15.1. Abbreviated threat modeling

**Assets:** submission contents, grades, learner identities, API tokens, audit history.

**Attack vectors:**

- Users altering `student_id` or `submission_id` to read someone else's work.
- Requests with oversized files or bursts exhausting server resources.
- Uploads containing malicious payloads; serving them back with unsafe MIME/headers risks client security.
- Logs accidentally capturing bearer tokens, submission text, or personal data.
- An email worker holding overly broad administrative DB credentials.

### 15.2. Authentication vs. authorization

**Authentication:** which identity owns this request? **Authorization:** what actions may that identity perform on a **specific object**?

A logged-in learner does not automatically have permission to call `GET /submissions/9002` if that submission belongs to another learner.

### 15.3. Validation at every trust boundary

Client-side validation aids UX; **server-side validation** protects contracts because clients can be modified or bypassed. Data crossing APIs must be validated for type, range, length, and permission. Never trust client flags like `is_teacher=true` as authorization proof.

### 15.4. Avoiding SQL injection

```python
# WRONG: user_input is concatenated directly into SQL syntax.
query = "SELECT * FROM submissions WHERE student_id = " + user_input
```

Use **parameterized queries**, check permissions, and grant least-privilege DB roles. Parameterization protects query construction; it does not replace object-level authorization.

### 15.5. Protecting data in observability and backups

Metrics and logs need request IDs, error classes, and latency, not passwords, tokens, or assignment body contents. Backups, staging environments, and analytics carry the same requirements for access control and sensitive-data governance.

### 15.6. Security acceptance criteria

```text
Given learner A is logged in
When A requests to read a submission belonging to learner B
  without corresponding authorization
Then the API denies per policy
And the response contains none of B's submission content
And logs contain no bearer tokens or secret contents
```

A UI test alone cannot verify this; verify at **API and data boundaries**.

## 16. Designing for operability

An operationally ready solution needs visibility into **how it is currently behaving** and **what to do when failures occur**.

### 16.1. Three common observability signals

- **Metrics:** submission success rate, errors by class, p95/p99 latency, queue depth.
- **Logs:** events carrying request ID, operation, error code, and approved fields.
- **Traces:** request paths across API, DB, and worker/queue when diagnosing slowness or errors.

These are complementary data sources, not substitutes for business contracts.

### 16.2. Defining success from the start

If submissions must **commit and issue receipts**, metrics counting only HTTP `2xx` can mislead if a handler returns `200` early before DB commit. Metrics must align with **actually satisfied business conditions**.

### 16.3. Runbooks

A runbook for "submitted but missing" incidents can specify: check request ID → verify commit via submission ID → query idempotency key → inspect replicas/cache → determine which receipt to return/recover without creating a duplicate submission.

### 16.4. External dependency failures

If the email service goes down, **should the submission still commit?** Often yes, because sending email is a secondary side effect, though business confirmation is required. Outboxes/queues decouple notifications from the main write path; bounded retries and idempotent consumers are needed.

### 16.5. Readiness is more than "the server is up"

Normal CPU and a `200` health check do not guarantee submissions are committing, queryable, and free of duplicates. **Verify critical user journeys** alongside monitoring vital dependencies.

## 17. Choosing architecture by trade-offs

### 17.1. Modular monolith

A small submission feature can live inside a monolithic service with clear module/domain boundaries. Pros: transactions sharing a DB are easy to coordinate, fewer components to deploy and debug, low operational overhead. Cons: without modularity, one change can ripple widely.

### 17.2. Microservices

Independent services let teams deploy and scale by domain, yet add networking issues, cross-service communication consistency, distributed tracing, API versioning, and distributed data challenges.

Never pick microservices merely because "professional software must be split up." Base decisions on **scale, domain boundaries, operational maturity, and invariants**.

### 17.3. Model shifts change architecture

Adding **large file** submissions may require object storage, short-lived upload URLs, upload statuses, malware scanning, and orphan-upload cleanup. That is not just changing `TEXT` to `BYTEA` in the DB; UX, timeouts, permissions, and transactions all change.

### 17.4. Avoiding premature abstraction

Extracting `can_submit` into a standalone function aids testability and fits when multiple callers share deadline rules. Yet building a 15-layer plugin engine for an uncertain future adds maintenance work. Designs should support **grounded axes of change**, not every imaginary scenario.

## 18. ADRs: recording decisions and rationale

An **Architecture Decision Record** (ADR) captures context, options, decision, and consequences concisely enough for future engineers to understand why an architecture was chosen.

```text
ADR-007: UNIQUE request key + DB transaction for submission

Context:
  Clients retry after timeouts; two submissions must not be
  created for the same logical request.

Options:
  A. Deduplicate in RAM per API instance.
  B. Distributed lock in a cache.
  C. Unique constraint + transaction in the relational DB.

Decision:
  Choose C for MVP using the existing DB.

Rationale:
  Constraint enforces uniqueness across multiple API instances,
  tied directly to durable submission state.

Consequences:
  Must define key scope, payload conflict handling, retention,
  isolation levels, and concurrency tests.

Revisit when:
  Submissions move to a separate service or data store.
```

### 18.1. ADRs are not immutable dogma

When constraints shift, write a superseding ADR linked to the old decision. Never erase history and pretend the new choice was always obvious.

### 18.2. Evidence-based choices

Measure request volumes, transaction needs, timeout data-loss risks, operational costs, and failure modes. Avoid picking technologies purely out of hype or habit.

### 18.3. What not to put in an ADR

You do not need an ADR for every local variable or helper function name. Record **decisions with significant impact, high reversal cost, or memorable trade-offs**.

## 19. Definition of Ready and Definition of Done

### 19.1. Definition of Ready (if used by the team)

Work ready to begin may include a goal, acceptance criteria, scope, dependencies, unresolved risks, and a verification approach. This is a **team convention**, not a mandatory rule for all Agile workflows.

### 19.2. Definition of Done

A change can be considered done when:

1. Code is reviewed, integrated, and free of unintended debug paths/errors.
2. Key tests pass; appropriate security/privacy checks are completed.
3. Affected APIs/schemas/migrations and documentation are updated.
4. CI produces reproducible artifacts carrying version/commit metadata.
5. Metrics, alerts, runbooks, and rollback paths are reviewed.
6. Evidence exists showing acceptance criteria are satisfied.
7. Code-complete, deployed, released, and validated states are clearly distinguished.

### 19.3. Code complete, deployed, released, and validated outcome

**Code complete:** changes are written and reviewed.

**Deployed:** the version is installed in a running environment.

**Released:** target users have the capability enabled/visible.

**Validated outcome:** metrics/evaluations show the feature meets user goals.

Never equate **PR merged** with **users received value**.

## 20. Work planning and vertical slicing

### 20.1. Slicing by value-delivering capabilities

Instead of splitting purely by "one week all DB, one week all API, one week all UI," teams can deliver small **vertical slices** spanning all layers:

```text
Slice 1: authorized learner submits a text assignment
    → minimal UI
    → API + authorization
    → DB transaction
    → receipt
    → unit/integration/E2E tests

Slice 2: look up submission history
Slice 3: explicit retries and conflict handling
Slice 4: authorized teacher views/grades submissions
```

Small slices enable early integration and feedback, yet **critical safety constraints must not be skipped** in the first slice if real users are served.

### 20.2. Estimates are forecasts, not mathematical commitments

Estimates depend on requirement clarity, integration risk, team experience, and external dependencies. A seemingly simple API may cost much more due to concurrency, migrations, or authorization testing.

### 20.3. Risk planning

A simple table:

| Risk | Impact | Evidence/mitigation |
| --- | --- | --- |
| Unclear acceptance time near deadline | Disputes over valid work | Lock down policy, test time boundaries |
| Retries create duplicate submissions | Wrong reports/grading | Unique constraints + concurrent tests |
| Large upload exceeds timeout | Lost learner progress | Spike on streaming uploads, size limits |
| Stale permission cache | Data leak | Server-side authorization tests |
| Migration locks large table | Submission outage | Review migration plan, rollout |

### 20.4. Logical ordering of technical dependencies

Defining contracts before frontend and backend teams code concurrently reduces mismatches. Contracts can evolve via **sample request/response pairs** and mutual reviews without waiting for a perfect specification before starting.

## 21. Implementation: turning design into understandable code

When writing code, the goal is not merely correct output for one example. Code must **clearly express policy, handle invalid data, control side effects, and remain easy to modify when requirements change**.

### 21.1. Separating pure logic from system side effects

A simple structure:

```text
HTTP handler
   ↓ parse request, identity, rate limit
Application service
   ↓ orchestrate use case and transaction
Pure domain function
   ↓ check deadline, status, limits
Repository
   ↓ DB reads/writes
```

Pure functions do not open DB connections or read system clocks, making them **easy to test across many input combinations**. Still, DB-backed authorization checks and concurrency rules require integration-level tests.

### 21.2. Do not optimize without evidence

Write a clear solution with appropriate algorithmic complexity. Then profile bottlenecks. A hash map aids lookups, yet adding uninvalidated caching to permissions can introduce bugs far worse than the milliseconds saved.

### 21.3. Avoid "magic numbers"

Limits like `MAX_CONTENT_BYTES=4096` need names, configuration scopes, rationale, and tests. If one handler checks 4096 bytes while another checks 5000 characters, the system carries **two conflicting contracts** that are hard to spot.

### 21.4. Error messages distinguish users from operations

Clients need codes like `CONTENT_TOO_LARGE` or `ASSIGNMENT_CLOSED`. Internal logs may hold request IDs and diagnostic details, never full submission bodies or tokens.

## 22. Illustrative Python: infrastructure-independent submission policy

The example below implements **local business decision logic only** under the assumption that a submission is valid if the learner is enrolled, the assignment is open, server receipt time is **strictly less than** the deadline, and non-empty UTF-8 content does not exceed 4,096 bytes. It **does not handle transactions, idempotency, or DB permissions**.

```python
from dataclasses import dataclass
from datetime import datetime


MAX_CONTENT_BYTES = 4096


@dataclass(frozen=True)
class SubmissionDecision:
    allowed: bool
    error_code: str | None = None


def decide_submission(
    *,
    enrolled: bool,
    assignment_open: bool,
    now: datetime,
    deadline: datetime,
    content: str,
) -> SubmissionDecision:
    if now.utcoffset() is None or deadline.utcoffset() is None:
        raise ValueError("now and deadline must be timezone-aware")

    if not enrolled:
        return SubmissionDecision(False, "NOT_ENROLLED")

    if not assignment_open:
        return SubmissionDecision(False, "ASSIGNMENT_CLOSED")

    # Illustrative contract uses half-open interval [open_at, deadline).
    if now >= deadline:
        return SubmissionDecision(False, "ASSIGNMENT_CLOSED")

    if not content.strip():
        return SubmissionDecision(False, "CONTENT_EMPTY")

    if len(content.encode("utf-8")) > MAX_CONTENT_BYTES:
        return SubmissionDecision(False, "CONTENT_TOO_LARGE")

    return SubmissionDecision(True)
```

### 22.1. Why pass `now` from outside?

If the function calls `datetime.now()` directly, tests near the deadline depend on execution timing and become flaky. Injecting a timezone-aware timestamp lets tests check **before, at, and after the deadline** without sleeps or altering machine clocks.

### 22.2. Bytes differ from characters

`len(content)` counts Python string Unicode code points, whereas `len(content.encode("utf-8"))` counts UTF-8 bytes. When contracts cap **storage/transmission bytes**, these two values diverge for Vietnamese text.

### 22.3. Returning stable error codes

`SubmissionDecision` avoids locale-specific messages. The API maps error codes to HTTP statuses and localized translations. If assignment existence must be hidden from unauthorized users, **authorization handlers** must still enforce that policy.

### 22.4. Limitations of the example

The function does not verify `enrolled` against real DB state, guard races when an assignment closes, or persist submissions. That separation is intentional—**isolating pure logic from DB interactions**; end-to-end correctness requires multi-layer testing.

### 22.5. Avoiding over-abstraction

A small dataclass clearly returns two fields. If only two simple checks exist, returning a boolean might suffice; do not build elaborate class hierarchies or plugin frameworks just to "look enterprise."

## 23. Git and traceable change history

Version control helps teams know **who changed what, why, and in which version**, coordinating work without losing history.

### 23.1. A typical change cycle

```text
Issue with goal/AC
    ↓
Branch or small trunk change per workflow
    ↓
Focused commit
    ↓
Pull request / code review
    ↓
CI runs lint/build/tests
    ↓
Merge per policy
    ↓
Build artifact and deploy as planned
```

### 23.2. Commits should express intent

Better examples than "fix":

```text
feat(submissions): reject duplicate request keys with conflicting payload
test(submissions): cover retry after lost response
docs(api): describe submission receipt and deadline policy
```

Not all projects follow the same commit convention. What matters is that **diffs and commit messages make change intent traceable**.

### 23.3. Smaller diffs review better

A PR combining schema edits, full auth refactoring, and UI theme changes risks missed bugs. When feasible, separate independent changes so reviewers can inspect **invariants, migrations, API compatibility, and tests** within focused scopes.

### 23.4. Never commit secrets or sensitive data

DB passwords, private keys, access tokens, and real learner data do not belong in source control. Once committed, deleting them in a later commit **does not make the secret safe again**; revocation/rotation and history/artifact auditing are required.

### 23.5. Merge conflicts are semantic problems

Tools can merge text cleanly while accidentally dropping an authorization check branch. After resolving conflicts, **re-read code and run relevant tests**; never trust a clean merge status alone.

### 23.6. Branching strategy does not create quality

Trunk-based development, feature branches, and release branches all carry trade-offs. Quality is protected by **controlled changes, reviews, CI, reproducibility, and release discipline** suited to the product.

## 24. Code review as an invariant safeguard

Review is not a ceremony to catch typos. Reviewers should ask:

- Which requirement/AC does this change satisfy?
- Are error states, timeouts, and concurrent requests handled?
- Does the API break compatibility? Can migrations run alongside old versions?
- Where is authorization enforced, and do negative tests cover denial cases?
- Were secrets, sensitive logs, or untrusted dependencies introduced?
- Does a function carry too many responsibilities or over-broad abstractions?
- Do tests verify behavior or merely mirror implementation details?
- If production breaks, how will we observe and roll back?

### 24.1. Testing does not replace review

Tests may miss an unthought-of authorization gap. Reviews can catch a **flawed business assumption** even when 100% of current tests pass.

### 24.2. Review does not replace testing

Reading code by eye struggles to catch race conditions or regressions. Combining reviews, tests, and operational telemetry outperforms either activity alone.

### 24.3. Do not let style become the primary bottleneck

Automatable checks like formatting and linting should run automatically. Human review time should focus on **correctness, risk, design, and maintainability**.

## 25. Builds, dependencies, and reproducibility

Source code relies on compilers/interpreters, package managers, libraries, operating systems, and configuration. Two developers sharing identical source files on different setups can see differing behavior if dependency versions are uncontrolled.

### 25.1. Dependency manifests and lockfiles

A manifest declares dependencies; an appropriate lockfile pins resolved versions and metadata. Different languages and package managers vary in formats and guarantees.

### 25.2. Build artifacts

An artifact may be a package, container image, or binary. Attach **version/commit, non-sensitive build config, and build provenance** to identify exactly what runs in production.

### 25.3. Reproducible builds and deterministic builds

A true **reproducible build** aims to produce identical artifacts from defined inputs and conditions. A lockfile alone **does not guarantee bit-for-bit reproducibility** due to compilers, timestamps, environments, and dependency sources.

### 25.4. Software supply chain

Compromised dependencies, untrusted package sources, or overly privileged CI pipelines can cause incidents. Control CI permissions, package registries, vulnerability advisories, dependency updates, and artifact verification proportionally to risk.

### 25.5. Configuration differs from code

DB addresses, load limits, feature flags, and secrets belong to configuration tiers of varying sensitivity. **Never commit production secrets**; nor allow uncontrolled environment variables to silently alter business semantics.

## 26. Verification and validation: two distinct questions

**Verification:** "Did we build the software **right according to the spec**?"

**Validation:** "Does the built software **solve the user's real need**?"

Example: an app accepts only image uploads, matching the approved technical spec. All image-upload tests pass. Yet most learners need to upload PDFs, so the product **fails to fit the need**, even though implementation matches the spec accurately.

### 26.1. Verification typically uses

- Code reviews and static analysis.
- Unit/integration/contract/system tests.
- Data constraint and security checks.
- Comparing behavior against acceptance criteria.
- Measuring latency/load against NFRs.

### 26.2. Validation typically uses

- Observing learners performing tasks.
- Usability tests and accessibility feedback.
- Product reviews with stakeholders.
- Controlled trials/limited releases measuring outcome metrics.
- Analyzing user support tickets and emerging issues.

### 26.3. A passing test does not prove initial requirements were right

If a test is written directly from a flawed assumption, it can **reinforce the mistake**. That is why we must review requirements with users, measure real behavior, and ask "are we measuring the right thing?"

## 27. Testing layers and what each protects

A model often called the **test pyramid** reminds us that many small, fast, reliable checks can complement fewer expensive integration/end-to-end checks.

```text
               /-----------------------\
              /      End-to-end         \
             /---------------------------\
            / Integration / API Contract  \
           /-------------------------------\
          /          Unit tests             \
         /-----------------------------------\
```

This is a **heuristic**, not a mandatory ratio. A data-processing system heavily tied to a DB may need more integration tests than a pure math library.

### 27.1. Unit tests

Test a small unit of logic, typically isolated from DB/network so they run fast and deterministically. Example: `decide_submission` in section 22.

### 27.2. Integration tests

Test multiple components together: API + DB + transactions, real migrations, unique constraints, auth policies, outbox, or workers. They require an environment closer to real conditions than unit tests.

### 27.3. Contract tests

Verify agreements between producers and consumers: request/response schemas, status codes, data types, and compatibility. When frontend and backend release independently, contract tests catch interface breakage before production.

### 27.4. End-to-end (E2E)

Simulate a real journey: learner logs in → opens assignment → enters content → submits → receives receipt → finds submission again. They catch UI/API/DB coordination bugs invisible to unit tests, yet can be **slow and flaky** if coupled to timing, UI selectors, or external services.

### 27.5. Exploratory testing

Testers try actions not fully anticipated in test cases: clicking repeatedly, switching tabs, cutting network, reloading pages, using keyboard/screen readers. Exploratory testing **uncovers classes of issues never written into scripted tests**.

### 27.6. Static analysis and code scanning

Type checking, linting, dependency vulnerability scanning, secret scanning, and SAST catch certain flaws without running the system. Yet **no static tool alone guarantees complete business correctness or zero vulnerabilities**.

## 28. Unit tests for submission policy

For `decide_submission` from section 22, Python's `unittest` can be used. The tests below illustrate before/at/after deadline, permissions, and byte limits.

```python
import unittest
from datetime import datetime, timedelta, timezone

# Assume decide_submission and MAX_CONTENT_BYTES from the domain module
# in section 22 have been imported into the test environment.


class SubmissionPolicyTest(unittest.TestCase):
    def setUp(self):
        self.deadline = datetime(2026, 11, 30, 17, 0, tzinfo=timezone.utc)
        self.base = {
            "enrolled": True,
            "assignment_open": True,
            "deadline": self.deadline,
            "content": "Valid submission",
        }

    def test_valid_before_deadline(self):
        result = decide_submission(
            **self.base,
            now=self.deadline - timedelta(microseconds=1),
        )
        self.assertTrue(result.allowed)

    def test_exactly_at_deadline_is_closed(self):
        result = decide_submission(**self.base, now=self.deadline)
        self.assertFalse(result.allowed)
        self.assertEqual(result.error_code, "ASSIGNMENT_CLOSED")

    def test_missing_enrollment(self):
        args = dict(self.base, enrolled=False)
        result = decide_submission(**args, now=self.deadline - timedelta(days=1))
        self.assertEqual(result.error_code, "NOT_ENROLLED")

    def test_unicode_byte_limit(self):
        args = dict(self.base, content="đ" * (MAX_CONTENT_BYTES // 2 + 1))
        result = decide_submission(**args, now=self.deadline - timedelta(days=1))
        self.assertEqual(result.error_code, "CONTENT_TOO_LARGE")

    def test_empty_whitespace(self):
        args = dict(self.base, content=" \n\t")
        result = decide_submission(**args, now=self.deadline - timedelta(days=1))
        self.assertEqual(result.error_code, "CONTENT_EMPTY")

    def test_naive_datetime_rejected(self):
        args = dict(self.base)
        with self.assertRaises(ValueError):
            decide_submission(
                **args,
                now=datetime(2026, 11, 30, 16, 0),
            )


# No test runner was executed while authoring this lesson.
# If placed in a file, run using the project's test runner.
```

### 28.1. Why not use sleep?

Tests waiting on wall-clock time are slow and flaky. Passing an explicit `now` lets tests check **exact boundaries** without relying on OS schedulers or machine speed.

### 28.2. Testing pure policy without a DB connection

This shortens CI feedback loops and pinpoints whether bugs live in rules or storage paths. However, these tests **do not prove** two concurrent requests cannot write duplicates in the DB.

### 28.3. Test names should state behavior

`test_exactly_at_deadline_is_closed` expresses the contract far better than `test_submit2`. If policy changes to permit submission right at the deadline, the test signals a semantic shift requiring team review.

### 28.4. Testing UTF-8 by bytes

The character `"đ"` occupies multiple UTF-8 bytes. The suite uses repeated characters to ensure limits measure bytes rather than silently drifting to code-point counts.

### 28.5. Do not mistake illustrations for a production test suite

Additional cases are needed for deadline before open time, closed assignment states, combining Unicode characters, null handling at API boundaries, and data-layer race conditions.

## 29. Integration tests for transactions and idempotency

**Race conditions** may surface only when multiple requests and transactions interact:

```text
Request A: checks key "req-001" does not exist yet.
Request B: checks key "req-001" does not exist yet.
Request A: inserts submission.
Request B: inserts submission.
```

If code checks without a unique constraint, both A and B can insert. With proper constraints and conflict-handling transactions, we expect **one logical request to create at most one submission**.

### 29.1. Integration cases to test

1. A valid request creates one row and returns a receipt.
2. Retrying the same key/payload returns the corresponding outcome without creating a new row.
3. Same key with a different payload triggers conflict without overwriting the submitted work.
4. Two concurrent requests sharing a key never create two records.
5. Transactions failing before commit never return an accepted receipt.
6. DB commits yet response is lost: retry/lookup retrieves the exact submission.
7. Assignment closes mid-race with a submission request: outcome follows timing/transaction policy.
8. Outbox events commit atomically with the submission; rollbacks never emit accepted events.
9. Consumers receiving duplicate events do not send unintended duplicate notifications.

### 29.2. Use a real DB for DB constraints

Mock repositories verify application flow yet **cannot accurately simulate unique constraints, isolation levels, deadlocks, migrations, or locks**. When correctness relies on the DB, run integration tests against an appropriate engine and version.

### 29.3. Resetting test data

Integration tests need deterministic initial data and post-test cleanup: transaction rollbacks or isolated schemas/databases. Never use a production database to test submission inserts or deletes.

### 29.4. Concurrency tests may miss some schedules

One passing two-thread test does not prove no races remain under every schedule. Combine **DB constraints/transaction properties**, repeated concurrency tests, and invariant reasoning rather than trusting lucky timing.

### 29.5. Failover and retry order

If a DB/leader fails over after commit, the idempotency key/result must reside in **durable state preserved per contract**. Storing it only in an ephemeral cache lost on failover exposes users to duplicates even if unit tests passed.

## 30. Contract tests and API evolution

A backend might accidentally rename a field:

```json
{
  "submissionId": "sub-9001"
}
```

while the frontend still reads `submission_id`. Both may build cleanly on their own yet break when integrated.

### 30.1. Contracts cover behavior and data

Beyond field names, cover:

- HTTP statuses, error codes, and error structures.
- Field types and nullability.
- Timestamp formats and timezones.
- Duplicate/retry semantics.
- Permissions and pagination.
- Important edge cases.

### 30.2. Consumer-driven contracts

Frontend or service consumers can specify minimal response expectations, which providers verify. This is one approach, not the only one. Even with contract tests, integration tests remain necessary for **DB logic and business invariants**.

### 30.3. Adding fields can be compatible

If clients ignore unknown fields, adding `receipt_version` may be compatible. However, strict schema-validating clients may reject new fields; check **actual consumer contracts**.

### 30.4. Breaking changes need planning

Changing `status="SUBMITTED"` to `status="RECEIVED"` can break clients switching on old enums. Strategies include dual support, deprecation windows, versioning, or coordinated migrations as requirements dictate.

### 30.5. Never test happy-path schemas alone

A contract test covering only `201` responses misses an API suddenly returning `200` on duplicates, `409` without an error code on mismatched payloads, or `500` on expired tokens. Verify **all paths consumers must handle**, not arbitrary random permutations.

## 31. E2E testing: verifying a user journey

Suppose an authorized learner submits an open assignment:

```text
Open course page
    ↓
Open assignment
    ↓
Enter content
    ↓
Click Submit
    ↓
See Sending state
    ↓
Receive committed receipt
    ↓
Reload page
    ↓
Look up the exact submission
```

### 31.1. What E2E catches well

- Frontend calls wrong API or serializes fields incorrectly.
- Cookies/sessions fail to attach properly.
- Loading spinners never clear after errors.
- Receipts render yet history views fail to find the entry.
- Wrong build/config paths or filenames.

### 31.2. Why E2E tests are prone to flakiness

E2E involves browsers, networks, backends, DBs, async jobs, and test fixtures. Hardcoded waits like "sleep 3s" can be **too short on slow machines and too long on fast ones**. Prefer waiting for **specific business conditions or element states** with timeouts.

### 31.3. Never use uncontrolled production data

E2E tests need dedicated accounts and resources—never submit test entries into real learners' courses. Use staging with synthetic data and least-privilege credentials.

### 31.4. Fewer, higher-quality tests

A handful of stable critical journeys usually outperforms thousands of brittle E2E tests that break on minor UI tweaks. Ratios must follow **risk and architecture**.

## 32. Usability, accessibility, and user validation

A product with a correct API can still be unusable if learners **cannot tell when an action is confirmed** or keyboard users cannot activate the submit button.

### 32.1. Critical UX states

```text
READY        → ready to input/submit
SUBMITTING   → sending, not yet confirmed by server
CONFIRMED    → receipt received per contract
UNKNOWN      → timed out after sending, needs status lookup
FAILED       → definite failure, actionable guidance shown
```

This is an illustrative state machine; apps supporting offline mode may add **DRAFT_SAVED_LOCAL**. Never label `UNKNOWN` as definite failure when the server might have committed.

### 32.2. Accessibility

Consider:

- Clear form labels, errors linked to corresponding fields.
- Full keyboard operability, logical focus order.
- Screen readers receive sending/success/error announcements.
- Color is never the sole indicator.
- Error messages explain how to fix the issue.
- UI remains usable under zoom and on small screens.

### 32.3. Validation through user testing

Have representative learners try submitting, getting receipts, losing network, and finding their work again. Observe confusion points, conduct brief interviews, and measure task completion. **Green E2E tests do not prove real people understand the UI**.

### 32.4. System wording must be accurate

"Saved on device," "Syncing," and "Submitted and confirmed" denote distinct states. An unexplained checkmark can mislead learners into thinking the server received work before the deadline, sparking disputes later.

## 33. Non-functional testing: more than output correctness

### 33.1. Performance testing

Measure **response time**, throughput, concurrency, I/O, CPU, memory, and saturation points. Never extrapolate production p99 from a single run on a laptop.

### 33.2. Load testing

Simulate representative workloads: e.g., a 10-minute spike before deadline with explicit request rates and payload distributions.

Include **committed success rate**, not just requests per second. High throughput achieved by returning `500` instantly is not a good result.

### 33.3. Stress testing

Push load beyond target limits to see how the system degrades, whether it sheds load gracefully, preserves data safety, and recovers once load subsides.

### 33.4. Soak testing

Sustain load long enough to uncover memory leaks, queue backlogs, connection leaks, abnormal disk growth, or periodic scheduled glitches.

### 33.5. Resilience testing

Simulate DB/queue/email timeouts, lost responses post-commit, instance restarts, and network partitions **in authorized environments**. Check whether the API fails per contract, avoids fake receipts, and recovers.

### 33.6. Security testing

Check object-level authorization, untrusted inputs, rate limiting, secret scanning, dependency risks, and threat-model abuse cases. A clean scanner report does not mean zero logic flaws.

### 33.7. Compatibility

For web/mobile platforms, test supported browser and client versions. Schema/API changes must account for **older active clients**, not only the latest build.

## 34. SLOs, SLIs, and error budgets

A **Service Level Indicator (SLI)** measures one aspect of service behavior. A **Service Level Objective (SLO)** sets a target for an SLI over a window. A **Service Level Agreement (SLA)** is a potentially contractual commitment, distinct from internal engineering targets.

### 34.1. Defining a successful request

For the submission API, one might choose:

\[
\operatorname{SuccessRate} =
\frac{\text{valid submissions confirmed committed per contract}}
     {\text{total valid submissions counted within SLI scope}}.
\]

This is a **sample definition**; clear rules are needed for duplicate retries, policy-valid rejections, and client cancellations. Never tweak counting rules just to make SLI numbers "look nicer" without real service improvement.

### 34.2. Error budget

Suppose a `99.9%` success SLO over 30 days under an appropriate request unit. Allowable failures under that model equal `0.1%` of counted requests.

With `100000` valid requests in the window, 0.1% equals **100 failed attempts** under that indicator. This is an illustrative calculation; real formulas may depend on request counts, time windows, or additional rules.

### 34.3. Releasing when error budgets run low

Teams may slow risky releases to focus on restoring reliability as error budgets deplete. This is a **decision-making framework**, not a law halting critical bug fixes whenever an SLO dips.

### 34.4. Non-technical indicators

Beyond latency and availability, track **rate of learners completing submissions independently**, manual support ticket counts, dispute resolution times, and satisfaction. These outcomes help validate whether the product delivers real value.

## 35. CI: continuous integration to catch drift early

**Continuous integration (CI)** is the practice of integrating changes frequently and running automated verification to catch conflicts early.

```mermaid
flowchart LR
    C["Commit / PR"] --> F["Format + Lint + Type check"]
    F --> UT["Unit tests"]
    UT --> IT["Integration + Contract tests"]
    IT --> SEC["Security/Dependency checks"]
    SEC --> B["Build versioned artifact"]
    B --> R["Review / merge gate"]
```

Steps can run in parallel to save time; the diagram illustrates verification stages, not a strict sequential wait.

### 35.1. Tests must run deterministically

Reliable CI minimizes uncontrolled dependencies, unstable fixtures, external networks, default timezones, and arbitrary timing. When tests flake, do not simply **retry until green** and move on.

### 35.2. Fast feedback before expensive tests

Type/lint/unit checks run early; E2E/load tests may run on appropriate branches or cadences. Yet crucial risk checks must never be dropped solely because "the pipeline needs to be fast."

### 35.3. Test reports are evidence, not just a green badge

Track which tests ran, on which commit/artifact, with what results, duration, and environment. An old pipeline green badge from another commit does not verify the build being deployed.

### 35.4. Pipelines hold sensitive permissions

CI can read secrets, build artifacts, and deploy. Isolate permissions for jobs triggered by untrusted PRs, pin dependencies/tools where warranted, never print tokens to logs, and separate build/test environments from production.

### 35.5. CI failures need triage paths

When a test turns red, classify it: feature bug, flaky test, transient infra glitch, or legitimate contract shift requiring updates. Never alter tests merely to dodge failures without understanding the cause.

## 36. Continuous delivery, continuous deployment, and releases

Three concepts often get conflated:

- **Continuous integration:** integrating code frequently with automated verification.
- **Continuous delivery:** keeping software in a **reliably releasable state**, potentially retaining a manual deployment approval/decision gate.
- **Continuous deployment:** changes passing checks automatically advance to serving environments per policy without per-release manual sign-off.

Not every product should enable full continuous deployment. An exam system during finals week may require **special release windows and approvals**.

### 36.1. Distinguishing deploy from release

**Deploy:** installing/starting a new code version in an environment.

**Release:** exposing a capability to target users, possibly via feature flags, entitlements, or config.

A feature can be **deployed yet still disabled**. Conversely, toggling a flag can release a previously deployed capability without a fresh build.

### 36.2. Immutable artifacts

Reliable delivery promotes the **exact tested artifact** from staging to production, instead of rebuilding from scratch with potentially shifting dependencies. Environment configuration still needs separate management and validation.

### 36.3. Staging is not a perfect miniature production

Staging may lack production traffic patterns, data volume, network topology, or permissions. Passing staging lowers risk yet **does not prove every production scenario**. Progressive rollouts and observability remain necessary.

### 36.4. Releases need a hypothesis and an escape hatch

Before releasing: what value should this change bring? Which metrics confirm it? If error rates or duplicates spike, how do we safely **halt rollout or roll back**?

## 37. Risk-reducing deployment strategies

| Strategy | Conceptual operation | Key considerations |
| --- | --- | --- |
| Rolling update | Replace batches of instances | Multiple versions coexist; API/schema must be compatible |
| Blue–green | Two environments, switch traffic | Shared DB/state may complicate rollback |
| Canary | Small slice of traffic hits new build | Is sample traffic representative? When to halt? |
| Feature flag | Toggle behavior at runtime per policy | Branch complexity, cleanup, entitlement/security |
| Ring-based rollout | Internal team → pilot → broader audience | Per-ring monitoring, feedback loops |

### 37.1. Canaries and observability metrics

Hypothetical example:

```text
Phase A: 5% of learners in trial cohort.
    -> monitor errors, p95 latency, receipts, duplicates.
Phase B: 25% if confirmation criteria pass.
Phase C: 100% with continued monitoring.
```

These percentages are **purely illustrative**, not universal rules. If 5% traffic is too tiny to surface rare failures, weigh **duration and statistical confidence** before expanding.

### 37.2. Stop conditions

Predefine rollout-halt triggers: submission failure rate crosses threshold, confirmed duplicate submissions appear, p99 spikes abnormally, or permission leaks are spotted.

Never wait for mass user complaints before deciding "maybe we should roll back."

### 37.3. Rollback is not always a single-button undo

Code can roll back while a migration has **dropped columns/data**, or the new version emitted irreversible events/side effects. Schema and business changes require **tested rollback or forward-fix plans**.

### 37.4. Conditional freeze windows

During major exam periods, teams may curb non-urgent changes while still permitting controlled hotfixes. What matters is **understanding risk and exception workflows**, not freezing all maintenance blindly.

## 38. Compatible migrations: expand–migrate–contract

Schema changes may need to run while **old and new application versions coexist**.

### 38.1. A common mistake

At deployment time, renaming `student_id` to `learner_id` with a breaking migration while rolling out code over 20 minutes leaves older instances still querying `student_id` and failing.

### 38.2. Expand

Add new fields/structures **without deleting old ones**:

```text
Prior schema: student_id
Expanded schema: student_id + learner_id
```

Update code to read/write compatibly by design; bounded **dual writes**, triggers, or adapters may be needed depending on the DB.

### 38.3. Migrate

Backfill legacy rows, verify consistency, switch reads to the new field once safe, and audit jobs, reports, or clients still reading the old schema.

### 38.4. Contract

Drop old fields/logic only after all consumers have migrated and data is verified. Deletion can be irreversible if data is lost; maintain clear backup and rollback policies.

### 38.5. Dual-write risks

Writing two places without proper transactions or guarantees can leave columns or stores **out of sync**. Never treat dual writes as "simple and always safe." Examine whether writes share one DB transaction or span two services, and how drift is detected and reconciled.

### 38.6. Large migrations

On tables with millions of rows, batched backfills avoid prolonged locks and load spikes. Consider transaction size, batch ordering, retries, indexes, and resumability; never run a long blocking command blindly in production without measuring impact.

## 39. Feature flags, configuration, and rollout

Feature flags support **deploy first, release later**, or disabling broken paths rapidly during incidents.

### 39.1. Different flag types

- **Release flags:** gradually enable new capabilities.
- **Operational flags:** pick fallbacks or shed risky tasks.
- **Experiment flags:** split cohorts for measured trials.
- **Permission/entitlements:** govern who is entitled to features; usually requires dedicated authorization mechanisms.

### 39.2. Flags do not replace authorization

If the UI hides the submit button past deadline using a flag, the backend endpoint must still **check deadlines and permissions**. Users can invoke APIs directly.

### 39.3. Flags expand the state space

Three independent binary flags create `2^3=8` configurations; ten flags yield `1024` combinations. Not every combination needs testing when dependencies are constrained, yet **critical interactions and flag cleanup** must be managed.

### 39.4. Flags changing mid-transaction

A running request could read one flag value at start and another later if snapshot/config semantics are unclear. For critical flows, **pin flag/policy evaluation per use case** rather than letting semantics shift mid-flight.

### 39.5. Flag hygiene

Record owner, purpose, expected retirement date, target audience, toggle criteria, and data impacts. Never leave temporary flags around forever as **technical debt**.

## 40. Post-release observability and incident management

Releasing does not end the lifecycle; it marks when the system begins collecting **evidence on real data and real behavior**.

### 40.1. Golden signals and business signals

Track:

- Submission request latency p50/p95/p99.
- Error rates by class and HTTP status.
- Traffic, concurrency, and DB/queue saturation.
- Submissions actually committed per policy.
- Failed receipt lookups.
- Duplicate requests/conflicts and retry frequency.
- Outbox event processing lag.

### 40.2. Distinguishing symptoms from causes

Rising `500` responses on `POST` submissions might stem from a full DB connection pool, a broken migration, or an unresponsive auth provider. Alerts should **identify learner impact**; investigation uses traces, logs, and metrics to locate root causes.

### 40.3. Concise incident workflow

1. Assess impact severity, scope, and start time.
2. Assign incident commander and communication channels.
3. Mitigate: roll back, disable flags, or fail over per approved playbooks.
4. Check integrity: committed submissions, duplicates, outbox backlogs.
5. Restore normal service and monitor recovery.
6. Record timeline, findings, contributing factors, and preventive actions.

### 40.4. Postmortems

Useful postmortems focus on **system conditions, detection gaps, decisions, and concrete improvements**, rather than scapegoating an individual. They produce action items with owners, priorities, and verification criteria.

### 40.5. Service recovery vs. data recovery

Rolling back code may stop API errors, yet duplicated, missing, or unreceipted submissions still need **reconciliation**. Never declare an incident fully resolved while business data remains unreconciled.

## 41. Software maintenance: four common categories

**Maintenance** is not simply "fixing bugs"—it covers all work keeping software useful, safe, and modifiable post-delivery.

| Maintenance type | Practical definition | Learning platform example |
| --- | --- | --- |
| **Corrective** | Fix discovered defects | Fixing retries creating duplicate submissions |
| **Adaptive** | Adapt when environment or external dependencies change | Upgrading DB drivers or updating partner APIs |
| **Perfective** | Improve performance, UX, or features to meet needs | Optimizing submission history and teacher filters |
| **Preventive** | Lower future defect risk, improve durability/modifiability | Adding concurrency tests, untangling coupled modules |

### 41.1. Corrective example

Learners retry after timeouts and end up with two submissions. The team fixes **idempotency constraints**, adds concurrency tests, and cleans up duplicates. Adding a UI check alone is insufficient because requests can arrive from multiple clients or older versions.

### 41.2. Adaptive example

A file-storage provider changes its API or TLS certificates/infra configs evolve. The team updates the client and contract tests even though the product requirement "upload file" stayed unchanged.

### 41.3. Perfective example

Teachers want to filter "late submissions" and load statistics faster. The team optimizes queries/indexes and UI based on feedback and metrics. That is not necessarily an old bug; it adds value.

### 41.4. Preventive example

Splitting a 400-line function into clear policy and transaction functions and adding tests before major new features arrive. Not every refactor delivers preventive value: weigh effort against risk of breaking behavior.

### 41.5. Lifecycle costs

Initial build effort is often only a fraction of total cost. **Incident investigation, requirement changes, dependency upgrades, data tuning, and user support** can dominate effort across years.

## 42. Technical debt and controlled refactoring

**Technical debt** describes technical shortcuts or omissions that make future changes **more expensive or riskier**. Not every messy snippet is debt, and not all debt warrants immediate repayment.

### 42.1. Sources of debt

- Deliberate temporary workarounds to ship an MVP, deferred afterward.
- Missing tests around critical logic.
- Overly coupled APIs/schemas causing wide change ripples.
- Outdated dependencies, incomplete migrations.
- Uncleaned experiment flags.
- Documentation/runbooks out of sync with production.

### 42.2. Debt carries interest

A shortcut in submission handling forces every grading feature to track five special-case status flags. Every edit costs more time and risks bugs. "Interest" is **extra time and cost on future changes**, not an exact financial figure calculable by formula in every project.

### 42.3. Refactoring vs. adding features

**Refactoring** improves internal structure **while preserving externally observable behavior per contract**. Changing API behavior or submission rules is no longer pure refactoring.

### 42.4. Safe refactoring

1. Clarify accepted behavior and edge cases.
2. Ensure reliable tests cover those behaviors.
3. Change small pieces, keeping commits/diffs readable.
4. Run tests, review, and measure performance where relevant.
5. Monitor post-deploy; avoid mixing large refactors with complex features when avoidable.

### 42.5. Do not chase false abstractions

Two code blocks that look similar yet change under independent business policies may **belong apart**. Conversely, duplicating a deadline rule across seven endpoints invites drift and may deserve consolidation.

### 42.6. Prioritize debt repayment by risk and payoff

Ask: how much does this debt slow frequent work? Does it cause incidents? Does it block upcoming requirements? What are fix costs and regression risks? Not every minor debt outranks bugs actively hurting learners.

## 43. Dependency upgrades and vulnerability patching across the lifecycle

Software relies on libraries, operating systems, runtimes, DBs, proxies, and external services—all with their own **release lifecycles and risks**.

### 43.1. Dependency inventory

Teams need to track major packages/components in use, versions, update sources, and component ownership. A **software bill of materials (SBOM)** helps catalog dependencies within process scope, yet an SBOM alone does not prove software is secure.

### 43.2. Patching is more than bumping versions

When a file-upload library receives a security patch:

1. Read affected scope for your version and code paths.
2. Check API, behavior, and dependency changes.
3. Update lockfiles and rebuild artifacts.
4. Run tests and verify critical behaviors.
5. Deploy per policy, monitor incidents, and confirm risk closure.

### 43.3. Schedule fixes by risk

An internet-exploitable vulnerability demands a different response than an alert inside a test-only dependency unreachable in production. Never prioritize solely by CVE ID or severity score without checking **reachability, exposure, and business impact**.

### 43.4. End-of-life

End-of-life runtimes or frameworks may stop receiving patches. Upgrade plans must budget testing time, backward compatibility, infrastructure, and team readiness—never wait until environments stop running.

### 43.5. Avoid data corruption during upgrades

Switching DB drivers or ORMs can alter transaction, datetime, decimal, and nullable handling. Run integration tests with **representative data cases**, not just pure-logic unit tests.

## 44. Versioning, deprecation, and end-of-life

An active API or feature creates dependents. **Changing or removing it** requires a controlled process.

### 44.1. Communicating changes

For an older endpoint, clarify:

- Which consumers still call it?
- Which changes are compatible vs. breaking?
- Is there a migration/data conversion path?
- When and under what conditions does support end?
- How do we detect remaining active old clients?

### 44.2. Semantic versioning is a convention, not a guarantee

Projects may use `Major.Minor.Patch` to signal public API compatibility. Version numbers help only if the team **genuinely upholds compatibility policies**; not every project follows identical versioning rules.

### 44.3. Deprecation differs from deletion

Marking `deprecated` signals planned retirement and discourages new usage while older clients keep working. Deleting endpoints/schemas breaks unmigrated consumers. Measure usage and provide compatibility windows when appropriate.

### 44.4. Decommissioning

When retiring a service completely:

1. Identify dependent systems and traffic paths.
2. Shut down gradually per policy, monitoring for zero remaining consumers.
3. Archive, migrate, or delete data per retention and privacy policies.
4. Revoke credentials, secrets, DNS/routes, and infrastructure resources.
5. Preserve documentation/audits needed for valid disputes.

Shutting down servers does not mean **all data and permissions have been safely retired**.

## 45. Documentation and knowledge handover

Good documentation helps others understand **how the system works and why non-obvious choices exist**.

### 45.1. Practically valuable documents

| Type | Audience | Key contents |
| --- | --- | --- |
| Product requirements/AC | Product, QA, engineering | Behaviors, scope, edge cases |
| API contract | Frontend, integrators | Request/response, statuses, auth, examples |
| Architecture overview | Engineers, SRE | Components, data flows, failure boundaries |
| ADR | Future engineers | Decisions, options, rationale, trade-offs |
| Runbook | On-call/support | Safe diagnosis and recovery steps |
| Deployment guide | Release/SRE | Artifacts, config, migrations, rollback |
| Security/privacy policy | Engineering/ops | Permissions, secrets, retention, audits |
| User help | Learners, teachers | Usage guides and troubleshooting |

### 45.2. Keep documentation close to change

API contracts linked to PRs/tests stay fresher than forgotten files in shared drives. User help docs may live in formats tailored to readers rather than needing everything inside the code repository.

### 45.3. Prevent documentation drift

If the API starts returning `409` for idempotency conflicts while docs still say `400`, docs become misinformation. Include doc updates in DoD and use contract tests or generated docs where appropriate.

### 45.4. Handover is not dropping a link

When transferring ownership, hand over **responsibility boundaries, risk hotspots, logs/metrics, runbooks, secret/permission ownership, and technical backlog**. Complete code that nobody knows how to troubleshoot in production is **not yet maintainable**.

## 46. Measuring feedback to guide the next cycle

Post-release, teams must ask whether the feature actually helps learners submit **more accurately and reliably**.

### 46.1. Leading and lagging signals

- **Leading:** fraction of users opening the form and reaching confirmation; validation error counts.
- **Lagging:** on-time submission rate, dispute ticket volume, incident resolution time.

Not every leading indicator predicts outcomes. Verify correlations with data and context.

### 46.2. Never treat one aggregate number as truth

A 99.9% overall submission success rate can mask a 10% failure rate among learners on weak networks. Analyze across **appropriate privacy-preserving segments**: device class, network speed, region, submission type, client version.

### 46.3. Collect less data, more meaningfully

You do not need to log assignment text into analytics to measure form submission success. Collect minimal metadata per policy to avoid unnecessary personal-data exposure.

### 46.4. Feedback loop

```mermaid
flowchart LR
    A["Form product hypothesis"] --> B["Ship increment"]
    B --> C["Measure behavior and quality"]
    C --> D["Compare against goals/AC/SLO"]
    D --> E["Fix, expand, or drop"]
    E --> A
```

**Software does not stop changing just because round one passed tests.** Fresh evidence on users, bugs, or environments feeds the next SDLC iteration.

## 47. End-to-end case study: shipping the assignment submission feature

Consider a team building text submission for learners. Follow the entire lifecycle.

### Phase A — Need

**Situation:** learners email submissions, teachers struggle to track the final copy, and learners lack reliable receipts.

**Desired outcome:** cut "never received my work" disputes, provide receipts with ID and confirmation timestamp.

### Phase B — Requirements

**FR:** enrolled learners submit text before deadline and look up receipts.

**NFR:** protect privacy, maintain hypothetical SLO success rate, deduplicate retries, show clear state when commit status is unknown.

**AC:** valid, unenrolled, expired, invalid payload, duplicate, timeout after commit, and receipt lookup cases.

### Phase C — Design

**Architecture:** UI → auth/API → submission service → DB transaction, outbox for notifications.

**Schema:** submission ID primary key, unique request key per learner/assignment scope.

**Rules:** enforce permissions and deadlines per agreed timing/policy; transaction/constraint prevents duplicates.

**ADR:** rationale for DB unique constraint over in-memory deduplication.

### Phase D — Implementation

**Code:** pure domain function `decide_submission`, request handler, repository transaction, explicit status responses.

**Process:** small PRs, focused tests, security and compatibility reviews.

### Phase E — Verification

**Unit:** before/at/after deadline, byte limits, empty text.

**Integration:** DB unique constraints, concurrent retries, rollback/outbox.

**Contract:** `201` responses, error codes, payload conflicts.

**E2E:** log in → submit → receipt → reload → see submission.

**Non-functional:** p95 latency, pre-deadline burst, authorization, DB/email failures.

### Phase F — Release

**Plan:** compatible migration → deploy tested artifact → enable for small cohort → inspect metrics → expand or halt.

**Evidence:** request IDs, committed receipt rate, duplicate count, and rollback procedure.

### Phase G — Operations and maintenance

**Incidents:** if timeouts spike, inspect DB pools, transactions, idempotency store, and receipt state before retrying.

**Improvements:** boost offline support if learners frequently report drops; clarify local drafts vs. server commits.

**Maintenance:** upgrade dependencies, update runbooks, pay down tech debt, audit permissions.

### 47.1. One requirement passing through multiple forms of evidence

| Activity | Artifact | Evidence / question |
| --- | --- | --- |
| Discovery | Lost-receipt problem | Did disputes decrease? |
| Specification | FR/AC | Which errors and edge cases are specified? |
| Design | API/schema/ADR | Can it commit uniquely and be queried back? |
| Implementation | Code, migrations, PRs | Is logic clear and reviewable? |
| Verification | Test reports | Verified at unit, transaction, API, UX layers? |
| Release | Artifacts, rollout | Controlled blast radius and rollback? |
| Operations | Dashboards, runbooks | Are SLOs and data correctness upheld? |
| Maintenance | Backlog, postmortems | What needs fixing and why? |

### 47.2. When requirements change

A month later, teachers want learners to **resubmit before the deadline**. It is not just adding an "Edit" button:

1. Clarify which version is official and how history displays.
2. Update domain model for versions/attempts.
3. Redefine idempotency keys and retry semantics.
4. Check whether API/schema changes stay compatible with older clients.
5. Add concurrency/resubmission and authorization tests.
6. Migrate legacy data, roll out, and monitor reporting impacts.

This illustrates how **a requirement change ripples through design, code, tests, and operations**.

### 47.3. Why not split the SDLC into isolated hand-off boxes?

If requirements are tossed over the wall to designers, designs to coders, and code to QA at the end, conflicts like "allow resubmission" surface far too late. Continuous collaboration catches gaps **early, when changes cost far less**.

## 48. Practice exercises with suggested answers

Try answering before reading the hints. Questions use a **hypothetical learning platform** and do not require changing any real system.

### Exercise 1 — What activities make up the SDLC?

List the main activities from when a team receives the request "online assignment submission" until the feature has operated for a year.

**Answer:** need discovery → requirements/AC → design → implementation/integration → verification/validation → release/operations → maintenance/feedback. Cycles can repeat rather than running linearly once.

### Exercise 2 — Output vs. outcome

The team built the submit button and working API, yet "don't know if my work was received" complaints did not drop. Did the team succeed?

**Answer:** there is technical **output**, but **outcome** is unproven. Check confirmation states, retries, receipts, and test with users.

### Exercise 3 — Overly vague requirement

Is "The system must be fast" verifiable? Rewrite it.

**Answer:** no. One rewrite: "At a hypothetical load of 50 req/s, p95 API confirmation latency for text submission must not exceed 800 ms, measured from full body receipt to response," paired with defined environment and measurement conditions.

### Exercise 4 — Functional vs. non-functional

Classify: "learners view submitted work," "never expose others' work," "p99 below threshold," "teachers grade work."

**Answer:** viewing and grading are functional; security/permissions and p99 are quality attributes. A single feature can carry both **functional and quality requirements**.

### Exercise 5 — Constraint

Is "Must use the existing DB during MVP" a functional requirement or a constraint?

**Answer:** a solution constraint. It bounds design choices rather than directly describing user behavior.

### Exercise 6 — Write a user story

Write a user story for a learner retrieving a just-submitted assignment.

**Hint:** "As a learner, I want to view the receipt and submitted content so I can confirm the system received the right work." Still needs AC and authorization policy.

### Exercise 7 — Acceptance criterion

Write a verifiable AC for late submissions.

**Answer:** "Given an authorized learner and server receipt time greater than or equal to the deadline; When submitting a valid request; Then the system rejects with code `ASSIGNMENT_CLOSED` and creates no submission," per agreed policy.

### Exercise 8 — Why can tests pass yet the product be wrong?

Tests verify only image uploads are accepted, yet learners need PDFs. Is this a verification or validation problem?

**Answer:** verification may match the image-only spec, yet **validation** reveals the spec fails real needs.

### Exercise 9 — MVP

Should authorization be skipped in an MVP to "move faster"?

**Answer:** no. An MVP can trim assignment types or secondary features, never **essential safety constraints** protecting real user data.

### Exercise 10 — Traceability

For the requirement "retries do not create duplicate submissions," what evidence links are needed?

**Answer:** duplicate/conflict ACs; unique key/transaction design; code; integration/concurrency tests; duplicate-attempt metrics; runbook for lost responses post-commit.

### Exercise 11 — Entity vs. value

Are two submissions with identical content but different submission IDs the same entity?

**Answer:** no; each submission has its own identity. Content may match as values without merging two submissions into one.

### Exercise 12 — Invariant

State an invariant for submissions when multiple API instances process requests concurrently.

**Answer:** one `(student_id, assignment_id, request_key)` must never produce two accepted submissions for the same logical request; DB constraints/transactions should enforce this invariant.

### Exercise 13 — Check-then-insert

Two requests both run "SELECT key absent, then INSERT" without a unique constraint. What is the issue?

**Answer:** a **race condition**: both can read "absent" and both insert. Design constraints and transaction/concurrency handling.

### Exercise 14 — Is HTTP 200 enough?

A server returns `200` before DB commit, and the transaction later rolls back. Can that response count as a confirmed submission receipt?

**Answer:** no, if the receipt contract requires **durable commit**. Success confirmation must bind to the actual business milestone.

### Exercise 15 — Why not send email before commit?

A teacher receives a "new submission" email despite a DB rollback. Propose a better design.

**Answer:** write the submission and an outbox event in the same transaction; send email post-commit via a worker; consumers need idempotency since events may redeliver.

### Exercise 16 — UI states

Network drops after the server may have committed, leaving the client without an ACK. Should the UI show "definitely failed" or "unknown"?

**Answer:** **unknown**, offering a lookup/retry action using the request ID/idempotency key; never silently create a second submission.

### Exercise 17 — Deadline boundary

Does `now < deadline` allow submitting at the exact deadline instant?

**Answer:** no. That is a half-open interval where equality is rejected. The rule must be agreed with product and boundary-tested.

### Exercise 18 — Client clock

Why should the phone's displayed clock not decide whether a submission is on time?

**Answer:** users can change clocks, clocks drift, and networks add delay; server/transaction policy must determine receipt time.

### Exercise 19 — UTF-8

Does a 4,096 **byte** limit equal 4,096 Unicode characters?

**Answer:** no. Vietnamese and many other characters span multiple UTF-8 bytes; check using the **exact unit defined by the contract**.

### Exercise 20 — Pure function

Why does passing `now` into `decide_submission` benefit unit tests?

**Answer:** tests can deterministically exercise before/at/after deadline without wall-clock dependence or sleeps.

### Exercise 21 — Unit vs. integration

All unit tests for valid submissions pass. Does that prove the DB prevents duplicates when two workers arrive simultaneously?

**Answer:** no. Transaction and unique constraint tests against an appropriate DB, plus concurrency reasoning, are required.

### Exercise 22 — Contract tests

Backend renames `submission_id` to `submissionId` while frontend has not updated. Which checks catch this?

**Answer:** API contract/consumer tests and E2E; backend unit tests alone may still pass.

### Exercise 23 — E2E

Outline a minimal E2E journey verifying submission.

**Answer:** log in → open assignment → enter content → submit → see receipt → reload → find exact submission.

### Exercise 24 — Accessibility

A button indicates status solely via green/red color with no labels or screen-reader announcements. Is it usable for everyone?

**Answer:** no. Provide non-color indicators, labels, focus behavior, and status announcements accessible to assistive technology.

### Exercise 25 — Performance testing

A benchmark shows 1,000 req/s on the API, yet 25% return `500`. Did it meet a successful throughput target?

**Answer:** no. Measure **goodput/contract-compliant success**, latency, and errors—not raw processed requests.

### Exercise 26 — SLO

A `99.9%` success-rate SLO covers `100,000` valid requests in a window. Under a request-counting model, what is the error budget?

**Answer:** `0.1%` = **100 unsuccessful requests**. Calculations must define exact scope and counted request types.

### Exercise 27 — Test coverage

Does 100% line coverage prove zero bugs remain?

**Answer:** no. Executing a line does not mean every logical path, invariant, race, permission, or real user need was verified.

### Exercise 28 — Flaky tests

An E2E test occasionally fails when waiting a fixed 2 seconds for a button. How to improve?

**Answer:** wait for a **specific condition** with an appropriate timeout, isolate test data/environment, and diagnose the cause—do not simply lengthen sleeps and retry blindly.

### Exercise 29 — Code review

A reviewer spots an endpoint with authentication that skips checking submission ownership. What bug class is this?

**Answer:** **authorization**/object-level access control, not authentication. Fix the policy and add negative tests.

### Exercise 30 — CI/CD

A pipeline runs tests and builds artifacts, yet production deployment needs manual sign-off. Can that be continuous delivery?

**Answer:** yes. **Continuous delivery** keeps software releasable via automated processes while permitting manual deployment gates. **Continuous deployment** promotes passing changes automatically per policy.

### Exercise 31 — Deploy vs. release

Large-file upload code is in production behind a feature flag enabled only for staff. Is it deployed? Released to all learners?

**Answer:** code is deployed, **not yet generally released**.

### Exercise 32 — Canary

Why not declare safety after 5 minutes of canary with 5 successful requests?

**Answer:** too small a sample misses rare bugs, peak loads, and diverse device/region segments. Rely on risk, representative traffic, and sound statistical evidence.

### Exercise 33 — Migration rollback

A new release dropped a DB column holding old data. Does rolling back code restore that data?

**Answer:** no. Dropped data may need backups/restores or forward fixes, requiring advance recovery planning.

### Exercise 34 — Expand–contract

Why add new columns and migrate consumers before dropping old columns in rolling deployments?

**Answer:** multiple app versions run concurrently; immediate drops break older instances. Expand–migrate–contract supports verified step-by-step transition.

### Exercise 35 — Feature flags and permissions

If the UI hides "Submit" with a flag while the API still accepts direct calls, does the flag protect the business rule?

**Answer:** no. The API must enforce permissions and deadline policies; feature flags never replace authorization.

### Exercise 36 — Observability

A submission hangs. Which three signal types help locate the cause?

**Answer:** metrics (errors/latency/queues), logs carrying request IDs, and traces spanning API–DB–workers; correlate with business receipt/commit state.

### Exercise 37 — Corrective vs. adaptive maintenance

What category is fixing a retry duplicate bug? Updating a DB driver because the old version hit end-of-life?

**Answer:** duplicate bug is **corrective**; updating the driver for environmental changes is **adaptive**. One task can serve multiple goals, though primary motivation should be noted.

### Exercise 38 — Perfective vs. preventive

Making the teacher filter screen faster? Adding concurrency tests to curb future bugs?

**Answer:** improving UX/performance is usually **perfective**; reducing future failure risk is **preventive**.

### Exercise 39 — Technical debt

One long function mixes HTTP, SQL, deadline rules, and sending emails. Why might this be debt?

**Answer:** high coupling causes one policy change to touch many concerns, impeding testing and edits. Refactor by responsibility when payoff/risk justifies it, protecting external contracts with tests.

### Exercise 40 — Refactoring

A PR labeled "refactor only" changes the conflict response status from `409` to `200`. Is it still pure refactoring?

**Answer:** no. That is an **API behavioral change**, requiring requirement/contract/test updates and compatibility planning.

### Exercise 41 — Dependency updates

A dependency version bumps and unit tests stay green. Can DB integration tests be skipped?

**Answer:** no if the change can affect encoding, transactions, datetimes, or driver behavior. Test proportionally to **real dependency risk**.

### Exercise 42 — Decommissioning

Is shutting down the server of a retired service enough for safe end-of-life?

**Answer:** no. Handle consumers, data/retention, secrets/permissions, routes/DNS, backups, and documentation/audits.

### Exercise 43 — Handover

Another team takes over operating the submission feature. Beyond the repository, what do they need?

**Hint:** API/schema/ADRs, runbooks, dashboards/alerts, on-call ownership, deploy/rollback docs, known risks, tech debt backlog, and proper access permissions.

### Exercise 44 — Case study: requirement change

Teachers want to allow resubmission before the deadline. List at least four lifecycle areas needing updates.

**Answer:** requirements/AC; domain/version model; schema/API/idempotency; UI/backend code; tests; migrations; rollout; monitoring and documentation.

### Exercise 45 — Feedback loop

Submission works technically, yet "didn't get a receipt" tickets keep rising. What should the team do?

**Hint:** check success metric definitions, segment data by version/device/network, observe users, inspect `UNKNOWN` state and lookup UX, ship a targeted fix increment, and re-measure outcomes.

## 49. Common misconceptions about the software lifecycle

| Inaccurate claim | Why it is wrong or incomplete | Better perspective |
| --- | --- | --- |
| "Writing the code finishes the project" | Lacks testing, release, and operational evidence | Code complete differs from released/validated |
| "Complete upfront requirements never change" | Contexts and users evolve | Manage change with traceability |
| "Agile means no documentation" | Missing contracts misalign teams | Just-enough documentation kept up to date |
| "Waterfall forbids ever looking back" | Feedback and rework still happen | Understand organizational phase gates and costs |
| "Microservices are always more modern than monoliths" | Adds network/ops/distributed failure modes | Pick boundaries based on real needs |
| "Unit tests pass so DB has no races" | Mocks/unit tests do not verify real transactions | Integration tests + invariants/constraints |
| "100% coverage means zero bugs" | Coverage does not check requirement validity | Pick tests by risk and behavior |
| "Test automation replaces usability testing" | Machines cannot judge human comprehension | Pair verification with validation |
| "HTTP 200 means business work committed" | Handlers can respond before DB commit | Tie success to the business contract |
| "Logged in means allowed to view any submission" | Authentication differs from authorization | Enforce object-level permissions |
| "Retrying just means resending the request" | Timeouts post-commit cause duplicate side effects | Idempotency and status lookup |
| "Green CI means learners got value" | CI only verifies pipeline scope | Release and measure outcomes separately |
| "Deploy equals release" | Flags can keep features disabled | Separate deploy from release |
| "Code rollback automatically rolls back data" | Migrations/side effects may be irreversible | Compatibility and data recovery plans |
| "Maintenance is just bug fixing" | Includes adaptive, perfective, preventive | Manage total lifecycle cost |
| "Refactoring needs no tests" | Structural edits can unintentionally alter behavior | Guard contracts with tests |
| "Log as much user data as possible" | Elevates privacy/secret exposure risk | Practice data minimization |
| "Ultra-terse code is always maintainable" | Over-compression and early abstraction obscure intent | Optimize clarity, cohesion, and modifiability |
| "SLOs must be 100% error-free" | Ignores trade-offs, cost, and failure models | SLOs have scopes, windows, and error budgets |
| "A good plan needs no real-world feedback" | Initial assumptions may be wrong | Iterate and improve from data |

### 49.1. "Correct" has multiple layers

A feature can be:

1. **Syntactically correct**, able to build.
2. **Logically correct** for several unit-test inputs.
3. **Contract-correct** across DB/API/workers.
4. **Requirement-correct** including boundary cases.
5. **User-need-correct** and actually usable.
6. **Operationally correct over time** under load, faults, change, and security threats.

Never use lower-layer proof to assume every higher layer is automatically proven.

## 50. Practical checklist across the entire lifecycle

### 50.1. Discovery and requirements

1. **Problem:** identified real users, context, and pain points?
2. **Outcome:** defined user/business value metrics rather than counting features?
3. **Stakeholders:** consulted users, ops, security, and impacted groups?
4. **Functional:** specified primary flows and error paths clearly?
5. **Quality attributes:** scoped/measurable conditions for latency, availability, accessibility, privacy, security?
6. **Constraints:** separated tech, legal, budget, and deadline limits from requirements?
7. **Acceptance criteria:** included Given–When–Then scenarios or concrete examples?
8. **Edge cases:** considered timeouts, duplicates, concurrency, empty data, deadlines?
9. **Scope/MVP:** know what is must-have, deferrable, and non-negotiable for safety?
10. **Traceability:** requirements have IDs linked to design, tests, and monitoring?

### 50.2. Design

11. **Domain:** entities, state transitions, and business invariants clear?
12. **Boundaries:** clear responsibilities across UI, API, application service, repository, workers?
13. **Data:** appropriate PK/FK/unique keys, indexes, constraints, and data lifecycle?
14. **Transactions:** analyzed commit points, retries, isolation, and race conditions?
15. **API:** contracted requests, responses, error codes, and versioning?
16. **Security:** identity, object-level authorization, validation, and threat model?
17. **Privacy:** no storing/returning/logging user data beyond stated purpose?
18. **Availability:** appropriate behavior on dependency failure/failover?
19. **Observability:** planned metrics, request IDs, and runbooks?
20. **Trade-offs:** ADRs for major decisions with context and rationale?
21. **Maintainability:** avoided unjustified coupling or speculative abstractions?

### 50.3. Implementation and integration

22. **Code clarity:** domain logic clearly named and separated from needed side effects?
23. **Determinism:** testable code accepts clock/random/IO at clean boundaries?
24. **Error handling:** API separates retryable, conflict, and permanent errors?
25. **Idempotency:** repeated requests avoid unintended duplicate side effects?
26. **Concurrency:** invariants protected at appropriate data stores/protocols?
27. **Input:** consistent UTF-8, byte limits, formats, and data types?
28. **Secrets:** no committing or logging production credentials, tokens, or private keys?
29. **Dependencies:** versions, sources, and patching policies managed?
30. **Review:** small, reasoned diffs inspected for correctness and impact?
31. **Build:** artifacts carry version/commit and traceable provenance?

### 50.4. Verification

32. **Unit:** domain rules and logic boundaries tested?
33. **Integration:** DB constraints, migrations, transactions, and auth tested in suitable environments?
34. **Contract:** checked API producer/consumer breaking changes?
35. **E2E:** end-to-end evidence for critical user journeys?
36. **Negative cases:** unauthorized, invalid payload, late, duplicate, timeout?
37. **Concurrency tests:** exercised concurrent requests and worker failover?
38. **Non-functional:** evaluated performance/load/security/accessibility?
39. **Test reliability:** isolated test data and environments, minimal flakiness?
40. **Verification vs. validation:** reviewed both specs and real user needs?
41. **Test evidence:** results bound to exact artifact/commit and environment?

### 50.5. Release and operations

42. **CI/CD:** pipeline enforces verification gates and proper permissions?
43. **Migration:** schema/data compatible across coexisting versions?
44. **Rollout:** canary/ring/flag/blue-green matched to risk level?
45. **Rollback:** planned handling for code, data, and irreversible side effects?
46. **SLO:** defined business success, latency, and measurement windows?
47. **Observability:** logs, metrics, traces, and audits free of secrets?
48. **Alerts:** tied to user impact with accountable responders?
49. **Runbook:** clear steps to trace/recover receipts on timeout?
50. **Incidents:** coordination, timelines, postmortems, and action items?
51. **Support:** staff have sufficient trace data without over-privileged access?

### 50.6. Maintenance and evolution

52. **Maintenance types:** categorized and prioritized corrective/adaptive/perfective/preventive work?
53. **Technical debt:** impact-ranked backlog rather than "ugly code" notes?
54. **Refactoring:** preserved contract behavior with test coverage?
55. **Deprecation:** planned support windows for legacy clients, data, and migrations?
56. **Dependencies:** tracked EOLs, security patches, and toolchain upgrades?
57. **Documentation:** updated APIs, ADRs, runbooks, and user help alongside changes?
58. **Ownership:** clear owners for services, dashboards, secrets, and incident response?
59. **Feedback:** measured outcomes across relevant user segments?
60. **Next iteration:** fed product feedback into new requirements and tests?
61. **Decommissioning:** cleaned up data, permissions, backups, and infrastructure upon retirement?

## 51. Summary: the lifecycle is a chain of contracts and feedback

A seemingly small request like **"learners submit assignments online"** triggers many decisions: who may submit, when submission is permitted, at what point a request counts as confirmed, how data persists, whether retries create duplicates, what teachers see, and how the system behaves when servers or DBs fail.

The software development lifecycle walks teams through those decisions systematically:

1. **Requirements** define the problem, scope, behaviors, and target qualities.
2. **Design** establishes boundaries, data, APIs, invariants, and reasoned trade-offs.
3. **Implementation** turns designs into readable, reviewable, version-controlled, integrated code.
4. **Verification** builds evidence across logic, contracts, integrations, and UX, separating building to spec from solving real needs.
5. **Release and operations** deliver changes safely, measurably, and with recovery paths.
6. **Maintenance** fixes defects, adapts, improves, and prevents risks, feeding fresh learning back into requirements.

No single technology or management methodology guarantees success. Waterfall, iterative/incremental, Agile, DevOps, monoliths, and microservices each carry **contexts and trade-offs**. What makes a system trustworthy is **traceability from goals to evidence**, protecting vital constraints, and learning continuously from reality.

**Takeaway:** **requirements answer "what must it do"; design answers "how do components and data coordinate"; implementation turns decisions into code; verification tells what evidence supports correctness; operations shows how the system behaves in reality; maintenance keeps it useful as the world changes**. A good product does not merely **run today**—it is **understandable, verifiable, safe to release, and modifiable tomorrow**.
