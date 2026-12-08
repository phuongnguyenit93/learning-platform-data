# Recording Decisions, Constraints, and Acceptance Criteria

An MVC design can look sound on a diagram yet still prove hard to implement if the team does not record why that structure was chosen, which constraints must be respected, and what criteria prove the design satisfies requirements. In real projects, readers need to understand not just "Controller calls Service then renders View," but also where data boundaries sit, how errors are handled, which layer checks permissions, which performance targets apply, and when the team can accept the result.

This lesson belongs to the **Design Review** chapter of the **MODEL_VIEW_CONTROLLER** module. It focuses on documenting architectural decisions, technical/business constraints, and verifiable acceptance criteria for an MVC design. The running example uses book management in a Java/Spring MVC web application. Learners will draft decision records, compare options, identify trade-offs, write acceptance criteria, link criteria to tests, and run reviews whose conclusions remain traceable afterward.

## 1. Why document design decisions?

A component diagram captures only part of the structure. It usually does not explain:

- Why the Controller calls an application service instead of a repository directly.
- Why forms use Request DTOs while detail pages use ViewModels.
- Why some operations return redirects while APIs return JSON.
- Why the app chooses optimistic locking over pessimistic locks.
- Which constraints stem from frameworks, legacy systems, budgets, data, or infrastructure.
- What conditions must be met before the team approves deployment.

When decisions live only in memory or chats, teams easily rehash old debates, misread original intent, or accidentally undo reasoned choices. When new members join, they cannot tell intentional rules from temporary compromises.

A good design record helps:

1. Preserve the context and problem that drove the decision.
2. Clarify alternatives considered and why one was chosen.
3. State trade-offs, risks, and accepted constraints.
4. Translate requirements into testable or measurable criteria.
5. Help reviewers confirm the design meets needs before implementation.
6. Provide a basis to revisit decisions when context changes.

Documenting decisions does not mean writing lengthy docs for every small change. Record choices affecting module boundaries, data contracts, security, operability, change cost, or multiple teams.

## 2. Distinguishing decisions, constraints, and acceptance criteria

These three concepts are related but answer different questions.

| Element | Question to answer | MVC example |
|---|---|---|
| Decision | What approach did the team choose and why? | Controller calls use case; does not access JPA repository directly |
| Constraint | What is mandatory or unchangeable within current scope? | Existing API must preserve JSON contract v1 |
| Acceptance criterion | What evidence proves the solution meets requirements? | Book update requests cannot alter tenantId even if the client sends that field |

### 2.1. Decision

A decision describes a deliberate choice. It should state the chosen option, context, alternatives considered, and consequences.

Example:

> Keep Controllers thin, invoking application use cases and receiving ViewModels/response DTOs. Queries and commands are handled in the application layer; persistence adapters handle JPA access.

This is a decision because it establishes responsibility boundaries and dependency direction.

### 2.2. Constraint

Constraints are conditions the design must respect. Constraints can come from:

- Business: ISBN must be unique within a library.
- Compatibility: Public APIs must not rename fields in the current version.
- Technical: The system runs on approved Java/Spring versions.
- Infrastructure: Shared database, no new operational services permitted.
- Security: All book queries must be scoped to the current tenant.
- Timeline: The upcoming release permits changes only within a bounded scope.
- Organization: Operations does not yet support a new technology.

Distinguish real constraints from assumptions. "The system must run on the existing database" may be a confirmed constraint. "We might migrate databases later" is merely an assumption without a plan or commitment.

### 2.3. Acceptance criteria

Acceptance criteria describe observable conditions determining when a requirement is complete. Good criteria are specific enough that implementers, reviewers, and testers interpret them identically.

Unclear example:

> Controller handles errors well.

Verifiable example:

> When the user submits an update form with a blank title, the system re-renders the edit book page, preserves entered values, displays an error attached to the title field, and does not invoke the update use case.

The second criterion can be verified with an MVC test observing the response and model.

