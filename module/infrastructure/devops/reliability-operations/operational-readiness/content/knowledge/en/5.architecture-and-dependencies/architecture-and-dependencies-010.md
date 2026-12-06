# Recording Design Decisions Alongside Unmitigated Risks

During design and preparation to promote a service into production, teams routinely choose among competing architectural options. Each choice carries rationale, assumptions, benefits, and trade-offs: sharing one database or splitting data stores, synchronous calls or queue-based processing, single-region or multi-region deployment, self-managing a component or adopting an external service. Some risks can be reduced through technical controls; others remain because eliminating them costs too much or the organization deliberately accepts the trade-off.

**Recording design decisions alongside unmitigated risks** helps the team understand why the system has its current shape, which assumptions are in force, and who owns the residual risk. Within **DevOps Reliability Operations – Operational Readiness**, this information is a key input to Operational Readiness Reviews (ORR), capacity planning, change management, incident response, and operational handoff.

An architecture diagram shows only components and connections. It does not explain why the team picked that option, which options were rejected, which constraints were accepted, or what would trigger revisiting the decision. Likewise, a risk list naming issues without linking them to decisions, controls, and approvers rarely helps on-call responders act. Both records must be maintained and tied to real evidence.

## Why Record Architectural Decisions?

Architectural decisions shape how a service operates over the long term. When rationale lives only in the designers' heads, new team members can mistake an intentional limit for a misconfiguration, or alter a component unaware of the assumptions the system relies upon.

Recording decisions helps:

- **Preserve context:** Readers see which problem needed solving, which requirements mattered, and what constraints existed at decision time.
- **Explain choices:** Reasons for picking an option and rejecting others are documented, avoiding repeated debates.
- **Clarify trade-offs:** The team understands gained benefits, added costs, technical limits, and reliability impact.
- **Support operations:** On-call engineers see which components are single points of failure, which dependencies have caps, which degraded modes are supported, and when to escalate.
- **Track risks:** Residual risks have owners, treatments, acceptance conditions, and review dates.
- **Support change:** When load, architecture, vendors, or business requirements shift, teams know which decisions require re-evaluation.

A recorded decision is not permanently valid. Records must indicate status and applicability windows so readers do not treat past choices as immutable rules.

## What Is an Architecture Decision Record (ADR)?

An Architecture Decision Record (ADR) is a concise record capturing an important architectural decision. An ADR typically focuses on one well-scoped decision rather than attempting to document the whole system. Multiple ADRs can link together to trace how an architecture evolved over time.

For example, a service may maintain separate ADRs covering:

- Communication between APIs and background workers.
- Transactional database choice and backup strategy.
- Service-to-service authentication approach.
- Canary deployment and rollback mechanisms.
- Timeout, retry, and circuit-breaker policies for external providers.
- Multi-region deployment topology or disaster recovery procedures.

An ADR should capture the decision and rationale as of decision time. When an approach changes, author a new ADR referencing the old one and mark the old record `Superseded` or `Deprecated` per convention. Never rewrite history to make a new decision appear as if it always existed.

## What to Include in an ADR

No single ADR template is mandatory across all organizations. A useful record typically includes the following sections:

| Element | What to Document |
|---|---|
| ID and title | Unique identifier and title expressing the decision |
| Status | Proposed, Accepted, Rejected, Deprecated, or Superseded |
| Date and scope | Timestamp, service, environment, version, and affected components |
| Participants and owner | Proposer, reviewers, approver, and maintainer |
| Context | Problem to solve, goals, constraints, and current conditions |
| Decision drivers | Latency, availability, security, data, cost, skill, and timeline requirements |
| Options considered | Evaluated alternatives with pros and cons |
| Decision | Selected option and applicability scope |
| Rationale | Why the chosen option fits best in the current context |
| Consequences | Benefits, trade-offs, limits, operational work, and long-term impact |
| Risks and assumptions | Residual risks, assumptions needing validation, and invalidation triggers |
| Evidence | Links to tests, diagrams, benchmarks, threat models, vendor docs, or drill results |
| Links | Related ADRs, risk tickets, runbooks, service profiles, and ORR records |

