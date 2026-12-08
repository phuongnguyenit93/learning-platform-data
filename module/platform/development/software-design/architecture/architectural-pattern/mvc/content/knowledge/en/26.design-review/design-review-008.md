# Challenge Questions for Change Requests

Evaluating an MVC design is not just checking whether the Controller is short or the View has minimal logic. A design must be examined in the context of a new change request: which behaviors does this change alter, which boundaries does it cross, how does it affect data and access control, does it break existing contracts, and how will the team prove correctness?

A change request can look tiny in the UI yet cut deeply into the domain. For example, adding a "Reserve" button to a book page can bring in reservation states, fair queues, pickup deadlines, notifications, concurrency locks, and staff permissions. If you edit only the View and Controller, the UI may display the button properly while failing when two readers reserve the same title concurrently.

This lesson provides a set of challenge questions for reviewing changes in **Model–View–Controller** applications. The reviewer traces requests from the route through Controller, Application Service, Domain Model, persistence, and View; examining data contracts, forms, errors, security, performance, testing, and operations. The goal is to uncover unverified assumptions, overlooked risks, and required evidence before approving a design.

## 1. What questions does a design review answer?

A good design review answers four questions:

1. **Correctness:** Does the design fulfill all desired behaviors and edge cases?
2. **Proper boundaries:** Are responsibilities placed at the layer with sufficient context and authority?
3. **Safety under change:** Are existing contracts, legacy data, access controls, and current flows protected?
4. **Verifiability and operability:** Does the team have suitable tests, logs, metrics, migrations, and rollout plans?

MVC is a way of organizing interaction handling, state/business logic, and presentation. Real applications commonly add application services, repositories, DTOs, policies, and infrastructure. Reviews should not force every project to use the exact same layer count; focus on whether responsibilities and dependencies are clear.

| Component | Responsibility questions |
|---|---|
| Route/Router | Do URL and HTTP method map cleanly to the operation? |
| Controller | Does it convert HTTP input, call the use case, and pick the response? |
| Form/Input Model | Does it accept only fields the client is allowed to send? |
| Application Service | Does it orchestrate the use case, transaction, and needed dependencies? |
| Domain Model | Does it protect business state and invariants? |
| Repository/Infrastructure | Does it handle queries, storage, locks, and persistence mappings properly? |
| Presentation Model/ViewModel | Does it supply prepared data for the View? |
| View/Template | Does it focus on presentation and submitting interactions per contract? |

Not every operation needs a dedicated service class, presenter, or repository. The review question is whether an abstraction guards a meaningful boundary or merely forwards calls.

## 2. Start by clarifying the change request

Before reading code, translate the request into verifiable behaviors. A statement like "add book reservation" leaves many decisions open.

Ask:

- Who are the actors: reader, librarian, admin, or background system?
- Where do actors initiate the action: HTML page, API, batch job, or message consumer?
- What are the preconditions before the operation?
- How are success and failure outcomes observed?
- Are there new states, state transitions, or data fields?
- Are there rules around timing, ordering, limits, or uniqueness?
- Which existing behaviors must keep working?
- Does the change affect historical data or active clients?
- What are the target volume, latency, availability, and consistency levels?
- Which assumptions require confirmation from a product owner or domain expert?

### 2.1. Breaking requirements into acceptance criteria

Example requirement: "Readers can reserve a title when no copies are available."

This can be broken down into criteria:

- Only logged-in, active readers may place a reservation.
- Only titles permitted for circulation can be reserved.
- A reader cannot hold two pending reservations for the same title.
- When a copy is returned, the system allocates it in queue order.
- Allocated reservations have a pickup deadline.
- Readers can cancel a reservation while in an eligible state.
- Notifications must not be sent if the allocation transaction fails.
- Two concurrent requests must never allocate the same copy twice.

Criteria must specify boundary conditions. Does a "48-hour pickup deadline" start when the copy is allocated, when the notification is sent, or at end of business day? If it expires right as a request arrives, which timezone governs? Questions like these prevent each layer from interpreting rules differently.

### 2.2. Distinguishing functional from quality requirements

