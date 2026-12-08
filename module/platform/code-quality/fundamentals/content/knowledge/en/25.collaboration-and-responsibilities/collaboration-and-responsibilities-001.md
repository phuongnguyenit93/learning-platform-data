# Code Quality as a Shared Responsibility with Clear Ownership

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **code quality is a shared responsibility** among everyone involved in creating, changing, testing, deploying, and operating software.
2. Distinguish **shared responsibility** from **unowned responsibility**; determine who is ultimately accountable for each decision and each technical boundary.
3. Define ownership boundaries by **module, domain, service, API, data, and operability**, rather than relying only on file names or job titles.
4. Allocate roles appropriately across developer, reviewer, tech lead, QA, platform/SRE, security, product, and operations without offloading all quality onto a single group.
5. Design collaboration practices through code review, Definition of Done, CODEOWNERS, test strategy, incident reviews, and cross-team change management.
6. Handle situations where multiple teams touch the same contract by clarifying the owner, those to consult, the evidence required, and a clear decision process.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that determine whether source code is **reliable, understandable, and changeable**. These attributes do not emerge solely from one programmer writing good code. They depend on decisions across many roles: those who understand the business domain, those who design solutions, those who write and review code, those who test, those who manage infrastructure, those who protect security, and those who monitor the system after deployment.

**Quality is a shared responsibility, yet every decision still requires clear ownership.** If a team says “everyone is responsible” without specifying who decides, who implements, who verifies, and who responds when issues arise, responsibility can become so diffused that no one acts.

## 1. Why Does Code Quality Not Belong Solely to Developers or QA?

A feature can be coded according to requirements and still cause production failures if:
- Business requirements are ambiguous or miss edge cases.
- The design overlooks concurrency, legacy data, or dependency failures.
- The code lacks tests for critical contracts.
- Reviews check only style while missing access permissions or side effects.
- The pipeline does not run the necessary checks.
- Deployment configuration differs from the test environment.
- No one monitors metrics or takes responsibility for post-release follow-up.

Quality is built across the **entire lifecycle of a change**, not only at the moment code is written.

### Example: A Shipping Fee Calculation Change

Suppose the product changes the free-shipping threshold from 500,000 to 700,000 VND.

- **Product/business** confirms the new policy, effective date, and how existing orders are handled.
- **Developer** identifies fee-calculation flows, updates the policy, and protects invariants.
- **Reviewer/domain owner** checks the business contract, edge cases, and impact on callers.
- **QA** helps build test scenarios for preview, checkout, cancelled orders, and historical data.
- **Platform/CI owner** ensures the pipeline runs the right test suites and produces traceable artifacts.
- **SRE/operations** confirms metrics, logs, alerts, and the rollback plan for deployment.
- **Finance/support** may need to confirm reconciliation or how issued invoices are explained.

No single role can guarantee every attribute on its own. If a developer updates only checkout while no one takes responsibility for preview, invoices, or historical data, the system can produce inconsistent results even though every piece of code compiles.

### Quality Attributes Involving Multiple Roles

| Attribute | Decisions That May Affect It | Roles Typically Involved |
| --- | --- | --- |
| **Correctness** | Rules, data, edge cases, invariants | Product/domain expert, developer, reviewer, QA |
| **Reliability** | Timeouts, retries, transactions, recovery | Developer, reviewer, SRE/operations |
| **Security** | Authentication, authorization, secrets, sensitive data | Developer, security, domain owner, operations |
| **Maintainability** | Module boundaries, naming, dependencies, tests | Developer, reviewer, tech lead, architecture/domain owner |
| **Performance** | Workload, queries, caching, resource limits | Developer, platform, SRE, product |
| **Compatibility** | APIs, events, schemas, legacy clients | API owner, producer/consumer teams, QA |
| **Usability** | Error messages, UI behavior, support workflows | Product, design, developer, support |
| **Operability** | Dashboards, alerts, runbooks, rollback | Service owner, SRE/operations, developer |

This list of roles is an example. In a small organization, one person may wear multiple hats; what matters is that **the necessary capabilities and decisions still have someone accountable**.

## 2. Shared Responsibility Does Not Mean Everyone Is Responsible for Everything

Saying “quality is everyone’s job” is easily misread as assuming someone else will check. When a bug happens, the team starts asking:
- Who is responsible for the API contract?
- Who was supposed to verify the migration?
- Who decides what level of risk is acceptable?
- Who watches the alerts after release?
- Who has authority to approve an exception?
- Who maintains the flaky test?

Without clear answers, quality rests on personal memory and goodwill.

A useful model distinguishes:

- **Responsible:** the person directly doing the work.
- **Accountable:** the person ultimately answerable for the outcome within the assigned scope.
- **Consulted:** people who provide domain expertise or are affected by the decision.
- **Informed:** people who need to know the outcome or change.

This is the common interpretation of the **RACI** model. Organizations may assign roles differently, but they should avoid having multiple people considered “ultimately accountable” without knowing who holds decision authority when disagreements occur.

### Shared Responsibility vs. Concrete Ownership

| Statement | Issue or Value |
| --- | --- |
| “Everyone must care about quality.” | Culturally right, but does not define actions |
| “Developers write tests for the logic they change.” | Clear execution responsibility |
| “The Order API owner decides contracts and compatibility.” | Clear decision scope |
| “Security is consulted when changing permissions or sensitive data.” | Expertise engaged at the right time |
| “The service owner monitors alerts and coordinates response.” | Clear operational accountability |
| “QA will find all bugs before release.” | Pushes correctness onto one role and creates a false sense of safety |

**QA cannot test every case on a developer’s behalf, reviewers cannot read every line as a substitute for the author, and SREs cannot safely operate a service without context from the people who built it.** Each role contributes to quality at the boundary where it has expertise and authority to act.

## 3. Defining Ownership Scope Around Real Boundaries

Code ownership is not just “who wrote this file.” A component may be edited by many people, yet the team must know who understands and maintains its **contracts, data, and operations**.

### Types of Ownership Boundaries