A good ADR can be brief yet must give someone absent from the meeting enough detail to grasp the problem, choices, and consequences. Avoid vague statements such as "agreed to use technology X because it fits". State which requirements made X fit, what conditions were assumed, and what limits the team accepted.

### Decision Status

Status indicates the lifecycle stage of a decision:

- **Proposed:** Under review; not yet a basis to treat as final configuration.
- **Accepted:** Approved by authorized decision-makers and active within its stated scope.
- **Rejected:** Evaluated and declined; rationale remains helpful if similar context recurs.
- **Deprecated:** No longer recommended, though it may remain in legacy systems.
- **Superseded:** Replaced by a newer decision; link to the superseding ADR.

Status must match reality. A `Proposed` ADR must not serve as evidence that a control is deployed. If an `Accepted` decision has unfinished implementation work, state those conditions explicitly and link open work items.

## Distinguishing Decisions, Assumptions, Issues, and Risks

These related concepts are not interchangeable:

| Concept | Meaning | Example |
|---|---|---|
| Decision | A choice made or proposed among options. | Process notifications asynchronously via a message queue. |
| Assumption | Something treated as true to proceed with design, not yet fully verified. | The vendor can sustain a minimum quota of 500 req/sec. |
| Issue | An event or defect that has already occurred and needs fixing. | Queue consumer currently fails on payloads exceeding size limits. |
| Risk | An uncertain future event that could occur and impact objectives. | If quota drops, queue backlog could grow and delay notifications. |
| Dependency | A component, team, or vendor a service relies on for a function. | Identity service, database, DNS, or payment API. |

An unverified assumption can generate a risk. A realized issue can shift the likelihood or impact of other risks. Once a risk materializes, convert it into an issue or incident and track remediation—do not keep tracking it as a hypothetical future event.

## Recording Residual Risks

A risk is the possibility of an event occurring and affecting objectives. To state it clearly, use the structure:

**Due to [cause or condition], [unwanted event] may occur, leading to [impact on users, data, operations, or organization].**

Example: "Due to reporting and transactional services sharing a database cluster, when reporting runs heavy queries at month-end, I/O resources can suffer contention, raising order-creation latency and breaching SLOs."

This phrasing is far more concrete than a label like "database overload" because it identifies cause, event, and potential consequence. A risk record should include:

- Risk ID and cause–event–impact statement.
- Affected components, business flows, and users.
- Triggers or observable early warning signs.
- Likelihood and impact ratings under the organization's scale.
- Existing controls and evidence showing they operate.
- Residual risk remaining after controls apply.
- Treatment plan, owner, due date, and status.
- Authorized approver if the organization chooses to retain the risk.
- Review date or triggers requiring reassessment.

### Inherent Risk and Residual Risk

**Inherent risk** is the risk level before accounting for controls. **Residual risk** is the risk remaining after controls are implemented and evaluated.

For example, synchronous calls to a payment API carry the risk of hanging requests when the vendor slows down. The team implements timeouts, circuit breakers, concurrency caps, and transaction status inquiries. These controls reduce incident probability or impact, yet do not eliminate the chance of prolonged vendor downtime or temporary unknown states. Residual risk must be documented alongside reconciliation procedures and customer support guidance.

Never automatically rate residual risk as low merely because controls exist on paper. Provide evidence such as live configs, test results, drill logs, or vendor confirmations. If a control is unimplemented or unverified, state that explicitly.

## Assessing Risk Levels

Organizations may use qualitative scales, likelihood–impact matrices, or quantitative models. Consistency in definition and contextual application is what matters.

| Level | Likelihood (Example) | Impact (Example) |
|---|---|---|
| Low | Rare; trigger conditions unlikely | Minor impact, simple workaround, no critical data affected |
| Medium | Possible under known conditions | Subset of users affected or notable operational intervention needed |
| High | Likely or observed multiple times | Critical business flow disrupted, SLO breached, or urgent recovery needed |
| Critical | Frequent under current conditions or imminent warning signs | Data loss, security/safety impact, severe transaction errors, or broad outage |

