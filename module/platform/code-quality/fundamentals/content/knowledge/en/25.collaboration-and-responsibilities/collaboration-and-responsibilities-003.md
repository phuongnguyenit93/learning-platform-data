# Turning Quality Requirements into Actionable Agreements

A product requirement states: “The checkout page must be fast, secure, maintainable, and reliable.” Everyone on the team agrees with the sentence, yet each person interprets it differently. Product assumes the page should load in two seconds; users assume the checkout action should complete in two seconds; backend engineers think only the API needs to respond quickly; operations focuses on error rates and recovery. When an incident happens, everyone can argue they finished their part because there was never a shared standard.

In the **Collaboration and Responsibilities** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson focuses on turning quality wishes into **agreements that can be implemented, verified, and sustained**. A good agreement gives requesters, designers, developers, testers, and operators a shared understanding of what must be true, who is accountable, what evidence is accepted, and how trade-offs are handled.

The goal is to keep source code and systems **reliable, understandable, and changeable**. That requires alignment from requirement clarification through deployment and monitoring, rather than adding a single quality gate at the end of the pipeline.

## 1. Why Must Quality Requirements Become Agreements?

Quality attributes are often stated using words that are true yet far too broad:

- Fast.
- Secure.
- Reliable.
- Maintainable.
- Scalable.
- Resilient.
- Testable.
- Backward-compatible.

These words are useful to start a conversation, but **they are not sufficient to decide whether a change passes or fails**.

| Initial Phrasing | Different Interpretations That May Arise | What Must Be Agreed |
| --- | --- | --- |
| The API must be fast | Mean latency, p95, p99, or end-to-end journey time? | Measurement point, workload, percentile, and threshold |
| The service must be reliable | Never crashes, low error rate, or self-recovers after dependency failure? | Error types, success rate, recovery time |
| Data must be secure | Encryption, authorization, auditing, or preventing log leakage? | Assets, threats, controls, and evidence |
| Code must be maintainable | Fewer lines, fewer warnings, or easy to change rules? | Specific changeability scenario and evaluation method |
| The system must scale | More users, data volume, instances, or modules? | Scale target, growth rate, and resource limits |
| Thoroughly tested | How much coverage, edge cases, or integration flows? | Risks to guard against and appropriate evidence |

Without clarification, a team can finish local work cleanly yet still miss the overall goal. A quality agreement creates **a shared, actionable understanding**.

### 1.1. An Agreement Is More Than One Number

A criterion such as “p95 under 300 ms” is still meaningless if we do not know:

- Measured from the client, gateway, or inside the service?
- Does it include queue time or only processing time?
- How many records exist in the dataset?
- What are the concurrency load and cache hit rate?
- In which environment is it measured?
- Are timeouts and errors included, or only successful requests?
- Who maintains the measurement after release?

An actionable agreement needs at minimum **goal, context, measurement conditions, acceptance threshold, evidence, accountable owner, and exception handling**.

### 1.2. Distinguishing Functional Requirements from Quality Requirements

| Requirement Type | Description | Example |
| --- | --- | --- |
| **Functional** | Which action or business rule the system performs | Eligible members receive free shipping |
| **Quality** | With what attributes that action must execute | Quote API achieves p95 under 300 ms at defined load |
| **Constraint** | Technical, legal, or organizational limit that must be obeyed | Payment data must not be written to application logs |
| **Acceptance criterion** | Concrete evidence used to decide whether the requirement is met | Test at the 500,000 VND threshold confirms policy behavior |
| **Operational condition** | How the behavior is monitored and maintained post-release | Alert fires when error rate exceeds SLO over a defined window |

These categories often overlap. For example, “do not log card data” is both a security requirement and an acceptance criterion for logging changes. Do not force every sentence into one strict label; ensure all parties understand and can verify it.

## 2. Moving from Vague Adjectives to Quality Scenarios

An effective way to clarify requirements is to write a **quality attribute scenario**. Instead of writing “the system must be fast,” specify who generates the stimulus, under what conditions, which component is affected, what response is expected, and how it is measured.

A scenario can have six parts:

1. **Source of stimulus:** who or what triggers the event?
2. **Stimulus:** what request, failure, load spike, data change, or action occurs?
3. **Environment:** is the system under normal conditions, peak load, dependency failure, or deployment?
4. **Artifact:** which API, module, database, worker, or whole system is affected?
5. **Response:** what must the system do?
6. **Response measure:** what metric proves the requirement is satisfied?