## 3. Starting reviews from context and scope

Before inspecting individual classes or methods, align on review scope. An unscoped review can devolve into debating everything about architecture when the real question concerns a single flow.

### 3.1. State the problem to solve clearly

Example for book management:

- The library needs librarians to search, view, and update book details.
- Currently, the Controller handles form binding, JPA queries, ISBN checks, entity updates, and View rendering.
- Different forms share the same entity.
- Validation and business errors display inconsistently.
- Several pages trigger lazy queries during rendering.
- Partner APIs serialize entities directly.

Describe problems by behavior and consequence. Avoid jumping straight to conclusions like "must use Clean Architecture" without naming the problems that choice solves.

### 3.2. Choosing scope

Reviews can target one of these scopes:

| Scope | What to inspect |
|---|---|
| One action | Route, input, validation, use case, response |
| One feature group | List, detail, create, edit, delete |
| One module | Controller, application service, domain, repository, View |
| One contract | Request DTO, response DTO, ViewModel, API errors |
| One architectural change | Dependency boundaries, transactions, integrations, migrations |

Explicitly state what is out of scope. For example, reviewing the edit-book flow may not evaluate the entire authorization platform or database backup strategy, while still noting relevant dependencies.

### 3.3. Gathering evidence

Do not judge solely from package names or author-drawn diagrams. Gather concrete evidence:

- Request flow from route to response.
- Controller actions and their dependencies.
- Request/response DTOs, ViewModels, and domain models.
- Use cases, repository ports, or persistence adapters.
- Validation, exception handlers, and security configurations.
- Generated SQL/JPA queries when reviewing performance.
- Existing tests and observed outcomes.
- Logs, traces, metrics, or SLOs when reviewing operations.
- Published API contracts or integration docs.

Conclusions should point to concrete evidence such as files/classes, tests, sample responses, or metrics. Where evidence is missing, record an open question or unconfirmed assumption.

## 4. Recording decisions with a stable structure

An Architecture Decision Record (ADR) does not require one rigid template, but should contain sections clear enough for others to understand and revisit.

### 4.1. Recommended sections

| Section | Content |
|---|---|
| ID and title | Stable identifier and short name describing the choice |
| Status | Proposed, Accepted, Rejected, Superseded, or Deprecated |
| Date and decision makers | When decided and who owns it |
| Context | Problem, goals, scope, and evidence |
| Constraints/assumptions | Mandatory rules and unverified conditions |
| Options | Alternatives considered |
| Decision | Selected option |
| Rationale | Why it fits goals and constraints |
| Consequences | Benefits, costs, trade-offs, and risks |
| Acceptance criteria | Verifiable conditions |
| Links | Related issues, PRs, tests, diagrams, or ADRs |

Do not fill every field mechanically if irrelevant. However, decision status and rationale must be clear enough not to confuse an unapproved proposal with an agreed rule.

### 4.2. Decision statuses

- **Proposed:** currently suggested, not yet effective.
- **Accepted:** approved and serves as the basis for implementation.
- **Rejected:** evaluated and not chosen.
- **Superseded:** replaced by a newer decision.
- **Deprecated:** no longer recommended, though it may still exist in the codebase.

Never rewrite old ADRs to make newer choices look always true. When context changes, write a new decision linking back to the old record to preserve history.

## 5. Comparing options before deciding

A quality review records not only the chosen option, but also the serious alternatives weighed.

Example: Controller needs book detail data. Three options:

1. Controller calls JPA repository and passes the entity to the View.
2. Controller calls an application service returning a ViewModel.
3. Controller calls a query service returning a projection, mapped to a ViewModel.