These thresholds are illustrative; exact criteria must follow your organization's risk governance policy. When evaluating impact, consider user scope, outage duration, recoverability, compliance obligations, data integrity, and cascading effects.

Scores do not replace judgment. A low-likelihood risk causing unrecoverable data loss may still justify strong mitigations or a No-Go decision. When a matrix collapses multiple impact dimensions into one rating, add qualitative notes so approvers understand the nature of the risk.

## Choosing Risk Treatments

Common treatment options include:

- **Avoid:** Alter design or scope to eliminate the risky activity. For example, exclude a feature lacking data protection controls from the release.
- **Mitigate:** Reduce likelihood or impact via technical and operational controls, such as timeouts, bulkheads, backups, access checks, or rate limits.
- **Transfer or share:** Allocate part of the responsibility or loss via contracts, insurance, or vendor SLAs. This does not remove the service owner's responsibility to users.
- **Accept:** Retain residual risk within bounds approved by authorized roles, paired with monitoring and response plans.

Not every risk needs complete elimination. Some mitigations cost more than the risk reduction they buy; an organization can accept residual risk when impact is understood and authorized roles approve. Acceptance must specify scope, expiration, or review conditions. "Accepting" never means ignoring the risk or dumping it onto on-call responders.

## Who Holds Authority to Accept Risk?

Whoever discovers a risk does not automatically hold authority to accept it. Distinguish remediation owners, service owners, and risk-acceptance authorities.

| Role | Responsibility |
|---|---|
| Discoverer | Describes the scenario, evidence, and potential impact |
| Risk owner | Tracks the risk, coordinates treatments, and updates status |
| Control owner | Implements, maintains, and supplies evidence for controls |
| Service owner | Owns overall readiness and coordinates across dependencies |
| Business / risk approver | Accepts risk within delegated authority and confirms business trade-offs |
| SRE / Operations | Evaluates detectability, response, recovery, and SLO impact |
| Security / Privacy or domain specialists | Evaluates domain-specific risks and required controls |

For risks affecting data, security, contractual commitments, or safety, approvers must align with organizational delegation policies. A service owner cannot unilaterally accept every risk type when policy requires sign-off from another role.

An acceptance record should name the approver, role, date, scope, rationale, conditions, expiration date, and mandatory re-evaluation triggers. Escalate risks exceeding local authority to qualified decision-makers.

## Linking ADRs, Risk Registers, and Operational Evidence

ADRs and risk registers serve distinct roles yet must cross-reference each other. ADRs answer "what did the team decide and why"; risk registers answer "what can still go wrong, what is the impact, and who manages it". Operational evidence answers "do the controls actually exist and work".

A traceability chain can flow as follows:

~~~text
Business requirements
      |
      v
Architecture Decision Record (ADR)
      |
      +----> Options and consequences
      |
      v
Related risks in Risk Register
      |
      +----> Controls and residual risk
      |
      v
Evidence: tests, dashboards, configs, drills
      |
      v
Operational Readiness Review (ORR)
      |
      +----> Go / Conditional Go / No-Go
      |
      v
Runbooks, owners, and review schedule
~~~

For example, an ADR selects a single database for both transactions and reporting to reduce operational overhead. The ADR states this holds within current load assumptions. The risk register links the risk of reporting queries impacting transactions; controls include read replicas, query limits, batch schedules, resource governance, and saturation alerts. Evidence includes concurrent transaction-plus-reporting load tests, I/O dashboards, replica lag tests, and backlog runbooks.

If evidence shows controls fall short, the risk must be reassessed. An `Accepted` ADR does not automatically mean associated risks are accepted. Track the two states independently: whether the architectural decision is approved, and whether residual risk has authorized acceptance.

## Sample ADR Template

The example below illustrates ADR structure. Service names, options, and data are illustrative for learning documentation structure.