Example:

| Element | Unclear Scenario | Verifiable Scenario |
| --- | --- | --- |
| Source | Shopper | Authenticated client |
| Stimulus | Opens checkout page | Sends quote request with a valid cart |
| Environment | Normal | 200 requests/second, test dataset of 100,000 products |
| Artifact | System | Quote API and its synchronous dependencies |
| Response | Must be fast | Returns quote or defined error without unbounded waiting |
| Measure | Fast | p95 under 300 ms in agreed load test, timeout rate below set threshold |

The numbers in these examples are **illustrative assumptions**, not universal standards. Teams must derive thresholds from user needs, baseline data, cost, and operational capacity.

### 2.1. Performance Scenario Example

```text
Attribute: Performance
Source: Authenticated client
Stimulus: Send quote calculation request
Environment: 200 requests/second, representative dataset of 100,000 products
Artifact: Quote API and synchronous dependencies
Response: Return quote or defined error
Measure:
  - p95 latency < 300 ms
  - timeout rate < 0.1%
  - measured over a steady 15-minute window
  - record offered load and completed throughput
```

This scenario leads directly to a load test, dashboard, and SLO. It also raises architectural questions: where do caching, queries, connection limits, and scaling need attention?

### 2.2. Reliability Scenario Example

```text
Attribute: Reliability
Source: Primary database
Stimulus: Connection drops while writing an order
Environment: Request is inside a transaction
Artifact: Order service and repository
Response:
  - Do not return success before commit is confirmed
  - Leave no half-written order state
  - Allow looking up outcome if response is lost after commit
Measure:
  - Integration test verifies rollback/commit
  - Retrying with same request ID does not create a second order
  - Zero orders in invalid state during reconciliation checks
```

This scenario ties quality to data invariants, transactions, and idempotency. Tracking uptime percentage alone does not verify correct behavior when a commit or response is interrupted.

### 2.3. Maintainability Scenario Example

“Maintainable” is hard to measure with a single number. Write a scenario anchored to **a common type of change**:

```text
Attribute: Modifiability
Source: Product team
Stimulus: Change free-shipping threshold
Environment: Policy applies to one market version
Artifact: Shipping policy and use cases consuming the policy
Response:
  - Rule is updated at the policy owner's location
  - Quote and order placement continue using the same contract
  - Unrelated modules need no edits
Measure / evidence:
  - Single source of policy decision
  - Boundary unit tests and caller integration tests pass
  - Diff contains no duplicated conditionals across use cases
  - Review confirms clear responsibilities and dependency direction
```

This measures **how feasible a concrete change is**, not a blanket claim that all future changes will be easy. Teams can also track lead time, modules touched, and regression rate, interpreted alongside requirement complexity.

## 3. Choosing Measurable Criteria Without Creating Perverse Incentives

A good criterion must be concrete enough to check without encouraging the team to game numbers at the expense of real quality.

### 3.1. Matching Metrics to Attributes

| Attribute | Useful Metrics / Evidence | What to Avoid |
| --- | --- | --- |
| Performance | p95/p99, throughput, timeouts, CPU/RAM under defined workload | Relying only on average latency |
| Reliability | Success rate, errors by severity, MTTR, invariant violation count | Counting raw errors while ignoring request volume |
| Security | Negative authz tests, completed scan results, finding remediation time | Treating a clean scan as proof of zero vulnerabilities |
| Maintainability | Number of places owning the same rule, change propagation, testability, review evidence | Optimizing only line count or complexity score |
| Compatibility | Contract tests, schema diffs, testing older client versions | Testing only the newest server |
| Resilience | Recovery time, retry success rate, post-error state | Testing only the happy path |
| Observability | Rate of requests with linked traces/logs, metric completeness, detection time | Collecting excessive sensitive data |

### 3.2. Defining Numerator, Denominator, and Measurement Window

For any rate, write it explicitly:

```text
failureRate = failedRequests / eligibleRequests
```

In practice, you must also lock down:

- Does a request retried three times count as one business request or three attempts?
- Are client-aborted requests included in the denominator?
- Do client invalid-input errors count as service errors?
- Is the window 5 minutes, 1 hour, or 30 days?
- When telemetry is missing or dropped, is it reported as 0 or missing data?