| Category | Example questions |
|---|---|
| Functional | Who can reserve, cancel, or pick up books? |
| Consistency | If two requests contend for one copy, which outcome is valid? |
| Performance | How fast must the list page load with a large queue? |
| Security | Can users view or cancel someone else's reservation? |
| Compatibility | Do existing APIs/clients continue working? |
| Operability | Can stuck queues or failed notifications be monitored? |
| Resilience | What if a worker crashes after allocating but before notifying? |

Do not let quality requirements surface for the first time in production. They shape transactions, indexes, queues, and API contracts from the start.

## 3. Tracing the change's path through MVC

For each requirement, trace the path from entry point to outcome. A typical web flow:

~~~mermaid
flowchart TD
    A["Browser / API client"] --> B["Route + HTTP method"]
    B --> C["Authentication + endpoint policy"]
    C --> D["Controller"]
    D --> E["Bind + validate input contract"]
    E --> F["Application use case"]
    F --> G["Domain rules and state transition"]
    G --> H["Repository / transaction"]
    H --> I["Application result"]
    I --> J["Presentation mapper"]
    J --> K["ViewModel / Response DTO"]
    K --> L["HTML / JSON / redirect"]
~~~

At each step, ask:

- Which route does the new request hit? Does the HTTP method fit the action?
- Where do authentication and authorization occur?
- Which type is input bound into?
- Which validations run before the use case, and which belong to business rules?
- Does the Controller call a repository directly or an application boundary?
- Where are state invariants protected?
- Where do transactions start and end?
- How is the result transformed into a ViewModel or Response DTO?
- How do errors travel to the user and logs?

The diagram shows endpoint-level authentication and policy before the action executes. Permissions on a specific resource often must be verified once the application knows the resource ID and use-case context; reviews must verify that check exists in the appropriate application/domain boundary.

### 3.1. Signs a change is placed in the wrong layer

| Sign | Challenge question |
|---|---|
| Controller adds multiple business conditional branches | Are these shared use-case/domain rules needed across callers? |
| Template decides permitted state transitions | Does the server re-verify when requests are sent directly? |
| Entity is bound directly from a form | Can clients submit extra internal properties? |
| Model calls HTTP or reads request context | Is the domain becoming coupled to web protocols? |
| Repository sends emails or notifications | Are side effects properly tied to transactions and retries? |
| Multiple Controllers duplicate the same rule | Should there be a shared use case or policy? |
| ViewModel is persisted as domain state | Is presentation data being mistaken for source-of-truth data? |

A single sign does not automatically prove a bad design. Check frequency, complexity, reusability, and maintenance cost before demanding extra layers.

## 4. Questions on responsibilities and boundaries

### 4.1. Controller and application boundaries

- Is the Controller coordinating HTTP or deciding business rules?
- Do multiple endpoints invoke the same use case?
- Is the same operation invoked from web, API, jobs, or message handlers?
- If multiple callers exist, where does shared logic live?
- Does the Controller know unnecessary ORM or transaction details?
- Can the use case be tested without starting an MVC context?
- Does the Controller handle redirects, status codes, and response types properly?

For example, if both HTML pages and a REST API allow borrowing books, two Controllers can keep separate Form/Request DTOs while calling the same use case. If borrowing rules live in one Controller, the new API endpoint could accidentally skip book-limit checks.

### 4.2. Domain Model and business rules

- Does the change introduce new states or state transitions?
- Which invariants must always hold after every operation?
- Must the rule apply when data changes via a job or another API?
- Does the domain object hold enough information to enforce the rule?
- What time, currency, calendar, or timezone rules apply?
- Is a policy/domain service needed to express the rule?
- Are display logic, HTTP, or persistence details creeping into the domain?

Not every condition belongs inside an entity. Rules spanning multiple aggregates can belong in a domain service or application service. Reviews must locate the authoritative enforcement point rather than forcing a single class layout.

### 4.3. View and Presentation Model

- Does the View receive the exact data needed for rendering?
- Is formatting logic, display-permission logic, or querying placed in templates?
- Does the ViewModel contain sensitive data or fields not meant for disclosure?
- Is display state derived from source data or stored redundantly?
- Do labels, dates, and numbers depend on locale/timezone?
- If UI layout changes, do domain entities or request contracts have to change?
- Are error and empty states represented clearly?

Hiding buttons in the View improves UX only. It never replaces server-side authorization.

## 5. Questions on data contracts