| Criterion | Direct entity | Application service returning ViewModel | Query projection + ViewModel |
|---|---|---|---|
| Initial simplicity | High | Medium | Medium |
| ORM coupling | High | Low if contract is independent | Low |
| Output field control | Depends on template/serializer | Explicit via ViewModel | Explicit via projection and ViewModel |
| Query control | Easy to trigger lazy loading | Depends on how service loads data | Explicit field/query selection |
| Reuse with REST | Risks exposing entity contract | Can share application result | Can share query result |
| Mapping cost | Low initially | Moderate | Can involve two steps |
| Fit | Very small prototype, tight scope | Most web use cases | Read screens needing tailored projections |

No option is universally best. Choices must align with constraints and goals. If a screen has a handful of fields and no external integrations, simpler choices may fit. With public APIs, tenant isolation, or complex entity graphs, explicit DTO contracts usually justify the mapping cost.

### 5.1. Evaluating trade-offs instead of slogans

Phrases like "DTOs are always better" or "Controllers must be ultra-thin" do not replace analysis. Ask:

- What benefit is being bought?
- What cost is incurred?
- Who will maintain it?
- Which risks decrease and which new risks appear?
- When should this choice be revisited?
- Can assumptions be measured or verified?

A decision may intentionally accept minor mapping repetition to reduce coupling to persistence. That is a deliberate trade-off, not a flaw.

## 6. Reviewing Model, View, and Controller responsibilities

In MVC, reviews must verify responsibilities through actual behavior.

### 6.1. Controller

Check:

- Do routes and HTTP methods fit read/write actions?
- Does the Controller handle protocol-level binding and validation?
- Does the Controller call use cases/services instead of writing business logic and queries itself?
- Are redirects, statuses, and View selection handled consistently?
- Are there unnecessary dependencies or overloaded methods?
- Is mutable state kept out of singleton fields?
- Are errors translated to responses at the right boundary?

A Controller does not have to be only a few lines long. It may coordinate binding, validation, model attributes, and navigation. What matters is keeping business logic and persistence out of the wrong layer.

### 6.2. Model and application/domain

Check:

- Can business rules be invoked from multiple adapters?
- Does the domain model enforce critical invariants?
- Does the application service clearly orchestrate use cases and transactions?
- Are there reverse dependencies on HttpServletRequest, ModelAndView, or template engines?
- Are Request DTOs, response DTOs, ViewModels, and persistence entities blindly unified?
- Does state change through meaningful domain behaviors?

Do not equate Spring's MVC Model (an attribute container for rendering) with the domain model. Reviews should state explicitly which model is under discussion.

### 6.3. View

Check:

- Does the View receive only presentation-ready data?
- Do templates access repositories or services directly?
- Is output escaped for the proper context?
- Do forms have labels, error summaries, and clear messages?
- Does the View handle loading, empty, success, and error states?
- Are keyboard navigation, focus, and responsiveness supported?
- Do contents respect locale or timezone requirements?

Views may contain presentation conditionals. However, permission decisions, business rules, and data queries must be enforced on the server.

## 7. Reviewing request flows and data contracts

Pick a representative flow, such as updating a book:

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Librarian
    participant Browser as Browser
    participant Controller as BookController
    participant UseCase as UpdateBookUseCase
    participant Domain as Book
    participant LoadPort as LoadBookPort
    participant SavePort as SaveBookPort
    participant Adapter as JPA Adapter
    participant DB as Database

    User->>Browser: Submit edit book form
    Browser->>Controller: POST /books/{id}
    Controller->>Controller: Binding and validation
    Controller->>UseCase: update(command)
    UseCase->>LoadPort: Load book by ID and tenant
    LoadPort->>Adapter: Call implementation
    Adapter->>DB: SELECT
    DB-->>Adapter: Book data
    Adapter-->>LoadPort: Persistence result
    LoadPort-->>UseCase: Book
    UseCase->>Domain: Apply rules
    UseCase->>SavePort: Save changes
    SavePort->>Adapter: Call implementation
    Adapter->>DB: UPDATE
    DB-->>Adapter: Write result
    Adapter-->>SavePort: Persistence result
    SavePort-->>UseCase: Complete
    UseCase-->>Controller: Use case result
    Controller-->>Browser: Redirect or error