Similarly, “recovery time under 30 minutes” must specify whether the clock starts when the incident begins, when it is detected, or when someone acknowledges it. Otherwise, two teams can report the same number while measuring two different things.

### 3.3. Using Percentiles Correctly

For performance, averages hide slow tail requests. `p95` means roughly 95% of observations fall at or below the 95th percentile value under the chosen calculation method; it does not mean every request is faster than p95.

The agreement must state:

- Measurement start and end boundaries.
- Request types and key segments.
- Workload, data size, cache state, and environment.
- Duration long enough to be representative and sampling method.
- How errors, timeouts, and cancelled requests are counted.
- Histogram source or raw data used to compute percentiles.

Never average per-minute p95 values to claim an hourly p95. To aggregate percentiles across windows, combine compatible distributions/histograms or appropriate underlying samples.

### 3.4. Adding Guardrails to Prevent One-Sided Optimization

If the only goal is p95 under 300 ms, a team could reject slow requests quickly to make latency look good. Always evaluate together:

- p95/p99 latency.
- Error and timeout rates.
- Offered load and completed throughput.
- Resource consumption.
- Rejected request rate.
- Result correctness.

A criterion can pass on speed while failing on correctness. Guardrails ensure the agreement reflects **what users actually experience**, not just a convenient dashboard number.

## 4. What Sections Should a Quality Agreement Contain?

The following template works for a requirement or high-risk change:

| Section | What to Record |
| --- | --- |
| **Goal** | User problem or risk being addressed |
| **Scope** | Services, modules, APIs, user segments, and environments |
| **Scenarios** | Source, stimulus, environment, artifact, response |
| **Acceptance criteria** | Specific testable conditions |
| **Metrics** | Units, numerator/denominator, percentile, window, workload |
| **Evidence** | Unit, integration, contract, load, security tests, reports, or observations |
| **Accountability** | Who decides, who implements, who verifies, who operates |
| **Trade-offs** | Cost, latency, security, compatibility, accepted limits |
| **Exceptions** | Waiver conditions, approver, scope, and expiration |
| **Operations** | Dashboards, alerts, runbooks, and post-release owner |
| **Changing the agreement** | How changes are proposed, reviewed, and approved when requirements shift |

This template does not need to become a long form for every task. For a small refactor inside a pure function, noting that the contract is unchanged and linking matching tests may suffice. For payments, personal data, or distributed transactions, more sections need explicit clarity.

## 5. End-to-End Example: Quality Agreement for Checkout

Suppose a team builds checkout for a retail platform. Stakeholders agree on these illustrative assumptions:

- Order-creation API accepts only valid requests from authenticated users.
- Product prices and promotions are verified server-side.
- Each logical request carries a stable idempotency key.
- Two orders are never created for the same logical request.
- An order enters `PAID` state only upon proper payment confirmation from the gateway.
- Sensitive payment data is never logged.
- Quote API has a separate performance target at defined load.

### 5.1. Writing Acceptance Criteria

| ID | Criterion | Evidence | Primary Verifier |
| --- | --- | --- | --- |
| AC-01 | Prices and promotions are computed from verified server data | Policy unit tests and pricing-source integration tests | Product + Engineering |
| AC-02 | Invalid requests create no order and emit no success event | API tests and DB/outbox state verification | QA + Engineering |
| AC-03 | Retries with the same idempotency key create no duplicate order/charge | DB integration tests and payment adapter tests | Engineering |
| AC-04 | Timeouts after sending a charge request are represented as unknown until reconciled | Failure injection and state contract tests | Product + Engineering + Operations |
| AC-05 | No card data or secrets are written to logs | Logging tests, config review, and appropriate scans | Security + Engineering |
| AC-06 | Quote API achieves p95 under 300 ms at 200 req/s on representative workload | Load test report with recorded environment | Performance/Operations |
| AC-07 | Dashboard displays payment errors, timeouts, and reconciliation status | Metric/trace inspection and runbook check | Operations |

These criteria can be split into tickets or tests. Crucially, each criterion has **one source of expectation and one type of evidence**.

### 5.2. Translating a Criterion Into Given/When/Then

Example AC-03:

```text
Given:
  A valid order-creation request with idempotency key K
  has been processed and produced orderId O.

When:
  The client resends the same logical request with key K.

Then:
  The system returns the result associated with O per contract.
  No new order is created.
  No second charge request is sent.
  No duplicate business event is emitted in violation of the contract.
```