Each data direction has its own purpose and lifecycle. During review, verify whether Form/Input DTOs, Commands, Domain Models, Query DTOs, Presentation Models, and API Response DTOs are being conflated.

### 5.1. Input contracts

- Exactly which fields is the client allowed to send?
- Is input bound directly onto a JPA/ORM entity?
- Which fields must be server-determined, such as ownerId, role, tenantId, or createdAt?
- Are optional, nullable, and defaulted fields distinguished?
- Do date/time fields have clear timezone semantics?
- How are unknown enum values or extra fields handled?
- Does validation cap length, range, format, and payload size?
- Is there any mass-assignment/overposting risk?

Input Models should express write permissions for an operation. Never add a field to a form merely because the entity has that attribute.

### 5.2. Output contracts

- Does the response return entities directly?
- Does the ViewModel/DTO include every needed field and only fields permitted for disclosure?
- Will field changes break older clients?
- Are absent values, empty values, and defaults distinguished?
- Are pagination, sorting, and filtering deterministic?
- Does the API need versioning or a compatibility window?
- Do errors carry stable codes for client handling?

### 5.3. Contracts across layers

Example change adding a pickup date to a loan:

| Contract | Question |
|---|---|
| Form Model | Does the user enter the pickup date or does the server set it? |
| Application Command | Must actor, branch, or policy context be passed? |
| Domain Model | Does pickup date affect state transitions? |
| Persistence | Is the new column nullable or does old data need backfilling? |
| Query DTO | Does the history page need the pickup date? |
| ViewModel | Which locale/timezone formats the date? |
| API Response | Can legacy clients safely ignore the new field? |

A change does not necessarily require creating new classes at every layer. Split only when contracts, ownership, lifecycles, or usage differ.

## 6. Questions on state and lifecycles

New requirements frequently add a state, action, or exception to an existing workflow. Before editing an enum or adding a boolean, map out the state machine.

Ask:

- What are the existing states?
- Does the new state carry independent business meaning?
- Which transitions are valid from and to which states?
- Which actor may perform each transition?
- What are pre- and post-conditions for transitions?
- Are there terminal states or reversible states?
- Are there timeouts, expirations, or scheduled transitions?
- If a task retries, is the transition idempotent?
- Is history recorded to explain who changed state and when?
- Do existing flows assume only the old states exist?

Example loan state flow:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> RETURNED: Return book
    ACTIVE --> OVERDUE: Overdue
    OVERDUE --> RETURNED: Return book
    RETURNED --> [*]
~~~

If adding a LOST status, ask whether the loan becomes LOST or the book copy becomes LOST. Those are two different concepts. Place state on the object whose lifecycle it belongs to.

Avoid independent boolean flags if they permit invalid combinations. For example, what would isBorrowed=true and isLost=true mean? An enum or state machine usually expresses mutually exclusive states much more clearly.

## 7. Questions on security and access control

Every new requirement must be examined for identity, permissions, and data scope.

- Who is allowed to call the endpoint?
- Does the user have permission on the specific resource ID submitted?
- Are permissions enforced per use case or only by hiding buttons?
- Can URL, form, or query IDs be swapped to read others' data?
- Are tenant/branch/owner boundaries enforced in queries?
- Does a new role alter permissions of existing actors?
- Does sensitive data appear in ViewModels, JSON, error messages, or logs?
- Do session-cookie forms have CSRF protection?
- Is user-entered content output-encoded when rendered?
- Are rate limits, upload sizes, or attempt limits enforced?
- Do audit logs capture actor, target, action, and outcome without leaking secrets?

### 7.1. Distinguishing authentication and authorization

Authentication identifies who is calling. Authorization decides whether that caller may act on a specific resource.

For instance, a librarian may create loans for readers at their own branch. Checking only the LIBRARIAN role may be insufficient; branch scope, reader status, and copy availability also matter. Access permissions must be verified on the server for each operation.

### 7.2. Commonly overlooked risks

| Risk | Review question |
|---|---|
| IDOR | Does changing loanId in the URL reveal another user's loan? |
| Mass assignment | Does sending extra ownerId or status overwrite data? |
| CSRF | Are POSTs protected when using session cookies? |
| XSS | Are user-entered book titles or notes output-encoded? |
| Privilege escalation | Does a new role grant broader access than intended? |
| Tenant leakage | Do queries filter properly by tenant/branch? |
| Log exposure | Are tokens, cookies, or personal data written to logs? |