~~~

Diagrams must match the order in actual implementation. If the domain object is loaded before calling repository save, depict that accurately; do not use an idealized diagram to hide a real dependency.

### 7.1. Checking input contracts

- Which fields may clients send?
- Which fields does the server populate?
- Are length, type, and format limits defined?
- Are structural validation and business validation separated?
- Is mass assignment prevented?
- Are tenant/ownership checked from authenticated context?
- Are versions or idempotency keys present where needed?

### 7.2. Checking output contracts

- Do Views/APIs receive only needed fields?
- Are tenant IDs, audit fields, internal notes, or secrets exposed?
- Can entity graphs trigger serialization cycles?
- Are lazy relations read during rendering?
- Does the API preserve compatibility with legacy clients?
- Are date/time, currency, and enum formats clearly defined?

### 7.3. Checking errors as part of the contract

Contracts do not describe only success responses. They must clarify:

- Whether validation errors render as field errors or object errors.
- How not found, forbidden, and conflict map.
- Which stable error structure APIs use.
- Whether users retain form input.
- Whether retries are safe.
- What is logged and what must never be logged.

## 8. Recording constraints and assumptions

Constraints must be concrete and traceable. Never write "system must be fast" or "high security" because nobody knows how to test them.

### 8.1. Common constraint categories

| Category | Example | How to verify |
|---|---|---|
| Business | ISBN unique within a library | Domain test and unique constraint |
| API compatibility | Preserve v1 API JSON fields | Contract tests |
| Security | All queries scoped by tenant | Authorization tests and query review |
| Performance | Lists paginated, no full entity graph loading | Query count and load tests |
| Availability | Listing books does not depend on email service | Failure test |
| Accessibility | Form labels and errors bound to fields | Accessibility test/manual review |
| Localization | Messages and formats follow locale | Locale tests |
| Operations | Logs include correlation IDs, omit tokens | Log inspection tests |
| Platform | Runs on supported Java/Spring versions | Build pipeline |

### 8.2. Constraints, assumptions, and dependencies

- **Constraint:** confirmed condition the design must satisfy.
- **Assumption:** condition presumed true that needs confirmation or monitoring.
- **Dependency:** external system, team, or service the solution relies on.

Example:

| Type | Content | Owner/verifier |
|---|---|---|
| Constraint | Current partner API must keep v1 response | API team |
| Assumption | Book catalog changes infrequently intraday | Product/operations |
| Dependency | Auth service supplies tenant context | Identity team |
| Constraint | All book edits must have audit records | Product/security |
| Assumption | Search traffic is predominantly reads | Metric observation |

Never turn assumptions into facts in ADRs. Record who must confirm them and when to revisit if an assumption strongly shapes the design.

### 8.3. Constraints can evolve over time

A constraint may be lifted when:

- Frameworks are upgraded.
- Migrations finish.
- New services or infrastructure arrive.
- Client contracts change.
- New performance telemetry is gathered.
- Security processes evolve.

Recording revisit triggers prevents outdated decisions from lingering after context shifts.

## 9. Writing verifiable acceptance criteria

Acceptance criteria turn expectations into pass/fail conditions. Write them concretely enough that developers know what to build and testers know what to verify.

### 9.1. Characteristics of good criteria

Good criteria:

- Identify a clear actor or input condition.
- Describe observable behavior.
- State the expected outcome.
- Can be verified by tests, inspection, or metrics.
- Avoid tying unnecessarily to one implementation detail.
- Avoid vague words like "fast," "pretty," or "secure" without definitions.

Examples:

| Too vague | Verifiable |
|---|---|
| Search works well | When a valid keyword is submitted, results contain only matching books and paginate within the configured size cap |
| Form must be safe | Update requests cannot modify tenantId, ownerId, or published via extra fields |
| Page must be fast | Under agreed representative dataset and load, GET /books p95 stays within the module SLO |
| Errors must be friendly | On duplicate ISBN, the form preserves input, attaches the error to ISBN, and writes no data |
| Must have tests | Core business criteria have corresponding unit/integration/controller tests in the pipeline |

### 9.2. Using Given–When–Then

Given–When–Then separates preconditions, action, and outcome:

- **Given:** initial state or conditions.
- **When:** action performed.
- **Then:** observable outcome.

Success example:

> Given a librarian has edit-book permission and the form contains the current version.  
> When the librarian submits the form with a valid title and an unused ISBN.  
> Then the system updates the book, saves an audit record, and redirects to the detail page.

Error example:

> Given the ISBN already belongs to another book in the same library.  
> When the librarian submits an update form with that ISBN.  
> Then the system leaves the book unchanged, preserves form inputs, displays an error on the ISBN field, and re-renders the edit page.

### 9.3. Functional and non-functional criteria

| Type | Example criterion |
|---|---|
| Functional | Authorized users can create, edit, view, and search books |
| Security | Tenant A users cannot read or edit Tenant B books |
| Data integrity | ISBNs cannot duplicate within a library |
| Performance | Lists use pagination and queries do not load full relation graphs |
| Accessibility | Form errors associate with inputs and are readable by screen readers |
| Reliability | Write timeouts are not blindly retried to create duplicate records |
| Observability | Unexpected errors include correlation IDs for tracing |
| Compatibility | API v1 retains its published response structure |

Quantitative thresholds such as p95, throughput, or error rates must come from agreed SLOs, baselines, or project requirements. Never invent arbitrary numbers just to look precise.

## 10. Example decision record for book management

Suppose the team is designing the book editing flow. This record illustrates connecting context, options, constraints, and acceptance criteria.

~~~text
ADR-007: Separate web, application, and persistence boundaries for books

Status: Accepted
Scope: HTML book management pages and partner REST API

Context:
BookController currently accesses BookJpaRepository directly,
binds forms into entities, and passes entities to templates.
This couples the Controller to persistence,
creates mass-assignment risks, and triggers lazy loading during rendering.

Goals:
- Keep Controllers focused on HTTP and navigation.
- Enforce business rules across multiple adapters calling use cases.
- Control accepted inputs and published outputs.
- Enable testing use cases without Spring MVC.

Constraints:
- Preserve existing HTML routes in this release.
- Partner API must maintain v1 responses.
- All queries must enforce tenant scoping.
- Current database remains the primary data store.

Options:
A. Controller calls JPA repository and returns entity.
B. Controller calls application service, receiving DTO/ViewModel.
C. Controller calls query use cases; query use cases read projections via port,
   while create/update commands go through application use cases.

Decision:
Use query use cases for list/detail; query use cases invoke query ports
implemented by JPA adapters returning projections. Create/update commands
go through application use cases. Controllers translate request DTOs to commands
and results to ViewModels. JPA adapters encapsulate ORM details.

Rationale:
- Query projections constrain fields and avoid lazy loading during render.
- Command use cases protect business rules and authorization.
- ViewModel/API contracts stay decoupled from entities.

Consequences:
- More data types and mapping classes.
- Requires projection and mapper tests.
- Schema changes may require updating adapter mappings.
- Controllers and templates depend far less on persistence.

Risks:
- Mappers omitting display fields.
- Query projections drifting behind ViewModel changes.
- Tenant scope forgotten in new queries.

Acceptance criteria:
- Controller does not inject BookJpaRepository.
- Forms do not bind directly to BookEntity.
- Update requests cannot alter tenantId or ownerId.
- List/detail queries return only needed fields.
- Tests confirm Tenant A cannot read Tenant B books.
- On duplicate ISBN, forms preserve inputs and show field-level errors.
- API v1 preserves published contract.

Revisit when:
- Data source changes are requested.
- Traffic or SLOs shift significantly.
- API v2 is approved.
~~~