This scenario is far more concrete than “support idempotency.” It also surfaces open questions to lock down: what if the same key arrives with a different payload? Is the key scoped per user, endpoint, or tenant? How long are keys retained? Should old results be returned after a policy change?

### 5.3. Identifying What One Test Cannot Conclude

A unit test mocking the payment gateway can confirm the application service passes the same idempotency key. It does not prove the real payment provider handles the key properly, that the DB enforces a uniqueness constraint, or that two concurrent requests cannot insert two rows.

Therefore, you may need:

- Unit tests for policies and state transitions.
- Integration tests with a real database or compatible environment.
- Contract tests against the payment adapter/provider sandbox.
- Concurrency and retry tests.
- Failure injection for post-send timeouts.
- Post-release monitoring.

The agreement should state **which evidence is mandatory pre-merge** and **which evidence is gathered in staging or production**.

## 6. Clarifying Accountability: Who Decides, Who Builds, Who Verifies?

A quality requirement usually spans multiple roles. Without explicit assignment, everyone assumes someone else is setting thresholds or owning operations.

### 6.1. Common Roles

| Role | Primary Responsibility in Quality Agreements |
| --- | --- |
| **Product owner / business owner** | Confirms needs, priorities, expected behavior, and acceptable trade-offs |
| **Architecture / technical lead** | Proposes solution, boundaries, technical risks, and architectural criteria |
| **Developer** | Clarifies feasibility, implements, writes tests, and supplies evidence |
| **QA / test engineer** | Turns criteria into scenarios, validates oracles and test coverage |
| **Security** | Evaluates threats, controls, and security evidence |
| **Operations / SRE** | Confirms operability, metrics, alerts, SLOs, and runbooks |
| **Data owner / DBA** | Confirms data ownership, schemas, migrations, retention, and consistency |
| **Support / customer-facing team** | Surfaces user impact and incident handling procedures |

One person can fill multiple roles in a small team. What must be avoided is **having no one ultimately accountable for a decision**.

### 6.2. Using RACI to Clarify Responsibilities

RACI is commonly defined as:

- **R — Responsible:** directly performs the work.
- **A — Accountable:** holds final accountability and decision authority.
- **C — Consulted:** provides two-way input.
- **I — Informed:** kept updated on outcomes.

Checkout example:

| Activity | Product | Tech lead | Developer | QA | Security | Operations |
| --- | --- | --- | --- | --- | --- | --- |
| Lock business behavior and priority | A | C | C | C | I | I |
| Choose technical boundaries and design | C | A | R | C | C | C |
| Implement logic and unit tests | I | A | R | C | C | I |
| Build acceptance/integration tests | C | C | R | A | C | I |
| Lock security criteria | C | C | R | C | A | C |
| Lock dashboards, alerts, runbooks | I | C | R | C | C | A |
| Accept residual risk | A or policy-delegated authority | C | I | C | C | C |

This table is an **illustrative assignment**. In practice, each item needs one clear **A** role or owner so neither side assumes the other decides. Authority to approve security or legal risks may belong to a dedicated specialist role under organizational policy rather than Product.

### 6.3. Accountability Does Not Mean Shifting Blame

When a criterion fails, helpful questions are:

- Was the criterion agreed upon beforehand?
- Who owns confirming expectations?
- Who owns implementation?
- What evidence was provided?
- Which boundary lacked testing?
- Do we need to update code, specs, tooling, or processes?

Never use RACI to hunt for individuals to blame. Its purpose is to ensure **decisions and work have clear owners** so issues get fixed.

## 7. Negotiating Trade-Offs Transparently

Quality attributes often conflict:

- Caching cuts latency but can serve stale data.
- Encryption and permission checks increase safety but add processing overhead.
- Strong consistency can increase latency or lower availability when dependencies fail.
- Extra verification steps boost reliability but lengthen response times.
- Abstractions aid future changes but add indirection and reading cost.
- Running all tests on every PR increases confidence but can slow feedback loops down excessively.

Conflicts cannot be resolved by saying “quality must always be highest.” Teams must **state options, risks, and boundaries explicitly**.

### 7.1. Trade-Off Table Example