~~~markdown
# ADR-014: Offload Notification Processing to a Message Queue

- Status: Accepted
- Date: 2026-12-01
- Service: order-processing
- Decision owner: Platform Architecture
- Service owner: Order Service Team
- Scope: Order confirmation emails and status notifications

## Context

Notification traffic spikes during order bursts. Sending notifications
synchronously increases order-creation latency and couples order intake
directly to email provider responsiveness.

## Options considered

1. Call the email provider synchronously during order creation requests.
2. Enqueue notifications onto a message queue processed by workers.
3. Persist events in a transactional outbox, then publish to a queue.

## Decision

Adopt a transactional outbox paired with a message queue to decouple
notifications from order requests and reduce lost-event risk when the
database commits but message publishing fails.

## Consequences

- Order requests no longer wait on the email provider.
- Requires operating queues, workers, retries, and dead-letter queues.
- Notifications may arrive delayed; ordering semantics must be defined.
- Requires idempotency mechanisms to avoid duplicate sends.

## Residual risks

- Email provider may throttle quotas or go down.
- Queues can build backlogs during peak campaigns.
- Failed messages can accumulate in dead-letter queues if unattended.

## Controls and evidence

- Monitor queue depth, message age, and delivery success rate.
- Test retries, duplicate deliveries, and replay.
- Runbook: handling notification backlogs and dead-letter messages.
- Evidence: load-test report, dashboard, and recovery drill.

## Review triggers

- Changes in email provider or quotas.
- Peak traffic exceeding current assumptions.
- Changes in notification delivery timeliness requirements.
~~~

In real documentation, replace example role names with concrete individuals or teams, and link to your ADR repository, risk register, and test IDs. Never present future plans under "Controls and evidence" in a way that looks already deployed.

## Sample Residual Risk Record

A risk register can track each risk as an independent record:

~~~yaml
id: RISK-021
title: Queue backlog delays customer notifications
service: order-processing
related_decisions:
  - ADR-014
statement:
  cause: "Email provider quota is lower than forecast peak"
  event: "Queue backlog grows during a campaign"
  impact: "Customers receive order notifications late"
inherent:
  likelihood: High
  impact: Medium
controls:
  - "Queue depth and oldest-message-age alerts"
  - "Provider quota monitoring"
  - "Retry with exponential backoff and jitter"
  - "Dead-letter queue with replay procedure"
residual:
  likelihood: Medium
  impact: Medium
  evidence:
    - "Peak load test report"
    - "Alert delivery exercise"
    - "Notification backlog runbook"
treatment: Mitigate
risk_owner: "Messaging Operations"
control_owner: "Order Service Team"
acceptance:
  status: Pending
  approver: null
  accepted_at: null
review:
  due_date: "2027-01-15"
  triggers:
    - "Provider quota changes"
    - "Campaign peak exceeds forecast"
~~~

Risk ratings, owners, and dates here are illustrative. When applying, use your organization's taxonomy and date formats. Without formal approval, acceptance status must show `Pending` or equivalent; never populate placeholder approver names.

## Example: Accepting a Dependency Risk

Suppose an order-processing service calls a payment provider API synchronously to confirm transactions. The team chose synchronous calls because business rules require confirmation before marking orders paid.

The ADR documents evaluated options: synchronous calls, asynchronous processing, or async intake followed by status polling. Synchronous execution was chosen because the business journey requires immediate confirmation. Consequently, payment latency and availability depend on the provider.

The team implements timeouts, circuit breakers, concurrency caps, idempotency keys, and post-timeout status inquiry. Controls are tested by simulating a slow provider, error responses, disconnects after transaction receipt, and late responses. The runbook details identifying unknown-state transactions and reconciling before retrying.

Even with controls, the residual risk remains that the provider could go down or return no results for extended periods, preventing users from completing payments during that window. The risk register documents impact, workarounds, owner, triggers, and authorized approver. If accepted, the acceptance carries a review expiration date and conditions to switch to a backup option if provider quotas or availability change.