1. **Domain ownership:** who understands and maintains business rules, terminology, and invariants?
2. **Code ownership:** who is responsible for a package, module, or repository?
3. **API ownership:** who decides schemas, versions, error models, and compatibility?
4. **Data ownership:** who decides authoritative data sources, access permissions, retention, and migrations?
5. **Operational ownership:** who monitors service health, alerts, capacity, and incidents?
6. **Security ownership:** who validates threat models, permissions, secrets, and controls?
7. **Platform ownership:** who maintains CI, the build system, deployment tooling, and shared infrastructure?

These boundaries may belong to the same team or different teams. How they coordinate must be explicit wherever they intersect.

### Example: Order Service

Suppose Order Service consists of an API, order logic, a repository, and an event-processing worker.

~~~mermaid
flowchart TD
    A[Product / Domain] --> B[Order contract and rules]
    B --> C[Order service team]
    C --> D[API and application logic]
    C --> E[Data access and events]
    F[Security] --> D
    G[Platform / SRE] --> H[CI, deployment, observability]
    H --> C
    I[Consumer teams] --> B
    J[QA / Test engineering] --> C
~~~

The diagram illustrates collaborative relationships rather than a mandatory org chart. The Order team may own service behavior and operations; consumer teams are consulted when contracts change; platform supports infrastructure; security engages on relevant risks.

### Signs That Ownership Scope Is Unclear

- Multiple teams edit the same schema, yet no one decides versioning.
- A shared library is changed without notifying consumers.
- Alerts fire, but the development team assumes operations owns them.
- Operations does not know how long the service takes to recover.
- Contract tests fail, and no one knows whether the producer or consumer must fix them.
- A package lists CODEOWNERS, but the listed owners are inactive or lack decision authority.
- Different teams use different definitions for the same business state.

When these signs appear, the first fix is usually **clarifying boundaries and contracts**, not scheduling another all-hands meeting for every change.

## 4. The Developer’s Role: Taking Responsibility for the Changes They Create

Developers are responsible for quality from the moment they understand requirements and design a change, not only after code review.

Key responsibilities:
- Clarify inputs, outputs, edge cases, and error behavior.
- Identify affected modules and owners.
- Choose structures that express intent clearly and protect invariants.
- Write tests at the appropriate layer for changed logic and contracts.
- Address warnings and defects discovered within scope.
- Update documentation, migrations, and observability when the change requires it.
- Describe risks, limitations, and verification steps in the pull request.
- Monitor the change after deployment according to the service’s process.

### Developers Do More Than “Complete Tickets”

A ticket might say “add cancel-order endpoint.” A responsible change clarifies:
- Who has permission to cancel?
- Which order statuses allow cancellation?
- Does cancellation trigger a refund or release inventory?
- Are repeated requests safe?
- Which events are emitted and when?
- What should the API return if the operation is already in progress?
- Do legacy clients depend on specific error codes?

If these questions remain unanswered, the developer should surface them for resolution with the domain owner/product rather than guessing and shifting the risk onto reviewers.

### Responsibility After Opening a PR

The author should:
- Provide context and rationale for the change.
- Respond to review feedback with evidence.
- Never dismiss warnings solely because existing tests are green.
- Update tests when missed cases are discovered.
- Notify stakeholders when scope or contracts change.
- Assist in investigating related post-deployment issues under the ownership agreement.

This does not mean the author bears personal blame for every incident. Quality is a system and team responsibility; the goal is to **learn and address root causes**, not search for someone to blame.

## 5. The Reviewer’s Role: Checking Decisions and Risks

Code review is not a spelling bee or a contest to prove the reviewer knows more than the author. Review is a mechanism to share understanding and examine decisions that could affect users, other modules, or maintainability.

Reviewers should check:
- Does the change solve the actual requirement?
- Do names and structure accurately express responsibilities?
- Does it alter APIs, data, transactions, permissions, or side effects?
- Do tests verify critical behavior and failure cases?
- Does it introduce new dependencies, dependency cycles, or unnecessary coupling?
- Are necessary migrations, rollbacks, logging, or metrics included?
- Is the scope larger than the goal without justification?

### Risk-Based Review

Not every change needs the same review depth.

| Change Type | Review Focus |
| --- | --- |
| Local variable rename | Meaning, consistency, no behavior change |
| Pricing logic update | Units, rounding, boundaries, invariants, tests |
| Authorization change | Subject, action, resource, alternative access paths |
| Schema/API change | Compatibility, consumers, versioning, migration |
| Transaction/concurrency change | Atomicity, idempotency, locking, retries, rollback |
| Hot-path optimization | Workload, p95/p99, memory, queries, error rate |
| Pipeline/deployment change | Artifacts, secrets, deploy permissions, rollout, rollback |

### Review Comments Should Enable Action

A helpful comment:

> “If two requests cancel the same order concurrently, both could read ACTIVE before updating. Does the contract require only one request to succeed? Please check conditional updates or transactions and add an appropriate concurrency test.”

A less helpful comment:

> “This code isn’t good. Rewrite it.”

Review comments should distinguish:
- **Blocker:** a bug or risk that must be addressed before merge.
- **Suggestion:** an improvement option worth considering.
- **Question:** an unclear point needing explanation from the author.
- **Nit:** a minor detail that does not affect major decisions.

If an organization uses different labels, what matters is that everyone understands the required severity and how disagreements are resolved.

## 6. The Role of QA and Test Engineering: Building a Verification Strategy

QA is not “the person at the end of the line who catches all bugs.” The role delivers far more value when engaged early to help the team determine **which risks need testing, at which layer, and with what evidence**.

QA/test engineering can:
- Analyze requirements and uncover edge cases.
- Build a risk-based test strategy.
- Design data, contract, and integration tests.
- Identify test flakiness and environment stability issues.
- Evaluate test adequacy by behavior, not just coverage.
- Support exploratory testing for complex flows.
- Analyze reproducible defects and improve testability.
- Help the team establish reliable quality gates.

### Developers and QA Jointly Own Test Quality

For example, for an order-placement API:
- Developers write unit tests for pricing policies and validation.
- QA helps design the matrix of inputs, states, and expected outcomes.
- Developers and QA jointly verify HTTP integration tests.
- The service owner confirms post-deployment metrics and behavior.
- The product/domain owner confirms expected behavior.

If developers hand off all testing to QA, defects are found late and tests are hard to isolate. If QA only tests the exact scenarios provided by developers, missed assumptions may go undetected.

### Choosing the Test Layer by Question