| Choice | Benefit | Cost / Risk | Acceptance Condition |
| --- | --- | --- | --- |
| Cache quotes for 30 seconds | Reduces load and latency | Prices/promos may shift inside cache window | Expiry rule and server re-validation at checkout |
| Synchronous payment call | Simpler flow when fast and successful | Timeouts leave state unknown | Idempotency and reconciliation process |
| Run full integration suite on every PR | Early boundary failure feedback | Slow CI and high resource cost | Split suites, parallelize, keep tests stable |
| Support old API version for 6 more months | Protects active clients | Maintaining two contracts | End date and migration plan defined |
| Share one policy across flows | Reduces divergence across use cases | Risk of merging two distinct semantics | Same owner, meaning, and change lifecycle |

### 7.2. Recording Decisions, Not Just Outcomes

A technical decision can be recorded as:

```text
Decision: Cache quotes for at most 30 seconds.

Rationale:
  Reduce price-query load during peak hours.

Trade-off:
  Displayed prices may be stale for up to 30 seconds.

Safeguard:
  At order confirmation, server re-verifies prices and vouchers.
  If price changed, return a status requiring user re-confirmation.

Owner:
  Checkout tech lead.

Review trigger:
  When pricing policies change or stale-price metric exceeds threshold.
```

This is a content template for a decision record. If a decision affects public contracts or user data, the business owner and relevant roles must participate in approval.

## 8. Embedding Agreements Into the Development Workflow

An agreement is only useful if it appears where the team actually works.

### 8.1. Before Starting: Definition of Ready

A change is ready to implement when:

- The goal and affected users are clear.
- Business terms, units, and edge cases are confirmed.
- Relevant quality attributes are stated.
- Acceptance criteria are testable or have a plan to generate evidence.
- Scope and dependencies are known well enough to estimate.
- The decision-maker for conflicts or exceptions is identified.

Not every ticket needs a long spec. For small changes, Definition of Ready may be just a few clear sentences. Yet if a requirement says “fast, secure, reliable” and nobody can explain what that means, the team lacks a sound basis to commit.

### 8.2. During Implementation: Definition of Done

A change can be considered done when appropriate conditions are met:

- Functional behavior meets acceptance criteria.
- Tests at required layers have run with reports.
- Mandatory quality gates pass or have valid waivers.
- Affected API/schema contracts and docs are updated.
- Required logs, metrics, traces, and alerts are reviewed.
- Unresolved risks and limitations are documented.
- Operational ownership and rollback/recovery steps are established when needed.

**Definition of Done must not be a static checklist identical for every change.** A doc edit does not need a load test; a payment transaction change may need integration, concurrency, and failure tests.

### 8.3. Putting Criteria Where Work Lives

| Storage Location | Appropriate Content |
| --- | --- |
| Ticket/issue | Goal, scope, acceptance criteria, decision-maker |
| API specification | Schemas, error codes, compatibility, field semantics |
| Test suite | Repeatable executable scenarios |
| CI quality gate | Automated blocking or warning conditions |
| ADR/decision record | Trade-offs and rationale for chosen approach |
| Runbook | Operations, reconciliation, and recovery steps |
| Dashboard/SLO | Post-release measurement |
| PR description | Changes, evidence, limitations, links to decisions |

Never duplicate the same criterion across multiple independent documents where they drift apart. Pick **one authoritative source** for each kind of information and link to it.

## 9. When Requirements Cannot Be Measured Yet

Initial requirements sometimes lack baselines or technical clarity. Never invent a number just to make a ticket look concrete.

A responsible approach:

1. Record what is known and what is unknown.
2. Identify which decisions are blocked by missing data.
3. Run a time-boxed, scoped spike or measurement experiment.
4. Capture baselines in a representative environment.
5. Propose thresholds alongside cost and trade-offs.
6. Have the authorized owner approve the criteria.
7. Convert outcomes into tests, gates, or SLOs where appropriate.

Example: the Quote API’s current p95 is unknown. Rather than promising an arbitrary 100 ms, measure baseline under realistic workload, inspect dependencies, and propose a target grounded in user needs.

### 9.1. Distinguishing Targets, SLIs, and SLOs

- **SLI (Service Level Indicator):** a concrete measurement, e.g., ratio of valid requests completing successfully.
- **SLO (Service Level Objective):** a target for an SLI over a window, e.g., at least 99.9% success over 30 days.
- **SLA (Service Level Agreement):** a service commitment that may carry contractual or financial consequences; do not label every internal SLO an SLA.