In ORR, the team presents the ADR, risk register, test results, dependency dashboards, runbooks, and drill evidence. Reviewers may conclude `Conditional Go` if reconciliation and escalation work while one pre-launch condition remains, or `No-Go` if there is no way to determine whether transactions were processed after timeouts. Decisions must rest on evidence and organizational risk appetite.

## When Should Decisions and Risks Be Revisited?

Update ADRs and risk registers whenever underlying conditions shift. Common triggers include:

- Traffic, workload mix, or business cycles exceed initial assumptions.
- SLOs, security, privacy, or contractual requirements change.
- Dependencies are replaced, upgraded, or undergo quota, SLA, or region changes.
- Tests, drills, or incidents reveal behavior diverging from ADR predictions.
- Controls are disabled, lose maintainers, or lack current validity evidence.
- Cost, team capacity, or platform technology renders the current approach unsuitable.
- Residual risks cross thresholds or acceptance windows expire.

When reviewing, do not merely flip ADR status. Check linked risks, runbooks, dashboards, dependency maps, and ORR conditions. If choosing a new design, author a superseding ADR linked to the prior one to preserve history. If risks drop further, update evidence and reassess residual risk.

## Common Mistakes

- **Writing overly terse decisions:** Naming only the chosen tech without context, alternatives, or rationale.
- **Turning every implementation detail into an ADR:** Bloats records and hides major choices. Keep day-to-day operational details in runbooks or appropriate docs linked from ADRs.
- **Editing decision history:** Overwriting old ADRs when designs evolve hides how the architecture progressed.
- **Lumping all risks into one generic item:** Erases individual owners, impacts, and treatments.
- **Confusing planned controls with working controls:** Plans or open tickets are not deployment evidence.
- **Accepting risk without authority:** Implementers marking risks "accepted" without proper approver sign-off.
- **Omitting review dates:** Leaving risks open indefinitely despite shifting quotas, traffic, or vendors.
- **Failing to link ORR and runbooks:** Responders cannot locate needed context during incidents.
- **Relying solely on aggregate scores:** A low composite score can mask catastrophic data-loss or critical-flow outage risks.

## Checklist for ORR

Before approving launch, reviewers can verify:

- ADRs for major architectural decisions show clear status, scope, owners, and rationale.
- Alternatives considered and operational consequences are documented.
- Critical dependencies and assumptions around quotas, SLAs, latency, support, and failure modes are confirmed.
- Linked risks appear in the risk register with cause–event–impact descriptions.
- Inherent risk, active controls, and residual risk are clearly separated.
- Controls carry evidence from live configs, tests, dashboards, or drills.
- Every risk lists a risk owner, control owner, actions, due date, and review triggers.
- Accepted risks show authorized approvers, scope, and expiration dates.
- Runbooks explain how to detect, mitigate, recover, and escalate when risks materialize.
- Go, Conditional Go, or No-Go decisions record open findings and launch conditions.

If a choice heavily impacting reliability lacks an ADR, clarify context and consequences before handoff. If a severe risk lacks an owner or authorized acceptance, that is a gap in the launch decision. If controls remain unverified, record their status and determine whether they block launch.

## Maintaining Records After Handoff

The service owner ensures decisions and risks tied to the service stay maintained. Risk owners update status and coordinate treatments; control owners supply evidence; SRE/operations update runbooks and monitoring signals; approvers re-evaluate risks on schedule or when triggers fire.

Store records where both engineering and operations can access them, under version control, and linked from the service catalog or service homepage. Before production changes, authors should check whether the change invalidates assumptions or controls in active ADRs. After incidents, post-incident review findings may lead to new ADRs, updated risk registers, or revised risk acceptance levels.

Recording design decisions alongside unmitigated risks helps organizations preserve context, recognize remaining constraints, and clarify accountability when conditions shift. When ADRs, risk registers, control evidence, and runbooks stay linked, ORR can evaluate readiness on verifiable facts, and receiving operations teams gain a clear foundation for safe operation.