This is an illustrative example, not a mandatory template for every project. IDs, decision makers, dates, issue links, and evidence must reflect the team's real artifacts.

## 11. From acceptance criteria to tests and evidence

Criteria only become operational when verification methods are defined. Link criteria to tests or review activities.

| Acceptance criterion | Appropriate evidence | Test/review scope |
|---|---|---|
| Controller does not access repository | Dependency inspection or architecture test | Architecture |
| Request cannot update tenantId | Submit spoofed field and inspect persisted state | Security/integration |
| Unique ISBN | Two concurrent requests and unique constraint | Integration |
| ISBN error preserves form | Assert model, field errors, and inputs | MVC test |
| Query triggers no N+1 | SQL/query count on representative data | Persistence test |
| API v1 unchanged | Schema/contract tests | API contract |
| Error messages readable by screen readers | DOM/accessibility inspection | Accessibility |
| Logs carry correlation IDs | Trigger error and inspect logs/traces | Observability |

Not every criterion needs a unit test. Some require integration tests, contract tests, load tests, security tests, or manual reviews. What matters is pre-defined, repeatable evidence.

### 11.1. Traceability

Link through the chain:

~~~text
Requirement
  -> Design decision
      -> Constraints/assumptions
          -> Acceptance criterion
              -> Test or evidence
                  -> Review/release outcome
~~~

For example, a tenant-isolation requirement drives the decision to take tenant from security context and scope queries. Acceptance criteria require Tenant A cannot access Tenant B books. Integration tests submit requests with two different identities and verify outcomes.

Traceability shows where each requirement is guarded and which tests need updates when requirements evolve.

## 12. Assessing risks and priorities

Not all findings share the same severity. Reviews must evaluate impact, likelihood, blast radius, and detectability.

A simple classification:

- **Critical:** risk of sensitive data exposure, broad unauthorized access, data loss, or system outage.
- **High:** violates critical security boundaries, corrupts business data, or breaks major flows.
- **Medium:** coupling, performance, or maintainability defects imposing noticeable cost within bounded scope.
- **Low:** minor naming, documentation, or consistency issues without major impact.
- **Note:** suggestions or observations that are not blocking defects.

Severity must pair with evidence and impact. Never escalate severity simply because a reviewer dislikes a coding style.

### 12.1. Example findings

| Finding | Severity | Evidence | Action |
|---|---|---|---|
| API returns BookEntity containing internalNote | Critical/High depending on data | JSON response exposes internal field | Block release, use response DTO |
| Controller calls repository directly | Medium | Constructor dependency and query inside action | Move query to application/query service |
| Error form drops author dropdown list | Medium | MVC test shows missing authors post-validation | Reload options when rendering form |
| Missing test for empty state | Low/Medium | Test suite omits empty state | Add controller/view test |
| Inconsistent method naming | Low | Similar actions named differently | Standardize when touching area |

Security or data-loss risks must be judged under organizational release policies. Never use aggregate scores to mask a critical finding.

## 13. Workflow for running a design review meeting

An effective review process can follow these steps:

### Step 1: Author shares document beforehand

The document should include:

- Problem statement and scope.
- Request flow diagram.
- Core components and dependencies.
- Input/output contracts.
- Proposed decision and alternatives.
- Constraints, assumptions, and dependencies.
- Acceptance criteria.
- Open risks and questions.

### Step 2: Reviewers read independently

Reviewers record evidence-based questions. They should distinguish:

- Defects or risks requiring resolution.
- Questions needing clarification.
- Improvement suggestions.
- Personal preferences irrelevant to requirements.

### Step 3: Discuss by objective

Start from requirements and constraints, then walk through flows, boundaries, contracts, risks, and criteria. Do not open with debates over class names or style when they do not affect decisions.

### Step 4: Record findings and owners

Each finding needs:

- Description and evidence.
- Severity and impact.
- Action required.
- Owner.
- Due date or closing condition.
- Post-fix verification method.

### Step 5: Record outcome

Possible outcomes:

- **Accepted:** design meets criteria and may proceed to implementation.
- **Accepted with actions:** approved provided explicitly listed actions are completed.
- **Needs revision:** design must be updated and re-reviewed.
- **Rejected:** approach fails constraints or carries unacceptable risk.
- **Deferred:** insufficient information or unready dependencies.

Never mark "Approved" while blockers lack owners or closing conditions.

## 14. Managing findings and action items

Findings and action items must not sit idle in meeting notes. Track them until closed.

A complete action item includes:

| Field | Example |
|---|---|
| ID | DR-024 |
| Finding | Update form binds directly to entity |
| Severity | High |
| Action | Create UpdateBookRequest and map to command |
| Owner | Books module lead |
| Due/condition | Before merging book-update PR |
| Evidence | MVC test proving tenant field cannot be altered |
| Status | Open / In progress / Resolved / Accepted risk |

If the team accepts a risk, record who accepted it, why, scope, and review date. "Known" does not equal "accepted."

## 15. When to revisit a decision?

Decisions are not permanent truths. Revisit when:

- Initial constraints change.
- Production telemetry disproves assumptions.
- SLOs miss or traffic grows significantly.
- New API/client requirements emerge.
- Frameworks or platforms upgrade.
- Module boundaries shift.
- An external dependency is replaced.
- New security threats emerge.
- Mapping or operational costs outweigh expected benefits.

When superseding a decision, create a new record linked to the old one. Clarify what stays valid, what is superseded, and required migrations. Never erase history, because it explains why the system looks as it does.

## 16. Template for recording decisions and acceptance criteria

Copy this template for an MVC change:

~~~markdown
# DR-XXX: <Decision Title>

- Status: Proposed
- Date:
- Author:
- Decision makers:
- Scope:

## Context and problem
Describe current flow, issues, and impact.

## Goals
- ...
- ...

## Out of scope
- ...
- ...

## Confirmed constraints
- ...
- ...

## Assumptions to verify
- ...
- ...

## Options considered
### A. ...
Pros:
Cons:

### B. ...
Pros:
Cons:

## Decision
Describe the chosen option.

## Rationale
Tie decision to goals, constraints, and evidence.

## Consequences and trade-offs
- Benefits:
- Costs:
- Risks:
- Mitigations:

## Acceptance criteria
- [ ] Given ... When ... Then ...
- [ ] ...
- [ ] ...

## Verification evidence
- Unit/integration/controller tests:
- Contract/security/performance tests:
- Manual review:
- Metrics/logs/traces:

## Findings and action items
| ID | Severity | Action | Owner | Closing condition | Status |
|---|---|---|---|---|---|

## Revisit triggers
List events or thresholds that warrant re-evaluating this decision.

## Links
- Issue:
- Pull request:
- Diagram:
- Related ADRs:
~~~

This template is a starting point. Remove irrelevant sections rather than filling ceremonial text just to lengthen the document.

## 17. Common mistakes when recording decisions and reviews

| Mistake | Consequence | How to improve |
|---|---|---|
| Recording only the conclusion without context | Readers cannot tell why it was chosen | Record problem and evidence |
| Not comparing alternatives | Decision reads like personal preference | State realistic options and trade-offs |
| Confusing assumptions with constraints | Design gets locked by unverified guesses | Label type and verifier |
| Vague acceptance criteria | Impossible to verify completion | Write observable behaviors and outcomes |
| Relying solely on unit tests as evidence | Misses integration, security, and ops issues | Match test types to boundaries |
| Reviewing by personal taste | Long debates with low value | Tie findings to requirements/risks |
| Leaving findings without owners | Issues linger after the meeting | Assign owners and closing conditions |
| Accepting risks silently | Future teams do not know risks were weighed | Record approver and review date |
| Editing old ADRs without keeping history | Rationale for past design disappears | Create new ADR and supersede |
| Reviewing only the happy path | Misses errors, permissions, and concurrency | Review failure paths too |
| Picking arbitrary performance thresholds | Criteria disconnect from real SLOs | Base on baselines and agreed requirements |