## 8. Questions on data, transactions, and migrations

A change can impact schemas, legacy data, queries, and consistency.

- Are there new tables, columns, or relationships?
- Are types, nullability, enums, or constraints changing?
- How is existing data migrated or backfilled?
- Can old and new application versions run concurrently during rollout?
- Will migrations lock large tables or run slowly?
- Are indexes present for new queries?
- Are there N+1 queries or full table scans?
- Which changes are wrapped in a transaction?
- If the final step fails, what must roll back?
- Are there external side effects outside the transaction such as email, SMS, or brokers?
- Are outbox, idempotency keys, or retry policies needed?
- Are there backup/restore and schema rollback plans?

### 8.1. Expand/contract for schema changes

When multiple application versions run simultaneously during deployment, breaking migrations can crash the older version.

A common strategy:

1. **Expand:** add new columns or tables compatibly; do not drop old structures yet.
2. **Deploy:** ship code reading/writing compatibly with both old and new schemas.
3. **Backfill:** migrate old data in retryable batches.
4. **Switch:** shift reads to new fields and verify.
5. **Contract:** drop old fields/structures only after old versions and consumers are gone.

Not every migration needs all five phases. Small changes with controlled downtime can be simpler. Base reviews on the real deployment strategy.

### 8.2. Transactions and side effects

If a use case updates the database and immediately sends an email mid-transaction, the email may go out even if the transaction rolls back. If sent before commit, recipients can be notified of an operation that never persisted.

Ask:

- Must notifications be delivered exactly-once or at-least-once?
- Can they be sent after commit?
- If a worker retries, will it send duplicates?
- Is a transactional outbox needed to save events in the same transaction?
- Are consumers idempotent?
- Are there dead-letter queues and replay mechanisms?

A transactional outbox is an option when database writes must stay atomic with intent to publish events. It does not automatically guarantee once-only consumer processing; consumers still need safe deduplication.

## 9. Questions on errors and HTTP contracts

New changes usually introduce new failure paths. Check where errors are caught and how they are surfaced.

| Error type | Example | Review question |
|---|---|---|
| Binding | Malformed UUID | Are field errors pinpointed and safe input preserved? |
| Input validation | Blank title | Which error contract do form/API follow? |
| Business rule | Copy unavailable | Are error codes and messages appropriate? |
| Authorization | No permission on loan | Does the response stay safe without leaking existence? |
| Not found | Book does not exist | Is it consistent with resource-hiding policy? |
| Conflict | State already changed | Are status codes and retry guidance clear? |
| Infrastructure | Database timeout | Are internal logs/traces captured and responses safe? |

Ask further:

- Should HTML forms re-render or redirect?
- Is Post/Redirect/Get used to prevent duplicate submits on refresh?
- Do validation errors retain user-entered values?
- Is auxiliary page data reloaded when rendering errors?
- Do API errors follow a stable schema such as Problem Details or error DTOs?
- Can retries cause duplicate operations?
- Which exceptions count as expected business errors vs. system faults?
- Are stack traces and SQL kept out of responses?

Do not catch all exceptions into a single generic response. Known business errors should be mapped explicitly; unexpected errors should be logged and handled at a shared error boundary.

## 10. Questions on performance and scalability

A change can degrade page latency even with very few added lines of code.

- Do new queries need indexes?
- Do Controllers or Views introduce N+1 queries?
- Are full lists loaded instead of paginated?
- Are filtering/sorting executed in the database or in memory?
- Does Page Model/Response DTO size grow significantly?
- What data can be cached and which events invalidate it?
- Are caches partitioned by user/tenant?
- Do expensive endpoints need rate limits?
- Should long-running tasks move to background jobs?
- Are locks held too long inside transactions?
- Are metrics in place to detect lock waits, timeouts, and queue backlogs?

When adding multi-criteria book search, inspect query plans against realistically sized data. A query that feels instant on dozens of rows can crawl on millions.

If shifting work to async, clarify immediate responses, job states, polling/callbacks, retries, and how users learn whether jobs succeeded or failed.

## 11. Questions on testing and evidence

A design review should not stop at "tests exist." Ask which tests prove which boundaries.