Example:

```text
SLI:
  Successful eligible quote requests / all eligible quote requests

SLO:
  At least 99.9% over a rolling 30-day window

Measurement:
  Exclude only explicitly defined client-invalid requests.
  Include server errors and timeouts.
  Publish missing-telemetry rate separately.
```

This is an illustrative definition, not a universal target for all products. You must define eligible requests, denominators, error classes, and missing-telemetry handling. An SLO without a clear SLI definition cannot be evaluated fairly.

## 10. When Parties Disagree

Quality debates arise when incentives and costs differ. For example, Product wants to ship quickly, Security wants extra verification steps, and Operations refuses a service without alerts and rollback.

A productive resolution process:

### Step 1 — Return to User Outcomes and Risks

Ask what goes wrong if the criterion is missed? Who is impacted and how severe are the consequences?

### Step 2 — Separate Must-Haves from Nice-to-Haves

Classify legal/security mandates, committed contracts, UX targets, and internal improvements. Do not lump everything into one priority bucket.

### Step 3 — Offer Options and Trade-Offs

For instance: phased user rollout, initial rate limits, keeping the legacy API, or deferring a secondary feature to finish observability.

### Step 4 — Identify the Rightful Decision-Maker

The business owner decides product trade-offs; security/legal roles decide domain controls per policy; operations confirms readiness to accept and recover the service.

### Step 5 — Record the Decision and Review Triggers

Document the option chosen, rationale, accepted risk, approver, expiration, and signals that trigger re-evaluation.

### 10.1. When Not to Negotiate

Some constraints may be **non-negotiable requirements**, such as never exposing credentials or logging sensitive payment details under applicable policy. In those cases, find an engineering approach that satisfies the constraint rather than lowering thresholds to legitimize a violation.

If any exception is permitted, it must follow formal risk governance with clear scope and proper authority approval.

## 11. Managing Changes to Agreements Over Time

Quality requirements evolve when:

- User counts or data volumes grow.
- New markets, devices, or clients are added.
- Databases, cloud providers, or third-party services change.
- New threats are discovered.
- SLOs or operational costs shift.
- API contracts require a version bump.
- An original design assumption stops holding.

When updating an agreement, record:

| Question | Why It Matters |
| --- | --- |
| What changed relative to the old agreement? | Defines the new behavior/quality scope |
| Why is the change needed? | Links to user need or risk |
| Who approves it? | Ensures rightful decision authority |
| Are legacy clients or old data affected? | Prevents breaking existing contracts |
| Which tests/gates/SLOs must update? | Keeps evidence aligned |
| When does it take effect? | Distinguishes old and new entities |
| When will it be re-evaluated? | Prevents temporary goals from becoming permanent rules |

A quality agreement must be **managed as a living contract**, never quietly edited to make current metrics look compliant.

## 12. Evaluating Whether Agreements Are Actually Helpful

Look at practical signals:

| Signal | Evaluation Question | Limitation |
| --- | --- | --- |
| Rate of verified acceptance criteria | Does the team have evidence for commitments? | Criteria themselves might be incomplete or wrong |
| Debates caused by differing interpretations | Did agreements reduce ambiguity? | Separate healthy design debate from avoidable confusion |
| Risks caught before release | Do reviews/tests catch problems early? | Higher catch counts may reflect larger changes |
| Exception turnaround time | Is the decision workflow clear? | Speed does not guarantee good decisions |
| SLO and incident trends | Are operational outcomes improving? | Control for traffic, scope, and measurement changes |
| Time from requirement to testability | Does the team turn requirements into evidence early? | Do not optimize by skipping clarification |
| Rate of unowned criteria | Are requirements left without accountability? | Assess quality of ownership, not just count |

Never measure collaboration by meeting counts, document page counts, or checkboxes ticked. A far better gauge is **whether stakeholders share the same understanding of contracts and can produce evidence when needed**.

## 13. Common Misconceptions