## 18. MVC design review exercise

Suppose the team receives a request to add book editing and a partner API.

The initial design has these traits:

- BookController receives BookEntity from the form.
- Controller calls BookJpaRepository directly.
- Template accesses author.books to display details.
- REST endpoint serializes the entity.
- ISBN uniqueness is checked via a query prior to saving.
- No version field is present in the form.
- On error, Controller catches Exception and shows a generic message.
- Tests verify only a single successful update path.

Complete the following parts.

### Part A — Identify issues

Record at least six findings. For each finding, state:

- Evidence in the flow or code.
- Impact on business logic, security, performance, or maintainability.
- Priority level.
- Verification method after fixing.

### Part B — Compare alternatives

Propose at least two ways to structure Controller, application service, and persistence. Compare:

- Complexity.
- Dependency direction.
- Use-case reusability.
- Input/output data control.
- Testability.
- Migration cost.

### Part C — Record the decision

Draft an ADR containing:

- Context and goals.
- Constraints and assumptions.
- Options considered.
- Decision and rationale.
- Consequences and risks.
- Revisit triggers.

### Part D — Write acceptance criteria

Write at least eight criteria, including:

1. Requests cannot modify tenant or owner.
2. Duplicate ISBNs do not update persisted data.
3. Stale forms are detected.
4. Queries do not load full entity graphs.
5. APIs expose only approved fields.
6. Validation errors preserve inputs and render on the right fields.
7. Other tenants cannot access the resource.
8. Test evidence exists for both success and failure flows.

### Part E — Plan the review

Create action items with owners, closing conditions, and evidence for every high/critical finding. Pick a review outcome and explain why.

## 19. Pre-approval checklist

### Context and decisions

- [ ] Problem, scope, and goals are clearly described.
- [ ] Evidence comes from real flows or requirements.
- [ ] Key alternatives have been weighed.
- [ ] Rationale ties directly to constraints and goals.
- [ ] Trade-offs, risks, and revisit triggers are recorded.

### Constraints and contracts

- [ ] Constraints are distinguished from assumptions and dependencies.
- [ ] Request DTOs accept only permitted fields.
- [ ] Response DTOs/ViewModels expose only required data.
- [ ] API compatibility is protected.
- [ ] Tenant, authorization, and sensitive data are controlled.

### MVC and quality

- [ ] Controllers focus on HTTP binding, orchestration, and responses.
- [ ] Application/domain hold business rules.
- [ ] Views do not access persistence directly.
- [ ] Validation, errors, and empty/success states are addressed.
- [ ] Transactions and concurrency have clear decisions.
- [ ] Performance, accessibility, and localization have appropriate criteria.
- [ ] Logging and observability do not leak sensitive data.

### Acceptance and review

- [ ] Acceptance criteria are verifiable.
- [ ] Each criterion has suitable tests or evidence.
- [ ] Findings carry severity, owners, and closing conditions.
- [ ] Review outcome is explicitly recorded.
- [ ] Decisions are stored and linked to issues/tests/PRs.
- [ ] Accepted risks have accountable owners and revisit dates.

## 20. Conclusion

An MVC design review does not stop at confirming Model, View, and Controller exist. The team must understand context, request flows, data contracts, dependency direction, constraints, and risks. Architecture decision records capture choices alongside rationale; constraints clarify mandatory conditions; acceptance criteria turn expectations into verifiable behavior.

When every finding carries evidence, severity, an owner, and a closing condition, reviews produce actionable outcomes. When decisions link to tests and get revisited as context shifts, design documentation becomes an active tool supporting development and operations rather than meeting minutes written and forgotten.