| Scope | Evidence to inspect |
|---|---|
| Domain unit tests | Invariants and valid/invalid state transitions |
| Application tests | Use-case orchestration, transaction boundaries, and error paths |
| Controller/MVC tests | Routing, binding, validation, principals, redirects/responses |
| View tests | Key rendered data and UI states |
| Repository integration tests | Queries, mappings, constraints, and locks against real database |
| Security tests | No cross-user/cross-tenant access; CSRF and roles |
| Concurrency tests | Contending requests preserve invariants |
| Contract tests | Client and API compatibility |
| Migration tests | New schema and legacy data backfill |
| End-to-end tests | Critical paths from request to observable outcome |

Ask:

- Do tests verify behavior or only mock invocations?
- Are legacy data cases tested?
- Are unauthorized actors tested?
- Are retries and duplicate requests tested?
- Do transaction tests accidentally run inside an outer test transaction?
- Do concurrency tests run on a production-like database?
- Are migrations tested from the currently deployed schema version?
- Are regression tests run for affected existing endpoints and Views?

Not every internal detail needs testing. Prioritize public behavior, invariants, contracts, and risky boundaries.

## 12. Questions on deployment and operations

A design is incomplete if the team does not know how to deploy, monitor, and recover from incidents.

- Does the change need a feature flag?
- Can code deploy before schema or vice versa?
- Is gradual rollout by tenant, branch, or user group needed?
- Which metrics show the feature is healthy?
- Do logs carry correlation IDs for tracing?
- Are alerts configured for critical errors or backlogs?
- Can the feature be turned off without corrupting created data?
- If the application rolls back, does the schema remain compatible?
- Can older app versions read data written in the new format?
- Are runbooks ready for migration, queue, or transaction failures?

Feature flags help with progressive rollouts or quick shutoffs. However, flags do not replace compatible migrations and should not live forever without an owner and cleanup plan.

## 13. Sample review scenario: adding a book reservation queue

Consider this requirement:

> When all copies of a title are on loan, readers may place a reservation. When a copy is returned, the system allocates it to the reader at the head of the queue. The recipient has 48 hours to pick it up.

A review must look beyond adding a button and a Reservation table.

### 13.1. Clarifying questions before designing

- Is the queue per title, per edition, per branch, or per copy?
- Can readers reserve if a copy is still available at another branch?
- Is there a limit on pending reservations per reader?
- Can a reader hold multiple requests for the same title?
- Can staff place reservations on behalf of readers?
- Is queue order strictly FIFO by creation time or prioritized by reader tier?
- Does the 48-hour window start at allocation or when the notification succeeds?
- If the head reader misses pickup, how does allocation advance to the next person?
- Can readers cancel after a copy has been allocated?
- Do holidays or closed days adjust deadlines?

Until these are answered, schemas and state machines rest on guesswork.

### 13.2. Questions on domain and state machine

A Reservation might have these states:

~~~mermaid
stateDiagram-v2
    [*] --> WAITING
    WAITING --> READY_FOR_PICKUP: Copy allocated
    WAITING --> CANCELLED: Reader cancels
    READY_FOR_PICKUP --> FULFILLED: Book picked up
    READY_FOR_PICKUP --> EXPIRED: Deadline expired
    READY_FOR_PICKUP --> CANCELLED: Cancelled per policy
    FULFILLED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

Questions:

- Does READY_FOR_PICKUP hold a specific copyId?
- When allocated, what state does BookCopy transition to?
- Are Reservation and Loan created together, or is Loan created only on pickup?
- Upon expiration, how is the copy released back to the queue?
- Must timestamps be recorded for enqueue, allocation, notification, and expiration?
- Can a reservation be re-allocated, or must a new record be created?
- Is there audit history to explain queue ordering?

Do not let the View infer status from whether copyId is null. States need clear business meaning enforced in use cases/domain.

### 13.3. Questions on transactions and concurrency

- If two copies return nearly simultaneously, how is the queue updated?
- Can two workers allocate the same copy to two reservations?
- Can two requests create two pending reservations for the same member and book?
- In what order are locks acquired?
- Is there a unique constraint enforcing "one active reservation per member and book"?
- If notification fails after allocation, does the reservation stay READY_FOR_PICKUP?
- Can expiration workers rerun idempotently?
- Is optimistic versioning or pessimistic locking needed on the queue?