| Misconception | Why It Falls Short | Better Practice |
| --- | --- | --- |
| “Fast and secure are already clear criteria.” | Lacks measurement points, workload, threats, or thresholds | Write concrete scenarios and metrics |
| “Developers decide all quality criteria.” | Some criteria belong to Product, Security, Operations, or Legal | Identify rightful decision owners |
| “Product just states requirements; engineering handles the rest.” | Engineering cannot guess business trade-offs | Align jointly on thresholds and consequences |
| “Having tests means we have an agreement.” | Tests may encode unapproved assumptions | Confirm test oracles and criteria |
| “High coverage means maintainable.” | Coverage measures neither responsibility nor changeability | Use modifiability scenarios and dependency reviews |
| “Internal SLO equals SLA.” | SLAs carry distinct contractual obligations | Use accurate terms and authority |
| “Just set very high thresholds to ensure quality.” | May be infeasible and encourage gaming metrics | Use baselines, user needs, and guardrails |
| “Exceptions are a process failure.” | Some trade-offs are intentionally accepted | Record waivers, approvers, and expiration dates |
| “Agreed once means never revisited.” | Scale, threats, and environments change | Version agreements and track effective dates |
| “More documents mean better collaboration.” | Copies drift and lose ownership | Maintain one authoritative source and link to it |
| “Every requirement must have a number.” | Some attributes require structured qualitative evidence | Use clear scenarios, reviews, and criteria |
| “Green gates mean the entire agreement passed.” | Gates check only what was configured | State limitations and missing evidence |

## 14. Applied Exercise: Agreeing on Quality Requirements for a Course Enrollment API

A team is building `POST /enrollments` for an online learning platform. Initial requirement from Product:

> “Enrollment must be fast, never lose seats, keep student data safe, and make it easy for us to add priority rules later.”

Assumed context:

- Each class holds at most 30 seats.
- Multiple application instances share one database.
- Students may click enroll repeatedly on slow networks.
- The system emits an event to send a confirmation email.
- Operations supports the service outside business hours.
- The team has no performance baseline yet.

Tasks:

1. **Clarify vague terms:** list questions to define “fast,” “never lose seats,” “safe,” and “easy to add rules.”
2. **Write four quality scenarios:** one for performance, one for seat-reservation concurrency, one for data protection, and one for policy modifiability.
3. **Write at least six acceptance criteria:** with concrete conditions, outcomes, and evidence; distinguish unit, integration, contract, and load tests.
4. **Lock denominators and measurement conditions:** for performance, specify workload, p95, timeouts, measurement window, and failed-request handling.
5. **Create a RACI table:** Product, Tech lead, Developer, QA, Security, and Operations; ensure every decision has one clear `A`.
6. **List three trade-offs:** e.g., caching, idempotency, outbox, consistency, or CI duration; state benefits, risks, and acceptance conditions.
7. **Define Definition of Ready and Done:** what must be clear before starting, and what evidence must exist before release?
8. **Resolve a disagreement:** Product wants to ship early, but concurrency integration tests cannot run yet; who decides, what evidence is needed, and when could an exception be accepted?
9. **Plan post-release monitoring:** metrics, alerts, runbooks, and post-release owners.

**Self-check guide:** “fast” means nothing without workload and measurement boundaries; “never lose seats” requires invariants and testing against the shared database, not just a single-JVM lock; “safe” requires identifying assets and threats; “easy to add rules” needs a concrete change type and clear policy ownership. Product confirms behavior and priorities; Security confirms security controls; Operations confirms operability; engineering proposes designs and evidence. Any exception for integration tests requires scope, approver, deadline, and compensating checks—never mark an unrun check as passing.

## 15. Key Takeaways

- **Quality requirements must be expressed as verifiable scenarios and criteria**, not left as adjectives like fast, safe, or maintainable.
- **Agreements require context, measurement points, workload, thresholds, evidence, and interpretation limits.**
- **Every decision needs an owner**; Product, engineering, QA, Security, and Operations contribute according to their responsibilities.
- **Negotiations must make trade-offs explicit**, along with accepted risks and review triggers.
- **Embed agreements into tickets, tests, API contracts, quality gates, ADRs, and runbooks**, maintaining one authoritative source per type of information.
- **Never invent thresholds without a baseline**; run a time-boxed measurement effort first, then lock targets on evidence.
- **Version agreement changes and effective dates**, protecting existing clients and historical data.
- **Evaluate collaboration by shared alignment and evidence**, not by meeting counts or page counts.

A good quality agreement turns “we want a good system” into **what must be true, under which conditions, who is accountable, and what evidence confirms it**. When agreed upon early and maintained across development, testing, and operations, teams make clearer decisions, handle trade-offs transparently, and improve code sustainably.