| Question | Typically Appropriate Test Layer |
| --- | --- |
| Does the formula compute correctly at boundaries? | Unit test |
| Does the API map payloads and return errors properly? | API/integration test |
| Do producer and consumer agree on the same schema? | Contract test |
| Do transactions and constraints work on a real DB? | Database integration test |
| Can the system sustain target load? | Load/stress test |
| Can users complete the end-to-end flow? | End-to-end/usability test |
| Does the system recover after a dependency failure? | Resilience/failure test |

Not every change needs every layer. The team selects layers based on **risk and affected boundaries**, avoiding both under-testing and an oversized, slow, hard-to-diagnose E2E suite.

## 7. The Roles of Tech Lead and Domain Owner

A **Tech lead** typically helps the team preserve technical quality across multiple changes:
- Clarifying architecture and dependency boundaries.
- Identifying technical risks that require consultation.
- Supporting trade-off decisions.
- Ensuring standards are practical and fit the context.
- Growing review and design capability within the team.
- Coordinating changes with a large blast radius.

A **Domain owner / product domain expert** is responsible for clarifying business semantics:
- Terminology and states.
- Rules and exceptions.
- Decision authority and authoritative data.
- Effective timing.
- Expected outcomes and consequences of errors.

Both roles may belong to one person in a small team, yet the two kinds of decisions remain distinct. A tech lead should not unilaterally decide refund policies without business authority; likewise, a product owner should not dictate transaction mechanics without technical assessment.

### Handling Disagreements

For example, product wants to ship account deletion immediately, while developers worry about historical data and retention obligations.

How to resolve:
1. Product/domain owner confirms what deletion means to users and which regulations apply.
2. Security/legal/privacy specialists are consulted as needed.
3. Developers and tech lead propose an appropriate deletion, anonymization, or retention model.
4. Data owner confirms affected tables, replicas, backups, and downstream flows.
5. The accountable decision-maker decides the trade-off and records it.
6. The team implements the change together with verification criteria.

Discussions should not end with “business asked for it so dev must build it” or “dev doesn’t like it so we won’t do it.” Decisions require **context, rightful authority, and evidence**.

## 8. The Role of Platform/SRE/Operations: Making Software Operable

An application can have correct code yet still be hard to operate if:
- Health checks are inadequate.
- Requests cannot be traced across services.
- Alerts have no owner or are too noisy.
- Timeout and concurrency limits are missing.
- No one knows how to roll back or recover data.
- Build artifacts are not reproducible or traceable to a commit.

Platform/SRE/operations support:
- CI/CD platforms, environments, and tooling.
- Observability: logs, metrics, traces.
- Alerting, runbooks, and incident processes.
- Capacity, resource limits, and deployment strategies.
- Backup/restore, migrations, and disaster recovery.
- Operational guardrails and reliability practices.

### Developers Still Own Service Operability

Platform may provide a logging library and dashboard templates, but the developer/service team must:
- Emit meaningful logs without exposing sensitive data.
- Create metrics reflecting key business states.
- Configure timeouts and retries per dependency contracts.
- Provide accurate health/readiness semantics.
- Write runbooks for service-specific scenarios.
- Participate in investigating and fixing root causes.

A service should never be “thrown over the wall” to operations after release without documentation, metrics, and people who understand the code. Conversely, developers should not build a custom monitoring stack when the platform already provides an appropriate shared mechanism.

## 9. The Role of Security: Integrating Safety Into Development

Security should not appear only at a final audit gate. Decisions around permissions, data, dependencies, and trust boundaries must be evaluated during design.

Security can:
- Support threat modeling.
- Identify sensitive data and trust boundaries.
- Review authentication and authorization.
- Guide secret management and cryptography.
- Assess dependencies and runtime configurations.
- Validate vulnerability handling processes.
- Advise on logging, auditing, and retention.

Developers and service owners must still implement and test safeguards in code. A security review does not replace permission tests on every relevant endpoint or service method.

### Example: Resource-Level Permission Check

An API accepts an `orderId` and returns order details. Checking whether the user is logged in is not enough; it must verify whether the user is allowed to view **that specific order**.

~~~java
import java.util.Objects;

record UserId(String value) {
    UserId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("user id is required");
        }
    }
}

record OrderId(String value) {
    OrderId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("order id is required");
        }
    }
}

record OrderSummary(OrderId id, UserId ownerId, long totalVnd) {}

interface OrderReader {
    OrderSummary findById(OrderId id);
}

interface OrderAccessPolicy {
    boolean canRead(UserId actor, OrderSummary order);
}

final class OrderQueryService {
    private final OrderReader reader;
    private final OrderAccessPolicy accessPolicy;

    OrderQueryService(
            OrderReader reader, OrderAccessPolicy accessPolicy) {
        this.reader = Objects.requireNonNull(reader);
        this.accessPolicy = Objects.requireNonNull(accessPolicy);
    }

    OrderSummary getOrder(UserId actor, OrderId orderId) {
        Objects.requireNonNull(actor, "actor");
        OrderSummary order = Objects.requireNonNull(
                reader.findById(orderId), "order");
        if (!accessPolicy.canRead(actor, order)) {
            throw new SecurityException("not allowed to read this order");
        }
        return order;
    }
}
~~~

This example illustrates only the boundary between policy and service. In a real application, you must also handle not-found cases, avoid leaking resource existence when required by the security contract, enforce permissions across all access paths, and ensure the policy is properly implemented.

**Who owns what?**
- Security helps define the threat model and control principles.
- Domain/service owner confirms the rules for who may view an order.
- Developer implements the check at the appropriate boundary.
- QA/developer tests both authorized and unauthorized actors.
- Operations supports auditing/alerting for anomalous access.

No single role can replace the contributions of all the others.

## 10. Product and Design Also Contribute to Code Quality

Unclear requirements often produce complex, hard-to-maintain code:
- Undefined business states.
- Inconsistent error handling or retry behavior.
- Unclear policy effective dates.
- Uncertainty over which data source is authoritative.
- Conflicting requirements from multiple stakeholders.

Product and design contribute by:
- Stating user goals and desired outcomes.
- Specifying concrete examples and exception cases.
- Clarifying priorities when requirements conflict.
- Accepting or adjusting scope when technical risks are explained.
- Confirming observable behavior.
- Participating in reviews when a trade-off affects user experience.