An allocation transaction may need to lock the copy, pick the first eligible reservation, transition it to READY_FOR_PICKUP, and bind copyId. Notifications emit post-commit via an outbox or equivalent mechanism. Verify real database isolation and constraints; in-memory list checks cannot protect concurrent workers.

### 13.4. Questions on MVC and contracts

- Does the form take only bookId or let users choose a branch?
- Does memberId come from the principal, or can staff pass it via a separate use case?
- Does the book page show total waiters or the reader's exact queue position?
- Is other people's personal info leaked via the queue?
- Does the API expose WAITING and READY_FOR_PICKUP statuses?
- How do existing clients handle new enum values?
- How are validation errors and business conflicts displayed?
- Is there a staff management page for reservations or only reader actions?

### 13.5. Required evidence before approval

- State transition tests for Reservation.
- Permission tests for reserving and cancelling.
- Tests preventing duplicate reservations.
- Integration tests for allocation and expiration.
- Concurrency tests for two workers handling one copy simultaneously.
- Tests proving notifications emit only post-commit and consumers deduplicate safely.
- Migration/backfill tests if adding tables or statuses.
- MVC tests for forms, principals, errors, and ViewModels.
- Metrics for waiting counts, expired reservations, and wait times.

From one UI request, the review uncovered domain, data, transaction, security, and operational decisions requiring alignment.

## 14. Other change scenarios and focus questions

| Change request | Focus questions |
|---|---|
| Add ISBN field to book form | Is it editable input or read-only? Are unique constraints and backfill needed? |
| Add librarian role | Are permissions enforced across all endpoints and resources, or only hidden buttons? |
| Add LOST status | Does status live on BookCopy or Loan? Which transitions are valid? |
| Add search filters | Do queries have indexes, pagination, and deterministic sorting? |
| Expose REST API for existing use case | Does the API invoke the same application use case with its own contract? |
| Send email after borrowing | How are post-commit delivery, retries, and deduplication handled? |
| Support multiple branches | Where does tenant/branch come from, and do queries scope by it? |
| Move report to background job | How are job status, retries, timeouts, and download permissions managed? |
| Change due-date calculation | How are timezones, holidays, historical loans, and policy versions handled? |
| Delete book title | Are copies/loans referencing it? Soft delete or archive? |

This table is a starting point. For each change, probe actors, states, contracts, legacy data, errors, and test evidence.

## 15. Comparing design alternatives before deciding

Not every request has a single right solution. Reviews should clarify trade-offs and selection rationale.

| Option | When it may fit | Risks to ask about |
|---|---|---|
| Add branch to existing Controller | Minor HTTP variation, no new shared rules | Is Controller bloating or duplicating logic? |
| Extract Application Service | Use case has transactions or multiple adapters | Does the service own behavior or just forward calls? |
| Separate Form DTO | Input write scope differs from entity or has distinct validation | Is mapping clear and tested? |
| Separate ViewModel | View needs formatted/derived state | Does it create redundant mapping or duplicate state? |
| Optimistic locking | Low contention, conflicts/retries manageable | Does the client recognize stale data? |
| Pessimistic locking | High contention or strict serialization needed | What are lock waits, deadlocks, and transaction times? |
| Asynchronous messaging | Work does not need to finish inside the request | How are retries, idempotency, and backlogs observed? |
| Synchronous execution | Fast work needing immediate results | How are latency and rollback handled on downstream failure? |

A good decision explains why the chosen option fits current load, complexity, and operational needs. Avoid choosing patterns solely out of popularity.

## 16. Classifying findings in design reviews

To make reviews actionable, classify findings:

- **Blocker:** Design violates invariants, access controls, data integrity, or fails mandatory criteria.
- **High risk:** Likely to cause significant production bugs, data loss, downtime, or client breakage.
- **Follow-up:** Safe to ship, but tracks needed improvements or measurements.
- **Suggestion:** Improves readability, naming, or structure without blocking the change.

Examples:

| Finding | Level | Reason |
|---|---|---|
| Controller accepts arbitrary memberId from form without permission check | Blocker | Enables acting under someone else's identity |
| Two workers can allocate the same copy | Blocker | Violates inventory invariant |
| Migration drops old column simultaneously with deploying new code | High risk | Older instances can fail during rollout |
| History query lacks an index, though current load is tiny | Follow-up | Needs measurement with realistic data |
| Method name does not clearly convey business intent | Suggestion | Harder to read, though behavior stays correct |