Developers need to translate risks into decision-ready language, for example:

> “If we allow immediate deletion of paid orders, reconciliation reports will lose source records. Instead, we can transition to a cancelled state and retain financial records per the retention policy. We need business and the data owner to confirm this choice.”

That is far more constructive than saying “the database doesn’t allow it” or “we need to refactor first.”

## 11. Code Ownership: How Helpful Is CODEOWNERS?

Many Git platforms support **CODEOWNERS** to assign teams or reviewers for specific paths.

Illustrative syntax example:

~~~text
# CODEOWNERS example
/src/orders/**          @team-orders
/src/security/**        @team-security
/platform/ci/**         @team-platform
/api/public/**          @team-api-governance
~~~

Exact syntax and approval enforcement depend on the Git platform and repository settings. A CODEOWNERS file generally helps:
- Route reviews to people familiar with the area.
- Clarify who should be notified when code changes.
- Reduce the risk of an unfamiliar module being modified without proper expertise.
- Support ownership maintenance as teams scale.

However, CODEOWNERS **does not prove code is good by itself**:
- Owners may approve without reading carefully.
- Listed individuals may have left the team.
- A cross-package change may involve multiple owners.
- The file may name a team without specifying who decides cross-team contracts.
- Mandatory review rules can be misconfigured or bypassed by permissions.

### Managing CODEOWNERS Responsibly

- Use stable groups or organizational aliases rather than individuals alone where appropriate.
- Maintain backup owners and a clear process when no one responds.
- Review the list whenever teams or modules change.
- Assign owners along meaningful boundaries instead of turning every file into an approval gate for too many groups.
- Specify when consumer/API/security owners must participate.
- Enforce required approvals in branch protection if the platform supports it.

Good ownership helps contributors find the right people; it must never be used as an excuse for everyone else to stop caring about quality.

## 12. Ownership Boundaries and Shared Components

A shared library or platform module may serve many teams. If one team makes a change without understanding the impact, all consumers can break.

Consider a `Money` library used by multiple services:
- Orders service needs addition and subtraction.
- Billing service needs scale and rounding rules.
- Reporting needs formatting and units.
- API clients need compatible serialization.

There can be a **library owner** responsible for the API and versioning, while consumer teams remain responsible for verifying usage within their own domains.

### Collaboration Rules for Shared Components

1. **Contract owner:** one group maintains the public API and compatibility policy.
2. **Consumer visibility:** know which services depend on it and which versions they use.
3. **Versioned changes:** breaking changes come with a migration plan.
4. **Contract tests:** verify public behavior and consumption examples.
5. **Rollout strategy:** upgrade in cohorts or phases when necessary.
6. **Deprecation window:** publish support timelines and migration paths.
7. **Feedback loop:** consumers report issues and the owner addresses them.

Do not solve this by forcing every team to edit everything every time, nor leave a shared library as an unowned “common” dump. **One owner maintains the contract; consumers own how they integrate with it.**

## 13. Handoffs Between Teams: Where Quality Easily Drops

Handoffs occur when work moves from:
- Product to engineering.
- Developer to QA.
- Engineering to operations.
- A producer team to a consumer team.
- A build team to a sustaining team.
- One team to another after an organizational restructuring.

The risk rarely lies in lacking a meeting; it lies in **information and decision authority failing to travel with the change**.

### What Does a Good Handoff Need?

- **Goal:** what problem the change addresses.
- **Contract:** inputs, outputs, errors, permissions, and compatibility.
- **Scope:** affected modules, services, and data.
- **Evidence:** tests, builds, migrations, and observations performed.
- **Limitations:** what remains unverified or carries residual risk.
- **Operations:** metrics, alerts, runbooks, and rollback.
- **Next owner:** who takes responsibility and whether they have the required access and tools.

### Example: Handoff to Operations

Insufficient:
> “Feature deployed. Ops please monitor.”

Better:
> “Order export is enabled for 10% of tenants. Monitor `export_job_failure_rate`, completion latency, and pending job count. If the error rate exceeds the agreed guardrail or the queue grows continuously, halt the rollout and route traffic back to the legacy flow. The runbook explains how to look up job IDs and retry safely. The Orders service owner is on call alongside SRE during the canary phase.”

Specific metrics and thresholds should be filled in from the actual system. The example shows that a handoff must carry **actions and accountable owners**, not merely a “done” status.

## 14. Definition of Done: A Shared Agreement on Completion

**Definition of Done (DoD)** is a shared agreement on the conditions under which work is considered complete. DoD prevents situations where developers say “coding is done,” QA says “not tested yet,” and operations says “not operable.”

DoD must be clear enough for daily use without turning every ticket into an oversized checklist blind to risk.

### Example General DoD for Software Changes

- Requirements and acceptance behavior have been clarified.
- Changes follow module boundaries and conventions.
- Appropriate unit tests or other tests have been added or updated.
- Required builds and quality gates pass.
- Affected APIs, schemas, or data migrations are reviewed.
- Security/privacy review is performed when the change touches relevant boundaries.
- Documentation and operational info are updated as needed.
- The PR is reviewed by the appropriate owner.
- Rollout/rollback and observability are defined for changes with operational risk.
- No unresolved blockers remain without authorized acceptance.

### Risk-Tiered DoD

| Change Level | Completion Conditions That May Apply |
| --- | --- |
| **Small change, no runtime impact** | Build, lint/format, appropriate review |
| **Business logic** | Unit tests, edge cases, domain review |
| **API or event contract** | Compatibility check, contract tests, consumer notification |
| **Database migration** | Migration test, backup/rollback or forward-fix, reconciliation |
| **Security/permissions** | Security review, allow/deny tests, appropriate auditing |
| **Hot path or capacity** | Benchmarks/load tests and operational guardrails |
| **High-risk production rollout** | Canary, dashboards, alerts, rollback owner |

DoD should not require a load test for fixing a documentation typo, nor let a critical transaction change pass with only “unit tests are green.”

## 15. Collaborate Early: Shift-Left Without Adding Bureaucracy

**Shift-left** means moving risk discovery earlier in the development lifecycle, when the cost of fixing issues is usually lower.

Examples:
- Product and developers align on states before coding starts.
- Security joins threat modeling before an API design is locked in.
- QA helps identify edge cases while writing acceptance criteria.
- Platform advises on deployability and observability before introducing a new dependency.
- Consumer teams review schemas before producers release breaking changes.

Shift-left does not mean everyone attends every meeting. It means engaging the **right people, at the right time, for the right decision**.

### Signals to Invite Expertise Early

- Personal or sensitive data is involved.
- Access permissions or identity are changing.
- Public APIs, events, or shared libraries are changing.
- Large migrations or hard-to-rollback schema changes are planned.
- Transactions, concurrency, or idempotency are affected.
- Load limits, caching, retries, or queues are changing.
- External services or new dependencies are added.
- Changes affect multiple domains or teams.

If a change only modifies an internal function with no impact outside its module, owner review and appropriate tests may be sufficient.

## 16. Cross-Team Decisions Must Be Recorded

When a change affects multiple teams, discussions in chat or verbal meetings easily get lost. A brief **Architecture Decision Record (ADR)** or decision note captures:
- Context and problem.
- Options considered.
- Decision and rationale.
- Contracts and constraints.
- Affected teams.
- Remaining risks.
- Review date or triggers to revisit.

### Example: Event Schema Change

An `OrderCreated` event needs a new `currency` field.

Questions to decide:
- Is the field required?
- Can legacy consumers handle payloads containing the new field?
- Does the producer emit a default value?
- How will historical events without the field be interpreted?
- Is a new version needed?
- Which consumers must update?
- When can backward compatibility be retired?

The producer team owns publishing the event according to the contract. Consumer teams are responsible for verifying how they read the event. An API/event owner may coordinate versioning and compatibility decisions. QA supports contract tests; platform supports schema registries or pipelines where present.

**Writing an ADR does not replace discussion**, but it turns discussion outcomes into traceable knowledge.

## 17. Collaborating Through Incidents and Post-Deployment Bugs

A production incident can reveal that:
- Tests missed real-world cases.
- Ownership was unclear.
- Alerts lacked an owner.
- Runbooks were outdated.
- One team changed an API without notifying consumers.
- Quality gates checked the wrong risks.
- The system lacked rate limits or recovery mechanisms.

Incident reviews should uncover the **systemic conditions that allowed the incident to happen and persist**, rather than merely identifying who wrote the last line of code.

### What a Useful Post-Incident Review Should Answer

1. What happened and who was affected?
2. When did the first signal appear?
3. How did the system and processes respond?
4. Which assumptions proved wrong?
5. Why did pre-release checks miss it?
6. What gaps existed in ownership or handoffs?
7. Which mitigations worked?
8. What changes are needed in tests, gates, observability, or processes?
9. Who owns each action and when will it be reviewed?

### Blameless Does Not Mean Accountless

A review without personal blame still requires:
- A clear owner for each corrective action.
- A deadline or trigger.
- Prioritization by risk level.
- Evidence of completion.
- Updated runbooks and shared knowledge.

The goal is to make it safe for participants to report mistakes and learn from the system while ensuring improvement actions actually happen.

## 18. Illustrative RACI for a Multi-Boundary Change

The table below illustrates role allocation for an order-creation API change. Each organization should adapt it to actual authority and team structure.

| Activity | Product/domain | Developer/team owner | Reviewer/tech lead | QA | Security | Platform/SRE |
| --- | --- | --- | --- | --- | --- | --- |
| Confirm business rules | **A/R** | C | C | C | I | I |
| Design API/domain | C | **R** | **A** | C | C | C |
| Implement logic and unit tests | I | **A/R** | C | C | C | I |
| Test strategy/acceptance | C | R | C | **A/R** | C | I |
| Assess permissions/sensitive data | C | R | C | C | **A/C** | C |
| CI/CD and artifacts | I | R | C | C | C | **A/R** |
| Rollout/observability | I | R | C | C | C | **A/R** |
| Monitor business behavior | **A** | R | C | C | I | C |

`A` is accountable for the final decision within the assigned scope; `R` executes the work; `C` is consulted; `I` is informed.

The table is only useful when:
- Each activity has a clearly accountable owner.
- Anyone assigned `A` has both authority and information to decide.
- `C` is not confused with a mandatory approver.
- The table does not replace actual communication during a change.

In a small team, one person may hold multiple roles. Do not maintain a complex matrix for every ticket; apply it at cross-team boundaries or recurring activities prone to falling through cracks.

## 19. Preventing Ownership From Becoming a Silo

Clear ownership does not mean “this file is mine, nobody else can touch it.” Ownership ensures **someone maintains and decides**, while allowing others to contribute through proper processes.

### Signs of Silos

- A team withholds documentation for fear of losing control.
- Only one person knows how to deploy or modify a critical module.
- PRs sit blocked for weeks because an owner has no backup.
- Consumer teams cannot give input despite being directly affected.
- Teams optimize local metrics at the expense of whole-system experience.
- A shared library has an owner but no mechanism to accept contributions.

### How to Reduce Silos

- Use pair or mob reviews in areas with concentrated knowledge.
- Document contracts and operational procedures.
- Maintain primary and backup owners.
- Include consumer teams in contract-change reviews.
- Share appropriate test fixtures and test environments.
- Conduct knowledge transfer when people rotate or modules move.
- Use clear contribution guides and escalation paths.

**An owner safeguards quality and continuity for an area—they do not monopolize every edit.**

## 20. Managing Cross-Team Changes Without Slowing Everything Down

Cross-team changes typically fail toward one of two extremes:
- Failing to notify affected teams, leaving consumers to discover breakage at release.
- Requiring excessive approvals for every change, slowing down even trivial work.

Coordination can be tiered by **blast radius** and **contract breakage**.

| Change Scope | Appropriate Coordination Approach |
| --- | --- |
| Internal to one module, contract unchanged | Module owner and appropriate reviewer |
| Touches another module, contract stable | Consult affected owner, run integration tests |
| Changes public API or event | Consumer notification, contract review, versioning/deprecation |
| Changes critical data schema | Data owner, migration plan, backup/rollback, reconciliation |
| Changes security or permissions | Early engagement of security/domain owner |
| Changes shared platform | Platform owner and representative consumers, phased rollout |

### Review Response-Time Agreements

If an owner becomes a bottleneck, teams can agree on:
- Initial response-time expectations.
- Backup reviewers.
- Escalation rules.
- Which cases require mandatory approval.
- How to proceed when an owner is unavailable.

Never bypass owner reviews automatically just because they are slow. If reviews are chronically delayed, fix ownership structure, capacity, or approval scope.

## 21. Java Example: Separating Responsibilities While Keeping Contracts Clear

Suppose order cancellation has two parts:
- **OrderCancellationPolicy** decides whether an order can be cancelled based on its status.
- **OrderCancellationService** coordinates loading the order, checking permissions, and updating status.

Java 17 example:

~~~java
import java.util.Objects;

enum OrderStatus {
    PENDING,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}

record Order(String id, String ownerId, OrderStatus status) {
    Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(ownerId, "ownerId");
        Objects.requireNonNull(status, "status");
        if (id.isBlank() || ownerId.isBlank()) {
            throw new IllegalArgumentException("invalid order");
        }
    }
}

@FunctionalInterface
interface OrderCancellationPolicy {
    boolean canCancel(Order order);
}

final class DefaultOrderCancellationPolicy
        implements OrderCancellationPolicy {
    @Override
    public boolean canCancel(Order order) {
        Objects.requireNonNull(order, "order");
        return order.status() == OrderStatus.PENDING
                || order.status() == OrderStatus.CONFIRMED;
    }
}

interface OrderRepository {
    Order findRequired(String orderId);
    void markCancelled(String orderId);
}

@FunctionalInterface
interface OrderAuthorization {
    boolean canCancel(String actorId, Order order);
}

final class OrderCancellationService {
    private final OrderRepository repository;
    private final OrderCancellationPolicy policy;
    private final OrderAuthorization authorization;

    OrderCancellationService(
            OrderRepository repository,
            OrderCancellationPolicy policy,
            OrderAuthorization authorization) {
        this.repository = Objects.requireNonNull(repository);
        this.policy = Objects.requireNonNull(policy);
        this.authorization = Objects.requireNonNull(authorization);
    }

    void cancel(String actorId, String orderId) {
        Objects.requireNonNull(actorId, "actorId");
        Objects.requireNonNull(orderId, "orderId");

        Order order = repository.findRequired(orderId);
        if (!authorization.canCancel(actorId, order)) {
            throw new SecurityException("not allowed to cancel order");
        }
        if (!policy.canCancel(order)) {
            throw new IllegalStateException("order cannot be cancelled");
        }
        repository.markCancelled(orderId);
    }
}
~~~

This example illustrates clear boundaries:
- **Policy** owns status rules.
- **Authorization** owns permission decisions by actor and order.
- **Service** coordinates the sequence of load, checks, and write.
- **Repository** owns persistence mechanics.

In a real application, `markCancelled` must ensure safe updates under concurrent requests. Transactions, conditional updates, or optimistic locking may be needed. This example does not address concurrency and should not be treated as production-ready.

### Testing Each Responsibility

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class DefaultOrderCancellationPolicyTest {
    private final DefaultOrderCancellationPolicy policy =
            new DefaultOrderCancellationPolicy();

    @Test
    void allowsPendingAndConfirmedOrders() {
        assertTrue(policy.canCancel(
                new Order("O-1", "U-1", OrderStatus.PENDING)));
        assertTrue(policy.canCancel(
                new Order("O-2", "U-1", OrderStatus.CONFIRMED)));
    }

    @Test
    void rejectsShippedAndCancelledOrders() {
        assertFalse(policy.canCancel(
                new Order("O-3", "U-1", OrderStatus.SHIPPED)));
        assertFalse(policy.canCancel(
                new Order("O-4", "U-1", OrderStatus.CANCELLED)));
    }
}
~~~

Policy tests require no database. A separate test for the service can verify that:
- Unauthorized actors do not mutate the repository.
- Orders in disallowed states are not updated.
- Valid, authorized orders are updated according to contract.
- When the repository fails, the service does not pretend to succeed.

### Who Reviews Which Part?

| Changed Area | Owner/Expertise Needed |
| --- | --- |
| Cancellable states | Domain owner |
| Caller authorization check | Security/domain owner |
| Orchestration sequence and error handling | Developer/service owner |
| Atomic updates, transactions | Data/service owner |
| Cancellation scenarios and user outcomes | QA/product |
| Alerts, logs, rollback | Service owner/operations |

Not every PR needs six approvers. The table simply shows **who needs awareness or decision input** when a change touches their area of responsibility.

## 22. Definition of Ownership: Documenting Who Owns What

A simple ownership map can include:

~~~text
MODULE / DOMAIN:
Purpose:
Code scope:
Data scope:
Public APIs / Events:
Primary owner:
Backup owner:
Domain decision owner:
Required reviewers:
Security contact:
Operational owner:
Consumers / dependent teams:
Definition of Done:
Required tests / quality gates:
Build / test / deploy instructions:
Dashboards / alerts:
Runbook / rollback:
Known risks:
Escalation path:
Last reviewed:
~~~

Sensitive details do not need to be exposed publicly in the repository. It can point to appropriate internal systems as long as authorized people can locate them when needed.

### Ownership Maps Must Be Maintained

Update when:
- A module is split or merged.
- An API becomes public or gains new consumers.
- Teams transfer responsibilities.
- A shared dependency or platform changes.
- A service changes environments or operating models.
- An owner leaves the team.
- An incident reveals unclear escalation paths.

A stale ownership map can be worse than none because it creates a false belief that someone is accountable.

## 23. Anti-Patterns in Collaboration and Responsibilities

### 23.1. “QA Will Catch the Bugs”

Developers skip writing tests and reviewers skip edge cases because they assume QA holds final responsibility. Bugs surface late and are hard to pinpoint.

**How to improve:** Developers protect logic and contracts at appropriate layers; QA drives strategy and independent verification.

### 23.2. “Dev Is Done, Ops Will Run It”

No dashboards, runbooks, or rollback plans exist; during incidents, operations must guess how the service behaves.

**How to improve:** The service team provides operability and partners with SRE prior to release.

### 23.3. “Security Approved It, So the Code Is Safe”

A single review does not guarantee every endpoint, access path, and future change remains protected.

**How to improve:** Security guides design and controls; developers and owners maintain tests and enforcement in code.

### 23.4. “The Owner Must Edit Every File”

Ownership turns into a bottleneck monopoly; PRs wait on one person and knowledge concentrates.

**How to improve:** Owners safeguard contracts, review by risk, maintain backups, and welcome contributions.

### 23.5. “Nobody Objected, So Everyone Agrees”

Affected parties were never notified or did not understand the change until deployment exposed the issue.

**How to improve:** Identify consumers and stakeholders early; record decisions and compatibility plans.

### 23.6. “Everyone Is Responsible” With No Decision-Maker

Disagreements drag on, tickets stall, and teams point fingers at one another.

**How to improve:** Assign an accountable owner for each decision and establish an escalation path.

### 23.7. “Having CODEOWNERS Is Enough”

A file lists reviewers but does not ensure owners understand risks, remain active, or hold authority.

**How to improve:** Audit ownership maps, backups, approval permissions, and response times.

### 23.8. “Done Means the Code Is Merged”

Tests, migrations, documentation, and observability remain incomplete while the ticket is closed.

**How to improve:** Apply risk-based DoD and verify operational readiness when changes require it.

### 23.9. Reviews Focus Only on Style

A PR has clean formatting and naming yet misses authorization or corrupts transactions.

**How to improve:** Automate style checks so reviewers focus on behavior, boundaries, and risks.

### 23.10. Finding Someone to Blame Instead of Conditions That Caused Failure

After an incident, the team merely tells the author to be more careful. No tests, alerts, or processes change.

**How to improve:** Analyze the system, assign owned action items, and verify effectiveness afterward.

## 24. Measuring Collaboration Effectiveness Without Individual Rankings

Useful signals to observe:
- Wait time for owner reviews.
- Rate of PRs reworked due to unclear requirements.
- Number of cross-team breaking changes discovered late.
- Percentage of incident action items completed.
- Number of alerts without an owner or runbook.
- Percentage of modules with primary and backup owners.
- Onboarding time to learn how to test and deploy a module.
- Number of contract breakages where consumers were not notified.

Interpret carefully:
- Long review wait times may stem from oversized PRs or understaffing, not poor reviewers.
- Discovered bug counts may rise because QA and tests improved.
- Low incident counts may reflect low traffic rather than strong ownership.
- Faster PR merges may result from rubber-stamp reviews.
- High action-item closure rates do not guarantee reduced recurrence.

**Never use these metrics to rank or blame individuals mechanically.** They are tools to spot process bottlenecks and improve collaboration.

### Qualitative Evaluation Questions

- Do newcomers know whom to ask when a contract is unclear?
- Are consumer teams notified before an API changes?
- Can developers run tests and reproduce bugs without requesting unnecessary permissions?
- When an alert fires, does the on-call engineer know the first step?
- Do reviewers understand the scope of decisions they are approving?
- Can a team contribute to a shared component without creating organizational dependencies?

Feedback from these questions often explains metrics better than numbers alone.

## 25. End-to-End Collaboration Workflow for a Change

A practical workflow can include:

1. **Clarify the problem:** product/domain owner confirms goals, states, rules, and acceptance criteria.
2. **Identify scope:** developer locates affected modules, APIs, data, and consumers.
3. **Engage the right expertise:** invite security, platform, QA, or data owners when their boundaries are affected.
4. **Align on decisions:** record trade-offs, contracts, owners, and invariants that must hold.
5. **Implement within boundaries:** developer writes code, tests, and docs within ownership scope.
6. **Focused review:** reviewer/owner checks behavior, risks, dependencies, and changeability.
7. **Verify:** CI, QA, and integration tests provide risk-appropriate evidence.
8. **Prepare operations:** service owner/SRE verifies metrics, alerts, runbooks, and rollback as needed.
9. **Controlled rollout:** execute canary/rollout per an appropriate plan.
10. **Monitor and learn:** observe metrics, errors, and user feedback; update tests, gates, and ownership if gaps surface.

Not every task needs a meeting at every step. For small changes, several steps happen naturally through PRs and checklists. For major API, data, or security changes, early consultation and explicit decision records are essential.

## 26. Case Study: Order Status Change Across Three Teams

A system has:
- **Order team:** owns Order Service and order states.
- **Warehouse team:** consumes events to prepare shipments.
- **Mobile team:** displays order status and lets users request cancellation.

New requirement: confirmed orders may be cancelled before the warehouse starts packing.

### Without Clear Ownership

The Order team adds `CANCEL_REQUESTED`, yet:
- Warehouse team only recognizes `CONFIRMED` and `CANCELLED`.
- Mobile team displays `CANCEL_REQUESTED` as an unknown status.
- It is unclear who emits events and who handles orders already being picked.
- No one decides whether inventory is restored.
- Every team’s tests stay green against the old model.

The issue is not simply a missing enum value. It is a **cross-boundary contract change**.

### How to Coordinate

1. **Product/domain owner** defines valid cancellation timing, user outcomes, and handling when packing has begun.
2. **Order team** owns authoritative states, transitions, and API/event contracts.
3. **Warehouse team** confirms required events, idempotency, and late-arriving event handling.
4. **Mobile team** confirms display behavior, retries, and backward compatibility with older app versions.
5. **QA** builds a matrix of states, event ordering, duplicate requests, and dependency failures.
6. **Security** is consulted on cancellation authorization.
7. **Platform/SRE** confirms metrics for event lag, consumer errors, and rollback capability.
8. Teams align on rollout and stop conditions.

### Required Contracts and Tests

- Only the order owner or an authorized actor may request cancellation.
- Valid transitions are defined by state and timing.
- Consumers can receive duplicate events without executing side effects twice.
- New events are compatible or carry proper versioning/migration.
- Older mobile clients have verified fallback behavior.
- Metrics exist to detect delayed events or unprocessed consumer messages.
- A reconciliation process handles divergence between Order and Warehouse states.

### Who Decides What?

Order team owns state and event contracts; Warehouse team owns warehouse-side processing; Mobile team owns client presentation and interaction; product/domain owner decides business rules; QA and specialists participate in verification. No single team can unilaterally alter the entire contract while ignoring consumers.

**Lesson:** Clear ownership does not eliminate collaboration. It tells each team what it must guarantee and which changes require consulting others.

## 27. Module Ownership Agreement Template

Teams can start with this concise template:

~~~text
MODULE / DOMAIN:
Purpose:
Code scope:
Data scope:
Public APIs / Events:
Primary owner:
Backup owner:
Domain decision owner:
Required reviewers:
Security contact:
Operational owner:
Consumers / dependent teams:
Definition of Done:
Required tests / quality gates:
Build / test / deploy instructions:
Dashboards / alerts:
Runbook / rollback:
Known risks:
Escalation path:
Review date:
~~~

This template does not require filling every slot with an individual name. If a role is unassigned, explicitly record the **gap to be resolved** rather than entering a generic group name to create an illusion of ownership.

## 28. Practice Exercises

### Exercise 1 — Distinguishing Shared Responsibility from Ownership

A PR changes order total calculation. The developer says “QA will check it”; QA says “I only test against acceptance criteria”; Product says “I already wrote the requirements”; the reviewer checks only style.

Identify which responsibilities are falling through the cracks. Propose who should:
- Confirm rounding rules.
- Write unit tests.
- Review edge cases.
- Check the API response.
- Verify business outcomes.
- Monitor discrepancies after deployment.

*Hint:* Many roles contribute, but each decision must have an ultimate owner.

### Exercise 2 — Designing a RACI for a Database Migration

A migration changes a monetary column type and transforms historical data. Create a RACI table for:
- Defining semantics and currency units.
- Designing the migration.
- Checking legacy data.
- Backup/restore.
- Integration testing.
- Deployment.
- Post-migration reconciliation.
- Rollback or forward-fix.

State who holds decision authority when a product deadline conflicts with data risk.

### Exercise 3 — Unresponsive CODEOWNERS

A critical module has only one owner. That person is away for two weeks, and a security-fix PR is waiting for review.

Propose:
- How to handle the immediate situation under organizational authority.
- A backup-owner mechanism.
- Updates to CODEOWNERS/ownership maps.
- Ways to prevent single-person knowledge concentration.
- Escalation rules that do not bypass essential controls.

### Exercise 4 — Cross-Team Review

The Order team wants to rename event `OrderPaid` to `PaymentCompleted`. Three consumer teams have not been notified.

List whom to consult, which contracts to verify, compatibility strategies, and conditions for removing the old event. Explain why a producer team should not unilaterally decide when to stop supporting consumers.

### Exercise 5 — Post-Release Bug Caught After QA

An authorization bug appears in production even though QA tested valid cases. The team proposes asking QA to increase manual testing.

Analyze which layers of control should be reviewed:
- Acceptance criteria and threat model.
- Unit/integration tests.
- Authorization policy.
- Code review/ownership.
- Observability and incident response.

Propose actions with owners and completion evidence; avoid merely adding “QA should be more careful.”

### Exercise 6 — Developer and SRE Disagree on Retries

A developer wants to retry five times on all HTTP errors; the SRE worries the downstream dependency is overloaded.

Describe:
- What data should be collected.
- Who owns the retry/idempotency contract.
- The roles of timeouts, backoff, jitter, and concurrency limits.
- Which tests are needed.
- Which metrics confirm the policy does not amplify incidents.

### Exercise 7 — Writing Risk-Based Definitions of Done

Create two DoDs:
1. Fixing text copy on an internal UI screen.
2. Changing payment flows and migrating data.

Compare the required conditions and explain why both should not use the same heavy checklist.

### Exercise 8 — Blameless Incident Review

An incident occurred because a consumer failed to handle a new event. The producer merged code after one reviewer approved, but there were no contract tests or consumer notifications.

Write post-incident review questions and action items covering:
- Contract changes.
- Ownership and notification.
- Contract tests.
- Rollout.
- Monitoring.
- Owners and deadlines.

Do not attribute the entire cause to an individual reviewer or developer.

## 29. Knowledge Check

**Question 1.** Is code quality solely the developer’s responsibility?

*Answer:* No. Developers are responsible for the changes they create, but quality also depends on requirements, reviews, testing, platform, security, deployment, and operations.

**Question 2.** Is “everyone is responsible” enough to establish ownership?

*Answer:* No. You must specify who executes, who makes the final decision, who is consulted, and who must be informed for each key activity.

**Question 3.** Does CODEOWNERS guarantee changes receive quality reviews?

*Answer:* No. It assists with routing ownership; you still need active owners, focused reviews, and appropriate approval rules.

**Question 4.** Can QA write all unit tests instead of developers?

*Answer:* No. Developers should protect logic and contracts close to the code; QA supports strategy, scenarios, and independent verification across appropriate layers.

**Question 5.** Is SRE solely responsible for a service’s operability?

*Answer:* No. SRE/platform provides foundations and expertise; the service team must still build metrics, timeouts, runbooks, and understand its service’s behavior.

**Question 6.** When changing an event, can the producer team unilaterally delete the old version?

*Answer:* Not while consumers still depend on it. You need consumer visibility, compatibility, deprecation timelines, and transition criteria.

**Question 7.** Is an identical DoD for every kind of change good?

*Answer:* A baseline DoD creates alignment, but verification depth should scale with the risk and scope of the change.

**Question 8.** Does a blameless incident review mean no owners are assigned for corrective actions?

*Answer:* No. Avoiding personal blame still requires owners, deadlines, completion evidence, and effectiveness checks.

**Question 9.** Does clear ownership mean only the owner can edit the code?

*Answer:* No. Owners safeguard contracts and quality; others can still contribute through proper review and coordination processes.

**Question 10.** What are signs that shared responsibility has become diffused?

*Answer:* No one decides contracts, alerts have no owner, consumers go unnotified, testing is tossed back and forth, or incident actions lack owners.

## Key Takeaways

**Code quality is a shared responsibility with clear ownership.** Developers protect the changes they create; reviewers inspect decisions and risks; QA supports verification strategy; tech leads and domain owners clarify technical and business boundaries; security protects trust boundaries; platform/SRE enables deployability and operability; product confirms user value and expected behavior. Every team must know **what it owns, which contracts it maintains, who holds decision authority, and when to consult other teams**. CODEOWNERS, Definition of Done, RACI, ADRs, and incident reviews matter only when used to clarify accountability and produce evidence. A collaborative team does not toss quality over the wall between roles; they protect outcomes together while keeping **owners, boundaries, and actions** clear so nothing critical falls through the cracks.