Severity must reflect impact, likelihood, and blast radius. Do not turn personal code-style preferences into blockers.

## 17. Template for recording review decisions

You can use this brief template in pull requests or design docs:

~~~text
Change request:
- ID/name:
- Actor and new behavior:
- Acceptance criteria:
- Existing behaviors to preserve:

Affected flow:
- Route/Controller:
- Input contract:
- Application use case:
- Domain state/rules:
- Repository/schema:
- ViewModel/response:

Review questions:
- Responsibility/boundary:
- Contract compatibility:
- State and concurrency:
- Authentication/authorization:
- Transaction and migration:
- Errors and HTTP behavior:
- Performance:
- Tests:
- Observability and rollout:

Decisions:
- Accepted:
- Changed:
- Deferred:
- Rejected:

Risks and evidence:
- Blockers:
- High risks:
- Required tests:
- Migration/deployment evidence:
- Owner and follow-up date:
~~~

This template keeps authors and reviewers aligned on scope. Skip filling every line for tiny changes; mark "not applicable" with rationale where evaluated.

## 18. Short pre-approval checklist

### Requirements and scope
- [ ] Actors, behaviors, and acceptance criteria are clear.
- [ ] Edge cases, errors, and quality requirements are defined.
- [ ] Unconfirmed assumptions have owners.

### MVC architecture
- [ ] Routes and HTTP methods are appropriate.
- [ ] Controller keeps HTTP responsibilities.
- [ ] Application/domain enforce use cases and invariants.
- [ ] View receives appropriate presentation data.
- [ ] No reverse dependencies from domain to HTTP/View.

### Contracts and data
- [ ] Inputs contain only client-permitted fields.
- [ ] Responses do not expose entities or internal data.
- [ ] Client/API compatibility has been evaluated.
- [ ] Migrations, backfills, indexes, and constraints have been assessed.
- [ ] Transactions and concurrency have clear strategies.

### Security and errors
- [ ] Authentication and authorization are checked on the server.
- [ ] CSRF/XSS/IDOR/mass assignment have been reviewed.
- [ ] Validation, business, and infrastructure errors have proper responses.
- [ ] Logs exclude secrets and unnecessary data.

### Testing and operations
- [ ] Tests cover invariants and use cases.
- [ ] MVC/security tests cover modified endpoints.
- [ ] Integration/concurrency tests cover contended data.
- [ ] Migration and regression tests are in place.
- [ ] Needed metrics/logs/traces and rollout/rollback plans exist.

Checklists are not rubber-stamp formalities. Each item needs a conclusion grounded in the change's actual risk.

## 19. Unhelpful challenges

Some comments sound strict yet do not improve the design:

- "Controllers must stay under 20 lines." Line count does not prove sound responsibility.
- "Every entity needs a Repository." Abstractions should stem from data access needs and boundaries.
- "Every screen must use CQRS." Read/write separation carries cost; use it when divergence warrants it.
- "No logic allowed in Models." Domain behavior often belongs right next to the state it protects.
- "Unit tests are enough." SQL, transactions, security filters, and concurrency need environment-accurate tests.
- "The button is hidden so users can't call it." Clients can issue direct HTTP requests.
- "Migration ran on my machine." Consider large data, locks, concurrent versions, and rollbacks.
- "Mock repository returned right results so the query works." Mocks do not run SQL, constraints, or locks.

Good challenges pinpoint failure scenarios, responsible layers, impacts, and verification evidence.

## 20. Conclusion

Challenge questions in design reviews must begin with the change request and trace the full MVC flow. Clarify actors, acceptance criteria, and quality requirements; map affected routes, Controllers, input/output contracts, application use cases, domain states, repositories, and ViewModels; then inspect access controls, transactions, migrations, errors, performance, testing, and operations.

A valuable review does not merely say "this design isn't good." It pinpoints unverified assumptions, invariants at risk of breaking, affected clients or data, and evidence needed to approve the change. When decisions, risks, and owners are documented clearly, teams can evolve MVC applications under control without turning every new requirement into an architectural rewrite.
